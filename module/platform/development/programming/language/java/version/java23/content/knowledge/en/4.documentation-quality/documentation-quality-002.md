# Placing Comments Before Annotations and Declarations

## 1. Objectives and scope

This lesson belongs to the **Documentation Quality** chapter, module `JAVA_VERSION_JAVA23`. The direct topic is **placing documentation comments in the right position so Javadoc associates them with the declaration**: before any Java annotation, modifier, or opening token of the declaration. This matters for code using `@Override`, `@Deprecated`, `@SuppressWarnings`, and framework annotations: placing a comment after an annotation may look closer to the method name, yet **Javadoc does not treat it as the declaration's comment**.

After this lesson, you will be able to:

1. Identify the start of a class, interface, method, constructor, field, enum constant, package, and module declaration.
2. Place **Markdown `///`** comments or **traditional `/** ... * /`** comments (remove the space between asterisk and slash in code) **before the first annotation**.
3. Distinguish Java annotations **outside** the comment from Javadoc tags such as `@param`, `@return`, `@throws`, or `@deprecated` **inside** the comment.
4. Understand cases where `javac` still compiles while documentation is ignored because the comment is **dangling**.
5. Use `-Xlint:dangling-doc-comments`, `-Xdoclint:all`, and HTML output for verification instead of inspecting source code alone.
6. Write proper Java 23+ examples across declaration kinds and preserve comment placement when IDE formatters or code generators move annotations.
7. Build a documentation quality checklist usable on a modern vendor-supported JDK.

> **Valid through 2026-11-29:** JEP 467 introduced **Markdown Documentation Comments** (`///`) in **JDK 23**, and the feature remains supported in modern JDKs—**not preview** and **requiring no `--enable-preview`**. Placement rules are consistently specified in the **JDK 23** and **JDK 27** Javadoc Specifications. JDK 23 is a non-LTS release past its regular update cycle; production should use a vendor-maintained JDK. Exercises can be performed on JDK 23 in a learning environment or on a newer JDK.

**Exact scope:** these are **documentation comments** read by `javadoc`. Regular `//` or `/* ... * /` comments do not become API documentation merely by standing near a declaration. Markdown comments may contain CommonMark, Javadoc tags, and links; however, their attachment position to a Java declaration follows the same rule as traditional Javadoc.

## 2. Core rule: stand before the *start* of the declaration

A Java declaration can **start with an annotation**, a **modifier**, or a keyword/identifier. By specification, the documentation comment must appear **before that start**—not merely right above the line containing the method name.

```text
CORRECT:
    /// Describes the method.
    @Override
    public String toString() {
        return "ok";
    }
    ^ comment before @Override: before the start of the declaration

WRONG:
    @Override
    /// Comment placed too late.
    public String toString() {
        return "ok";
    }
    ^ declaration already started at @Override
```

| Declaration kind | What does the comment precede? | Where must it NOT go? |
|---|---|---|
| Class / interface / enum / record | First annotation, if any; otherwise modifier/keyword | After `@Deprecated` before `public class` |
| Method | `@Override`, `@Deprecated`, framework annotations, or first modifier | Between `@Override` and `public void m()` |
| Field/constant | First annotation or `public`/`private`/type | After `private` before type |
| Constructor | First annotation/modifier or constructor name | After `public` before constructor name |
| Annotation interface | `@Target`/`@Retention`, or `public @interface` | Between meta-annotations and `@interface` |
| Enum constant | First annotation or constant name | After the constant's annotation |
| Package | In `package-info.java`, before package annotation or `package` keyword | Between annotation and `package` |
| Module | In `module-info.java`, before module annotation or `module` keyword | After the declaration has started |

### 2.1. The rule applies to both Javadoc styles

```java
/// This is a Markdown documentation comment, supported from JDK 23.
@Deprecated(since = "23")
public class NewStyle {}

/**
 * This is a traditional documentation comment.
 */
@Deprecated(since = "23")
class ClassicStyle {}
```

Both `///` and `/** ... */` are placed **before** the annotation. Switching comment styles **does not fix** a placement error.

### 2.2. Annotations are part of the declaration

```java
/// Reads a value for compatibility purposes.
@Deprecated(since = "23", forRemoval = false)
@SuppressWarnings("unused")
public int legacyValue() {
    return 1;
}
```

Both annotations above belong to the same method declaration. The comment must sit above **the first annotation**. When adding another annotation after commenting, keep it **below** the Javadoc. If a formatter reorders annotations, the comment must remain above the entire group.

**Do not confuse annotations with tags:**

- Java annotations such as `@Override`, `@Deprecated`, `@Transactional` are metadata belonging to the declaration, located **outside** the doc comment.
- Javadoc tags such as `@param`, `@return`, `@throws`, `@deprecated` sit **inside** the doc comment, describing the API contract.
- Inline tags such as `{@link #read()}` or `{@code x}` also sit **inside the comment**.

A line `/// @param value description` is not a Java annotation. A Java `@Deprecated` line also **does not replace deprecation explanation text inside Javadoc**.

## 3. Examples with `@Override` methods

### 3.1. Correct: comment sits above the annotation

```java
public final class Job implements Runnable {
    /// Runs a short task and finishes.
    @Override
    public void run() {
        System.out.println("done");
    }
}
```

`javadoc` attaches the comment to `run()` because the comment precedes the start of the declaration. The Java compiler still enforces `@Override` rules normally.

### 3.2. Wrong: comment inserted between annotation and method

```java
public final class Job implements Runnable {
    @Override
    /// This description does not attach to run() as expected.
    public void run() {
        System.out.println("done");
    }
}
```

The API documentation may **omit that description**, even though the Java source is valid and compiles. Enable `javac -Xlint:dangling-doc-comments` to catch warnings of this kind and inspect the HTML.

### 3.3. Wrong: comment sits after a modifier

```java
public final class Job implements Runnable {
    public
    /// Already positioned after the public modifier.
    void run() {
        System.out.println("done");
    }
}
```

Placement errors occur even without annotations: the declaration already began with `public`. Fix by **moving the comment before all modifiers and annotations**, not merely changing `///` to `/** ... */`.

## 4. Multiple annotations and framework conventions

A method may carry simultaneous annotations for transactions, validation, tracing, or serialization. For instance, the following **placement illustration** is not standalone runnable Java source without dependencies for `@Transactional` and `@Timed`:

```java
/// Updates data within a transaction.
///
/// @param accountId account identifier
/// @param amount delta amount
@Transactional
@Timed
public void updateBalance(long accountId, long amount) {
    // System implementation.
}
```

| Order in source | Assessment |
|---|---|
| `/// description` → `@A` → `@B` → `public void m()` | **Correct** |
| `@A` → `/// description` → `@B` → `public void m()` | **Wrong**, declaration already started |
| `@A` → `@B` → `/// description` → `public void m()` | **Wrong**, even though comment is closest to method name |
| `/// description` → `public void m()` (no annotation) | **Correct** |

**Quality note:** do not merely repeat that the method "has `@Transactional`". Good documentation must explain the behavior API users care about: inputs/outputs, side effects, error conditions, transaction/authorization requirements, and thread-safety when applicable. Annotations are metadata for compilers/frameworks, whereas Javadoc is the contract readers rely upon.

Do not assume every custom annotation is valid on every declaration: Java uses `@Target`; for example `@Override` is only for methods and cannot be placed on fields or classes. The framework-free examples below use **only valid Java SE annotations** so they can be self-verified.

## 5. Two comment styles and multiple comments on one declaration

**Only one documentation comment is used per declaration**. If multiple documentation comments appear before one declaration, Javadoc uses **the last comment closest to the start of the declaration**; earlier ones may be treated as dangling.

### 5.1. Do not stack two documentation comments

```java
/// Intro paragraph A.

/** Intro paragraph B. */
public final class TwoDocs {}
```

Do not expect A and B to merge into two paragraphs. **Group B**, closest to the declaration, takes effect. If you want two Markdown paragraphs in **one** comment:

```java
/// Intro paragraph A.
///
/// Intro paragraph B.
public final class OneDoc {}
```

A line containing only `///` is a **blank line inside a Markdown documentation comment**. A completely blank source line between two `///` groups **splits** the groups; Javadoc does not merge them automatically.

### 5.2. Do not mix two styles to form a single comment

```java
/** Traditional-style description. */
/// Markdown description appearing as a continuation.
public final class MixedDocs {}
```

Those are still **two separate documentation comments**. Pick **one** style for a declaration; gather descriptions, links, `@param`, code examples, and compatibility notes inside that same comment.

### 5.3. Regular comments can sit beside Javadoc without replacing it

```java
// Maintainer note: do not call this public API while holding the internal lock.
/// This is the actual public API description.
public final class DocumentedApi {}
```

Point to remember: in Java, `///` is the Markdown Javadoc prefix whereas `//` is just a regular comment. Do not use extra slashes to substitute for standard documentation conventions. To reduce ambiguity around placement, keep the **documentation comment group adjacent to the declaration** and place implementation notes elsewhere.

**Avoid claiming that every way of inserting regular comments inside a declaration triggers a mandatory compiler error.** This is primarily a Javadoc association issue; let `-Xlint:dangling-doc-comments` and HTML output decide according to the actual toolchain.

## 6. Declaration kinds other than methods

### 6.1. Class, enum, record, and interface

```java
/// Describes the contract for an immutable record.
///
/// @param id identifier
/// @param label display label
@SuppressWarnings("unused")
public record Item23(long id, String label) {}
```

In the sample above, `@SuppressWarnings` is a valid Java SE annotation on a type. The comment is placed **before** it, and `@param` inside the comment explains the **record components** and is used by Javadoc when generating record documentation. This sample is meant for a **separate `Item23.java` file**; do not copy two public types into one source file.

An annotation interface follows this same rule:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

/// Marks a method to be audited.
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface Audited23 {}
```

This sample belongs in `Audited23.java`. `@Retention` and `@Target` are Java annotations belonging to the annotation interface declaration. Placing Javadoc **between** `@Retention` and `@Target` does not produce valid documentation for `Audited23`.

Enum constants example:

```java
/// Three job states.
public enum Phase23 {
    /// Not started yet.
    NEW,

    /// Currently executing.
    RUNNING,

    /// Completed.
    DONE
}
```

Each enum constant is an independent documented item; place the comment before the **constant name**. Do not write a single comment at the end of the enum list expecting it to document all constants.

### 6.2. Field and constructor

```java
/// An immutable counter with a usage limit.
public final class Counter23 {
    /// Maximum accepted count.
    public static final int MAX = 100;

    private int count;

    /// Creates a counter with an initial value.
    ///
    /// @param initial initial count
    public Counter23(int initial) {
        this.count = initial;
    }

    /// Returns the current value.
    ///
    /// @return stored value
    public int get() {
        return count;
    }
}
```

If a field has an annotation, move the description **before the annotation**, for example:

```java
/// Legacy configuration, kept for compatibility only.
///
/// @deprecated Use the new configuration value.
@Deprecated(since = "23", forRemoval = false)
public static final String OLD_KEY = "old.key";
```

This is a **field declaration snippet inside a class**, not a standalone Java file. Combine the Java `@Deprecated` annotation with the Javadoc `@deprecated` tag to convey both **compiler metadata** and **migration guidance for readers**. Do not create new APIs depending on legacy symbols simply because this example still runs.

### 6.3. `package-info.java`

To document a package, use `package-info.java` inside the right package directory:

```java
/// Example APIs for documentation and annotation ordering.
///
/// Every public declaration should have its contract clearly documented.
package example.docs;
```

If the project has **valid package annotations under `@Target(ElementType.PACKAGE)`**, the package documentation comment must come **before the first annotation**, followed by `package example.docs;`. Do not place the comment between a package annotation and the `package` keyword.

There is no need to use legacy `package.html` for new projects. `package-info.java` has a standard role, aligns cleanly with the compiler/doclet, and supports package annotations when present.

### 6.4. `module-info.java`

Inside a **named module**:

```java
/// Module providing APIs for documentation examples.
///
/// Module documentation is generated along with the JavaDoc system.
module example.docs {
    exports example.docs;
}
```

This is a **`module-info.java` file sample**, requiring package `example.docs` to exist in the module at compile time. If there are module annotations with `@Target(ElementType.MODULE)`, place the comment **before all annotations**.

**Distinguish modules from packages:** the two files above hold documentation for **two different declarations**, even though they share the sample name string. Do not take `package-info.java`'s comment as a substitute for module documentation or vice versa.

## 7. Complete Java 23+ program for practice

Create a file named **`DocumentationPlacement23.java`** in a lab directory. This sample uses only Java SE, needs no libraries/frameworks, and uses no preview features.

```java
/// Demonstrates placing Markdown Javadoc before annotations.
///
/// Class includes both a deprecated method and an overridden method.
@SuppressWarnings("unused")
public final class DocumentationPlacement23 {

    /// Default limit value.
    public static final int DEFAULT_LIMIT = 100;

    private DocumentationPlacement23() {
        // Utility class; constructor is not part of the public API.
    }

    /// Sums two integers.
    ///
    /// @param left first operand
    /// @param right second operand
    /// @return sum of the two numbers
    public static int sum(int left, int right) {
        return left + right;
    }

    /// Legacy method name, kept only for existing code.
    ///
    /// @param left first operand
    /// @param right second operand
    /// @return sum of the two numbers
    /// @deprecated Use {@link #sum(int, int)}.
    @Deprecated(since = "23", forRemoval = false)
    public static int oldSum(int left, int right) {
        return sum(left, right);
    }

    /// A unit of work runnable on a thread.
    public static final class Work implements Runnable {

        /// Constructs a work item.
        public Work() {}

        /// Runs a short task and terminates.
        @Override
        public void run() {
            System.out.println("running");
        }
    }

    /// Launches the example.
    ///
    /// @param args command-line arguments, unused in this example
    public static void main(String[] args) {
        System.out.println(sum(2, 3));
        new Work().run();
    }
}
```

**Things to observe in source:**

- Class Javadoc sits **before** `@SuppressWarnings`.
- `oldSum` Javadoc sits **before** `@Deprecated`, and also contains `@deprecated` inside the comment.
- `Work.run` Javadoc sits **before** `@Override`.
- Annotation-free fields and methods still place comments **before modifiers**.
- The private constructor is not in the public API, though it can be documented when internal docs and `-private` are requested.

### 7.1. Compiling, enabling placement warnings, and generating HTML

On Linux/macOS/POSIX shells:

```bash
java --version
javac --version
javadoc --version

javac --release 23 \
    -Xlint:dangling-doc-comments \
    -Werror \
    -d out \
    DocumentationPlacement23.java

javadoc -encoding UTF-8 -docencoding UTF-8 \
    -Xdoclint:all \
    -Werror \
    -d docs \
    DocumentationPlacement23.java

java -cp out DocumentationPlacement23
```

On Windows PowerShell, put options on a single line:

```powershell
javac --release 23 -Xlint:dangling-doc-comments -Werror -d out DocumentationPlacement23.java
javadoc -encoding UTF-8 -docencoding UTF-8 -Xdoclint:all -Werror -d docs DocumentationPlacement23.java
java -cp out DocumentationPlacement23
```

**Expected Java program output:**

```text
5
running
```

**Javadoc expectations:** the class HTML file appears under `docs/DocumentationPlacement23.html`, showing the type description, `DEFAULT_LIMIT` field, `sum` and `oldSum` methods, and nested type `Work`. The `oldSum` section displays deprecation and links to `sum`; `run`'s description is attached to the overridden method.

**Why use both tools?** `javac -Xlint:dangling-doc-comments` checks for **redundant or misplaced comments** near declarations; `javadoc -Xdoclint:all` checks **documentation content issues** such as references, tags, and HTML. The two checks complement rather than replace each other. `-Werror` turns warnings into build errors: suited to a strict lab, though real projects should design a warning policy before enabling it broadly.

When using a newer JDK, `--release 23` can still compile **source using Java 23 or older APIs** if the target JDK supports that target. Normal Java 23 class files have major version **67**. However, the `javadoc` compiler/runtime in the command is still **the installed JDK's tool**, not automatically switched to JDK 23 binaries because of `--release 23`.

### 7.2. Inspecting HTML output with concrete questions

After running, open the HTML page and verify:

1. The class description was not dropped due to `@SuppressWarnings`.
2. `oldSum` has description, parameter docs, return docs, and deprecated status.
3. `Work.run` shows the description `Runs a short task...`.
4. The link from `oldSum` to `sum(int,int)` resolves.
5. Misplaced examples in the following section **do not appear in HTML as valid comments** merely because Java compiles cleanly.

Do not compare HTML strictly byte-for-byte across JDK upgrades: the standard doclet can change layout/CSS. Measure **documentation semantics** and review `javadoc` warnings.

## 8. Negative tests — errors that still compile while docs are missing

Create **`BadPlacement23.java`** in a separate lab directory:

```java
/// Class used to test misplaced comment diagnostics.
public final class BadPlacement23 implements Runnable {

    @Override
    /// WRONG: comment appears after annotation.
    public void run() {
        System.out.println("done");
    }

    @Deprecated(since = "23", forRemoval = false)
    /// WRONG: comment stands after annotation.
    public static int oldValue() {
        return 1;
    }

    public
    /// WRONG: comment appears after modifier.
    int currentValue() {
        return 2;
    }
}
```

**The purpose of this file is to trigger warnings intentionally**, not code for production. Run:

```bash
javac --release 23 -Xlint:dangling-doc-comments BadPlacement23.java
```

The class may still produce a `.class` file, yet diagnostics indicate that documentation comments are **not attached to declarations**. Enable strict checking:

```bash
javac --release 23 -Xlint:dangling-doc-comments \
    -Werror BadPlacement23.java
```

When warnings of this kind occur, `-Werror` causes the build to fail. This is **expected for the negative test**, not a JDK 23 blocker. Next generate Javadoc (without `-Werror` to observe output):

```bash
javadoc -d bad-docs -Xdoclint:all BadPlacement23.java
```

Because documentation comments are unattached, the HTML may miss the method descriptions in the example; the standard doclet may issue varying warnings depending on JDK version policies/options. **Do not match warning sentences verbatim** across vendors/update builds; focus on the warning category and whether the comment appears on the right API.

**Fix all three properly** by moving the documentation comments before `@Override`, `@Deprecated`, or `public` respectively, then re-run both `javac` and `javadoc`. Do not remove `-Xlint:dangling-doc-comments` or use `@SuppressWarnings("dangling-doc-comments")` just to hide a fixable placement mistake.

**Note:** some patterns emit different warnings across compiler versions, and `-Xlint` does not certify **overall documentation quality**. That is why the lesson adds real HTML inspection.

## 9. Diagnostics: distinguishing placement checks from content quality checks

The two mechanisms are often used together but are **not equivalent**:

| Tool | Flag | Primary goal | Cannot guarantee |
|---|---|---|---|
| `javac` | `-Xlint:dangling-doc-comments` | Warns on **redundant/misplaced documentation comments** near declarations | Does not ensure readable text, valid links, or valid HTML |
| `javac` | `-Xlint:all` | Enables many compiler warnings, including dangling | Many warnings are not directly Javadoc-related |
| `javac` | `-Werror` | Turns warnings into compile errors | Cannot find issues without an appropriate lint/check |
| `javadoc` | `-Xdoclint:all` | Checks syntax, missing docs, HTML, references, accessibility per doclet | Does not replace specialized compiler lint for misplaced comments |
| `javadoc` | `-Werror` | Turns Javadoc warnings into errors | Does not prove business descriptions are accurate |
| HTML output | Open page/snapshot check | Confirms comments **actually appear on the right declaration** | Does not prove the API behaves as described |

**Check order:** compiler lint → doclet diagnostics → HTML output → contract content review. If you only run `javadoc` and check exit code 0, a misplaced comment can **silently vanish**. If you only run `javac`, `@param` contents or Markdown links might still be broken.

### 9.1. Common errors and symptoms

| Symptom | Common cause | Verify / fix |
|---|---|---|
| Source has `///` yet HTML lacks the method description | Comment lies after `@Override` or `public` | Move before the first annotation/modifier, re-run lint and Javadoc |
| Javadoc only shows the last paragraph | Two `///` groups separated by a blank source line or consecutive doc comments | Combine into one group with blank `///` lines |
| `-Xlint:dangling-doc-comments` emits warning | Comment is not attached to a declaration | Inspect declaration start, do not suppress blindly |
| HTML still shows docs even without a valid method comment | Likely **inherited documentation** from an overridden method | Evaluate overriding method contract; do not mistake inherited text for misplaced custom comments |
| `@deprecated` appears yet API lacks deprecated metadata | Missing `@Deprecated` annotation | Add proper annotation when actually deprecating; align migration guide |
| Comment has `@param` that method lacks | Copied docs with mismatched signature | Fix names/descriptions, enable doclint, reference the right API |
| Comment inside method body does not appear | Javadoc documents declarations, not local statements | Move public API info to comment before declaration; use `//` for implementation logic |
| `/** ... */` became `/* ... */` | Missing an asterisk, turned into regular comment | Use valid syntax or `///` |
| Class Javadoc missing from HTML | Class is non-public/protected or excluded by command/visibility filter | Check access level and doclet options before editing comments |
| Markdown `///` not recognized | `javadoc` from JDK older than 23 or line-doc-comments disabled | Confirm `javadoc --version` and options, use a supported runtime |
| Compiler reports duplicate/missing declarations | Snippet pasted in invalid Java position | Check source structure separately; not all errors are Javadoc issues |
| Gradle/Maven compile PASSES yet docs are wrong | Build only compiled, Javadoc task did not run | Run docs task with proper JDK/doclint and check HTML |

### 9.2. Why do overrides need special checking?

Javadoc has a **documentation inheritance** mechanism for overriding methods. Thus a `run()` missing a comment may display existing text from an interface or superclass, making a quick visual review assume the method is documented. For a method that genuinely modifies preconditions or error policies (when allowed by the type contract), write the **contract in the right place** and inspect its content separately.

Do not create an identical copy of the superclass description if nothing differs. When needed, use `{@inheritDoc}` or Javadoc-supported inheritance. However, placing `///` **between `@Override` and `public`** is not a valid way to add or inherit docs.

### 9.3. `@SuppressWarnings("dangling-doc-comments")` is only a justified exception

Oracle JDK permits `@SuppressWarnings("dangling-doc-comments")` on a suitable enclosing declaration to silence compiler warnings. **Do not use it as a default solution**: warnings usually point to an overlooked documentation comment degrading API docs quality. If a generator or fixture intentionally uses dangling comments for testing, confine suppression to the fixture with an explanation and keep lint active for production code.

## 10. Changing annotations without losing Javadoc

### 10.1. Adding a new annotation to a documented method

Before:

```java
/// Returns the display name.
///
/// @return name string
public String displayName() {
    return "demo";
}
```

**Correct after adding annotation:**

```java
/// Returns the display name.
///
/// @return name string
@Override
public String displayName() {
    return "demo";
}
```

This `@Override` sample assumes the method **actually overrides** a supertype method. If not, the compiler reports an error independent of Javadoc. **Do not** apply annotations merely to mimic examples when no inheritance relationship applies.

**Wrong after refactoring:**

```java
@Override
/// Returns the display name but will be ignored.
public String displayName() {
    return "demo";
}
```

An IDE "Add annotation" action or code generation tool must keep Javadoc above the **entire declaration**. During code review, check **whether the diff shows comment positions**, not just the newly added annotation line.

### 10.2. Reordering annotations

Before:

```java
/// Describes the contract.
@Deprecated
@SuppressWarnings("unused")
public void oldMethod() {}
```

After intentional reordering, the comment must remain on top:

```java
/// Describes the contract.
@SuppressWarnings("unused")
@Deprecated
public void oldMethod() {}
```

This example only illustrates **placement**. When actually marking an API `@Deprecated`, include `@deprecated` in Javadoc with replacement guidance. Annotation ordering conventions are worth considering, but **never blame annotation order for Javadoc failing to attach a comment**: the error happens when the comment slips between parts of the declaration.

### 10.3. Adding annotations on fields and constructors

When code generation adds `@Inject` or `@NotNull` to a constructor or field, keep the comment in place above them. If an annotation is only valid on a parameter (for example, some validation constraints with `@Target(PARAMETER)`), it is **not a method-level declaration annotation**, but part of the **parameter list**; there is no need to move Javadoc between parameters.

Distinguish:

```java
/// Allocates resources.
///
/// @param count number of resources
public Resource23(int count) {
    this.count = count;
}
```

If the actual code is `public Resource23(@Positive int count)`, the `@Positive` annotation belongs to the **parameter declaration**, not the start of the constructor. The constructor's documentation comment must still precede **`public Resource23`**; `@param count` inside the comment describes the parameter.

Both `Resource23` and `@Positive` are **structural examples only**; the resource class and validation annotation must be defined/imported from their respective dependencies before compiling a real program.

## 11. Evaluating package and module documentation

Beyond classes and methods, a modern codebase may use `package-info.java` and `module-info.java`. These files are not "comment-only places"; they actually contain **declarations** and can carry annotations.

| File | What is documented? | Where to place the comment? |
|---|---|---|
| `package-info.java` | Package-level API contract, overview guidance, and package annotations | Before package annotations (if any), before `package name;` |
| `module-info.java` | Module contract, exports/requires/provides/uses | Before module annotations (if any), before `module name { ... }` |
| `Class.java` | Type and member contracts | Before all annotations/modifiers of each declaration |

**The package annotation example below is a placement diagram** (will not compile on its own without defining `@PackageMarker` with target PACKAGE):

```java
/// Package containing public contracts.
@PackageMarker
package example.docs;
```

**Do not do this:**

```java
@PackageMarker
/// Placed after the package annotation is too late.
package example.docs;
```

**Modules with custom annotations work the same way**: document before the annotation, then `module ...`. Do not place `@SuppressWarnings` on a module if the Java version's annotation target disallows it; check the annotation's `@Target` instead of assuming.

**Do not confuse with module source comments:**

```java
module example.docs {
    // Implementation note for maintainers.
    exports example.docs;
}
```

The `//` line inside the module body is merely a regular source comment, **not** the module description. Module documentation must appear before the module declaration (or in supplementary documentation supported by Javadoc), not after the `module` keyword.

## 12. Controlling in IDEs, build tools, and CI

### 12.1. IDE operations prone to regressions

- **Generate/Override Methods:** IDEs generate methods with `@Override`; when adding Javadoc, place the comment before `@Override`, not just before `public`.
- **Add/Remove Annotation:** refactorings adding `@Deprecated`/`@SuppressWarnings`/framework annotations must keep comments above the first annotation.
- **Convert comment style:** switching `/** ... */` to `///` must not break lines or move the comment below modifiers.
- **Format/Rearrange Code:** `///` lines must stay contiguous; formatters must not split one comment into two groups with blank source lines.
- **Copy/paste generated method:** create one separate documentation comment per declaration, without leaving multiple consecutive comments before a method.
- **Move method between interfaces/classes:** if visibility or override contracts change, update `@param`, `@return`, `@throws`, and links in Javadoc.

### 12.2. Minimal CI for Java 23+ Markdown Javadoc source

Logical pipeline example:

```text
Checkout commit, pin supported vendor/build JDK
                      |
                      v
Check actual javac and javadoc (not just JAVA_HOME)
                      |
                      v
Compile with -Xlint:dangling-doc-comments
                      |
                      v
Fail warnings per policy (-Werror when appropriate)
                      |
                      v
Run Javadoc -Xdoclint:all
                      |
                      v
Inspect HTML summary, members, links, annotations
                      |
                      v
Compare API docs sample + review sign-off
```

POSIX shell example with the Java file from section 7:

```bash
javac --release 23 -Xlint:dangling-doc-comments \
      -Werror -d out DocumentationPlacement23.java

javadoc -encoding UTF-8 -docencoding UTF-8 \
        -Xdoclint:all -Werror \
        -d docs DocumentationPlacement23.java
```

With Gradle/Maven, run **both compilation** (with compiler lint) and the **Javadoc task/plugin**; do not treat `mvn compile` or `gradle classes` as sufficient proof that API docs are generated properly.

**Which JDK actually runs the tool?** `--release 23` only selects the compiler's language/API/class target, not switching the JVM running the tool to 23. On vendor-supported JDK 25/27, Javadoc Markdown still works; use a toolchain/plugin supporting the right JDK and log `javac --version`/`javadoc --version`.

### 12.3. DocLint scope and criteria

`-Xdoclint:all` can report issues such as missing docs or invalid links for the selected API, and `-Werror` turns warnings into build failures. For legacy projects with many undocumented APIs, **design an incremental improvement roadmap by module** rather than disabling checks outright.

Across JDK upgrades, the standard doclet's HTML output may change layout. For stable tests, compare **member description text, links, deprecation status, `@param` names/entries**, and semantic elements rather than comparing HTML files byte-for-byte. Use a fresh output directory per CI run to avoid reusing stale HTML.

### 12.4. Generated source and annotation processors

Starting in JDK 23, `javac` changed its default policy **not to automatically discover/run annotation processors on the classpath** unless explicitly requested. For Lombok, MapStruct, Dagger, or processors generating source/docs, configure the proper processor path/plugin and run a **clean build**.

This is a **different issue from placement**. A processor failing to run can omit declarations/generated APIs entirely; a misplaced Javadoc comment can leave declarations intact while **missing descriptions**. CI must diagnose the two separately by inspecting generated sources, compiler warnings, and HTML docs rather than lumping them together as Javadoc Markdown issues.

## 13. Practical exercises and explained answers

Work through these independently before reading the answers. For questions about Java source, **do not claim you ran them** if you do not have an appropriate JDK. In a lab environment, use JDK 23 or a newer supported JDK and record the version.

### Exercise 1 — Choosing the right position with the first annotation

Given:

```java
@Deprecated
/// Description too late?
public class Api23 {}
```

**Question:** will Javadoc attach this comment to the class? Fix it.

**Answer:** no under Javadoc rules, because the declaration starts at `@Deprecated`. Fix:

```java
/// Public API description.
@Deprecated(since = "23", forRemoval = false)
public class Api23 {}
```

If this is a real deprecated API, accompany it with a replacement explanation using the Javadoc `@deprecated` tag in the same comment so readers know the migration path.

### Exercise 2 — Modifiers before the comment

```java
public final class Example23 {
    public static
    /// Computes the sum.
    int sum(int a, int b) {
        return a + b;
    }
}
```

**Answer:** the comment appears **after the modifiers** `public static`, so it is not in the method's documentation comment position. Move it above `public static` and add `@param a`, `@param b`, `@return` to complete the contract. Verification: run `javac -Xlint:dangling-doc-comments`, then inspect the Javadoc HTML.

### Exercise 3 — Two annotations

```java
@Deprecated
/// Comment sits between two annotations.
@SuppressWarnings("unused")
public void old() {}
```

**Answer:** place the comment before `@Deprecated`. There is no need to reorder annotations to fix association. Additionally, for `@Deprecated`, add a `@deprecated` Javadoc tag with a replacement path when appropriate.

### Exercise 4 — Distinguishing Javadoc tags from Java annotations

In the sample:

```java
/// Processes an integer.
///
/// @param value input value
/// @return incremented value
@Override
public int process(int value) {
    return value + 1;
}
```

Classify `@param`, `@return`, and `@Override`.

**Answer:** the first two are **Javadoc block tags inside the comment**; `@Override` is a **Java annotation belonging to the method declaration**. The comment is in the right **position**; however, the method compiles only if it actually overrides a supertype method. Correct comment attachment does not exempt `@Override` validity checks.

### Exercise 5 — Is the class documentation A or B?

```java
/// Introduction A.

/// Introduction B.
public class Description23 {}
```

**Answer:** the two `///` groups are separated by a completely empty source line. Under the **one documentation comment per declaration** rule, only B—closer to the declaration—is used. To keep both A and B, replace the blank line with a `///` line.

### Exercise 6 — Creating a record with metadata

Write a record `Order23(long id, String title)` with `@SuppressWarnings("unused")` on the type and Markdown Javadoc describing both components.

**One solution:**

```java
/// Record describing an order.
///
/// @param id order identifier
/// @param title display name
@SuppressWarnings("unused")
public record Order23(long id, String title) {}
```

The solution puts Javadoc **before the annotation** and uses `@param` to document components. Name the file `Order23.java`; test with `javadoc -Xdoclint:all` on the target JDK.

### Exercise 7 — Package annotation

You have an organization-defined `@MyPackageMarker` with `@Target(ElementType.PACKAGE)`. What is the valid order in `package-info.java`?

**Answer:**

```java
/// Package-level API contract.
@MyPackageMarker
package org.example.docs;
```

**Do not** place the documentation comment between the annotation and the `package` keyword. This example requires `@MyPackageMarker` to be properly defined/imported; the goal is **placement**, not providing a pre-built framework.

### Exercise 8 — Checking inherited documentation

An overriding method has HTML documentation even though the source method has no valid comment.

**Answer:** this can happen because Javadoc **inherits content from the supertype**. Do not rely on seeing some paragraph to conclude a comment placed after `@Override` was picked up. Check the documentation and verify the method's specific description, while running `-Xlint:dangling-doc-comments`.

### Exercise 9 — Choosing two checking tools

A project runs `javadoc -Xdoclint:all`, yet code review finds `///` placed after an annotation. Which tool should be added?

**Answer:** enable `javac -Xlint:dangling-doc-comments` on the compilation task; when appropriate, use `-Werror` to fail PRs with warnings. **Keep** `-Xdoclint:all` because it catches a different set of content quality issues, and still inspect the HTML output.

### Exercise 10 — Fixing code after an IDE adds an annotation

Originally:

```java
/// Reads connection info.
public String getConnectionInfo() {
    return "ok";
}
```

A code action adds `@Deprecated`, producing:

```java
@Deprecated
/// Reads connection info.
public String getConnectionInfo() {
    return "ok";
}
```

**Answer:** move the comment **before `@Deprecated`**. Then consider adding `@deprecated` and a link to the replacement API, because the annotation marks deprecation while the description does not yet help users migrate.

### Exercise 11 — Keeping all descriptions in one comment

Choose the fix when a learner inserts a new `/** ... */` between `///` and a documented class.

**Answer:** merge the content into **one** comment (pick Markdown or traditional). Two comments are not concatenated automatically; only the comment closest to the declaration is used by Javadoc.

### Exercise 12 — End-to-end verification practice

Run on `DocumentationPlacement23.java` and an intentionally wrong `BadPlacement23.java`:

1. Record `javac --version`, `javadoc --version`.
2. On the good file, run `javac --release 23 -Xlint:dangling-doc-comments -Werror`.
3. On the bad file, run `javac --release 23 -Xlint:dangling-doc-comments`, noting warnings.
4. Fix the three misplaced comments and re-compile.
5. Run `javadoc -Xdoclint:all -d docs`.
6. Open HTML and verify `oldSum`, `sum`, `run`, and the class description.
7. Summarize **root causes** and **fixes**; do not merely screenshot "build success".

**Pass criteria:** prove that valid comments actually appear in the docs, misplaced comments trigger warnings or fail to display as expected, and you can explain the two lint categories.

## 14. Documentation quality evaluation matrix in a real project

This acceptance checklist can be used after upgrading compilers, frameworks, or migrating from traditional Javadoc to Markdown `///`.

| Criterion | Evidence | Risk if skipped |
|---|---|---|
| Appropriate JDK/doclet | Full vendor/build JDK; `javac`/`javadoc --version` | `///` unrecognized if toolchain is too old |
| Comment placement | Zero dangling warnings; source review | Documentation ignored |
| Continuity | Contiguous `///` lines, blank `///` lines where needed | Split groups, partial description lost |
| One comment/declaration | No two doc comments adjacent before one declaration | Only the last comment is chosen |
| Annotations and modifiers | Documentation precedes first annotation/modifier | Comment trapped mid-declaration |
| Complete contract | `@param`, `@return`, `@throws` match signature | Callers misunderstand the API |
| Deprecation | `@Deprecated` and `@deprecated` info synchronized | Legacy API lacks migration guidance |
| Override/inheritance | Override method doc is accurate, not falsely relying on inherited text | HTML displays text mismatched with new behavior |
| Package/module | `package-info.java`, `module-info.java` properly positioned | Missing API-level overview |
| Code samples | Javadoc Markdown/fences and HTML render cleanly | Broken or unreadable examples |
| Links | `{@link ...}` and references resolve in HTML | Broken links |
| CI | Compilation lint + doclint + HTML semantic checks | PR passes compile while docs are missing |
| Tooling | Formatters/IDE code actions do not insert `///` between annotations | Recurring regressions |
| Security | No secrets placed in public API comments | Information leaked on public docs pages |

### 14.1. Why do code generators also need this rule?

Some systems generate Java source and then generate API docs. If the generator puts `///` **after** generated annotations, the source may still compile, yet Javadoc for generated types/methods will be missing. Therefore:

- Generate **the documentation comment before all annotations and modifiers**.
- Use snapshot/source tests on the generator to preserve order.
- Run `-Xlint:dangling-doc-comments` and `javadoc` on generated output just as on handwritten code.
- Do not use `@SuppressWarnings` to disable lint wholesale on generated code when the generator can be fixed.
- When annotation processor versions/JDKs change, run a **clean build** so stale generated source does not mask placement bugs.

### 14.2. Short review template

```text
[ ] Documentation comment precedes the first annotation/modifier
[ ] No dangling comments / split comment groups
[ ] Javadoc tags match the Java signature
[ ] @Deprecated and @deprecated are synchronized when API is deprecated
[ ] Javadoc compile/doclint pass on target JDK
[ ] Public API HTML has accurate descriptions and valid links
[ ] IDEs/code generators do not move comments after annotations
```

Reviewers can use this template in pull requests. A checklist only has value when CI or manual inspection provides **real evidence**; never mark it passed simply because `javac` compiled.

## 15. Retention checklist

- [ ] Know Markdown Javadoc `///` is a **standard feature since Java 23** under JEP 467, still supported on newer JDKs.
- [ ] Know valid comments must **precede the start of the declaration**, not just the method name.
- [ ] Know the first annotation, first modifier, or keyword/type-name can be the start of the declaration.
- [ ] Place `///`/`/** ... */` **before** `@Override`, `@Deprecated`, `@SuppressWarnings`, and framework annotations when present.
- [ ] Never place a comment between two annotations or between a modifier and type/name.
- [ ] Understand Java annotations differ from Javadoc `@param`, `@return`, `@throws`, `@deprecated`.
- [ ] Understand only **one documentation comment is used** per declaration.
- [ ] Do not expect two adjacent Javadoc comments to merge automatically; `///` lines join Markdown sections whereas blank source lines split groups.
- [ ] Know comments inside a method body do not generate API declaration descriptions.
- [ ] Know `package-info.java` and `module-info.java` also require comments before annotations/declarations.
- [ ] Place `@Deprecated` and `@deprecated` intentionally with replacement paths when needed.
- [ ] Know override documentation can be inherited; do not confuse inherited text with a new comment.
- [ ] Know how to use `javac -Xlint:dangling-doc-comments` and `-Werror` when required by policy.
- [ ] Know `javadoc -Xdoclint:all` catches a different set of errors from compiler lint.
- [ ] Do not rely solely on compiler success: open HTML and verify descriptions/links.
- [ ] Have tests for code generators and formatters when they insert/move annotations.
- [ ] Do not use suppressions to hide dangling comments wholesale.
- [ ] Prefer vendor-supported JDKs in production and check compatibility on JDK upgrades.

## 16. Authoritative and still-applicable references

1. [Oracle — JavaDoc Documentation Comment Specification (JDK 23)](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html) — **Documentation Comments**, comment placement before annotations/modifiers/keywords, multiple comments taking only the closest, Markdown from Java 23.
2. [Oracle — The `javadoc` Command (JDK 23)](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html) — association rules and usage of `javac -Xlint:dangling-doc-comments`; `-Xdoclint:all`, `-Werror`.
3. [Oracle — The `javac` Command (JDK 23)](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) — `-Xlint:dangling-doc-comments`, `-Xlint:all`, and `-Werror`.
4. [Oracle — JDK 27 Javadoc Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html) — confirms comments must still precede declaration start and corresponding lint on modern JDKs.
5. [Oracle — JDK 27 Doc Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html) — current rules of the standard doclet.
6. [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467) — adds `///` syntax to JDK 23; not preview, does not alter association rules.
7. [Oracle — Markdown in Documentation Comments (JDK 24)](https://docs.oracle.com/en/java/javase/24/javadoc/using-markdown-documentation-comments.html) — guide to `///`, consecutive lines, links, CommonMark, and tags.
8. [Oracle — jdk.compiler module summary (JDK 23)](https://docs.oracle.com/en/java/javase/23/docs/api/jdk.compiler/module-summary.html) — `dangling-doc-comments` warning category and suppression when genuinely needed.
9. [Java Language Specification — Annotations (JDK 23)](https://docs.oracle.com/javase/specs/jls/se23/html/jls-9.html) — annotation declarations, `@Target`, `@Deprecated`, and `@Override` semantics.
10. [Oracle — `java.lang.Deprecated` API](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/lang/Deprecated.html) — metadata for deprecated declarations, distinct from Javadoc descriptive text.
11. [Oracle — JavaDoc Standard Doclet Guide (JDK 24)](https://docs.oracle.com/en/java/javase/24/javadoc/) — guide to generating documentation and formatting output.
12. [Oracle — Java 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) — release milestone of Javadoc Markdown and changes that may affect toolchains/annotation processing.

**Summary:** Place `///` **before the first annotation or first modifier**, keep one documentation comment per declaration, enable `-Xlint:dangling-doc-comments` and `-Xdoclint:all`, and inspect the generated HTML pages. That is how to protect documentation quality across JDK upgrades and framework/codegen changes.
