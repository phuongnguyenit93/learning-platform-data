# Distinguishing Regular Markdown Links from Java Element References

> **Javadoc Markdown Chapter — updated as of 29/11/2026.** Java 23 introduced **Markdown Documentation Comments (JEP 467)** into `javadoc` as an **official** feature. The `///` syntax and link forms supported by the standard doclet continue working on **JDK 25 LTS, JDK 26, and JDK 27**, **without needing `--enable-preview`**. This lesson focuses on two mechanisms that are very easy to confuse: **Markdown links to a URI** and **semantic references to Java modules/packages/classes/members**. All examples use current syntax, without relying on superseded preview features or outdated documentation methods.

## 1. Problem: Same Square Brackets, Different Link Semantics

In an ordinary Markdown article, you write:

```markdown
[Javadoc Guide](https://docs.oracle.com/en/java/javase/25/javadoc/)
```

The destination is a **URL**, supplied completely by the author. The Markdown processor does not need to know Java has a `String` class, a `length()` method, or a `java.util` package.

However, inside a **Javadoc Markdown comment** in Java 23 or newer, you can also write:

```java
/// Uses [java.util.List] to hold data.
/// Measures length with [String#length()].
/// See [API description][String#isBlank()] when needed.
public class TextGuide { }
```

Here, the square brackets **do not contain a URL**—they contain a **Java program-element reference**. The standard doclet analyzes the element name using **Java symbol resolution**, determines the API documentation page/anchor itself, and builds the link. This is an **extension of Markdown reference links** inside `javadoc`, not universal Markdown syntax understood by every renderer.

**Quick distinguishing questions:**

- Is the target a **web page, user guide, homepage, issue, or file**? → Use a **Markdown URI link**.
- Is the target a **Java class, method, field, constructor, module, or package**? → Prefer a **Javadoc element reference**.
- Want to display custom prose different from the Java name? → Use **`[description][JavaReference]`** or `{@linkplain ...}`.
- Want to **only print a Java name without creating a link**? → Use a **code span ``name``** or plain text.
- Want to link to a **heading/anchor on a generated Javadoc page**? → See `##fragment` and Markdown `#fragment` in Section 9.

### Learning Objectives

After this lesson, learners can:

1. Accurately distinguish **`[text](URI)`, `[text][label]`, `[Class]`, and `[text][Class#method()]`**.
2. Write links to **modules, packages, classes, constructors, fields, and methods** using Java names resolved by the standard doclet.
3. Understand their relationship to `{@link}`, `{@linkplain}`, and `@see`, including choosing monospace vs. plain text.
4. Know when a Markdown reference label is **explicitly defined via `[label]: URI`** and when Javadoc **implicitly treats it as a Java element**.
5. Handle **overloaded methods, `#` symbols, array parameters, imports, name collisions**, external docs, and anchors.
6. Compile a Java 25+ file, run `javadoc`, inspect resulting HTML, and classify link errors.
7. Design CI/documentation review checks so documentation is never published with broken Java references, dead links, or misleading content.

## 2. How Javadoc Markdown Works in Modern Java

### 2.1. `///` Is the Official Markdown Documentation Comment

Since **JDK 23**, the standard doclet processes a sequence of contiguous `///` lines as a Markdown document attached to the Java declaration immediately following it:

```java
/// This is API documentation for [String].
///
/// Supports **bold**, _italic_, and links.
public final class TextGuide { }
```

To include an empty line inside the comment, you must write a **content-empty `///` line**. A **completely blank line without `///`** **breaks the documentation comment chain**, leaving earlier comments unattached to the intended declaration.

```java
/// First paragraph is no longer part of a contiguous documentation comment.

/// Only this paragraph attaches directly to the class.
public final class SeparateDocs { }
```

This is not preview. Projects using JDK 23, 24, 25, 26, or 27 can all generate Javadoc Markdown **without `--enable-preview`**. Because Java 23 is non-LTS, examples in this lesson use **JDK 25 LTS** for practice; if building with JDK 27, verify docs and configuration against actual JDK 27 behavior.

### 2.2. Underlying Grammar

The standard doclet supports:

- **CommonMark Markdown**, including headings, paragraphs, code spans, fenced code blocks, and links.
- Select extensions, such as **GFM pipe tables**.
- **Javadoc inline tags** `{@link ...}`, `{@code ...}`, `{@inheritDoc}` and **block tags** `@param`, `@return`, `@see`, `@throws`.
- **Java program-element reference links** added onto Markdown reference link rules.

**Important:** `/** ... */` remains a supported traditional Javadoc comment style. You **do not have to convert all old comments** to `///`, yet if wanting to use **`[Class]`** syntax to link Java APIs, put it inside a **Markdown documentation comment `///`** rather than assuming every Java comment is parsed as Markdown.

### 2.3. Which Links Need the Java Resolver?

| Pattern Written in `///` | How the Processor Interprets the Target | Example |
|---|---|---|
| **Inline URI link** `[text](URI)` | Uses the author-supplied URI directly. | `[OpenJDK](https://openjdk.org/)` |
| **Reference URI link** `[text][id]` and `[id]: URI` | Looks up the **label definition** within the allowed comment section, then uses that URI. | `[Docs][guide]` |
| **Shortcut Java link** `[JavaReference]` | When no explicit URI label is defined, standard doclet checks Java reference grammar and resolves symbol. | `[java.util.List]` |
| **Labeled Java link** `[text][JavaReference]` | Resolves Java element from right brackets, displays text from left brackets. | `[a list][java.util.List]` |
| **Javadoc inline tag** `{@link JavaReference}` | Resolves a Java reference via traditional Javadoc tag. | `{@link String#length()}` |
| **Literal code span** ``[JavaReference]`` | **Code text** only, generates no link. | ``[String]`` |

**What decides is not `[` or `]`**, but **link structure, existence of a reference definition, and standard doclet context**. Putting `[String]` in a GitHub README **without defining a reference** normally renders as plain text; putting `[String]` in `///` Javadoc in context makes the standard doclet treat `String` as the Java class.

## 3. Regular Markdown Links: Target Is a URI, Not a Java Symbol

In API documentation, **ordinary Markdown links** make sense when pointing to **sources outside Java APIs**, such as JEPs, RFCs, design guides, issue trackers, or user manuals.

### 3.1. Inline Link `[text](URI)`

```java
/// See [JEP 467](https://openjdk.org/jeps/467)
/// for the history of Markdown documentation comments.
public class DocLinks { }
```

Analysis:

1. **`JEP 467`** is the displayed text.
2. **`https://openjdk.org/jeps/467`** is the target URI.
3. Javadoc **does not check** whether `JEP 467` is a Java class/method name.
4. Even if Java classes get renamed, the link points to the same URI; **URIs can go dead or redirect** over time.

### 3.2. Markdown Reference Link with Explicitly Defined URL

Long docs often link repeatedly to one guide. Instead of repeating the URI:

```java
/// [Read the Oracle guide][oracle-guide] before writing docs.
/// Link details appear in [the same guide][oracle-guide].
///
/// [oracle-guide]: https://docs.oracle.com/en/java/javase/25/javadoc/using-markdown-documentation-comments.html
public class LinkNotes { }
```

Here:

- `[oracle-guide]: URI` is the **reference definition**.
- Both `[...][oracle-guide]` links use **that exact URI**, **without** asking Java whether an element named `oracle-guide` exists.
- The label can differ from the display text. The Markdown renderer uses the definition to emit links.
- In Javadoc Markdown, **the definition must reside in the same documentation comment**, and obey main description / block tag boundaries (see Section 8).

**Do not treat reference URI labels as a global store** where a `///` comment in file A defines a label and a `///` comment in file B consumes it. Each documentation comment is an independent parsing context.

### 3.3. Links to Files and Ordinary Anchors

```markdown
[Usage page](doc-files/usage.md)
[Related section](#example-section)
[Public page](https://example.org/docs/#configuration)
```

These are still **Markdown URI links**. For `doc-files/usage.md`, **the file must actually exist** in a location published/preserved by the standard doclet with the right relative path. For `#example-section`, you must know the **real anchor ID** of the generated HTML. `javadoc` does not automatically verify whether an external site or arbitrary fragment actually has content.

**Do not hand-construct paths to Java pages like `java/lang/String.html#length()`** when targeting a Java API. Javadoc HTML paths and anchors can vary by release, module/package layout, and doclet. Using a **Java program-element reference** delegates destination generation to the doclet.

### 3.4. Regular Links Do Not Resolve Java Overloads

Example:

```java
/// See [method on HTML page](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html).
```

This link merely points to the **`String` page**. It **does not** identify the `String.valueOf(int)` or `String.valueOf(Object)` overload. To link to a specific method, use `[String#valueOf(int)]` or `[convert int to string][String#valueOf(int)]`. The doclet checks parameter types and generates the matching anchor.

## 4. Java Element References: Markdown Links with Semantic Meaning

This is a major extension of **JEP 467**. The standard doclet allows the **label of a Markdown reference link** to carry **Javadoc program-element reference syntax**. If that label **has no explicit URI definition** and is structurally valid, the doclet **looks up the Java element** in documentation scope.

### 4.1. Short References, Shortcut, and Collapsed Forms

```java
import java.util.List;

/// Returns a [List] of valid elements.
/// Details in [java.util.List].
/// Compare with [String] and [String][].
public class ShortLinks { }
```

- `[List]`: **shortcut reference link** to `java.util.List` (via `import java.util.List;`).
- `[java.util.List]`: same target, written **fully qualified**; clearer when imports are absent or names collide.
- `[String]`: Java class `java.lang.String`, resolved via `java.lang` in Java.
- `[String][]`: equivalent **collapsed reference link** when no explicit URI definition exists.

Both **shortcut** and **collapsed** forms usually render the Java name in **monospace font**, similar to `{@link java.util.List}`. **Forms with replacement text** (Section 5) usually render in normal font.

### 4.2. Classes, Interfaces, Records, and Generic Types

```java
/// - [String]
/// - [java.util.List]
/// - [java.util.Map]
/// - [java.util.Map.Entry]
public class TypesGuide { }
```

These links point to the **declaration/documentation of the type**, not a runtime `List<String>` instance. `java.util.Map.Entry` is a **nested type**; Javadoc references resolve the type name without requiring you to guess `Map.Entry.html`.

When referring to a parameterized type, write **custom descriptive text**:

```java
/// Data is stored as a [list of strings][java.util.List],
/// with each value being a [String].
```

This avoids confusing a **generic usage** like `List<String>` with a separate documentation page per type argument. Javadoc reference syntax supports names with type parameters per specification, yet in ordinary API docs **linking to the `List` declaration** is easier to read and maintain.

### 4.3. Modules and Packages

```java
/// - Base Java module: [java.base/]
/// - Collections package: [java.util]
/// - Date/time package: [java.time]
/// - Class: [java.time.Instant]
```

Do not omit `/` in `[java.base/]` when **intentionally targeting a module**. When a module/package/class could share a name, **the `/` clarifies the target is a module** per Javadoc reference syntax. Module links normally go to the **module summary**; package links go to the **package summary**.

### 4.4. Fields, Enum Constants, and Methods

```java
/// - Field: [Integer#MAX_VALUE]
/// - Enum constant: [java.time.DayOfWeek#MONDAY]
/// - Parameterless method: [String#isBlank()]
/// - Method with parameter: [String#valueOf(int)]
/// - Method in current class: [#calculate(int)]
```

**`#` is Javadoc's member separator**, not a Markdown heading here. Inside a class defining `calculate(int)`, `[#calculate(int)]` is a valid reference to that class's own member. Without such a member, the doclet cannot resolve the reference.

### 4.5. Constructors and Method Overloads

An API can declare two methods with the same name:

```java
/// [#parse(String)] handles the simple form.
/// [#parse(String,int)] applies a size limit.
public final class ParserGuide {
    /// Parses with default settings.
    /// @param raw input
    /// @return processed string
    public String parse(String raw) { return raw; }

    /// Parses with a limit.
    /// @param raw input
    /// @param limit limit
    /// @return processed string
    public String parse(String raw, int limit) { return raw; }
}
```

Both `[#parse(...)]` point to **two distinct declarations**. **Do not rely on `[#parse]` when overloads exist** and a specific method is meant; writing the signature is far more stable. For constructors, references typically take `[ClassName#ClassName(Type)]` when targeting a specific constructor.

### 4.6. Summary of Reference Syntax

| Target | `///` Pattern | Meaning |
|---|---|---|
| Module | `[java.base/]` | Module page for `java.base`. |
| Package | `[java.util]` | Package page for `java.util`. |
| Class | `[String]` or `[java.lang.String]` | Declaration page for `String`. |
| Nested type | `[java.util.Map.Entry]` | Nested type page. |
| Field | `[Integer#MAX_VALUE]` | Field `MAX_VALUE`. |
| Enum constant | `[java.time.DayOfWeek#MONDAY]` | Enum constant `MONDAY`. |
| Parameterless method | `[String#isBlank()]` | Method with empty parameter list. |
| Overloaded method | `[String#valueOf(int)]` | Exact overload accepting `int`. |
| Member of current class | `[#calculate(int)]` | Member inferred from declaration context. |
| Constructor | `[Parser#Parser(String)]` | Constructor matching signature when present. |
| Javadoc heading anchor | `[custom section][Type##fragment-id]` | Fragment inside the type's documentation page. |

**The syntax is a Java symbol reference, not a reflection expression**: you do not invoke methods, load classes, or execute code when generating docs. The standard doclet simply looks up **program symbols and doc metadata**, then generates HTML hyperlinks.

## 5. Java References with Custom Display Text

In technical documentation, authors very often want to link an exact symbol while **displaying natural prose** instead of raw class/method identifiers.

### 5.1. `[description][JavaReference]`

```java
/// Use an [unmodifiable list][java.util.List]
/// and check [whether the string is blank][String#isBlank()].
```

Details:

- **Text in the first bracket pair** is the **label visible on the web page**.
- **Target in the second bracket pair** is the **Java program-element reference**.
- The standard doclet links to the **Java declaration**, matching the goal of `{@linkplain ...}`.
- The visible label usually uses **normal font**. To render only part of the label in monospace, add a **code span**.

Example mixing natural prose and code font:

```java
/// Read [the `isBlank()` method][String#isBlank()]
/// before processing input.
```

Above, with real backticks, the code span `isBlank()` sits **inside the display label** of the Markdown link, while the surrounding words stay in normal font.

### 5.2. Short Java Names vs. Fully Qualified Names

```java
import java.util.List;

/// [List] is concise enough when the import is unambiguous.
/// [java.util.List] clarifies the target for readers outside the module.
/// [the elements][java.util.List] reads more naturally in long sentences.
```

**Practical rule:** use **fully qualified names** when name collisions are possible, when docs might move to another package, or when links should **not depend on imports**. Use simple names when unambiguously resolved and improving source readability.

### 5.3. Markdown Link Labels Differ from Java Type Labels

Two examples:

```java
/// [`List` docs](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html)
/// [`List` docs][java.util.List]
```

Both can look identical visually yet behave very differently:

- The first **hardcodes an HTML page from one specific JDK**. If docs are published for a different JDK, the link still points to Java 25 unless manually edited.
- The second **points to a Java symbol**. The standard doclet decides the destination from module/package, generated docs, and Javadoc link configuration; maintainability is much higher.

**Do not confuse “has a URL to an API page” with “referenced a Java element.”** An HTML URL may open cleanly yet never verify overloads, member existence, or module resolution.

### 5.4. Display Font Comparison

| Syntax | Target | Typical Display |
|---|---|---|
| `[String]` | Java class `String` | `String` in monospace. |
| `[String][]` | Java class `String` | `String` in monospace. |
| `[string handling][String]` | Java class `String` | “string handling” in normal font. |
| ``[`String`][String]`` | Java class `String` | `String` in monospace because author put it in a code span. |
| `[String](https://example.org/)` | Web URI | “String” via normal Markdown rendering, not a class reference. |
| ``[String]`` | No target | Literal code text; **not clickable**. |

Font only communicates intent to readers; **it is not a check of link destination**. During review, inspect **generated HTML `href`** rather than merely checking whether text looks blue.

## 6. Comparing with `{@link}`, `{@linkplain}`, and `@see`

Markdown links to Java elements **do not delete** pre-Java 23 Javadoc tags. They remain valid in both `///` and `/** ... */`; what changed is gaining a **cleaner, Markdown-native** way to express them.

### 6.1. Two Ways to Write Monospace Links

```java
/// You can use [String#isBlank()] for input validation.
/// You can use {@link String#isBlank()} for input validation.
```

Given full context, both target the **same Java member**. `[String#isBlank()]` reads closer to Markdown, while `{@link ...}` fits codebases already using traditional Javadoc tags.

### 6.2. Two Ways to Write Plain-Text Links

```java
/// See [blank-string check][String#isBlank()].
/// See {@linkplain String#isBlank() blank-string check}.
```

Both carry an **author-chosen description** and usually render in normal font. To show the method name in monospace inside the description, write:

```java
/// See [`isBlank()` returning boolean][String#isBlank()].
```

### 6.3. When to Use `@see`?

`@see` is a Javadoc **block tag**: it normally adds an entry under **See Also**, rather than an inline link mid-sentence like a Markdown link:

```java
/// Method checking content.
///
/// @see String#isBlank()
/// @see java.util.List
```

Therefore:

- Write **`[String#isBlank()]`** or `{@link ...}` when readers should click **right inside the explanation**.
- Write **`@see String#isBlank()`** when building a reference list under **See Also**.
- You can use **both** when adding clear navigation value; avoid duplicating links repeatedly just to make docs look “well-linked.”

### 6.4. Semantic Mapping Table

| Javadoc Markdown Form | Closest Javadoc Tag Equivalent | Where Is the Link? |
|---|---|---|
| `[java.util.List]` | `{@link java.util.List}` | Inline, monospace Java text. |
| `[java.util.List][]` | `{@link java.util.List}` | Inline, monospace Java text. |
| `[a list][java.util.List]` | `{@linkplain java.util.List a list}` | Inline, plain text. |
| ``[`a list`][java.util.List]`` | `{@link java.util.List a list}` in link/code-label intent | Inline, monospace label via code span. |
| `[Guide](https://openjdk.org/jeps/467)` | No Java element; use appropriate URL/HTML link | Inline, URI destination. |
| `@see java.util.List` | Same tag | See Also section, not inline body. |
| ``java.util.List`` | `{@code java.util.List}` | **Creates no link**. |

Equivalence here means **destination semantics and primary presentation**, not promising **byte-for-byte identical HTML** between Markdown and Javadoc tag renderers. Inspect actual output if CSS/site themes impose special constraints.

### 6.5. Literal Text Differs from Links

Code span:

```java
/// Write `[String]` when teaching link syntax.
/// Write [String] when actually wanting to point to class String.
```

The first line **displays square brackets as text**, without resolving a Java reference. The second creates a Java element link. Similarly, inside a **fenced code block**:

```java
/// ~~~text
/// [String]
/// [String#isBlank()]
/// ~~~
```

both bracketed lines are **literal examples**, not rendered links. This matters greatly when writing tutorials about Javadoc syntax itself: put `[Class#method()]` inside code spans/fences for copying, and outside literal contexts to make it clickable.

## 7. Java Reference Resolution: Imports, Overloads, and Name Collisions

### 7.1. JavaDoc Looks Up Symbols by Java Context

Reference `[List]` is not resolved by guessing which directory holds `List.html`. The doclet uses **Java program-element reference syntax**, examining **the current package/class, relevant imports, and program element structure**.

```java
package example.docs;

import java.util.List;

/// Short reference [List] points to java.util.List.
/// Write [java.util.List] when wanting explicit package clarity.
public class ImportGuide { }
```

If the project later adds another class also named `List` or changes imports, `[List]` may become **hard to read, ambiguous, or point to the wrong target**. For public API contract docs, consider **fully qualified references**.

### 7.2. Members in the Current Class

```java
/// See [#calculate(int)] for computation details.
public final class Calculator {
    /// Computes the square.
    /// @param value number to square
    /// @return square
    public int calculate(int value) { return value * value; }
}
```

`[#calculate(int)]` searches for the member in **Calculator**. If you move the comment to another class, that reference may break; for reused docs, writing `[Calculator#calculate(int)]` is clearer.

### 7.3. Overloads Require Parameter Signatures

Suppose:

```java
public static String valueOf(int number);
public static String valueOf(Object value);
```

These two declarations are **illustrative API shapes**, not a standalone compilable Java file since bodies are omitted. To point accurately:

```java
/// [String#valueOf(int)] is the overload accepting primitive int.
/// [String#valueOf(Object)] is the overload accepting Object.
```

**Do not guess anchor URLs.** Put the signature in the Java reference and let Javadoc resolve it. When method signatures change, CI documentation builds should catch invalidated references.

### 7.4. Array Parameters: Escaping Square Brackets

In a **Markdown reference link**, `[` and `]` carry syntactic meaning, so when a Java method takes an **array parameter** you must **escape square brackets** inside the parameter type name:

```java
/// Convert char array with [String#copyValueOf(char\[\])].
/// Another phrasing: [copy characters][String#copyValueOf(char\[\])].
```

Step-by-step explanation:

1. `String#copyValueOf(char[])` is the intended **Java reference**.
2. Markdown must see the parameter type's square brackets as **literal**, so write `char\[\]` in `///` source.
3. Use `[String#copyValueOf(char\[\])]` or `[description][String#copyValueOf(char\[\])]`.
4. In **generated HTML**, Javadoc builds the destination from the method and type signature, without literal backslashes in the Java method name.

**Do not drop the escapes inside Markdown square brackets as `String#copyValueOf(char[])`** hoping every renderer parses it right. Oracle explicitly cites this as a case requiring escaping per CommonMark.

### 7.5. Distinguishing Java `#` from Markdown `#`

| Written Form | Processor | Target |
|---|---|---|
| `[#calculate(int)]` | Javadoc reference resolution | Method in context class. |
| `[Calculator#calculate(int)]` | Javadoc reference resolution | Method in `Calculator`. |
| `[Section A](#section-a)` | Markdown URI link | Fragment `section-a` on current page. |
| `[Section A][Calculator##section-a]` | Javadoc fragment reference | Anchor `section-a` on `Calculator`'s page. |

Specifically, **`##` inside a Java reference** denotes a **URI fragment on the Java element's documentation page**, not “two level-2 Markdown headings.” See Section 9 for details.

## 8. Precedence Rules for Markdown Reference Definitions

This is the **easiest area to misunderstand** when combining CommonMark with Javadoc extensions.

### 8.1. No Explicit URI Definition → Try Java Symbol

```java
/// See [String] when working with text.
public class AutoRefGuide { }
```

If no `[String]: ...` definition exists and `String` resolves, this is a **Java element link**. The doclet creates the link using Java semantics.

### 8.2. Explicit `[label]: URI` Exists → Use URI

```java
/// Here is [String] as explained by the author.
///
/// [String]: https://example.org/language-notes
public class ExplicitRefGuide { }
```

Within **the same valid comment section**, `[String]: URI` is an **explicit Markdown reference definition**, so `[String]` now uses the **URI**, and is **not** implicitly resolved to `java.lang.String`.

**Risk:** naming a Markdown reference label after a common Java class (like `String`, `List`, `Map`) can mislead readers into **thinking it is an API link**. Avoid this by using URL-descriptive labels like `oracle-guide`, `design-note`, `project-readme`.

### 8.3. Labels Must Stay in the Same Comment and Valid Section

The standard doclet **does not allow a Markdown reference link label to point to a definition in another comment**. Moreover, a documentation comment is split into the **main description** and **inline/block tag** regions. An **explicitly defined URI reference label** must reside **in the same section** where that reference is used.

**Correct example:**

```java
/// Read the [guide][guide] on Javadoc Markdown.
///
/// [guide]: https://docs.oracle.com/en/java/javase/25/javadoc/using-markdown-documentation-comments.html
///
/// @see java.lang.String
public class SamePartRefGuide { }
```

`[guide]` is defined inside the **main description**, where `[guide][guide]` also sits. **Do not** move `[guide]: ...` into `@param`/`@return` assuming links in the main description can still reach it.

### 8.4. Important Exception in the First Sentence

Per the **JavaDoc Documentation Comment Specification**, do not use a **reference link in the opening summary sentence** if it relies on a **user-defined Markdown reference definition located elsewhere in the comment**. When needing a URI in the first sentence, use an **inline URI link**:

```java
/// See [Oracle documentation](https://docs.oracle.com/en/java/javase/25/javadoc/)
/// to understand how API HTML is generated.
public class FirstSentenceGuide { }
```

After the first sentence, you can use `[description][guide]` with `[guide]: URI` in the same comment section. **Implicit Java-element reference links** like `[String]` are not “user-defined link reference definitions”; they use the Javadoc program-element mechanism.

### 8.5. Label Shaped Like a Java Reference That Fails to Resolve

```java
/// See [ClassDoesNotExist#missing()].
public class BadJavaRefGuide { }
```

Because the label has the form of a **Java program-element reference** and **no explicit URI definition exists**, the standard doclet attempts resolution and **reports an error when no matching element is found**. This **differs** from a Markdown URI link `[title](https://example.org/)`: Javadoc cannot check the Java symbol table to know whether an external URL will remain alive later.

**Not every broken Markdown sequence makes `javadoc` error**: CommonMark can render unrecognized constructs as plain text. Thus combine **doclet diagnostic checks with visual HTML inspection**.

## 9. Links to Headings, Fragments, and Generated Documentation Pages

Markdown links to headings on the current page and Javadoc references to fragments of a Java element **both use `#` in syntax**, yet follow **two distinct mechanisms**.

### 9.1. Same-Page Markdown Link via `#fragment`

```java
/// [Jump to usage guide](#usage-guide).
///
/// ## Usage guide
///
/// Examples here use [String].
public class HeadingLinks { }
```

Above:

- `[Jump to usage guide](#usage-guide)` is a **Markdown inline URI link**.
- `usage-guide` is a fragment on **the current page**, typically generated by the doclet from heading `Usage guide` per heading ID rules.
- If you rename the heading, the fragment may change; **inspect the actual `id` in HTML**.

### 9.2. Javadoc Reference Using `##fragment`

Oracle Javadoc supports a **Java reference to a fragment**:

```java
/// [Go to Usage guide][HeadingLinks##usage-guide].
```

Meaning:

1. The doclet locates **program element `HeadingLinks`**.
2. The doclet points to **its HTML page**.
3. `##usage-guide` specifies **fragment `usage-guide` on that page**.

The benefit is **not hardcoding HTML filenames and directory paths**. `[HeadingLinks##usage-guide]` links to the fragment, yet **does not verify via the Java symbol table that a custom fragment always exists**; you still need to check IDs/HTML after building, especially when renaming headings.

### 9.3. When to Use Which Form?

| Need | Syntax | Risk to Check |
|---|---|---|
| Section on the **same page** | `[guide section](#usage-guide)` | Does `id` match generated HTML? |
| Heading in **another class's** docs | `[guide][HeadingLinks##usage-guide]` | Class exists and fragment exists. |
| Java **Method** | `[HeadingLinks#methodName()]` | Method/signature exists. |
| **External web page** | `[guide](https://docs.example.org/)` | URL alive, SSL, redirects, version. |
| **File in doc-files** | `[guide](doc-files/usage.md)` | File published and relative path accurate. |

**Note on headings:** In `///` Markdown, use `#`/`##` logically and let the standard doclet adjust HTML heading levels. Do not mechanically enforce `<h4>` HTML rules for member docs inside Markdown source. Nevertheless, **anchor `id`s must still be inspected on output HTML** when linking fragments.

## 10. Complete Java Example: Both URI Links and Java Element Links in One Class

This is the main lab. Create **`src/sample/docs/LinkGuide.java`** in your practice directory; compile with **JDK 25 LTS or newer**. The file simultaneously illustrates:

- Direct Markdown URLs and URLs defined via reference labels.
- Shortcut Java references, labeled links, module/package/class/member links.
- Overloaded methods, fields, array parameters needing escaping.
- Links to headings via `##fragment`.
- Code spans containing link syntax without generating hyperlinks.
- `{@link}`, `{@linkplain}`, `@see`, and block tags.

### 10.1. Complete Source: `LinkGuide.java`

```java
package sample.docs;

import java.util.List;

/// Guide to API links based on [List] and [String].
///
/// ## Link targets
///
/// **Markdown URI links:**
///
/// - [JEP 467](https://openjdk.org/jeps/467)
/// - [Oracle Guide][oracle-guide]
///
/// **Java element references:**
///
/// - Module: [java.base/]
/// - Package: [java.util]
/// - Class: [java.util.List]
/// - Field: [LinkGuide#DEFAULT_LIMIT]
/// - Method: [String#isBlank()]
/// - Overloaded method 1: [#parse(String)]
/// - Overloaded method 2: [#parse(String,int)]
/// - Method taking array: [String#copyValueOf(char\[\])]
///
/// **Java element links with custom text:**
///
/// - [parse with limit][#parse(String,int)]
/// - [simple `parse`][#parse(String)]
/// - [jump to this page's heading][LinkGuide##link-targets]
///
/// **Still-valid Javadoc inline tags:**
///
/// - {@link String#isBlank()}
/// - {@linkplain String#isBlank() blank-string check}
///
/// **Literal only:** `[String]` creates no hyperlink.
///
/// [oracle-guide]: https://docs.oracle.com/en/java/javase/25/javadoc/using-markdown-documentation-comments.html
///
/// @see String#length()
/// @see java.util.List
public final class LinkGuide {

    /// Default length limit for parsed input.
    public static final int DEFAULT_LIMIT = 32;

    private LinkGuide() { }

    /// Parses a string using the default limit.
    ///
    /// Use [#parse(String,int)] when specifying a custom limit.
    ///
    /// @param raw input content, must not be blank
    /// @return value wrapped in an [Entry]
    /// @throws IllegalArgumentException if input is invalid
    public static Entry parse(String raw) {
        return parse(raw, DEFAULT_LIMIT);
    }

    /// Parses a string with the specified size limit.
    ///
    /// Uses [String#strip()] before validating data.
    ///
    /// @param raw input content
    /// @param limit maximum character count after trimming both ends
    /// @return new [Entry] result
    /// @throws IllegalArgumentException if input or limit is invalid
    public static Entry parse(String raw, int limit) {
        if (raw == null || limit < 1) {
            throw new IllegalArgumentException("Invalid input");
        }
        String cleaned = raw.strip();
        if (cleaned.isEmpty() || cleaned.length() > limit) {
            throw new IllegalArgumentException("Invalid length");
        }
        return new Entry(cleaned);
    }

    /// A validated input result.
    ///
    /// @param value data trimmed at both ends
    public record Entry(String value) { }

    /// Entry point to run a console smoke test.
    ///
    /// @param args unused
    public static void main(String[] args) {
        Entry entry = parse("  demo  ");
        System.out.println(List.of(entry));
    }
}
```

**Why use `List` in the source?** `import java.util.List;` both lets `[List]` resolve by simple name and is used in `main` to produce output. Additionally, `Entry` is a public nested record inside the class; `[Entry]` links navigate to its documented declaration when the doclet includes that type.

**Why keep reference definition `[oracle-guide]: ...` in the main description?** Because it serves `[Oracle Guide][oracle-guide]` in the same main part of the comment, before `@see`, without relying on a label in another comment or block tag.

### 10.2. Compile, Run, and Generate Javadoc

**Bash (Linux/macOS) or PowerShell (Windows)**, run from the directory containing `src/`:

```bash
java -version
javac -version
javadoc --version

javac --release 25 -d out src/sample/docs/LinkGuide.java
java -cp out sample.docs.LinkGuide

javadoc -encoding UTF-8 -charset UTF-8 -Xdoclint:all -Werror \
    -d api-docs src/sample/docs/LinkGuide.java
```

**PowerShell** (do not use Bash-style `\` for line continuation):

```powershell
java -version
javac --release 25 -d out src/sample/docs/LinkGuide.java
if ($LASTEXITCODE -ne 0) { throw "javac failed" }

java -cp out sample.docs.LinkGuide
if ($LASTEXITCODE -ne 0) { throw "java failed" }

javadoc -encoding UTF-8 -charset UTF-8 -Xdoclint:all -Werror -d api-docs src/sample/docs/LinkGuide.java
if ($LASTEXITCODE -ne 0) { throw "javadoc failed" }
```

**Condition:** the `javac --release 25` commands above require **`javac` from JDK 25 or newer supporting target 25**, though learners should prefer **JDK 25** for the initial environment. If using JDK 27 to generate docs, the standard doclet/HTML/Java platform docs correspond to **JDK 27**, and output should be verified on that version. No `--enable-preview` is needed for `///` and links from JDK 23 onward.

Program output when running `main`:

```text
[Entry[value=demo]]
```

Documentation is expected to generate HTML files including:

```text
api-docs/
  index.html
  sample/docs/LinkGuide.html
  sample/docs/LinkGuide.Entry.html
  ...
```

**`api-docs` is the output directory from the learner's own run**, not a file created by a Worker in the lesson repository. Exact auxiliary filenames and HTML details may vary by JDK release. Open **`api-docs/sample/docs/LinkGuide.html`** first.

### 10.3. Do You Need to Download Java API Docs from the Internet?

The default example omits `-link` so it **does not depend on Internet access during doc generation**. However, to actually get hyperlinks pointing to **externally documented JDK platform APIs** (such as `String`, `List`, or `java.base/`), generate docs with appropriate **platform external links** for the JDK version:

```bash
javadoc -encoding UTF-8 -charset UTF-8 -Xdoclint:all -Werror \
    -link https://docs.oracle.com/en/java/javase/25/docs/api/ \
    -d api-docs-linked src/sample/docs/LinkGuide.java
```

`-link` declares **external API documentation**, distinct from `[Oracle docs](https://...)` inside a comment. If CI lacks Internet access, use `-linkoffline` with pre-cached external doc metadata per team policy; **do not assume online `-link` always works**. Java references to **members of the project itself being generated** (like `[#parse(String)]`) need no external URL.

**Rendered output can differ across `-link` configs, JDK versions, and documented type scopes**, yet the link in source remains a **Java reference**: authors do not manually write URLs per method.

### 10.4. Hyperlinks to Verify Yourself in HTML

| Content on `LinkGuide.html` | Expected Destination | Why? |
|---|---|---|
| “JEP 467” | `https://openjdk.org/jeps/467` | Markdown URI link. |
| “Oracle Guide” | Oracle `using-markdown-documentation-comments.html` | Defined Markdown reference URL. |
| “List” | Java API docs for `java.util.List` | Java element reference, per `-link`/platform docs. |
| “Overloaded method 1” | `parse(String)` in `LinkGuide` | Java reference resolves exact signature. |
| “Overloaded method 2” | `parse(String,int)` in `LinkGuide` | Distinct from overload 1, different anchor. |
| “Field” | `DEFAULT_LIMIT` in `LinkGuide` | Java field reference. |
| “jump to this page's heading” | `LinkGuide.html` fragment `link-targets` | `##fragment` in Java element reference. |
| “Literal only: `[String]`” | **No separate `href` for `[String]`** | Code span does not parse into a link. |
| “See Also” | `String#length()`, `java.util.List` APIs | `@see` block tags, not duplicated inline in body. |

**Acceptance check:** HTML contains **two distinct overload targets**, URI links point to the right websites, Java links point to the right elements, and literal code spans **do not become hyperlinks**. Do not rely solely on `javadoc` returning exit code 0.

## 11. Linking to Java Elements in Other Libraries and Java Platform APIs

An internal library often generates Javadoc **only for its own APIs**, yet may want to link to:

1. Declarations in the project currently processed by `javadoc`.
2. Declarations from a **dependency** or a **JDK module** outside the exported source set.
3. **Non-Java-API** guides like OpenJDK JEPs, company docs, or RFCs.

These three goals use **different mechanisms**.

### 11.1. Declarations in the Same Generation Run

```java
/// [#parse(String)] leads to a method in the current class.
/// [LinkGuide.Entry] leads to the documented nested record.
```

Here Javadoc creates links to pages and anchors **it generates itself**. Authors **do not need** to know HTML directories, filenames, or doclet anchor conventions.

Thus when refactoring code:

- If moving `parse`, update `[#parse(String)]` to reference its new location.
- If renaming a method/changing its signature, re-verify docs; old references may fail.
- If a class becomes non-public or excluded from docs scope, **the target may lack a public HTML page** even if code compiles.

### 11.2. Declarations in Dependency/JDK Docs

Example:

```java
/// Returns a [java.util.List] of data.
/// Length calculation details in [String#length()].
```

In a project generating only its own classes, `java.util.List` and `String` typically link to **Java Platform documentation**. To direct destinations to an **external doc set**, the standard doclet provides options:

| `javadoc` Option | Purpose | Condition |
|---|---|---|
| `-link URL` | Registers **external API docs** via its URL/path and metadata. | Access to external docs/metadata during generation. |
| `-linkoffline URL PATH` | Registers display URL while using **local metadata** of external API to resolve. | Version-matched external doc metadata prepared ahead. |
| `-d OUTPUT` | Sets HTML output destination for generated docs. | Does not download external pages into OUTPUT. |
| `-Xdoclint:all` | Enables broader checks for Javadoc comments. | Does not replace an external website link checker. |
| `-Werror` | Treats `javadoc` warnings as build errors. | Does not catch all dead URLs or missing fragments. |

**Important:** `-link` is **not** the URI target of a single link in a comment—it is **configuration for the entire API docs build**. Writing `[String]` still requires the doclet to resolve symbol `String`, after which configuration decides where to point.

When wanting a **fixed link to a guide page** (not a Java declaration), choose Markdown `[Guide](https://...)` rather than `-link`.

### 11.3. Knowing a URL Does Not Mean a Symbol Exists

Example:

```java
/// [List Guide](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html)
```

`javadoc` can generate HTML with this link even when:

- The external site returns **404**.
- The URL targets an **older JDK version**, not the API the project supports.
- The author really meant `List#of(E...)`, yet the link only points to class `List`.

Conversely:

```java
/// [java.util.List#of()]
```

is parsed as a **Java member reference** and resolves the zero-argument overload of `List.of` when the symbol is present. For an overload taking specific parameter counts/types, write the exact signature instead of guessing from method names.

### 11.4. Multi-Module and JPMS

For projects using the Java Platform Module System, Javadoc references can carry a **module name** in front:

```java
/// [java.base/java.lang.String]
/// [java.base/java.util.List]
/// [java.base/]
```

When generating multi-module documentation:

- Include module names when needing to clarify the **owning module** or avoid ambiguity.
- Target classes/packages that are **exported/visible** per docs config; do not assume public docs for every internal package.
- Configure **module-path/class-path/source-path** consistently with how the project builds, then run `javadoc` on the exact source/module inputs.
- Do not confuse **`module/Type`** in a Java reference with an author-guessed **file path `module/Type.html`**.

**The public API contract matters more than a “blue-colored link.”** If a symbol is missing because a dependency was omitted from classpath/module-path or unexported, fix the **build configuration and reference**; never substitute a fake URL to dodge a diagnostic.

## 12. Diagnosing Broken Links: Reading Diagnostics and HTML Output

### 12.1. Not All Failures Look the Same

| Symptom | Cause Category | How to Fix |
|---|---|---|
| `[String]` appears unclickable in README | README uses plain Markdown, **lacking Javadoc element extensions**. | In READMEs use real URLs or reference URI definitions. |
| `[List]` in Javadoc points to wrong class | Missing import, name collision, different package/module context. | Write `[java.util.List]` and inspect source/imports. |
| `[Class#method()]` reports reference error | Nonexistent method, different overload, non-visible class. | Use exact qualified name and current source signature. |
| `[String#copyValueOf(char[])]` misparsed | Unescaped `[ ]` in array parameter. | Write `[String#copyValueOf(char\[\])]`. |
| `[oracle-guide]` fails to link as intended | Label lacks definition in same comment section. | Use `[text](URI)` or `[text][oracle-guide]` + `[oracle-guide]: URI` in scope. |
| `[String]` unexpectedly links to a website instead of the class | Explicit `[String]: https://...` exists in the comment. | Rename URI label to `java-doc-guide` and reserve `[String]` for the class. |
| Java platform link points to unexpected JDK | External `-link` docs selected wrong release. | Pin docs URL to supported JDK, verify generated `href`. |
| Link to heading 404s / fails to scroll | Wrong `#fragment` or `##fragment`, or heading changed. | Open HTML, inspect `id`, update reference. |
| `[String]` inside code fence is unclickable | This is **literal code**, expected behavior. | Put links outside code spans/fences if wanting real hyperlinks. |
| Website URL in Markdown breaks | Site changed host/path or network error. | Run external link checker separately; review URL/redirect policy. |
| `javadoc` exits 0 yet HTML is wrong | Bad Markdown can render as plain text, or fragment is missing. | **Review HTML** and assert link output with proper tests. |

### 12.2. Negative Test: Nonexistent Java Element

Create **`BrokenJavaLink.java` in a test directory**:

```java
/// Intentionally references [MissingService#notThere()].
public final class BrokenJavaLink { }
```

Generate docs:

```bash
javadoc -Xdoclint:all -Werror -d broken-docs BrokenJavaLink.java
```

**Expected:** the doclet tries to resolve the Java reference and **emits a diagnostic because no matching symbol exists**; with `-Werror` the job fails on link errors. **Never include this intentionally broken file in released docs.**

**Difference from URI links:** replacing the comment with:

```java
/// Here is [an example page](https://example.org/does-not-exist).
public final class ExternalUrlGuide { }
```

allows `javadoc` to generate a hyperlink with that URI **without verifying whether the external URL returns HTTP 200**. Do not treat `-Werror` as a promise that “every external link is alive.”

### 12.3. Negative Test: Missing Markdown Label Definition

Example:

```java
/// See [internal guide][missing-guide] for details.
public class MissingUriLabel { }
```

If `[missing-guide]` lacks a definition in the same comment section, it may **fail to produce a proper link** and render as **literal Markdown text** or emit a diagnostic depending on structure/content. Thus this case **requires reviewing output**, rather than assuming “anything in `[...]` is guaranteed to be a link.”

**Note:** `[missing-guide]` differs from `[MissingService#notThere()]`. The former is a Markdown label that may not match Java reference syntax; the latter clearly looks like a Java class/member reference, so Javadoc rules flag an error when the element is absent.

### 12.4. Inspecting Generated HTML in a Browser

After generating `api-docs/sample/docs/LinkGuide.html`:

1. Open the file in a **browser** (or staged docs server).
2. Hover/click **JEP 467**, **Oracle Guide**, **List**, **String#isBlank()**, **parse(String)**, and **parse(String,int)**.
3. Verify the two overloads jump to **distinct anchors**.
4. For `##link-targets`, confirm clicking scrolls to the “Link targets” heading, not staying at the top of the page.
5. For `[String]` inside a code span, confirm it is **literal text**.
6. Inspect `See Also` and method `@param/@return` entries.
7. Check mobile/accessibility views and link colors/underlines so clickable targets are obvious.

**Do not inspect `href` strings with a naive grep if HTML is minified/escaped or changes format across JDKs.** Query DOM/HTML output or use a proper link checker, scoping tests to **destination/semantics** rather than enforcing identical CSS or attribute ordering.

### 12.5. Caution When Logging/Publishing Diagnostics Publicly

`javadoc` logs can expose **source paths**, internal packages, module names, internal hostnames, or unreleased doc URIs. When generating docs in CI, control log/artifact access; do not enable `-linksource` blindly if it could reveal private implementation details.

## 13. Documentation Design Scenarios and Choosing the Right Link

### 13.1. Scenario A: Documenting a Method Returning a Collection

You are writing a Java library API returning a list:

```java
import java.util.List;

/// Retrieves validated results.
///
/// @return [list][List] of results; never `null`
List<String> findResults();
```

**Why choose `[list][List]`?** Because `List` is a **Java interface**, not an arbitrary article page. Javadoc resolves the type name via import. `@return` inside `///` still supports Markdown and Java element references.

**Avoid:**

```java
/// @return [list](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html)
```

For a Java API, hardcoding a URL **couples the link** to one specific Java version instead of leveraging symbol resolution. A URI link still makes sense if intentionally **pinning** a specific external API doc version due to documentation policy.

### 13.2. Scenario B: Explaining Method Overloads

```java
/// Choose the [default version][#parse(String)]
/// or the [bounded version][#parse(String,int)].
```

Within the same class, both links carry **explicit-signature Java references**, independent of author-invented URL fragments. When a signature changes or an overload is removed, Javadoc can detect the stale reference.

### 13.3. Scenario C: Linking to a Design Decision / RFC

```java
/// Limits are described in
/// [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110).
```

**This is the right use for a Markdown URI link** since an RFC is not a Java class/method. Never invent a Java class “RFC9110” just to write `[RFC9110]`. Link syntax should reflect **the nature of the target document**.

### 13.4. Scenario D: Linking Within the Same Page or to Another API Page

```java
/// Read [Details section](#details) when already on this page.
/// Read [Details section][LinkGuide##details] when wanting
/// to jump to the heading on LinkGuide's class page.
```

This assumes **a heading with anchor `details` actually exists**. If the target page **lacks that fragment**, the browser cannot scroll to the expected spot; Java element references only resolve the **right page**, without creating missing fragments. For Javadoc HTML, inspect IDs whenever titles change.

### 13.5. Scenario E: Code Sample Containing API Names

```java
/// Use [String#isBlank()] to check strings.
///
/// Example code:
///
/// ~~~java
/// boolean valid = !text.isBlank();
/// // [String#isBlank()] here is a literal comment inside the code sample.
/// ~~~
```

The opening prose has a real API link; the code block holds **copyable source**, without generating hyperlinks automatically. If readers must click a symbol **inside rendered source**, Javadoc `{@snippet ...}` supports richer annotation/link markup—that is a **different mechanism**, not something triggered by putting `[String]` inside a fenced code block.

### 13.6. Scenario F: Preventing a Java Name from Becoming a Link

Suppose you are explaining syntax:

```java
/// To link to String, type `[String]` in documentation.
/// Here is an actual hyperlink: [String].
```

A **code span** is the simplest way to show **syntax** instead of generating a link. To mention a Java keyword/name without navigation, write ``String`` instead of `[String]`.

### 13.7. Team Documentation Conventions

A pragmatic style guide might specify:

| Purpose | Recommended Convention | Rationale |
|---|---|---|
| Java type/member inline in prose | `[Class#method(args)]` | Semantic, auto-resolved, monospace. |
| Java type/member with natural phrasing | `[text][Class#method(args)]` | Accurate target, readable. |
| Design docs, JEPs, RFCs | `[text](https://...)` | Target is a URL, not a program element. |
| Reused URI | `[text][guide-id]` and `[guide-id]: URI` | Reduces repeated URLs, readable labels. |
| Literal code/syntax | ``code`` or fenced code block | Avoids unintended links. |
| Java member in same class | `[#method(args)]` when clear | Concise, doclet resolves in scope. |
| Cross-package/module docs | Fully qualified Java references | Reduces breakage if imports change. |
| Heading reference | `[text](#fragment)` or `[text][Class##fragment]` | Same page vs. another page; verify IDs. |

**Accessibility check:** Link text like “click here” does not describe its destination, hurting screen-reader navigation. Prefer **meaningful labels** like “Javadoc Markdown guide,” “method `parse(String,int)`,” or “data-limit rules.” Avoid stuffing too many duplicate links into one short paragraph.

## 14. Integrating Javadoc Link Checks into CI

### 14.1. Suggested Verification Layers

```text
*.java source with /// comments
             |
             v
     javac --release 25
             |
             v
  javadoc -Xdoclint:all -Werror
             |
             +------> Valid Java symbol references?
             |
             +------> Matching @param/@return/@throws?
             |
             v
       Generated HTML
             |
             +------> Accurate href/anchors for method overloads?
             |
             +------> Markdown labels rendered properly?
             |
             +------> Code spans did not become hyperlinks?
             |
             +------> External websites still reachable?
             |
             v
      Review & publish docs
```

**Do not assume Java handles every box automatically.** `javadoc` handles generation and Javadoc reference checking; link checkers/DOM tests verifying fragments or external URLs are **extra steps** chosen by the engineering team.

### 14.2. Shell Commands for a Small Project

```bash
# Run in the practice project directory after creating LinkGuide.java.
javac --release 25 -d out src/sample/docs/LinkGuide.java
java -cp out sample.docs.LinkGuide

javadoc -encoding UTF-8 -charset UTF-8 \
    -Xdoclint:all -Werror \
    -d api-docs src/sample/docs/LinkGuide.java
```

**JDK tools must belong to the same build ecosystem.** Confirm `java -version`, `javac -version`, and `javadoc --version` align with the **JDK 25 baseline**. Never run `javac` from JDK 25 alongside `javadoc` from JDK 21 expecting `///` to work.

### 14.3. Separating Local Reference Checks from External Reference Checks

A practical pipeline can split:

1. **Local offline build:** verify Java code, Javadoc comments, internal links/anchors, and HTML generation.
2. **Docs build with external API metadata:** pass `-link` or `-linkoffline` for the right docs version; verify Java Platform API links.
3. **Scheduled link checker:** verify external URLs like `openjdk.org`, RFCs, project docs (handling rate limits, redirects, and bot-blocking sites).
4. **Review on public API changes:** audit Java references affected by renames, moves, overload additions/removals, and module export changes.
5. **Visual/accessibility review:** clear link labels, avoiding code spans when real interaction is wanted.

Because external sites can return **transient 429/503** or require auth, link checkers should use **timeouts, bounded retries, allowlists, and sensible reporting** instead of failing every production build over unrelated external web blips. For internal docs, never run an external link checker against **private URLs** without authorization.

### 14.4. Checking Across JDK Upgrades

From Java 23 to JDK 25/27, Javadoc Markdown **remains a final feature**, while the standard doclet and HTML output can improve. When upgrading:

- Regenerate docs using the target JDK's `javadoc` instead of reusing old HTML when new APIs exist.
- Check `-link` external platform version (JDK 25 vs. 27), class references, and module graphs.
- Avoid **byte-for-byte** HTML snapshot tests if only verifying link semantics; CSS, DOM wrappers, and ID styles can shift between releases.
- Use `-Xdoclint:all` plus stable **DOM/link assertions** per project rather than grepping raw HTML blindly.
- If exporting docs via a **custom doclet**, confirm that doclet supports the standard doclet's Markdown extensions; never assume every renderer shares identical rules.

### 14.5. Security and Privacy When Creating Links

- **Never send users to suspicious URLs** disguised with text resembling trusted API names; URI links can mimic Java API links, so review both labels and `href`s.
- Never embed **tokens, session IDs, bearer headers**, or API keys in URLs/Markdown links; they leak into HTML, referrers, and access logs.
- For external websites, prefer **HTTPS**, official sources, and clear doc versions.
- With Javadoc `-linksource`, remember it can export **source code** with details not meant to be public; never enable it carelessly for private repositories.
- Avoid leaking **internal package/module names** in public docs by copy-pasting diagnostics or link fragments. Audit the published scope.

## 15. Practice Exercises and Review Questions

### 15.1. Exercise A — Classify 12 Link Expressions

Read these expressions **inside `///` Markdown comments** and fill in target type:

| Syntax | Type | Needs Java Symbol Resolution? |
|---|---|---|
| `[Java Docs](https://docs.oracle.com/en/java/javase/25/)` | ... | ... |
| `[java.util.List]` | ... | ... |
| `[String#isBlank()]` | ... | ... |
| `[how to create a list][java.util.List]` | ... | ... |
| `[List][]` | ... | ... |
| `[guide][guide-ref]` with `[guide-ref]: https://example.org/` | ... | ... |
| `[java.base/]` | ... | ... |
| `[java.util]` | ... | ... |
| `[#parse(String,int)]` inside class with matching method | ... | ... |
| `[examples section](#examples)` | ... | ... |
| `[examples section][LinkGuide##link-targets]` | ... | ... |
| ``[String]`` | ... | ... |

**Summary answers:**

- **Markdown URI**: rows 1, 6, 10 (target comes from explicit URI/fragment).
- **Java element reference**: rows 2, 3, 4, 5, 7, 8, 9, 11 (target resolved by Javadoc as program element; row 11 adds a fragment).
- **Non-linked literal text**: row 12.

If `[List]` has an **explicit reference definition `[List]: URI` in the same comment section**, re-evaluate: it no longer carries its default Java-element meaning.

### 15.2. Exercise B — Fix Wrong Overload Method Link

An API has:

```java
public String load(int id) { return ""; }
public String load(String code) { return ""; }
```

These method declarations are excerpts for the exercise, not a standalone runnable class. The docs team wants:

- Link A to the `int` overload.
- Link B to the `String` overload, displaying “find by code”.
- Link C to the enclosing class (assuming `LookupService`).

**Suggested answer:**

```java
/// A: [LookupService#load(int)]
/// B: [find by code][LookupService#load(String)]
/// C: [LookupService]
```

**Do not** hand-assemble URLs like `LookupService.html#load` when exact method signatures can be specified.

### 15.3. Exercise C — Fix Array Parameter and Label Scope

These two lines have risks:

```java
/// [String#copyValueOf(char[])]
/// [guide][guide]
```

For the first line, **escape `[ ]` in the array parameter**:

```java
/// [String#copyValueOf(char\[\])]
```

For the second line, define the label in the **same comment section**:

```java
/// See [guide][guide] for rules.
///
/// [guide]: https://docs.oracle.com/en/java/javase/25/javadoc/using-markdown-documentation-comments.html
```

If the link appears in the **first summary sentence**, switch to an **inline URL** instead of a user-defined reference defined elsewhere in the comment.

### 15.4. Exercise D — Generate Docs and Test Three Link Kinds

From `LinkGuide.java` in Section 10:

1. Generate docs with `-Xdoclint:all -Werror`.
2. Verify `JEP 467` is a **URI link**, while `[#parse(String)]` and `[#parse(String,int)]` are **Java symbol links**.
3. Verify `[oracle-guide]: URI` does not appear as a visible “definition” paragraph in normal HTML.
4. Verify `[String]` inside a **code span** renders literally.
5. Click `[jump to this page's heading][LinkGuide##link-targets]` and verify the right fragment.
6. Rename `parse(String,int)` in source **without editing the documentation comment**; observe `javadoc`'s response. Then fix the reference and regenerate docs.
7. Replace an external URL with a nonexistent address in a test environment; compare Javadoc's result against an external link checker.

**Acceptance:** learners can explain via **actual HTML `href`s** rather than just saying “both use square brackets.”

### 15.5. Exercise E — Choosing Link Styles in a Library Project

Documentation has five needs:

1. Point to overload `String.valueOf(int)` in the Java Platform API.
2. Point to a project GitHub guide.
3. Add `@see` to group references at the end of the doc.
4. Point to heading `Compatibility` on class page `LibraryConfig`.
5. Explain literal syntax `[Class#method()]` without making it clickable.

**Solutions:**

| Need | Recommended Syntax |
|---|---|
| 1. Java member | `[String#valueOf(int)]` — Javadoc resolves the exact `int` overload, not just the `String` page. |
| 2. GitHub guide | `[usage guide](https://github.com/your-org/your-project)`, after substituting the real URL. |
| 3. See Also | `@see String#valueOf(int)` in the block tags section. |
| 4. Other page heading | `[compatibility][LibraryConfig##compatibility]` if fragment `compatibility` exists. |
| 5. Literal | ``[Class#method()]`` inside a code span. |

**Lesson from item 1:** overloaded methods need a **reference with a real parameter signature**. `[String#valueOf(int)]` and `[String#valueOf(Object)]` are both structurally valid yet **have distinct targets**, so never substitute arbitrarily. If only class docs are needed, `[String]` suffices.

### 15.6. Short Interview Questions

1. Why do `[String]` in a GitHub README and `[String]` in `///` Javadoc **differ**?
2. What is the purpose of **`[label]: URI`**? If `label` matches a Java class name, where does the link go?
3. How do `[description][List]` and `[List]` differ in displayed text and font?
4. Why is `[String#valueOf(int)]` better than linking directly to `String`'s HTML page?
5. When do you need to write `[java.base/]`?
6. Why does `String.copyValueOf(char[])` need escaped square brackets inside a Markdown reference link?
7. How does `[section](#id)` differ from `[section][Type##id]`?
8. Were `{@link}` and `{@linkplain}` removed in JDK 25?
9. Why does `@see` not completely replace inline links?
10. Are `-link`/`-linkoffline` used to define a URL for an individual `[text](URI)`?
11. Should you conclude Javadoc links are right just because `javadoc` exits 0?
12. Why might a dead external URL go undetected by doclint?
13. Can a Markdown reference definition sit in another file or block tag and still be used here?
14. Does a link inside a fenced code block resolve Java symbols?
15. Does using `///` Markdown syntax on Java 25/27 require `--enable-preview`?

**Short answers:** (1) Javadoc adds implicit Java program references; (2) explicit URI definitions take precedence within the same section; (3) natural labels are usually plain, shortcuts are usually monospace; (4) targets the exact overload and lets the doclet build the link; (5) when specifying a **module**; (6) the Markdown parser uses brackets for links; (7) URI fragment on current page vs. fragment on a Java element's page; (8) no, still supported; (9) See Also block vs. inline; (10) no, those configure external API docs; (11) no; (12) URLs are not Java symbols; (13) no; (14) no; (15) no.

## 16. Official Sources and Summary

### 16.1. Java/OpenJDK Documentation

- [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467): official design from **JDK 23**, `///` syntax, Java reference link forms, relation to traditional Javadoc tags.
- [Oracle — Markdown in Documentation Comments, JDK 25](https://docs.oracle.com/en/java/javase/25/javadoc/using-markdown-documentation-comments.html): direct guide to `[java.util.List]`, `[text][element]`, `[String#chars()]`, array parameter `char\[\]`, and `##fragment`.
- [Oracle — Markdown in Documentation Comments, JDK 27](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html): confirms the same mechanisms remain supported on current JDKs.
- [Oracle — JavaDoc Documentation Comment Specification, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): **the most authoritative semantic standard** for Markdown reference definitions, Java symbol resolution, first-sentence rule, main description/block tag scoping, and `{@link}`/`{@linkplain}`.
- [Oracle — JavaDoc Documentation Comment Specification, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): corresponding docs for newer JDKs, verifying standard doclet contract.
- [Oracle — `javadoc` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html): `-link`, `-linkoffline`, `-Xdoclint`, `-Werror`, `-encoding`, and `-d`.
- [Oracle — `javadoc` Command, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): cross-check command-line options and behavior on current JDKs.
- [Oracle — Java Language Specification `3.7 Comments`, Java SE 25](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.7): rules attaching `///` comments to declarations.
- [Oracle — JDK 25 `String` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): real examples of `length()`, `isBlank()`, `copyValueOf(char[])`.
- [Oracle — JDK 25 `List` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): examples of class/interface references and factory method overloads.

### 16.2. Underlying Markdown Standards

- [CommonMark — Link syntax](https://spec.commonmark.org/0.31.2/#links): inline, reference links, shortcut/collapsed forms, and escaping.
- [CommonMark — Link reference definitions](https://spec.commonmark.org/0.31.2/#link-reference-definitions): distinguishing `[label]: destination` from Javadoc-added Java element references.
- [CommonMark — Code spans](https://spec.commonmark.org/0.31.2/#code-spans): why `[String]` in a code span is literal without resolving links.
- [GitHub Flavored Markdown — Tables](https://github.github.com/gfm/#tables-extension-): basis for pipe tables supported by the standard doclet inside `///` comments.

### 16.3. End-of-Lesson Quick Reference Table

| Goal | Pattern | Who Decides the Destination? |
|---|---|---|
| Link to web URL | `[Description](https://example.org/)` | **Author** typing the URI. |
| Reuse a URL | `[Description][guide]` + `[guide]: URI` | **Reference definition** in the same comment section. |
| Link to Java class | `[java.util.List]` | **Javadoc Java symbol resolver**. |
| Link to specific member | `[String#isBlank()]` | **Javadoc resolver** by signature. |
| Link to member, custom prose | `[check blank string][String#isBlank()]` | **Javadoc resolver** for target; author picks text. |
| Link to module | `[java.base/]` | **Javadoc module reference**. |
| Link to fragment in Java type | `[guide section][Type##fragment]` | **Javadoc** for page; fragment must be verified. |
| Link to fragment on same page | `[guide section](#fragment)` | **Markdown URI link**, author/HTML anchor. |
| Display literal code only | ``[String]`` | **No hyperlink**. |
| Entry in See Also | `@see java.util.List` | **Javadoc block tag**, not an inline link. |

**Conclusion:** **Java 23 did not replace Markdown links with Java references**; it made `javadoc` smarter when encountering a **reference label formatted as Java syntax**. `[text](URI)` and `[text][label]` with `[label]: URI` still work as Markdown; `[String]` or `[text][String#method()]` resolve to Java elements whenever no explicit URI definition exists. On JDK 25/27, **pick the right link form for the target**, write **full method signatures**, escape **`char\[\]`**, separate **literal code** from real links, and verify results via **`javadoc` + HTML review + external link checks**. That yields API documentation that is both readable and resilient across application and JDK upgrades.
