# `PathMatcher` in Java: Differences Between `glob` and Regular Expressions When Walking File Trees

## 1. Objective: Matching Paths Properly Instead of Manual String Checks

Suppose a build tool needs to find all `.java` files in a project tree; another tool only accepts names like `Main1.java` and `Main12.java` while rejecting `MainA.java`. We need two distinct capabilities:

1. **Traversing the file tree** to obtain actual `Path` objects.
2. **Matching paths** against a *pattern* according to defined rules.

Since Java 7, NIO.2 provides `java.nio.file.PathMatcher`, an interface with the method:

```java
boolean matches(Path path);
```

A `PathMatcher` is created from `FileSystem.getPathMatcher(String syntaxAndPattern)`. The two standard syntaxes supported by `FileSystem`s are:

- **`glob`**: simple patterns for filenames and path structures, e.g., `glob:*.java`.
- **`regex`**: regular expressions following `java.util.regex.Pattern` syntax, e.g., the Java string `"regex:Main\\d+\\.java"`.

Example:

```java
import java.nio.file.FileSystems;
import java.nio.file.Path;
import java.nio.file.PathMatcher;

PathMatcher javaFile = FileSystems.getDefault()
        .getPathMatcher("glob:*.java");

System.out.println(javaFile.matches(Path.of("Main.java"))); // true
System.out.println(javaFile.matches(Path.of("README.md"))); // false
```

**This is an illustrative snippet inside a method**, not a standalone program. A complete example with `javac`/`java` commands and verified stdout is in Section 10.

**Key message:** `PathMatcher` **only tests a `Path` passed into it**; it does not open directories, search for files, or recurse automatically. To find files in a directory tree, pair it with `Files.walk`, `Files.find`, `Files.walkFileTree`, or `DirectoryStream` as needed.

This lesson focuses on understanding how **`glob` differs from `regex`**, the meaning of **filename versus multi-component path**, and how to apply them when walking trees. These APIs remain supported in Java 17+ and modern Java; `PathMatcher` and `FileSystem.getPathMatcher` have existed since Java 7.

## 2. Creating a `PathMatcher` with `FileSystem.getPathMatcher`

### 2.1. `syntax:pattern` Syntax

```java
FileSystem fs = FileSystems.getDefault();

PathMatcher byGlob = fs.getPathMatcher("glob:*.java");
PathMatcher byRegex = fs.getPathMatcher("regex:.*\\.java");
```

In the example above:

- `FileSystem` determines the **filesystem provider** used to interpret paths.
- `getPathMatcher` accepts a string of the form `syntax:pattern`: the first colon separates the syntax name from the pattern.
- `glob` and `regex` are standard syntax names; the syntax name part is matched case-insensitively per the Java API.
- `PathMatcher.matches(path)` returns `true` or `false` for the passed `Path`.

**Note:** Java source code must write `"regex:.*\\.java"` because `\` in a regular expression must be escaped in a **Java string literal**. The actual regex after Java reads the string is `.*\.java`.

### 2.2. Obtaining a Matcher from an Existing `Path`'s Filesystem

When working across different providers, a clearer approach is:

```java
Path root = /* a real path provided by the application */;
PathMatcher matcher = root.getFileSystem()
        .getPathMatcher("glob:*.java");
```

This is **illustrative code**, where `root` must be supplied by the application; the comment does not create a `root`. Creating the matcher on the **same filesystem** as the `Path`s to be checked avoids misconceptions about separators, name comparison, and roots.

A `Path` inside a ZIP filesystem does not necessarily follow the exact same interpretation as `Path.of(...)` on the default filesystem. Do not obtain a matcher for filesystem A and assume it has completely identical semantics for path objects coming from filesystem B.

### 2.3. Errors When Creating a Matcher

According to the API documentation:

- Missing the `syntax:pattern` format may throw `IllegalArgumentException`.
- An invalid `glob` or `regex` pattern may throw `PatternSyntaxException`.
- A syntax name not supported by the provider may throw `UnsupportedOperationException`.
- Regex or glob patterns are parsed **when creating the matcher**, so create it once and reuse it instead of recreating it for every file.

```java
PathMatcher good = fs.getPathMatcher("glob:*.java");

// Invalid regex syntax: * at the start with no preceding expression.
// fs.getPathMatcher("regex:*.java"); // PatternSyntaxException
```

This snippet is illustrative, assuming `fs` is already declared. Do not treat `*.java` as a pattern where you can simply "swap the `glob:` prefix for `regex:`" and keep the same meaning.

## 3. How `glob` and `regex` Differ in Grammar

### 3.1. Quick Comparison Table

| Intent | `glob` Pattern | `regex` Pattern |
| --- | --- | --- |
| Filename ending with `.java` | `*.java` | `.*\.java` |
| Name starting with `Main` and having **one** character before `.java` | `Main?.java` | `Main.\.java` |
| Name starting with `Main`, followed by one or more digits | No direct `\d+` equivalent in glob | `Main\d+\.java` |
| Match `.java` **or** `.class` | `*.{java,class}` | `.*\.(java\|class)` |
| Match `Main1.java` or `Main2.java` | `Main[12].java` | `Main[12]\.java` |
| Match a single character not in `a` to `c` | `[!a-c]` | `[^a-c]` |
| Match across multi-level paths | Use `**` to cross directory boundaries | Use a regex matching path representation, e.g., `.*\.java` |

**In the regex column**, expressions are written in **raw regex** form so the symbols are clear. When placing them in a Java string literal, escape backslashes again (e.g., `"regex:Main\\d+\\.java"`).

### 3.2. Three Fundamental Confusions

**First: `*` has two different meanings.**

- In `glob`, `*` matches **0 or more characters within a single name component**, without crossing directory separators.
- In `regex`, `*` is a **quantifier** applying to the immediately preceding expression: repeat 0 or more times. Therefore, `regex:*.java` is syntactically invalid.

**Second: `?` has two different meanings.**

- In `glob`, `?` matches **exactly one character** in a name component.
- In `regex`, `?` usually means **0 or 1 occurrence** of the preceding expression. To match any single character in regex, use `.`.

**Third: the dot `.` has two different meanings.**

- In `glob`, `.` is normally a **literal** dot character.
- In `regex`, `.` matches an arbitrary character per regex rules; for a literal dot, write `\.` in regex (and `\\.` in a Java string).

Confusing any of these three causes filters to **select the wrong files, miss files, or fail to construct the matcher**.

## 4. `glob` Rules in Java: `*`, `**`, `?`, `[]`, `{}`

`FileSystem.getPathMatcher` defines a relatively small, path-oriented glob language. It is **not** the glob syntax of every shell or every library. Extensions from Bash, PowerShell, Node.js, and other tools are not standard Java glob rules.

### 4.1. `*` — Any Number of Characters Within **One Name**

```java
PathMatcher matcher = fs.getPathMatcher("glob:*.java");

matcher.matches(Path.of("Demo.java"));          // true
matcher.matches(Path.of("ExampleTest.java"));   // true
matcher.matches(Path.of("notes.txt"));          // false
```

This is illustrative code with `fs` already available. `*` can match the empty string within a name, but **does not cross directory boundaries**.

Therefore, if we match against **a full relative path**:

```java
Path relative = Path.of("src", "Demo.java");

matcher.matches(relative);           // false per example behavior
matcher.matches(relative.getFileName()); // true
```

This is the exact reason a filter appears to "find no `.java` files in the tree" even though `*.java` is right: **the input passed to the matcher is a multi-component path**, not just the filename.

### 4.2. `**` — Allowing Directory Boundaries to Be Crossed

`**` matches 0 or more characters **and may cross directory components**. For example, with relative paths:

```java
PathMatcher deep = fs.getPathMatcher("glob:**.java");

deep.matches(Path.of("Demo.java"));                 // true
deep.matches(Path.of("src", "Demo.java"));          // true
deep.matches(Path.of("src", "app", "Util.java"));    // true
```

**Do not arbitrarily replace `**.java` with `**/*.java` assuming the two patterns are always identical.** An expression containing an explicit `/` separator may not match files located directly at the root as you expect. To select all filenames ending in `.java` regardless of depth, the two clearest strategies are:

1. Walk the tree and test **`path.getFileName()`** against `glob:*.java`.
2. Walk the tree, convert to a relative path, and use a `glob:**.java` pattern suited to the provider.

The first approach is usually more portable and easier to explain when filtering solely by **filename extension**.

### 4.3. `?` — Exactly One Character

```java
PathMatcher one = fs.getPathMatcher("glob:Main?.java");

one.matches(Path.of("Main1.java"));  // true
one.matches(Path.of("MainA.java"));  // true
one.matches(Path.of("Main12.java")); // false
```

`?` does not mean a digit. It can match a letter, digit, or any other character accepted by the provider in a name component. If you need "one or more digits", use regex `\d+` or another sufficiently expressive rule.

### 4.4. `[]` — A Single Character in a Set or Range

```text
glob:Main[12].java    → Main1.java or Main2.java
glob:Part[0-9].txt    → a single digit at that position
glob:[abc]*.java      → name starting with a, b, or c
glob:[!a-c]*.java     → first character not in a, b, c
```

In **glob**, the negation symbol inside a bracket expression is `!` after `[`; in **regex**, it is typically `^`. A bracket expression selects only **one character**, not an arbitrary-length string.

### 4.5. `{}` — Alternatives Across Multiple Subpatterns

```java
PathMatcher codeFiles = fs.getPathMatcher(
        "glob:*.{java,class}");
```

This pattern selects names ending with `.java` **or** `.class`. Commas separate branches inside braces.

**Do not nest brace groups arbitrarily:** the Java glob specification states that **groups cannot be nested**. If complex conditional structures are needed, regex or combining multiple matchers may fit better.

### 4.6. Leading Dots: `*.java` Can Match `.Hidden.java`

Unlike some shells where glob `*` ignores names starting with a dot by default, **Java's glob treats a leading dot as an ordinary character**.

```java
PathMatcher javaFiles = fs.getPathMatcher("glob:*.java");

System.out.println(
        javaFiles.matches(Path.of(".Hidden.java"))); // true
```

**Do not use glob as a way to detect "hidden files".** The hidden attribute depends on the filesystem. If you need to filter hidden files, use `Files.isHidden(path)` and handle `IOException`, permissions, and OS rules. A name like `.Hidden.java` is not necessarily marked hidden by Windows just for having a leading dot.

## 5. Regular Expressions `regex`: When Is Greater Expressiveness Needed?

`regex` uses the grammar of `java.util.regex.Pattern`, suited for conditions involving digits, groups, repetition counts, prefixes/suffixes, or complex structures.

### 5.1. One or More Digits

```java
PathMatcher numberedJava = fs.getPathMatcher(
        "regex:Main\\d+\\.java");
```

When testing **filename only**:

| Name | `glob:Main?.java` | `regex:Main\d+\.java` |
| --- | --- | --- |
| `Main1.java` | true | true |
| `Main12.java` | false | true |
| `MainA.java` | true | false |
| `Main.java` | false | false |
| `Main123.java` | false | true |

Explanation of regex `Main\d+\.java`:

- `Main`: four fixed characters.
- `\d`: a digit character per Java regex semantics.
- `+`: repeat **one or more** times.
- `\.`: a literal dot.
- `java`: fixed extension.

In Java source, write **`\\d` and `\\.`** so the string passes the proper escapes down to the regex engine. Writing `"regex:Main\d+\.java"` in Java source **is invalid** because `\d`/`\.` are not valid Java string literal escapes.

### 5.2. Regex with Groups, Alternation, Anchors, and Quantifiers

Raw regex examples:

```text
Main[0-9]+\.java        Main name with 1+ ASCII digits
(Test|Spec).+\.java     Name starting with Test or Spec, with a following part
[a-zA-Z_]\w*\.java     Example rule for identifier-style names
.*\.java               Any path string representation ending in .java
```

These are **raw regex expressions**, not complete string literals. When calling `getPathMatcher("regex:...")`, escape backslashes per Java string syntax.

To apply regex only to a filename, use `p.getFileName()`. To apply regex to a **multi-level relative path**, use `root.relativize(p)` and write a pattern that accounts for the provider's names and separators.

**Do not force regex to understand "paths" uniformly across all OSes automatically.** Regex `.*` can match directory separators, while Windows paths typically use `\` and Unix paths use `/`. If your pattern contains separator characters itself, build and test per provider or choose a solution based on `Path` components instead of ad-hoc path strings.

### 5.3. `PathMatcher.matches` Is Not `Matcher.find`

`PathMatcher.matches(Path)` asks **whether the path matches the pattern**. For the default provider's regex syntax, matching is performed against **the entire representation of the `Path`**, not as a "substring search" like `java.util.regex.Matcher.find()`.

Example:

```java
PathMatcher onlyMain =
        fs.getPathMatcher("regex:Main");

onlyMain.matches(Path.of("Main"));      // true
onlyMain.matches(Path.of("Main1.java"));// false
```

To use a broader expression:

```java
PathMatcher hasMain =
        fs.getPathMatcher("regex:.*Main.*");
```

Do not confuse regex `.*Main.*` (matches the entire string containing `Main`) with `Matcher.find()` (finds a matching region), even though both can yield the same boolean in some cases.

### 5.4. When Glob Is a Better Choice Than Regex

If you are only filtering file extensions, selecting a single name, or matching a few extensions, `glob` is usually:

- Shorter and easier to read.
- Less prone to excessive regex escaping.
- Aligned with filename/path thinking.
- Able to preserve clear **single-name-component** boundaries via `*` and `?`.

When you need "one or more digits", complex groups, or repetition counts, regex has the advantage. **Choose the syntax that expresses the condition accurately**, not whichever syntax feels "more powerful".

## 6. What to Match Against: Filename, Relative Path, or Absolute Path?

### 6.1. `path.getFileName()` — Only the Final Entry Name

Suppose:

```text
root = /workspace/project
p    = /workspace/project/src/app/Util.java
```

We have:

```java
Path name = p.getFileName();      // Util.java
```

If the requirement is "find every file with a `.java` extension in any directory", a filename pattern usually fits:

```java
if (javaMatcher.matches(p.getFileName())) {
    // This is a file whose name matches the pattern.
}
```

The advantage is that the pattern does not need to know how many levels deep the file sits and does not depend on separators across parent directories.

**Note:** `getFileName()` can return `null` for certain root paths, so if traversing a tree that includes the root, filter for files or check for `null` before calling `matches`. When traversing only regular files, a final name component normally exists.

### 6.2. `root.relativize(p)` — Path Relative to the Task Root

```java
Path relative = root.relativize(p);
// src/app/Util.java (shown in Unix style)
```

When the requirement is "only select files under `src` or `test` directories", using **relative paths** gives the pattern directory-tree context.

```java
PathMatcher recursiveJava =
        root.getFileSystem().getPathMatcher("glob:**.java");

if (recursiveJava.matches(root.relativize(p))) {
    // The file matches including its relative path portion.
}
```

Use `root.relativize` on `Path`s that genuinely sit under `root` on the same filesystem; do not apply it blindly to paths from another provider.

### 6.3. Full Absolute Path — Usually Unnecessary for Extension Filters

If `p` is an absolute path such as `C:\Users\...\Util.java` or `/home/.../Util.java`, a `glob:*.java` pattern **does not match** because the path has multiple components; separators and roots make the path completely different.

Do not use **absolute paths** when the requirement only concerns filenames or paths relative to a root. Doing so also ties tests to drive letters, user directories, or wherever the process happens to run.

### 6.4. Do Not Convert `Path` to String and Join with `/` Just for the Matcher

`PathMatcher` takes a **`Path`**, not a `String`. In application code, keep:

```java
Path relative = root.relativize(file);
boolean selected = matcher.matches(relative);
```

If portable logging or test output is needed, you can normalize separators in the **display string** after checking. Do not make `Path.toString().replace("\\", "/")` the foundation of logic across all providers and then treat that string as a real filesystem path; that is not guaranteed to be valid for every filesystem and filename.

## 7. Combining with `Files.walk`: Deep Traversal and Matcher Filtering

`Files.walk(root)` returns a `Stream<Path>` traversing items in the tree under `root`. That is the **path-listing** operation, while the matcher performs **filtering on the traversed paths**.

### 7.1. Minimal Pattern for Java Files at Any Depth

```java
Path root = Path.of("project");
PathMatcher matcher = root.getFileSystem()
        .getPathMatcher("glob:*.java");

try (Stream<Path> paths = Files.walk(root)) {
    paths.filter(p ->
            Files.isRegularFile(p, LinkOption.NOFOLLOW_LINKS))
         .filter(p -> matcher.matches(p.getFileName()))
         .forEach(System.out::println);
}
```

This is **illustrative code inside a method** handling `IOException`, requiring imports for `java.nio.file` and `java.util.stream.Stream`. `Path.of` has been supported since Java 11; the whole lesson runs on Java 17+.

Explanation:

1. `Files.walk(root)` traverses entries in the tree. By default it does not follow symbolic links at the traversal level.
2. `Files.isRegularFile(p, LinkOption.NOFOLLOW_LINKS)` selects only **regular files** and does not follow symbolic links when inspecting entry attributes.
3. `matcher.matches(p.getFileName())` tests the **filename**, not the absolute path.
4. `forEach` performs logic only on the filtered paths.
5. `try-with-resources` closes `Stream<Path>` immediately after use to release open directory resources.

**Especially important:** `Files.walk` is a *lazy* stream and may hold open directory handles. Do not omit `close()` when traversing directories.

### 7.2. `Files.walk` Does Not Guarantee Ordering

The order of directories/files returned by the stream **is not guaranteed to be alphabetical or consistent across runs or providers**. Therefore:

```java
try (Stream<Path> paths = Files.walk(root)) {
    paths.filter(p ->
            Files.isRegularFile(p, LinkOption.NOFOLLOW_LINKS))
         .sorted()
         .forEach(System.out::println);
}
```

`sorted()` sorts using `Path.compareTo`, which still depends on the provider and path representation. If a **well-defined display order** is needed for cross-OS tests, convert each relative path to a consistent display key and sort by that key. The program in Section 10 applies this technique.

### 7.3. Why Not Filter Files Simply with `p.toString().endsWith(".java")`?

An `endsWith` check is enough for small, well-controlled needs, but `PathMatcher` helps:

- Express a single rule for multiple extensions or name groups.
- Separate patterns from traversal logic.
- Use `glob:Main?.java` or `regex:Main\\d+\\.java` when filename structure rules apply.
- Clarify the difference between **a filename** and **an entire path**.
- Cleanly turn valid configuration patterns into a pre-parsed/validated matcher.

This does not mean every application needs regex. If only checking an exact extension with a defined case policy, simple name logic can be completely reasonable.

### 7.4. I/O Errors During Traversal

`Files.walk(root)` can throw `IOException` immediately when starting traversal; errors arising **later while the stream is being consumed** can surface as `UncheckedIOException`. Do not catch errors only around stream creation and assume no errors can occur inside the pipeline.

If an application needs very granular policies for unreadable files or directories, `Files.walkFileTree` with `visitFileFailed`, `preVisitDirectory`, and `postVisitDirectory` callbacks is usually clearer.

## 8. Traversing Trees with `Files.walkFileTree` and `SimpleFileVisitor`

When you need depth control, branch skipping, per-directory error handling, or traversal over huge numbers of files, `Files.walkFileTree` is the right tool.

```java
PathMatcher matcher = root.getFileSystem()
        .getPathMatcher("glob:*.java");

Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
    @Override
    public FileVisitResult visitFile(
            Path file, BasicFileAttributes attrs)
            throws IOException {

        if (attrs.isRegularFile()
                && matcher.matches(file.getFileName())) {
            System.out.println(file);
        }

        return FileVisitResult.CONTINUE;
    }

    @Override
    public FileVisitResult visitFileFailed(
            Path file, IOException error)
            throws IOException {
        throw error; // Or report error and continue per custom policy.
    }
});
```

This is **illustrative code**, with `root` and imports for `java.nio.file`, `java.nio.file.attribute.BasicFileAttributes`, and `java.io.IOException` declared in context.

What it does:

- `visitFile` receives both `Path` and `BasicFileAttributes`, allowing regular-file filtering via already-read attributes.
- `FileVisitResult.CONTINUE` tells the walker to continue traversing.
- `SKIP_SUBTREE` in `preVisitDirectory` is used to skip a subdirectory (such as generated output or cache directories).
- `visitFileFailed` handles file access errors instead of ignoring them silently.

**Do not overestimate the matcher's role:** it decides **which entries match**; it does not stop the visitor from entering non-matching directories. To improve performance by skipping subtrees, put that logic in the traversal callback.

### 8.1. Configuring Maximum Depth

`Files.walk(root, maxDepth)` and the `Files.walkFileTree` overload with a depth parameter limit traversal scope.

Example:

```java
try (Stream<Path> paths = Files.walk(root, 2)) {
    // Traverse at most two levels down from root.
}
```

Depth limits differ from `*`/`**` patterns: **traversal depth** determines whether Java visits a directory; **glob/regex** determines whether a visited entry is selected.

A `glob:**.java` pattern does not cause `Files.walk(root, 0)` to access every directory.

## 9. `Files.newDirectoryStream` When Only One Directory Is Needed

Not every task needs recursion. If you only need to read **direct entries** in directory `dir`:

```java
try (DirectoryStream<Path> entries =
        Files.newDirectoryStream(dir, "*.java")) {

    for (Path file : entries) {
        System.out.println(file);
    }
}
```

This is an illustrative snippet inside a method handling `IOException`, requiring imports for `java.nio.file.DirectoryStream` and `Files`.

This approach uses `DirectoryStream`'s glob filter, yet **does not automatically traverse subdirectories**. If `dir` contains `src/app/Util.java` in a nested branch, a call opening only `dir` will not find it.

**Similarities/differences with `PathMatcher`:**

- Same glob syntax family per API contract.
- `newDirectoryStream(dir, glob)` combines single-directory listing with name filtering of direct entries.
- `PathMatcher` takes a `Path` and only returns a boolean; pair it with whichever traversal you choose.
- `DirectoryStream` is also a resource that must be closed.
- When an error occurs during iteration, the iterator may throw `DirectoryIteratorException` wrapping the I/O cause; ensure an appropriate error policy.

Choose `DirectoryStream` for direct listings, `Files.walk` for short deep-traversal pipelines, and `walkFileTree` when fine-grained depth/branch/error control is needed.

## 10. Complete Java 17+ Program: Verifying `glob` and `regex` During Tree Traversal

The program creates a **dedicated temporary directory**, generates sample files, and uses `Files.walk` to collect the file list. It matches that same list using two syntaxes and two input forms:

- `glob:*.java` applied to **`getFileName()`**.
- `regex:Main\\d+\\.java` applied to **`getFileName()`**.
- `glob:Main?.java` applied to **`getFileName()`**.
- `glob:*.java` applied to a **multi-component relative path**.
- `glob:**.java` and `regex:.*\\.java` applied to a relative path.
- A dot-prefixed name and a **nonexistent** name, proving the matcher does not depend on shell behavior or I/O.

The program sorts paths **before printing**, normalizes separators only for **display**, and uses `walkFileTree` to clean up only the temporary directory it created.

Create the file **`PathMatcherGlobRegexDemo.java`**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.*;
import java.util.stream.*;

public final class PathMatcherGlobRegexDemo {

    static String display(Path path) {
        return path.toString().replace('\\', '/');
    }

    static List<Path> collectFiles(Path root) throws IOException {
        try (Stream<Path> walk = Files.walk(root)) {
            return walk.filter(p ->
                        Files.isRegularFile(p, LinkOption.NOFOLLOW_LINKS))
                    .sorted(Comparator.comparing(
                            p -> display(root.relativize(p))))
                    .toList();
        }
    }

    static String select(
            Path root,
            List<Path> files,
            PathMatcher matcher,
            boolean nameOnly) {

        return files.stream()
                .filter(p -> matcher.matches(
                        nameOnly
                                ? p.getFileName()
                                : root.relativize(p)))
                .map(p -> display(root.relativize(p)))
                .collect(Collectors.joining(", "));
    }

    static void check(boolean value, String detail) {
        if (!value) throw new AssertionError(detail);
    }

    static void deleteTree(Path root) throws IOException {
        Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
            @Override
            public FileVisitResult visitFile(
                    Path file, BasicFileAttributes attrs)
                    throws IOException {
                Files.delete(file);
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult postVisitDirectory(
                    Path dir, IOException error)
                    throws IOException {
                if (error != null) throw error;
                Files.delete(dir);
                return FileVisitResult.CONTINUE;
            }
        });
    }

    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("matcher-demo-");

        try {
            Path src = Files.createDirectories(
                    root.resolve("src"));

            Path app = Files.createDirectories(
                    src.resolve("app"));

            for (String name : List.of(
                    "Main1.java",
                    "Main12.java",
                    "MainA.java",
                    ".Hidden.java")) {

                Files.writeString(
                        src.resolve(name),
                        "class Demo {}",
                        StandardCharsets.UTF_8);
            }

            Files.writeString(
                    app.resolve("Util.java"),
                    "class Util {}",
                    StandardCharsets.UTF_8);

            Files.writeString(
                    root.resolve("README.md"),
                    "Read me",
                    StandardCharsets.UTF_8);

            List<Path> paths = collectFiles(root);
            FileSystem fs = root.getFileSystem();

            PathMatcher glob = fs.getPathMatcher("glob:*.java");
            PathMatcher regex = fs.getPathMatcher(
                    "regex:Main\\d+\\.java");
            PathMatcher oneCharacter = fs.getPathMatcher(
                    "glob:Main?.java");
            PathMatcher doubleStar = fs.getPathMatcher(
                    "glob:**.java");
            PathMatcher regexRelative = fs.getPathMatcher(
                    "regex:.*\\.java");

            Path example = src.resolve("Main1.java");
            Path nested = root.relativize(
                    app.resolve("Util.java"));

            String g = select(root, paths, glob, true);
            String r = select(root, paths, regex, true);
            String q = select(
                    root, paths, oneCharacter, true);

            System.out.println(
                    "files=" + paths.stream()
                            .map(p -> display(root.relativize(p)))
                            .collect(Collectors.joining(", ")));

            System.out.println("glob.names=" + g);
            System.out.println("regex.numeric=" + r);
            System.out.println("glob.oneChar=" + q);

            System.out.println("glob.relative="
                    + glob.matches(root.relativize(example)));

            System.out.println("glob.fileName="
                    + glob.matches(example.getFileName()));

            System.out.println("glob.doubleStar="
                    + doubleStar.matches(nested));

            System.out.println("regex.relative="
                    + regexRelative.matches(nested));

            System.out.println("glob.dotFile="
                    + glob.matches(Path.of(".Hidden.java")));

            System.out.println("regex.fullMatch="
                    + fs.getPathMatcher("regex:Main")
                            .matches(Path.of("Main1.java")));

            System.out.println("missingStillMatches="
                    + glob.matches(Path.of("Ghost.java")));

            check(g.equals(
                    "src/.Hidden.java, src/Main1.java, "
                    + "src/Main12.java, src/MainA.java, "
                    + "src/app/Util.java"), "glob");

            check(r.equals(
                    "src/Main1.java, src/Main12.java"), "regex");

            check(q.equals(
                    "src/Main1.java, src/MainA.java"),
                    "single-char");

            check(!glob.matches(root.relativize(example))
                    && glob.matches(example.getFileName()),
                    "file-name selection");

            check(doubleStar.matches(nested)
                    && regexRelative.matches(nested),
                    "path selection");

            System.out.println("checks=PASS");
        } finally {
            deleteTree(root);
        }
    }
}
```

Run command on **JDK 17+**:

```bash
javac -encoding UTF-8 PathMatcherGlobRegexDemo.java
java PathMatcherGlobRegexDemo
```

**Exact stdout from the test run on the default filesystem:**

```text
files=README.md, src/.Hidden.java, src/Main1.java, src/Main12.java, src/MainA.java, src/app/Util.java
glob.names=src/.Hidden.java, src/Main1.java, src/Main12.java, src/MainA.java, src/app/Util.java
regex.numeric=src/Main1.java, src/Main12.java
glob.oneChar=src/Main1.java, src/MainA.java
glob.relative=false
glob.fileName=true
glob.doubleStar=true
regex.relative=true
glob.dotFile=true
regex.fullMatch=false
missingStillMatches=true
checks=PASS
```

### 10.1. Explaining the Output by Group

**File list group:**

- `files=...` is sorted by a display key using relative paths with `\` replaced by `/`. Never rely on traversal order, which is not guaranteed.
- `glob.names=...` selects all `.java` files across different directories because the matcher runs on **`getFileName()`**.
- `regex.numeric=...` selects only `Main1.java` and `Main12.java`; `MainA.java` is excluded because there are no digits after `Main`.
- `glob.oneChar=...` selects `Main1.java` and `MainA.java`; `Main12.java` is excluded because there are two characters after `Main`.

**Path scope group:**

- `glob.relative=false` yet `glob.fileName=true`: the very same file can match or not match depending on whether you pass **the relative path** or only **the final name** to the matcher.
- `glob.doubleStar=true`: `**` crosses the boundaries between `src`, `app`, and `Util.java`.
- `regex.relative=true`: regex `.*\.java` covers the entire multi-level relative path.
- `glob.dotFile=true`: Java glob does not automatically exclude dot-prefixed names.
- `regex.fullMatch=false`: `regex:Main` does not match the full name `Main1.java`.
- `missingStillMatches=true`: `PathMatcher` matches patterns against a **`Path` expression**, without calling `Files.exists` before returning a boolean.
- `checks=PASS`: all key assertions passed. If any failed, the code would throw `AssertionError`.

### 10.2. Why Not Print Absolute Temp Paths?

`Files.createTempDirectory` generates different paths on different machines. The program prints only `root.relativize(path)` and boolean values, so stdout does not depend on a specific random directory name.

**Portability limitation:** Java's API does not mandate that all providers share the same case-sensitivity policy or interpret all roots/separators identically. The program avoids case-sensitive matches that might vary; when deploying on specialized providers, real integration tests are still needed.

### 10.3. Safe Practice Example

The program creates and deletes only the fresh temporary tree it owns. **Do not apply `deleteTree` directly to a project directory or a user-supplied directory**: a recursive delete method is destructive; here it serves solely to clean up the demo.

## 11. Pattern Syntax, Filesystems, and Platform Differences

### 11.1. Case Sensitivity Is Not Universally Guaranteed by Java

A common question: does `glob:*.JAVA` match `Main.java`?

**There is no universal `true`/`false` answer across all filesystems and providers.** The `getPathMatcher` documentation states that matching details, including **whether matching is case-sensitive**, are *implementation-dependent*.

Therefore:

- Do not write unit tests forcing `*.java` to match `Main.JAVA` across every OS.
- If business rules require an **OS-independent** case-insensitive policy, explicitly define the rule on the **filename**, such as comparing against a name normalized via `Locale.ROOT` for a fixed character set/extension; with regex, build a `Pattern` with explicit flags and apply it to filenames per your contract.
- Do not blindly `toLowerCase()` an entire path and then use it to access the filesystem; case-folding can break filenames on case-sensitive filesystems.

### 11.2. Separators and Roots

A glob pattern containing `/` in a path **is not guaranteed to be interpreted identically as a Windows path** in every situation. The documentation specifies that certain details of matching separators and roots are implementation-dependent.

Path format examples:

```text
UNIX:    src/app/Util.java
Windows: src\app\Util.java
```

To select files by their **final name**, use `getFileName()` with glob/regex on the name to reduce separator dependence. To match by **tree structure**, construct the matcher on the appropriate filesystem, use `root.relativize(p)`, and test on the supported OSes/providers.

### 11.3. Java `glob` Is Not Shell Glob

Do not assume:

- Bash extensions like extglob or globstar configured by the shell and expanded before invoking a program.
- PowerShell or third-party glob libraries supporting the exact same syntax/escaping as Java.
- Dot-prefixed files being excluded by Java's `glob:*` as in some shells.
- Every `[a-z]`/`[!...]` expression following identical Unicode/case policies across all providers.

`FileSystem.getPathMatcher` has **Java's own glob specification**, which you should read accurately instead of copying shell patterns and assuming they match.

### 11.4. Regex in `PathMatcher` Is Still a Pattern on `Path`

The `regex` syntax originates from `java.util.regex.Pattern`, yet the target being tested is still a `Path` and its provider's representation. When operating on a filename `getFileName()`, the regex applies to **that name**. When operating on a multi-level path, the regex must match **the full string representation** of the path according to the provider.

If code needs logic independent of `Path` (such as matching lines inside a file), use `Pattern`/`Matcher` directly on `String`; do not turn `PathMatcher` into a general-purpose text regex tool.

## 12. Symbolic Links, Access Errors, and Traversal Performance

### 12.1. `Files.walk` Does Not Follow Symbolic Links by Default

When calling `Files.walk(root)` without `FileVisitOption.FOLLOW_LINKS`, traversal **by default does not follow symbolic links** to open target directories.

In the example, the filter step also uses:

```java
Files.isRegularFile(p, LinkOption.NOFOLLOW_LINKS)
```

to avoid checking *regular file* attributes by following links during filtering. This makes the demo's decisions explicit.

**Do not enable `FOLLOW_LINKS` just to "avoid missing files"** without examining the intent: a symlink can point outside the root or create a cycle. When following links, traversal must handle loops, errors, root-containment policies, and ownership.

### 12.2. Patterns Only Filter; They Do Not Prune Traversal Automatically

Suppose the pattern is `glob:*.java`. If there are 100,000 unrelated files and directories, `Files.walk(root)` still has to traverse items until the pipeline processes them or stops. A matcher does not turn `walk` into "only read matching names" at the filesystem level.

When you want to skip entire branches like `build` or `node_modules`, a visitor can return `SKIP_SUBTREE` in `preVisitDirectory`. Choose conditions carefully and account for identically named directories at different locations.

### 12.3. Errors While the Stream Is Running

If a directory is deleted or loses permissions during traversal, `Files.walk` can fail while consuming the stream. Depending on when it occurs, the I/O error is surfaced as `IOException` or `UncheckedIOException`.

If you need to:

- Continue when a directory cannot be read.
- Log errors with the failing file.
- Stop at a specific depth.
- Avoid entering a named branch.
- Control symbolic link following.

…prefer `Files.walkFileTree` with appropriate callbacks. Do not wrap the entire traversal in `catch(Exception ignore)` and return results as if the file list were complete.

### 12.4. Pattern Performance

- **Create the matcher once** per scan; do not call `getPathMatcher` for every file.
- For simple extension checks, `glob:*.java` on the final name is usually readable and fast enough.
- Complex regexes can incur significant CPU cost, especially patterns with catastrophic backtracking. If patterns come from user input, constrain length, complexity, and execution time per your trust model.
- For huge trees, do not necessarily collect an entire `List<Path>` as in the demo; process the stream or use a visitor to reduce memory usage.
- Sorting all files for deterministic output adds memory and CPU overhead. Only do it when ordering is needed.
- Enforce root, depth, file-count, and permission limits when processing untrusted data.

## 13. Security: `PathMatcher` Is Not an Access Control Check

A `glob:*.java` pattern returns `true` for a syntactically matching `Path`, yet **does not check whether the file lies inside an allowed directory**, does not verify it exists, and does not verify its contents are safe.

Example:

```java
PathMatcher matcher = FileSystems.getDefault()
        .getPathMatcher("glob:*.java");

boolean syntaxMatch =
        matcher.matches(Path.of("Secret.java"));
```

`syntaxMatch` can be `true` even if that path does not exist. A matcher does not perform authorization.

If an application allows users to download filtered files, separate:

1. **Validation** of inputs and format bounds.
2. **Authorization**: is the caller permitted to access the real path/file?
3. **Traversal containment**: where is the tree rooted, are symlinks followed, is there path-traversal risk?
4. **Pattern matching**: which files *within the allowed set* satisfy the pattern?
5. **I/O**: open/read files with safe permissions and access modes.
6. **Failure handling**: report errors if the scan was incomplete or files changed mid-scan.

Do not construct a matcher from a user-supplied pattern and assume "matching the glob means the file is safe". In multi-user systems, traverse only within authorized roots rather than granting access based on extensions.

### 13.1. Caution If Patterns Come from User Input

`getPathMatcher` can throw on invalid patterns; regexes can slow matching if overly complex. Validate syntax before starting traversal, impose business limits on pattern length/depth/file count, and return clear error messages rather than silently rewriting syntax.

A `regex:.*` pattern can match nearly any path; that does not grant permission to open every file on the filesystem.

## 14. Common Mistakes and How to Fix Them

| Mistake | Why Is It Wrong? | Right Way |
| --- | --- | --- |
| Using `getPathMatcher("*.java")` | Missing `syntax:` prefix | `getPathMatcher("glob:*.java")` |
| Changing `glob:*.java` to `regex:*.java` | Regex `*` is a quantifier, not a standalone wildcard | `regex:.*\\.java` as a Java string |
| Thinking `glob:*` crosses directories | `*` matches within one name component only | Use `**` or match `getFileName()` |
| Thinking `glob:Main?.java` requires a digit | `?` matches any single character | Use regex `Main\\d+\\.java` |
| Passing an absolute path to `glob:*.java` | Root and separators prevent matching a single name | Pass `p.getFileName()` |
| Applying glob to path strings with manually replaced separators | Discards provider `Path` semantics | Use `PathMatcher.matches(Path)` |
| Thinking `matches` searches for a substring | Matcher matches the pattern against the `Path` representation | Write a pattern covering the entire path/name to match |
| Confusing `[!a-z]` with regex negation | Glob uses `!`, regex uses `^` | Use the matching syntax |
| Thinking `*.java` excludes dot-prefixed files | Java glob treats a leading dot as ordinary | Filter with `Files.isHidden` if required |
| Thinking all filesystems are case-insensitive | Case policy is implementation-dependent | Test per provider; enforce explicit case rules |
| Thinking `PathMatcher` reads the tree | It only returns a boolean for one `Path` | Pair with `Files.walk`/`walkFileTree` |
| Forgetting to close the `Files.walk` stream | Can leak directory traversal resources | Use `try-with-resources` |
| Thinking a glob filter shrinks filesystem traversal scope | Patterns only filter already-visited entries | Limit root/depth and skip subtrees in a visitor |
| Using `Files.walk` while ignoring I/O errors | Results may be incomplete | Handle `IOException`/`UncheckedIOException` |
| Enabling `FOLLOW_LINKS` unchecked | Can escape root or hit cycles | Define a symlink policy |
| Confusing extension match with permission to open a file | Patterns do not check authorization | Enforce permissions and safe file opening separately |
| Hardcoding absolute temp paths in stdout tests | OS-dependent and random names | Use `root.relativize(p)` and sort |
| Using default provider matcher for ZIP paths assuming identical rules | Providers may differ in rules | Obtain matcher from `path.getFileSystem()` |

## 15. Pre-Use Checklist for `PathMatcher`

- [ ] Clearly choose **`glob`** or **`regex`** based on actual conditions.
- [ ] Pattern format follows provider's `syntax:pattern` structure.
- [ ] Do not confuse `*`/`?` between glob and regex.
- [ ] Consider `**` when matching across multiple directory components.
- [ ] Decide clearly whether to match **filename** or **relative path**.
- [ ] Use `path.getFileName()` when filtering only filenames/extensions.
- [ ] When filtering by tree path, use `root.relativize(path)` on the same filesystem.
- [ ] Determine case-sensitivity policy per OS/provider.
- [ ] Understand handling of dot-prefixed files, hidden attributes, and symbolic links.
- [ ] Choose `Files.walk`/`walkFileTree`/`DirectoryStream` matching the scope.
- [ ] If using `Files.walk`, close the stream.
- [ ] For large trees, bound depth, quotas, or skip unneeded subtrees.
- [ ] Handle invalid patterns and traversal I/O errors.
- [ ] Test single/multi-digit names, extensions, nested paths, leading dots, and nonexistent files.
- [ ] Do not use pattern matching in place of authorization, containment, or data validation.
- [ ] Avoid OS-specific absolute path strings in portable tests.

## 16. Review Questions

**Question 1.** Does `PathMatcher` list files in a directory by itself?  
**Answer:** No. It only evaluates `matches(Path)`; pair it with `Files.walk` or an appropriate traversal API.

**Question 2.** How does `glob:*.java` differ from `regex:*.java`?  
**Answer:** `glob:*.java` is valid and matches names ending with `.java`. `regex:*.java` is invalid regex because `*` has no preceding expression.

**Question 3.** To match `Main1.java` and `Main12.java` without matching `MainA.java`, what should you use?  
**Answer:** Regex `Main\d+\.java`, written as `"regex:Main\\d+\\.java"` in a Java string, matched against `path.getFileName()`.

**Question 4.** Does `glob:Main?.java` match `Main12.java`?  
**Answer:** No, `?` corresponds to a single character; `Main12.java` has two characters (`1`, `2`) between `Main` and `.java`.

**Question 5.** Why doesn't `glob:*.java` match a relative path `src/app/Util.java` directly?  
**Answer:** Because `*` does not cross directory separators. Match against `getFileName()` or use an appropriate `**` pattern.

**Question 6.** How does `glob:**.java` differ from `glob:*.java`?  
**Answer:** `**` can match across multiple directories, whereas `*` matches within a single name component.

**Question 7.** Should you assume `glob:*.java` ignores `.Hidden.java` like a shell?  
**Answer:** No. Java glob treats a leading dot as a normal character; use separate rules for hidden status.

**Question 8.** To match a literal dot in regex, do you write `.` or `\.`?  
**Answer:** Write `\.` at the regex level; in a Java string literal, write `"\\."`.

**Question 9.** If `matches(Path)` returns `true`, does that prove the file exists or is accessible?  
**Answer:** No. A matcher checks the pattern only; it performs no I/O or authorization.

**Question 10.** Does `Files.walk` guarantee ascending filename order?  
**Answer:** No. If order matters, sort according to a chosen rule before outputting results.

**Question 11.** When should you use `Files.walkFileTree` instead of `Files.walk`?  
**Answer:** When you need to skip subtrees, manage per-entry access errors, or control depth and symlink policies explicitly.

**Question 12.** If `regex:Main` returns `false` for `Main1.java`, is that a bug?  
**Answer:** No. `PathMatcher.matches` checks whether the entire path representation matches, not substring search like `Matcher.find()`.

## 17. Conclusion and Current Oracle Documentation

**Remember the four layers of responsibility:**

1. **`FileSystem`** determines how paths are interpreted and creates matchers.
2. **`PathMatcher`** tests a `Path` against glob or regex; it does not search for files.
3. **`Files.walk`/`walkFileTree`** traverses real directories, involving I/O, symlinks, and resources.
4. **The application** decides between filenames and relative paths, error handling, access permissions, and portability.

Choose **glob** for simple name patterns and **regex** for conditions requiring regular expression grammar; always distinguish `*`, `**`, `?`, and `.` between the two syntaxes. For extension filters across multiple directories, a maintainable solution is typically:

```java
PathMatcher matcher = root.getFileSystem()
        .getPathMatcher("glob:*.java");

try (Stream<Path> paths = Files.walk(root)) {
    paths.filter(p ->
            Files.isRegularFile(p, LinkOption.NOFOLLOW_LINKS))
         .filter(p -> matcher.matches(p.getFileName()))
         .forEach(System.out::println);
}
```

The concluding snippet is illustrative inside a method with `root` declared and appropriate imports.

### Current Official Documentation

- [Java SE 17 — `FileSystem.getPathMatcher(String)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystem.html#getPathMatcher(java.lang.String)): specification of `glob`, `regex`, `*`, `**`, `?`, `{}`, `[]`, leading dots, and implementation-dependent behavior.
- [Java SE 17 — `PathMatcher`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/PathMatcher.html): `matches(Path)` contract.
- [Java SE 17 — `Files.walk`, `Files.find`, `Files.walkFileTree`, and `Files.newDirectoryStream`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): traversal, stream resources, options, error handling.
- [Java SE 17 — `Path.getFileName`, `relativize`, and `getFileSystem`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): selecting the `Path` part to match.
- [Java SE 17 — `java.util.regex.Pattern`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/regex/Pattern.html): regex syntax and escaping.
- [Dev.java — Listing the Content of a Directory](https://dev.java/learn/api/io/java-io/file-system/listing/): glob examples when listing files.