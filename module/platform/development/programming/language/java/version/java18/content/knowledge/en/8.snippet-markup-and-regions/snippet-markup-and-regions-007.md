# Referencing Overloaded Methods in `@link`'s `target` and Verifying Resolved Links

## Lesson Objectives

In a Javadoc snippet, the `@link` markup comment can turn a method name inside an example into a link to its API documentation. When a class has multiple methods with the same name, writing just the method name is usually insufficient to identify the exact destination. You must include the **parameter type list** in the `target` attribute.

This syntax was introduced alongside `{@snippet}` in Java 18 and remains supported in modern JDKs. This lesson belongs to the **Markup and Regions** chapter of module `JAVA_VERSION_JAVA18`.

After studying it, you will be able to:

- Disambiguate overloads sharing the same name using the parameter list in `target`.
- Write references to methods with primitive, reference, array, and generic parameter types.
- Understand why parameter names and return types are not placed in the reference.
- Distinguish Javadoc resolving a declaration reference from the Java compiler choosing an overload at a call site.
- Identify why a target fails to resolve.
- Use `javadoc` and DocLint to validate references, then inspect the anchor in the generated HTML.

## 1. Why Do Overloaded Methods Need a Parameter List?

Java allows a class to declare multiple methods with the same name as long as their signatures differ. For example:

~~~java
public String format(String text) { ... }

public String format(String text, int width) { ... }

public String format(int value) { ... }
~~~

All three methods are named `format`, yet they are three distinct declarations. In a snippet, if you write only:

~~~java
api.format("hello"); // @link substring="format" target="demo.FormatterApi#format"
~~~

the target does not unambiguously specify the overload to link to. Under the Javadoc reference specification, a method or constructor name **normally must be accompanied by a parameter type list**; the list may be omitted only when the method is not overloaded and its name does not collide with a field or enum member in the same class.

Write the signature explicitly:

~~~java
api.format("hello"); // @link substring="format" target="demo.FormatterApi#format(java.lang.String)"
~~~

As a result, the text `format` in the snippet links to the `format(String)` overload.

Another target:

~~~java
api.format("hello", 20); // @link substring="format" target="demo.FormatterApi#format(java.lang.String, int)"
~~~

links to the overload taking two parameters, `String` and `int`.

**Principle:** the `substring` or `regex` selector chooses the text inside the snippet to attach the link to; the parameter list in `target` chooses the destination API declaration. Those two parts answer two different questions.

## 2. Structure of a Reference Used in `target`

`target` uses the same reference syntax as the inline Javadoc `{@link ...}` tag. General form:

~~~text
module/package.Class#member(parameterType1, parameterType2)
~~~

Components:

| Component | Meaning |
| --- | --- |
| `module/` | Module name; may be omitted if not needed for disambiguation. |
| `package.Class` | Class or interface containing the member. Can be fully qualified or inferred from context/imports. |
| `#` | Separates the class from the member. |
| `member` | Name of the method, constructor, field, or enum member. |
| `(parameter types)` | Parameter type list in declaration order. Required when the method is overloaded. |

Examples:

~~~java
// Zero-parameter method:
api.reset(); // @link substring="reset" target="demo.FormatterApi#reset()"

// Single-parameter method:
api.format("hello"); // @link substring="format" target="demo.FormatterApi#format(java.lang.String)"

// Two-parameter method:
api.format("hello", 20); // @link substring="format" target="demo.FormatterApi#format(java.lang.String, int)"
~~~

### 2.1. Parameter Type Names Must Be Accurate

The parameter list describes the **types of the parameters in the declaration**, not parameter variable names and not argument values passed at the call site.

Suppose a method is declared as:

~~~java
public String format(String text, int width)
~~~

Valid reference:

~~~text
demo.FormatterApi#format(java.lang.String, int)
~~~

Invalid references:

~~~text
demo.FormatterApi#format(text, width)
demo.FormatterApi#format(String text, int width)
demo.FormatterApi#format(String, int)
~~~

The first two use parameter names or parameter declaration syntax. The last line works only if `String` can be resolved in context; to keep references stable and readable, examples in this lesson use the fully qualified type `java.lang.String`.

### 2.2. Short Names Can Be Used When Resolvable in Context

Javadoc evaluates references within the scope of the documentation comment. Imports of the compilation unit are taken into account when resolving class and interface names.

For example, if the file has:

~~~java
import java.util.List;
import java.lang.String;
~~~

then the reference can use `List<String>` or `String`. However, fully qualified names are usually clearer in documentation illustrating overloads:

~~~text
demo.FormatterApi#format(java.util.List<java.lang.String>)
~~~

Fully qualified names prevent confusion when classes share names across packages or when source is moved to another package.

Leading components of the reference can be omitted if Javadoc can infer them from context. If the method lives in the exact class currently being documented, you can write `#format(java.lang.String)`.

### 2.3. Whitespace in References

The specification allows whitespace between tokens inside the parameter list. Do not insert arbitrary whitespace in other parts of the reference.

Maintain a consistent style, for example:

~~~text
demo.FormatterApi#format(java.lang.String, int)
~~~

Commas separate parameter types. Do not place a trailing comma after the last parameter.

## 3. Identifying the Right Overload by Parameter Types

### 3.1. Primitive Types and Wrapper Types Are Distinct Types

A class has two overloads:

~~~java
public String format(int value) { ... }

public String format(Integer value) { ... }
~~~

Two distinct targets:

~~~java
// primitive int
api.format(42); // @link substring="format" target="demo.FormatterApi#format(int)"

// reference type Integer
api.format(Integer.valueOf(42)); // @link substring="format" target="demo.FormatterApi#format(java.lang.Integer)"
~~~

Do not use `int` to reference the `Integer` overload or vice versa. Java performs boxing and unboxing when resolving method calls, whereas a Javadoc reference points solely to the declaration identified by its parameter types.

### 3.2. Parameter Order Matters

Suppose you have:

~~~java
public String combine(String prefix, int count) { ... }

public String combine(int count, String prefix) { ... }
~~~

Both methods have the same set of types in a different order. The reference must reflect the exact order in the declaration:

~~~java
api.combine("item", 3); // @link substring="combine" target="demo.FormatterApi#combine(java.lang.String, int)"
api.combine(3, "item"); // @link substring="combine" target="demo.FormatterApi#combine(int, java.lang.String)"
~~~

If you swap the type order in `target`, Javadoc will not point to the intended overload.

### 3.3. Array Types Are Part of the Parameter Type

A class might declare:

~~~java
public String format(String text) { ... }

public String format(String[] parts) { ... }
~~~

Two targets:

~~~java
api.format("hello"); // @link substring="format" target="demo.FormatterApi#format(java.lang.String)"
api.format(new String[] {"a", "b"}); // @link substring="format" target="demo.FormatterApi#format(java.lang.String[])"
~~~

The `[]` brackets belong to the parameter type. Do not omit the square brackets when referencing an array-taking overload.

### 3.4. Parameterized Types in `target`

The reference specification allows parameterized types in class and member references. For instance, if the API has:

~~~java
public String format(List<String> parts) { ... }
~~~

it can be referenced as:

~~~java
api.format(List.of("a", "b")); // @link substring="format" target="demo.FormatterApi#format(java.util.List<java.lang.String>)"
~~~

You cannot create two overloads that differ only in type arguments, such as `format(List<String>)` and `format(List<Integer>)`, because type erasure gives them identical signatures at the declaration level. Use genuinely distinct parameter types to form valid overloads.

## 4. Parameter Lists Do Not Contain Return Types

A method reference requires only the method name and parameter type list:

~~~text
demo.FormatterApi#format(java.lang.String)
~~~

Do not write the return type before the method name:

~~~text
java.lang.String demo.FormatterApi#format(java.lang.String)
~~~

Java does not permit overloading solely by changing the return type. Under the Java Language Specification's method signature rules, a signature is determined by the method name, type parameters, and formal parameter types; the return type is not an overload discriminator.

Therefore:

- `format(String)` and `format(int)` are two distinct overloads.
- Two methods with the same name and parameter types but different return types do not form valid overloads.
- `target` neither needs nor accepts the return type as part of the reference.

That is also why you should not try to disambiguate overloads by the result type of an expression at the call site.

## 5. Method References Are Not Call-Site Overload Resolution

Distinguish two separate activities:

1. **Java compiler choosing a method for a call:** considers argument count, compile-time type of each argument, boxing, widening, varargs, and overload resolution rules.
2. **Javadoc resolving a target:** locates the declaration named in the reference using class/member names and the parameter type list.

Example:

~~~java
Object input = "hello";
String result = api.format((String) input);
~~~

The Java call is resolved by the compiler using the argument type at the call site. In the markup comment, `target` still specifies the declaration explicitly:

~~~java
api.format((String) input); // @link substring="format" target="demo.FormatterApi#format(java.lang.String)"
~~~

Do not deduce `target` purely from how the call is written or the values passed in. Inspect the API class declaration and write the exact parameter types.

### Quick Comparison Table

| Aspect | Java Compiler | Javadoc `target` |
| --- | --- | --- |
| Purpose | Selects the method invoked by the program. | Selects the declaration the hyperlink points to. |
| Primary input | Compile-time types of arguments, argument count, and call context. | Class/member name and parameter type list in the reference. |
| Boxing/widening | Can participate in overload resolution. | Not used to infer a different overload. |
| Parameter names | Not used to select an overload. | Not written in the reference's parameter list. |
| Return type | Not used to distinguish overloads. | Not included in the reference. |

## 6. Complete Example with Multiple Overloads

Let's create two files in package `demo` to test common cases.

### 6.1. File `FormatterApi.java`

~~~java
package demo;

import java.util.List;

/**
 * API demonstrating multiple overloads of the same method.
 */
public final class FormatterApi {

    /**
     * Formats a string.
     * @param text string to format
     * @return formatted string
     */
    public String format(String text) {
        return text;
    }

    /**
     * Formats a string with a width.
     * @param text string to format
     * @param width minimum repetition count
     * @return formatted string
     */
    public String format(String text, int width) {
        return text.repeat(Math.max(1, width));
    }

    /**
     * Formats a primitive integer value.
     * @param value integer value
     * @return string representation
     */
    public String format(int value) {
        return Integer.toString(value);
    }

    /**
     * Formats a boxed integer value.
     * @param value boxed integer value
     * @return string representation
     */
    public String format(Integer value) {
        return String.valueOf(value);
    }

    /**
     * Joins elements in a string array.
     * @param parts string elements
     * @return joined string
     */
    public String format(String[] parts) {
        return String.join(", ", parts);
    }

    /**
     * Joins elements in a list of strings.
     * @param parts list of string elements
     * @return joined string
     */
    public String format(List<String> parts) {
        return String.join(", ", parts);
    }

    /**
     * Combines a string with a repetition count.
     * @param prefix prefix to repeat
     * @param count minimum repetition count
     * @return combined string
     */
    public String combine(String prefix, int count) {
        return prefix.repeat(Math.max(1, count));
    }

    /**
     * Combines a repetition count with a string.
     * @param count minimum repetition count
     * @param prefix prefix to repeat
     * @return combined string
     */
    public String combine(int count, String prefix) {
        return prefix.repeat(Math.max(1, count));
    }
}
~~~

### 6.2. File `FormatterDoc.java`

~~~java
package demo;

import java.util.List;

/**
 * Demonstrates how to reference each overload in a snippet:
 *
 * {@snippet :
 *     FormatterApi api = new FormatterApi();
 *     String a = api.format("hello"); // @link substring="format" target="demo.FormatterApi#format(java.lang.String)"
 *     String b = api.format("hello", 2); // @link substring="format" target="demo.FormatterApi#format(java.lang.String, int)"
 *     String c = api.format(42); // @link substring="format" target="demo.FormatterApi#format(int)"
 *     String d = api.format(Integer.valueOf(42)); // @link substring="format" target="demo.FormatterApi#format(java.lang.Integer)"
 *     String e = api.format(new String[] {"a", "b"}); // @link substring="format" target="demo.FormatterApi#format(java.lang.String[])"
 *     String f = api.format(List.of("a", "b")); // @link substring="format" target="demo.FormatterApi#format(java.util.List<java.lang.String>)"
 *     String g = api.combine("item", 3); // @link substring="combine" target="demo.FormatterApi#combine(java.lang.String, int)"
 *     String h = api.combine(3, "item"); // @link substring="combine" target="demo.FormatterApi#combine(int, java.lang.String)"
 * }
 */
public final class FormatterDoc {
}
~~~

Each line has its own `@link` markup comment. The `substring="format"` selector chooses the name in the snippet; the target points to the specific overload. Identical `format` text spans link to different declarations.

## 7. Verifying Resolved Targets

Do not check merely that the method name in the snippet has link styling. An anchor can look like a hyperlink yet point to the wrong overload or lack its intended destination. Verify both the build process and the URLs in HTML.

### 7.1. Generating Documentation with DocLint

From the example root directory containing `src/demo` with those two files, run:

~~~bash
javadoc -d docs -sourcepath src -Xdoclint:reference -Werror demo
~~~

Meaning of the options:

- `-d docs`: writes HTML documentation into `docs`.
- `-sourcepath src`: specifies where to find source for package `demo`.
- `-Xdoclint:reference`: enables reference checking inside documentation comments.
- `-Werror`: treats warnings as errors so the doc build fails if any warning remains.

`-Xdoclint` is enabled by default in modern `javadoc`. Explicitly specifying the `reference` group focuses checks on referenced class, method, and API element names.

If a target cannot find a method or a type name fails to resolve, DocLint reports a corresponding error or warning. Read the message and indicated line position to identify the reference to fix.

### 7.2. Opening HTML and Checking Hyperlinks

After generation succeeds, open:

~~~text
docs/demo/FormatterDoc.html
~~~

Locate the snippet and verify:

1. `format` on the first line links to declaration `format(String)`.
2. `format` on the second line links to `format(String, int)`.
3. The calls with `int` and `Integer` link to their respective overloads.
4. The line using `String[]` links to the array overload.
5. The line using `List<String>` links to the parameterized-type overload.
6. The two `combine` calls link to the two overloads with opposite parameter orders.

Use the browser's Inspect tool or view the raw HTML to check each anchor's `href` attribute. In the standard doclet, method detail sections carry an `id` built from the method name and comma-separated fully qualified parameter types. Example anchor fragments are:

~~~text
format(java.lang.String)
format(java.lang.String,int)
format(int)
format(java.lang.Integer)
format(java.lang.String[])
~~~

Match the fragment in `href` against the `id` of the method detail section in `FormatterApi.html`. This confirms the hyperlink points to the exact overload, not merely the right class page.

### 7.3. Distinguishing Reference Errors from External Link Errors

There are two distinct error categories:

- **Unresolved reference:** the class, member, or parameter type does not match a declaration. Check spelling, package, imports, parameter count, and parameter type order.
- **Reference to an external API missing doc location:** the declaration exists, but the current doc build does not know the destination URL. For external APIs, configure `-link` or `-linkoffline` for that documentation set.

Example when linking to external Java SE APIs:

~~~bash
javadoc -d docs -link https://docs.oracle.com/en/java/javase/27/docs/api/ -sourcepath src demo
~~~

For external API documentation, use the URL matching the published version and inspect the generated HTML links. For JDK platform APIs, the modern standard doclet generates platform links by default; `--no-platform-links` disables them.

## 8. Common Mistakes When Referencing Overloads

| Mistake | Why It Is Incorrect | How to Fix |
| --- | --- | --- |
| Writing only `target="demo.FormatterApi#format"` when multiple overloads exist. | The reference does not specify the parameter list clearly. | Provide full parameter types, e.g. `#format(java.lang.String)`. |
| Including parameter names in `target`. | References require parameter types, not variable names. | Use `#format(java.lang.String, int)`. |
| Including the return type in `target`. | Return types are not part of member reference syntax and do not disambiguate overloads. | Omit the return type; keep only class/member and parameter list. |
| Swapping parameter type order. | `format(String, int)` differs from `format(int, String)`. | Match the declaration's parameter order. |
| Confusing `int` with `Integer`. | Primitive and wrapper are two different types. | Use `int` or `java.lang.Integer` accurately. |
| Omitting `[]` on an array parameter. | `String` differs from `String[]`. | Write `java.lang.String[]`. |
| Using an unimported or uninferable short class name. | References resolve within comment scope. | Use a fully qualified class name or add an appropriate import. |
| Writing parameter types using call-site argument names. | `target` references a declaration rather than resolving call expressions. | Read the method signature in source and write exact parameter types. |
| Declaring two overloads differing only in generic type arguments. | Generic types can share the same erasure, making the declarations invalid. | Design overloads with valid, distinct parameter types per Java rules. |
| External library method fails to open a link. | Missing external doc URL configuration. | Use `-link` or `-linkoffline` and verify the destination URL. |
| Checking only that text looks styled as a link. | It might point to the wrong overload in the same class. | Check `href` and `id` in HTML. |

## 9. Workflow for Fixing an Unresolved Target

When `javadoc` reports an invalid reference, proceed in order:

1. **Verify the target class.** Check package, class name, and nested class if any.
2. **Verify the member.** Confirm exact method name and casing.
3. **Compare the parameter list.** Count parameters, check types, and check order.
4. **Check type names.** Use primitive names or imported/resolvable class names; when unsure, write fully qualified names.
5. **Check array/generic types.** Do not drop `[]`; parameterized types must match the declaration.
6. **Check scope.** References are evaluated in the documentation comment's scope with compilation unit imports.
7. **Check external documentation.** If the target lies outside the current source set, supply external documentation links.
8. **Regenerate Javadoc.** Run the DocLint reference check, then inspect `href` and fragment in HTML.

A target is considered verified only when both checks pass: DocLint reports no invalid reference and the HTML hyperlink lands on the right method detail section.

## 10. Self-Check Exercises

### Exercise 1 — Selecting an Overload by Primitive Type

A class has:

~~~java
public String convert(int value) { ... }
public String convert(long value) { ... }
~~~

Write two targets for the two overloads.

**Answer:**

~~~text
demo.Converter#convert(int)
demo.Converter#convert(long)
~~~

### Exercise 2 — Distinguishing Primitive and Wrapper

A class has:

~~~java
public String find(int id) { ... }
public String find(Integer id) { ... }
~~~

**Answer:**

~~~text
demo.UserFinder#find(int)
demo.UserFinder#find(java.lang.Integer)
~~~

### Exercise 3 — Distinguishing Array and Single Element

A class has:

~~~java
public String join(String value) { ... }
public String join(String[] values) { ... }
~~~

**Answer:**

~~~text
demo.Joiner#join(java.lang.String)
demo.Joiner#join(java.lang.String[])
~~~

### Exercise 4 — Parameter Order

A class has two overloads:

~~~java
public String pair(String name, int count) { ... }
public String pair(int count, String name) { ... }
~~~

**Answer:**

~~~text
demo.PairFormatter#pair(java.lang.String, int)
demo.PairFormatter#pair(int, java.lang.String)
~~~

### Exercise 5 — Should Return Type Be Included?

Method declaration:

~~~java
public String parse(String input) { ... }
~~~

Do you need to write `String` before the method name in `target`?

**Answer:** No. The target is `demo.Parser#parse(java.lang.String)`. References use class, member, and parameter types; the return type is not part of `target`.

### Exercise 6 — Which Link Is Actually Correct?

A snippet contains `api.format("hello", 10)`. Two targets are considered:

~~~text
demo.FormatterApi#format(java.lang.String, int)
demo.FormatterApi#format(java.lang.String)
~~~

**Answer:** The first target is correct because the invoked method takes two parameters, `String` and `int`. The second target points to the one-parameter overload and is therefore the wrong target.

## Summary

- `@link` in snippets uses the same reference syntax as `{@link}`; `target` must accurately identify the class, member, and overload.
- For overloaded methods, include the parameter type list in parentheses, matching the declaration's count, types, and order.
- Do not include parameter names or return types in references.
- Primitive, wrapper, array, and parameterized types must be distinguished when choosing an overload.
- Javadoc reference resolution is based on declarations and doc comment scope; it does not run Java call-site overload resolution.
- Use `-Xdoclint:reference` to check references, `-Werror` to fail builds on warnings, and inspect `href` and method detail `id`s in HTML.
- If the target belongs to an external API, configure appropriate external documentation links.

## Official References

1. [Oracle — JavaDoc Documentation Comment Specification, JDK 27, section References](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html#references): reference syntax, parameter lists, import scope, parameterized types, and member references.
2. [Oracle — JavaDoc Documentation Comment Specification, JDK 27, section Snippet / Linking text](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html#snippet): `@link` attributes, `target`, selectors, regions, and linking rules.
3. [Oracle — JavaDoc Output Generated by the Standard Doclet, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/std-doclet-output.html): how the standard doclet builds method detail IDs from method names and fully qualified parameter types.
4. [Oracle — The javadoc Command, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): DocLint, the `reference` check group, `-Werror`, and external documentation linking options.
5. [Oracle — Java Language Specification, Java SE 27, `8.4.2 Method Signature` and `8.4.9 Overloading`](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html): method signature and overloading rules.
