# `@link`: Linking Code Segments to Target Classes, Fields, Constructors, or Methods

## Lesson Objectives

Java 18 introduced `{@snippet}` via JEP 413. Beyond highlighting or replacing displayed text, snippets can also turn **names inside code into links**. The `@link` markup tag turns a selected portion of snippet text into a hyperlink to the documentation page of an API element.

This capability remains supported in modern JDKs. It is useful when readers inspect a code example and want to open the documentation for a class, field, constructor, or method used there right away.

This lesson belongs to the **Markup and Regions** chapter of module `JAVA_VERSION_JAVA18`. After studying it, you will be able to:

- Use `@link` to link text inside a snippet to an API element.
- Write the `target` attribute accurately following `{@link}` reference syntax.
- Link to classes, fields, constructors, and methods.
- Specify parameter lists to distinguish overloads.
- Choose `type=link` or `type=linkplain` for link presentation.
- Extend linking scope across multiple lines using `region`.
- Avoid overlapping links and configure links to external APIs.

## 1. What Problem Does `@link` in a Snippet Solve?

A code example often refers to multiple APIs:

~~~java
String normalized = input.strip();
System.out.println(normalized);
~~~

Readers may recognize a method name yet still have to leave the example to find its documentation. `@link` lets you attach a link directly to `strip()` or `println` inside the code block.

Example:

~~~java
/**
 * Normalizes an input string:
 * {@snippet :
 *     String normalized = input.strip(); // @link substring="strip()" target="java.lang.String#strip()"
 * }
 */
public class StringSnippetDoc {
}
~~~

When `javadoc` generates HTML:

- The code line remains visible.
- The `// @link ...` control comment is stripped from the code block.
- The text `strip()` becomes a link to the `String.strip()` method documentation if the target resolves successfully.

`@link` is a **markup comment inside a snippet**. It differs from `{@link ...}` in Javadoc prose:

| Syntax | Location | Effect |
| --- | --- | --- |
| `{@link String#strip()}` | Textual description section of Javadoc. | Creates an inline link within a sentence. |
| `// @link substring="strip()" target="java.lang.String#strip()"` | Comment inside snippet content. | Creates a link directly on the selected code span. |

Both share the same API element reference rules, but serve different display contexts.

## 2. Syntax of the `@link` Markup Tag

General syntax:

~~~text
// @link [substring="text" | regex="expression"] [region="region_name"] target="API_REFERENCE" [type=link|linkplain]
~~~

Attributes:

| Attribute | Meaning |
| --- | --- |
| `substring` | Selects every occurrence of the literal character string within scope. |
| `regex` | Selects every text span matching the regular expression within scope. |
| `region` | Extends link scope from the current line to a region closed by a matching `@end`. |
| `target` | Link destination, written using the reference syntax used by `{@link}`. |
| `type` | Link style: `link` (default) or `linkplain`. |

**Two independent decisions:**

1. `substring`, `regex`, and `region` determine **which code span receives the link**.
2. `target` determines **where the link points**; `type` determines how the link is styled.

If neither `substring` nor `regex` is given, the entire scope is linked. The default scope is the line containing the markup comment; with `region`, the scope is the lines inside that region. Therefore, always specify a selector when you do not want to turn the entire code line into one link.

Example linking only a method name:

~~~java
item.strip(); // @link substring="strip()" target="java.lang.String#strip()"
~~~

Example linking all occurrences of a string on a line:

~~~java
System.out.println("done"); // @link substring="println" target="java.io.PrintStream#println(java.lang.String)"
~~~

The example above is appropriate only when `println` is called with a `String` argument. If the line invokes another overload, pick the corresponding target.

## 3. Understanding `target` Syntax: Class and Member References

`target` uses the same program element reference format as `{@link ...}`. General form:

~~~text
module/package.Class#member
~~~

Leading qualifiers may be omitted if `javadoc` can infer them from context, but when writing lessons or reusable examples, spelling out the class and member names improves readability.

| Target Kind | Example Target | Meaning |
| --- | --- | --- |
| Class or interface | `java.lang.String` | Documentation page of type `String`. |
| Field | `java.lang.System#out` | Field `out` of `System`. |
| Enum constant | `java.time.DayOfWeek#MONDAY` | Enum constant `MONDAY`. |
| Constructor | `java.lang.String#String()` | No-argument constructor of `String`. |
| Method | `java.lang.String#strip()` | Method `strip()` of `String`. |
| Overloaded method | `java.io.PrintStream#println(java.lang.String)` | Overload taking one `String` parameter. |

A reference can point to a constructor, method, field, enum member, or class/interface. For constructors, the member name uses the class name itself. The `#` character separates the class from the member.

### 3.1. Linking to a Class

~~~java
LinkTargets item; // @link substring="LinkTargets" target="LinkTargets"
~~~

Here, the text `LinkTargets` links to the documentation for class `LinkTargets` in the same package or in the generated documentation set.

A fully qualified name can be used:

~~~java
String value; // @link substring="String" target="java.lang.String"
~~~

Using a fully qualified name avoids ambiguity when multiple classes share the same simple name across packages.

### 3.2. Linking to a Field

~~~java
int limit = LinkTargets.DEFAULT_LIMIT; // @link substring="DEFAULT_LIMIT" target="LinkTargets#DEFAULT_LIMIT"
~~~

`target` has the form `Class#fieldName`. Only `DEFAULT_LIMIT` is selected, while the rest of the line remains non-linked code.

The target field must be an element that `javadoc` can resolve and that has a corresponding destination doc entry. If the field is excluded from the generated doc set, or external doc linking info is missing, the link may not be produced as intended.

### 3.3. Linking to a Constructor

A constructor is referenced by repeating the class name after `#`:

~~~java
item = new LinkTargets("A"); // @link substring="new LinkTargets" target="LinkTargets#LinkTargets(java.lang.String)"
~~~

Here:

- `LinkTargets#LinkTargets(...)` identifies the constructor of class `LinkTargets`.
- `java.lang.String` is the constructor parameter type.
- Selector `new LinkTargets` links the whole phrase to the constructor while the rest of the line stays plain code.

If a class has multiple constructors, include the parameter list to disambiguate accurately. Do not rely on the constructor name alone when overloads exist.

### 3.4. Linking to a Method

~~~java
String value = item.value(); // @link substring="value()" target="LinkTargets#value()"
~~~

Reference `LinkTargets#value()` points to method `value()`. The parentheses denote an empty parameter list.

For a method taking parameters:

~~~java
LinkTargets result = LinkTargets.of("A"); // @link substring="of" target="LinkTargets#of(java.lang.String)"
~~~

Method `of` is selected and linked to the overload accepting one `String` parameter.

## 4. Overloads: Why Parameter Types Should Be Included in `target`

A class may declare several methods with the same name but different parameter lists:

~~~java
public static LinkTargets of(String value) { ... }

public static LinkTargets of(String value, int version) { ... }
~~~

Writing just `LinkTargets#of` lets `javadoc` resolve the method only when that name is unique. When overloads exist, the reference should spell out parameters so the destination is unambiguous.

~~~java
LinkTargets first = LinkTargets.of("A"); // @link substring="of" target="LinkTargets#of(java.lang.String)"
LinkTargets second = LinkTargets.of("B", 2); // @link substring="of" target="LinkTargets#of(java.lang.String, int)"
~~~

Both lines select `of`, yet their targets differ:

- `LinkTargets#of(java.lang.String)` is the overload taking one `String` parameter.
- `LinkTargets#of(java.lang.String, int)` is the overload taking `String` and `int`.

Rules for writing parameter lists:

- Parameters appear in the order declared by the method or constructor.
- Use fully qualified type names when you want the reference to resolve reliably in any context.
- Whitespace is permitted between tokens in the parameter list, such as `(java.lang.String, int)`.
- If a method or constructor is not overloaded and its name does not collide with a field/enum member in the same class, the parameter list can be omitted; however, writing the signature explicitly still makes examples easier to verify.

**Do not confuse selector with target:** `substring="of"` selects the text `of` in the snippet; `target="LinkTargets#of(java.lang.String, int)"` selects the two-parameter overload. The two attributes solve different problems.

## 5. Complete Example: Linking Class, Field, Constructor, and Method

Let's create a small API class so all link targets reside within the same documentation run. This lets us verify each reference type without depending on external API docs.

File `LinkTargets.java`:

~~~java
/**
 * A simple type used as link targets for snippets.
 */
public final class LinkTargets {
    /** Default limit for the example. */
    public static final int DEFAULT_LIMIT = 10;

    private final String value;

    /** Creates an instance from an input string. */
    public LinkTargets(String value) {
        this.value = value;
    }

    /** Returns the stored value. */
    public String value() {
        return value;
    }

    /** Creates an instance with an input string. */
    public static LinkTargets of(String value) {
        return new LinkTargets(value);
    }

    /** Creates an instance with a string and version. */
    public static LinkTargets of(String value, int version) {
        return new LinkTargets(value + "-" + version);
    }
}
~~~

File `SnippetLinkDoc.java`:

~~~java
/**
 * Example showing how to link to different kinds of API elements.
 *
 * {@snippet :
 *     LinkTargets item; // @link substring="LinkTargets" target="LinkTargets"
 *     item = new LinkTargets("A"); // @link substring="new LinkTargets" target="LinkTargets#LinkTargets(java.lang.String)"
 *     int limit = LinkTargets.DEFAULT_LIMIT; // @link substring="DEFAULT_LIMIT" target="LinkTargets#DEFAULT_LIMIT"
 *     LinkTargets first = LinkTargets.of("A"); // @link substring="of" target="LinkTargets#of(java.lang.String)"
 *     LinkTargets second = LinkTargets.of("B", 2); // @link substring="of" target="LinkTargets#of(java.lang.String, int)"
 *     String text = item.value(); // @link substring="value()" target="LinkTargets#value()"
 * }
 */
public class SnippetLinkDoc {
}
~~~

Links generated:

| Text in Snippet | Target | Target Element |
| --- | --- | --- |
| `LinkTargets` | `LinkTargets` | Class. |
| `new LinkTargets` | `LinkTargets#LinkTargets(java.lang.String)` | Constructor. |
| `DEFAULT_LIMIT` | `LinkTargets#DEFAULT_LIMIT` | Field. |
| `of` on first line | `LinkTargets#of(java.lang.String)` | One-parameter overload. |
| `of` on second line | `LinkTargets#of(java.lang.String, int)` | Two-parameter overload. |
| `value()` | `LinkTargets#value()` | Method. |

Here, each markup comment selects a distinct span, so links do not overlap. Control comments are stripped from the displayed code; the selected text spans become anchor links in HTML.

## 6. `type=link` and `type=linkplain`

`@link` markup supports two values for the `type` attribute:

| Value | Meaning |
| --- | --- |
| `link` | Default style. The link typically renders in monospace font, suited to API element names inside code. |
| `linkplain` | The link renders in regular text style rather than code-link monospace style. |

Example:

~~~java
int limit = LinkTargets.DEFAULT_LIMIT; // @link substring="DEFAULT_LIMIT" target="LinkTargets#DEFAULT_LIMIT" type=link
String name = item.value(); // @link substring="value()" target="LinkTargets#value()" type=linkplain
~~~

Both create links to the same kinds of API targets as before. The `type` attribute changes only how the link text is styled.

Typically:

- Use `link` for class, method, field, or constructor names in code.
- Use `linkplain` when the displayed label is a natural phrase, or when you want the link font to blend into regular prose styling.
- If `type` is omitted, the default is `link`.

Do not confuse `@link`'s `type` with `@highlight`'s `type`. `@highlight` uses `bold`, `italic`, or `highlighted`; `@link` uses `link` or `linkplain`.

## 7. Linking Multiple Occurrences in a Region

If a method appears multiple times across several lines and all should point to the same documentation, use `region`:

~~~java
/**
 * All value() calls link to the same method:
 * {@snippet :
 *     // @link region="valueCalls" substring="value()" target="LinkTargets#value()" :
 *     String first = item.value();
 *     String second = another.value();
 *     String third = fallback.value();
 *     // @end region="valueCalls"
 * }
 */
public class RegionLinkDoc {
}
~~~

`@link region="valueCalls"` opens the linking scope. The selector `substring="value()"` applies across lines inside the region; every occurrence of `value()` links to `LinkTargets#value()`. The `@end` marker line terminates the scope.

If `region` is omitted, the selector applies only to the line containing the markup comment. If both `substring` and `regex` are omitted, the entire region becomes a link. Consider this carefully before using it, because a large region can turn an entire block of code into a single anchor.

A region can also be opened with `@start region=...` and closed with `@end region=...`. Specifically, `@link region=...` both opens a region and defines the linking behavior inside it.

## 8. Avoid Overlapping Links

`javadoc` reports an error if multiple `@link` directives apply to overlapping text. Overlapping links can originate from two `substring` or `regex` selectors.

Example to avoid:

~~~java
item.value(); // @link substring="value" target="LinkTargets#value()" @link substring="value()" target="LinkTargets#value()"
~~~

Both selectors match `value` inside `value()`. Assigning multiple targets to a shared text span is invalid.

The fix is to pick a single selector per span, or split the example across separate lines when different targets are needed:

~~~java
String value = item.value(); // @link substring="value()" target="LinkTargets#value()"
LinkTargets copy = LinkTargets.of("A"); // @link substring="of" target="LinkTargets#of(java.lang.String)"
~~~

When using regex, check the actual matches. A broad pattern like `.*` can turn the entire line into one link, colliding with another link markup on the same region.

## 9. Linking to External APIs

When the target belongs to a class documented in the same `javadoc` run, the standard doclet creates the link directly. When the target resides in an external API documentation set, you must supply external linking information.

For example, a snippet may reference `java.lang.String#strip()` or `java.io.PrintStream#println(java.lang.String)`. To link to Java SE documentation published independently of your project's source, configure the `-link` or `-linkoffline` option of `javadoc`.

Example with Java SE 26 documentation:

~~~bash
javadoc -d docs -link https://docs.oracle.com/en/java/javase/26/docs/api/ LinkExternalDoc.java
~~~

The URL must match the API documentation set you intend to reference. If building docs with another JDK, pick the matching version URL and verify the output links. `-linkoffline` is useful when you want to use a pre-downloaded `package-list` or `element-list` without fetching external API docs live during the run.

Without external link configuration, a target may fail to produce a hyperlink even if the `@link` syntax is valid. When debugging, separate two checks: **is the reference valid** and **does Javadoc know the URL of the target documentation set**.

## 10. How to Verify with `javadoc`

Place `LinkTargets.java` and `SnippetLinkDoc.java` in the same directory. Run:

~~~bash
javadoc -d docs LinkTargets.java SnippetLinkDoc.java
~~~

Open `docs/SnippetLinkDoc.html` and verify:

1. `LinkTargets` links to the class documentation page.
2. `new LinkTargets` links to the `String`-parameter constructor.
3. `DEFAULT_LIMIT` links to the corresponding field.
4. The two occurrences of `of` link to the two distinct overloads.
5. `value()` links to the `value()` method.
6. The `// @link ...` markup comments do not appear in the code block.
7. If `type=linkplain` is used, the link's typography differs from `type=link` according to the stylesheet.

In HTML, linked portions are wrapped in anchor elements whose `href` points to the target documentation. You can use the browser's Inspect tool to check the actual URL; do not guess HTML filenames or fragments when classes, packages, or overloads change.

If the target is an external API, try adding `-link` with the corresponding documentation URL. If the target is an overload, re-check the full parameter types and parameter order. When `javadoc` reports an error, read the reference diagnostic before changing the selector.

## 11. Common Mistakes

| Mistake | Cause | Resolution |
| --- | --- | --- |
| Using `target="String#strip()"` and the reference fails to resolve. | The class name cannot be inferred from context or imports. | Use the fully qualified name `java.lang.String#strip()`. |
| Linking an overloaded method using only `#of`. | Multiple methods share the name, making the target ambiguous. | Specify the parameter list, e.g. `#of(java.lang.String, int)`. |
| Using `target="LinkTargets.of"`. | `target` uses Javadoc reference syntax, not dot-separated Java method call syntax. | Use `LinkTargets#of(java.lang.String)`. |
| Trying to link a constructor using a different method name as target. | Constructors are referenced using the class name after `#`. | Use `LinkTargets#LinkTargets(java.lang.String)`. |
| Omitting the selector and accidentally linking the entire line. | Without `substring`/`regex`, the entire scope is linked. | Add `substring` or `regex`. |
| Two link markups selecting overlapping text. | Overlapping links are disallowed; Javadoc reports an error. | Adjust selectors or split lines so selected spans do not intersect. |
| Target in an external library without external doc links configured. | Javadoc has no location info for the destination docs. | Configure `-link` or `-linkoffline`. |
| Using `type=bold` in `@link`. | That is a style for `@highlight`, not a link type. | Use `type=link` or `type=linkplain`. |
| Thinking link markup changes program execution. | `@link` only generates anchors in Javadoc HTML. | Treat links as documentation navigation aids, not Java code changes. |

## 12. Self-Check Exercises

### Exercise 1 — Linking to a Field

Given the line:

~~~java
int limit = LinkTargets.DEFAULT_LIMIT;
~~~

To make only `DEFAULT_LIMIT` link to the corresponding field, what markup should you write?

**Answer:**

~~~java
int limit = LinkTargets.DEFAULT_LIMIT; // @link substring="DEFAULT_LIMIT" target="LinkTargets#DEFAULT_LIMIT"
~~~

### Exercise 2 — Linking to the Right Constructor

Given the statement:

~~~java
LinkTargets item = new LinkTargets("A");
~~~

**Answer:**

~~~java
LinkTargets item = new LinkTargets("A"); // @link substring="new LinkTargets" target="LinkTargets#LinkTargets(java.lang.String)"
~~~

The target repeats the class name after `#` along with the constructor parameter type.

### Exercise 3 — Distinguishing Overloads

A class has two methods `of(String)` and `of(String, int)`. Write the targets for each call.

**Answer:**

~~~java
LinkTargets first = LinkTargets.of("A"); // @link substring="of" target="LinkTargets#of(java.lang.String)"
LinkTargets second = LinkTargets.of("B", 2); // @link substring="of" target="LinkTargets#of(java.lang.String, int)"
~~~

### Exercise 4 — Choosing Presentation Style

When you want to link a method name in code using the default monospace font, which `type` do you use?

**Answer:** `type=link`, which is also the default value. `type=linkplain` renders the link in normal prose font.

### Exercise 5 — Why Does Javadoc Report Overlapping Links?

A line has two link markups, one with `substring="value"` and one with `substring="value()"`, both applied to `item.value()`.

**Answer:** The two selectors select overlapping text spans. Javadoc forbids multiple link markups from applying to the same text segment. Keep one appropriate selector or separate the targets onto different lines.

## Summary

- `@link` is a markup comment in `{@snippet}` to attach hyperlinks onto code text.
- `substring`, `regex`, and `region` select **which code span is linked**; `target` specifies the destination API element.
- `target` uses `{@link}` reference syntax: class, field, enum member, constructor, or method.
- For overloads, specify the parameter type list; constructors use the class name after `#`.
- `type=link` is the default; `type=linkplain` uses regular text style.
- Without a selector, the whole line or region is linked. Overlapping links cause an error.
- For external APIs, configure `-link` or `-linkoffline` to provide documentation URLs.
- `@link` was introduced in Java 18 and remains in the JDK 27 Javadoc specification.

## Official References

1. [Oracle — JavaDoc Documentation Comment Specification, JDK 27, section Linking text](https://download.java.net/java/early_access/jdk27/docs/specs/javadoc/doc-comment-spec.html#snippet): `substring`, `regex`, `region`, `target`, `type` attributes and overlapping links rules.
2. [Oracle — JavaDoc Documentation Comment Specification, JDK 27, section References](https://download.java.net/java/early_access/jdk27/docs/specs/javadoc/doc-comment-spec.html#references): reference syntax for classes, fields, constructors, methods, and overloads.
3. [Oracle — JavaDoc Guide, JDK 26, chapter Markup Comments](https://docs.oracle.com/en/java/javase/26/javadoc/javadoc-guide.pdf): practical examples of linking text in snippets.
4. [Oracle — The javadoc Command, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): `-link` and `-linkoffline` options for external API documentation.
5. [OpenJDK — JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): origin of `{@snippet}` and markup comments in Java 18.
