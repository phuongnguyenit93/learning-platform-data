# Checking Prefixes, Suffixes, and Path Relationships with `Path` in Java

## 1. Objective: Comparing Paths by Components, Not by Strings

When working with files and directories, we often ask:

- Does a path start from a particular base directory?
- Does a path end with a given filename or sequence of **name elements**?
- Do two paths represent the same **path value**?
- Can we compute a relative route from one directory to another file?
- Do two different path names actually point to the same file?

Java NIO.2 provides the `java.nio.file.Path` interface, introduced in **Java 7** and still used in modern Java. Two central methods are:

```java
boolean prefix = path.startsWith(other);
boolean suffix = path.endsWith(other);
```

These expressions are **illustrative snippets inside a method**; `path` and `other` must be declared `Path` variables. `startsWith` and `endsWith` inspect **path structure**, **not** `String` character prefixes/suffixes.

Example:

```java
import java.nio.file.Path;

Path base = Path.of("workspace", "reports");
Path report = Path.of("workspace", "reports", "2026", "summary.txt");

boolean insideByNames = report.startsWith(base);          // true
boolean endsWithFile = report.endsWith("summary.txt");     // true
boolean endsWithExtension = report.endsWith(".txt");       // false
```

`Path.of` appeared in **Java 11**; for Java 7/8, you can use `java.nio.file.Paths.get(...)`. The concepts of `Path`, `startsWith`, `endsWith`, `resolve`, `relativize`, and `normalize` apply from Java 7 through Java 17+.

**General rule:** A path is **a value belonging to a `FileSystem`**, not the file on disk itself. Checking component-based path relationships normally **does not require the file to exist**. When real file identification or access control is needed, additional file system APIs and appropriate protections must be used.

## 2. Name Elements, Roots, and Relative/Absolute Paths

To understand prefixes and suffixes, break a path into **name elements**:

```text
workspace / reports / 2026 / summary.txt
    0          1       2         3
```

This is an **illustrative representation**, not the sole path format across all operating systems. On Windows, `Path.toString()` typically uses `\` as separator; on Unix, usually `/`. `Path` relationships are governed by the **file-system provider**.

Consider these statements:

```java
Path report = Path.of("workspace", "reports", "2026", "summary.txt");

Path name = report.getFileName(); // summary.txt
Path parent = report.getParent(); // workspace/reports/2026 (slash illustrated)
Path first = report.getName(0);  // workspace

boolean absolute = report.isAbsolute(); // false
Path root = report.getRoot();            // null
```

These are illustrative statements inside a method with `import java.nio.file.Path;`.

- `getFileName()` only retrieves the final name element. It **does not verify** that `summary.txt` exists or is a regular file.
- `getParent()` retrieves the path value preceding the final element, **without opening the parent directory**.
- `getRoot()` can be `null` if the `Path` is relative.
- `Path.of("summary.txt").getParent()` can return `null`. Do not call `getParent().resolve(...)` without checking.
- `getNameCount()` reports the number of name elements, not a verified physical depth on the file system.

**Relative and absolute:** A relative path like `workspace/reports/summary.txt` has no root; an absolute path is tied to a root and provider context. On Windows, roots may involve drives or UNC shares; on Unix, usually `/`. `startsWith`/`endsWith` must be understood in the **context of path form and file system**, not just display string comparison.

## 3. `Path.startsWith`: Component-Based Prefix Checking

### 3.1. Basic pattern

```java
Path directory = Path.of("workspace", "reports");
Path file = Path.of("workspace", "reports", "2026", "summary.txt");

System.out.println(file.startsWith(directory)); // true
```

In this example, the first two components of `file` are `workspace` and `reports`, matching all of `directory`. The syntax supports both `Path` and `String` overloads:

```java
boolean a = file.startsWith(Path.of("workspace", "reports"));
boolean b = file.startsWith("workspace"); // String is interpreted as a Path.
```

With `startsWith(String)`, the string is interpreted **as a path value according to the corresponding file system**. It is **not** equivalent to `file.toString().startsWith(text)`.

### 3.2. Why is string prefix matching error-prone?

Suppose there are two similarly named directories:

```java
Path allowed = Path.of("workspace", "reports");
Path lookalike = Path.of("workspace", "reports-old", "draft.txt");

boolean stringCheck =
        lookalike.toString().startsWith(allowed.toString()); // true
boolean pathCheck = lookalike.startsWith(allowed);           // false
```

Both expressions operate on relative paths in a typical default file system:

- `"workspace/reports-old/draft.txt"` **character-wise starts** with `"workspace/reports"`.
- Yet the second name element is `reports-old`, which **does not equal** `reports`. Thus `Path.startsWith` returns `false`.

This is why component-based comparison is necessary when determining which logical branch a location belongs to.

**Security warning:** `Path.startsWith` being structurally true **is not enough** to prove the real file resides inside the allowed directory: `..` components, symbolic links, and race conditions must be addressed separately in section 11.

### 3.3. Other prefix relationships

| Path being checked | Prefix given | Illustrative result |
| --- | --- | --- |
| `workspace/reports/2026/summary.txt` | `workspace` | `true` |
| `workspace/reports/2026/summary.txt` | `workspace/reports` | `true` |
| `workspace/reports/2026/summary.txt` | `workspace/reports/2026` | `true` |
| `workspace/reports/2026/summary.txt` | `workspace/images` | `false` |
| `workspace/reports-old/draft.txt` | `workspace/reports` | `false` |
| `workspace/reports/2026/summary.txt` | The same path itself | `true` |

These examples apply to relative `Path` values sharing the same provider. When the **argument has a root** or belongs to another file system, matching rules depend on the `Path`/provider contract and compatibility; do not arbitrarily mix Windows, Unix, or ZIP file system paths expecting identical results.

## 4. `Path.endsWith`: Component-Based Suffix Checking

### 4.1. A suffix can consist of one or more components

```java
Path report = Path.of("workspace", "reports", "2026", "summary.txt");

boolean endByName = report.endsWith("summary.txt"); // true
boolean endByPath =
        report.endsWith(Path.of("2026", "summary.txt")); // true
```

Unlike asking "what trailing characters does the filename have?", `Path.endsWith` checks whether the end of the path has **matching name elements**.

Example:

```text
workspace / reports / 2026 / summary.txt
                      \________________/
                          Path suffix
```

`Path.of("2026", "summary.txt")` matches because it covers the last two components. `Path.of("reports", "2026", "summary.txt")` also matches the last three components.

### 4.2. `endsWith(".txt")` is not a file extension check

```java
Path report = Path.of("workspace", "reports", "2026", "summary.txt");

System.out.println(report.endsWith("summary.txt")); // true
System.out.println(report.endsWith(".txt"));        // false
```

The `Path` suffix `".txt"` is interpreted as **an entire name element** equal to `.txt`. It does not match the element `summary.txt`.

When you genuinely need to check whether **the filename string** ends with `.txt`, you can use:

```java
Path fileName = report.getFileName();

boolean hasTxtSuffix = fileName != null
        && fileName.toString().endsWith(".txt");
```

This is a **string suffix check on the final name**, not `Path.endsWith`. It does not prove the path leads to a regular file and does not handle all cross-platform extension conventions; for instance, `SUMMARY.TXT` may require a separate case policy per business rules. Java `Path` does not define a mandatory "file extension" across all file systems.

### 4.3. Absolute suffixes: do not assume the root is irrelevant

When the `endsWith` argument has a **root**, comparison must account for root rules and matching components per provider. Do not treat an absolute `Path` as an equivalent suffix to a relative `Path` with the same trailing names.

If you only need a suffix consisting of one or more **names**, pass a relative `Path` such as `Path.of("2026", "summary.txt")`. If you need to compare the **entire** absolute path, consider `equals` after defining its form/normalization. Do not replace `endsWith` with `toString().endsWith(...)` because it can match character sequences that do not align on name-element boundaries.

## 5. `startsWith` and `endsWith` Do Not Automatically Resolve `.` or `..`

A common pitfall is expecting `Path.startsWith` to automatically understand that `..` navigates back to the parent directory. In fact, prefix/suffix operations inspect the **path value as currently represented**; to simplify syntax, you must call `normalize()` intentionally.

```java
Path raw = Path.of(
        "workspace", "reports", "old", "..", "2026", "summary.txt");
Path normalized = raw.normalize();

Path target = Path.of("workspace", "reports", "2026", "summary.txt");

System.out.println(raw.equals(target));           // false
System.out.println(normalized.equals(target));    // true
```

Illustrating the prefix check:

```java
Path desiredPrefix = Path.of("workspace", "reports", "2026");

System.out.println(raw.startsWith(desiredPrefix));        // false
System.out.println(normalized.startsWith(desiredPrefix)); // true
```

The two statements differ because `raw` contains `old` where `desiredPrefix` expects `2026`. After `normalize()`, the `old/..` pair is removed **syntactically**.

**Limitation:** `normalize` does not access the file system to know whether `old` exists or is a symbolic link. In certain symbolic link structures, syntactically collapsing `link/..` can **differ from how the file system resolves the real object**. Hence lexical normalization is useful for name comparison, yet is not absolute proof of physical location or access permissions.

## 6. Roots and Absolute/Relative Forms Determine Path Relationships

### 6.1. Do not mix a relative prefix with an absolute path

```java
Path relativeBase = Path.of("workspace", "reports");
Path relativeFile = relativeBase.resolve("2026").resolve("summary.txt");

Path absoluteBase = relativeBase.toAbsolutePath();
Path absoluteFile = relativeFile.toAbsolutePath();

boolean mismatched = absoluteFile.startsWith(relativeBase); // false
boolean matched = absoluteFile.startsWith(absoluteBase);    // true
```

This is an illustrative snippet inside a program sharing the same working environment and file system. Absolute values created from the same context share the corresponding root and names.

**Unify path forms** before comparing. If one side is absolute and the other is relative, prefix matching will not succeed as you might expect even when the names look alike. `toAbsolutePath` can depend on the **current working directory**; do not print a fixed absolute path assuming identical results on every machine.

### 6.2. Absolute does not mean existent

```java
Path path = Path.of("not-created", "file.txt").toAbsolutePath();
```

The statement neither creates the file nor checks existence. `isAbsolute()` is a property of the **path value**, not an indicator of file status.

### 6.3. Providers can differ

A program may work with `Path` values from the default file system, the ZIP/JAR provider, or installed custom providers. Comparison rules should not be bypassed by forcing everything to `String`.

- `startsWith`/`endsWith` use the provider's path semantics.
- `equals`, `hashCode`, and `compareTo` are also tied to the implementation's representation and rules.
- `relativize` requires paths compatible in file system/root.
- A string valid on Unix may be invalid on Windows; case sensitivity and filename characters can also differ.

Prefer **`Path` values originating from the same file system** when testing component relationships. Across providers, convert deliberately at **protocol boundaries** rather than relying on `toString()` as a universal interchange format.

## 7. `getParent`, `resolveSibling`, `resolve`, and `relativize` to Express Relationships

One path can be related to another via several transformations, not always starting with `startsWith`.

### 7.1. Parent path: `getParent()`

```java
Path report = Path.of("workspace", "reports", "2026", "summary.txt");

Path parent = report.getParent();
// workspace/reports/2026
```

`getParent()` represents the **parent portion of the path value**, without checking whether the parent directory actually exists. It can return `null` when the path has no parent in its representation.

**Warning:** the final name of a `Path` can be a directory, a file, or nonexistent. `getParent` does not infer the "file type" of the object at the path.

### 7.2. Sibling path: `resolveSibling()`

```java
Path report = Path.of("workspace", "reports", "2026", "summary.txt");
Path sibling = report.resolveSibling("overview.md");
// workspace/reports/2026/overview.md
```

This operation **replaces the final name element with another name at the same parent level**. It does not create `overview.md` and does not rename `summary.txt` on disk. To perform a real rename, use an I/O API like `Files.move` with error handling.

### 7.3. Joining from a base: `resolve()`

```java
Path base = Path.of("workspace", "reports");
Path target = base.resolve(Path.of("2026", "summary.txt"));
```

With a **relative** suffix, the result is a value representing `workspace/reports/2026/summary.txt`. If the argument is **absolute**, `resolve` follows different rules, usually keeping the argument's absolute path; do not rely on `resolve` as an automatic guard keeping all inputs under `base`.

### 7.4. Relative route: `relativize()`

```java
Path base = Path.of("workspace", "reports");
Path target = Path.of("workspace", "reports", "2026", "summary.txt");

Path relative = base.relativize(target);
// 2026/summary.txt

Path rebuilt = base.resolve(relative);
// workspace/reports/2026/summary.txt
```

With the compatible values above, `rebuilt.equals(target)` is `true`. This is useful when a fixed working directory is configured while needing to store **relative routes** for each item.

**Note:** `relativize` does not require the file to exist. Comparing incompatible absolute and relative paths can throw `IllegalArgumentException`. Do not treat `relativize` as a check for "has access permission" or "path definitely lies under directory".

### 7.5. Should `relativize` be called after `startsWith`?

Once you have ensured two paths share the same representation and want the relative suffix, you can do:

```java
Path base = Path.of("workspace", "reports");
Path target = Path.of("workspace", "reports", "2026", "summary.txt");

if (target.startsWith(base)) {
    Path within = base.relativize(target);
    System.out.println(within); // 2026/summary.txt (illustrative)
}
```

The `startsWith` step confirms the **name prefix**; `relativize` extracts the remaining steps. This pattern is useful for **trusted path-processing logic**, such as generating relative display names inside a controlled workspace. **Do not use this pattern alone as a security sandbox for adversarial input**, because `..`, symbolic links, and concurrent file system changes must be handled at the appropriate level.

## 8. `equals`, `hashCode`, and `Files.isSameFile`: Name Identity vs File Identity

Distinguish two questions:

1. **Are two `Path` values equal?** → `a.equals(b)`, based on provider semantics.
2. **Do two real paths refer to the same file object?** → `Files.isSameFile(a,b)`, which may access the file system and throw `IOException`.

```java
Path file = Path.of("workspace", "reports", "summary.txt");
Path withDot = Path.of("workspace", ".", "reports", "summary.txt");

boolean sameValue = file.equals(withDot); // May differ because of the "." element.
```

The snippet above **does not check** whether the real file exists. Typical file system implementations distinguish the two un`normalize`d values, even though they may point to the same file if the file system resolves `.` as expected.

When **a real file exists**, you can use:

```java
import java.nio.file.Files;

// file and withDot are valid Paths; snippet placed inside a method
// declaring throws java.io.IOException.
boolean sameFile = Files.isSameFile(file, withDot);
```

`Files.isSameFile` checks file identity via the file system. It is useful when paths differ in name due to `.`, symbolic links, or hard links, though behavior/comparability depends on the provider and file system state. Do not substitute `equals` when the business requirement actually asks for **the same file object**.

### Do not check physical identity via `toString()`

The following is insufficient:

```java
file.toString().equals(withDot.toString())
```

Two different strings can still lead to the same file, and on a specific file system casing or roots can be interpreted differently. When comparing `Path` values, use `Path.equals`; when checking identity of existing files, use `Files.isSameFile`.

### Timing and permission notes

Even when `Files.isSameFile` returns `true`, the file can still be deleted or replaced afterward. It is an observation on a mutable file system, **not a promise about future state**. Similarly, `Files.exists` is neither a permanent permission check nor a substitute for handling I/O exceptions when opening files.

## 9. `Path.endsWith` Is Not Glob, Regex, or Content Checking

Commonly confused needs:

| Actual need | Appropriate approach | Do not confuse with |
| --- | --- | --- |
| Check whether a path ends with specific trailing components | `path.endsWith(Path.of("reports", "summary.txt"))` | Checking trailing characters of a string |
| Check whether the final name has suffix `.csv` | `path.getFileName().toString().endsWith(".csv")` after `null` check | `path.endsWith(".csv")` |
| Check whether a name matches pattern `*.csv` | Appropriate pattern/glob API, e.g. `PathMatcher`, or name processing per requirements | `path.endsWith("*.csv")` |
| Find real files in a directory tree | `Files.walk`, `Files.find`, or directory traversal API | Calling `startsWith`/`endsWith` alone |
| Check whether two names point to the same file | `Files.isSameFile` when identity is needed | `path.endsWith(filename)` |
| Validate directory access permission | Environment-appropriate permission controls and safe I/O | String checking with `startsWith` |

`startsWith` and `endsWith` do not read files, do not search directories, and do not interpret wildcards. For example, `path.endsWith("*.txt")` does not mean "all `.txt` files"; the asterisk is part of a literal name per provider parsing, or may even be deemed invalid on some systems.

When reading untrusted paths, avoid relying on simple string tricks to interpret filenames if safety is required. Name parsing, permission verification, and file opening should be designed consistently.

## 10. Standalone Java 17+ Example: All Prefix, Suffix, and Relationship Checks

The following program illustrates:

- Comparing **character prefixes** with **path component prefixes**.
- `endsWith` on a filename and on two trailing components.
- Computing **relative paths**, **sibling paths**, and normalizing `..`.
- Distinguishing **absolute** vs **relative** paths.
- Creating a temporary file to prove two different `Path` values can point to the same **real file**.

The code is verified on Java 17, independent of any specific working directory, and does not print random temporary directory names.

Create the file **`PathRelationsDemo.java`**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class PathRelationsDemo {
    private static String show(Path path) {
        return path.toString().replace('\\', '/');
    }

    private static void verify(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) throws IOException {
        Path base = Path.of("workspace", "reports");
        Path report = base.resolve(Path.of("2026", "summary.txt"));
        Path lookalike = Path.of("workspace", "reports-old", "draft.txt");
        Path suffix = Path.of("2026", "summary.txt");
        Path raw = Path.of("workspace", "reports", "old", "..",
                "2026", "summary.txt");
        Path normalized = raw.normalize();

        verify(report.startsWith(base), "prefix");
        verify(!lookalike.startsWith(base), "lookalike");
        verify(report.endsWith(suffix), "suffix");
        verify(report.endsWith("summary.txt"), "file name suffix");
        verify(!report.endsWith(".txt"), "not extension");
        verify(base.resolve(base.relativize(report)).equals(report),
                "round trip");
        verify(normalized.equals(report), "normalize");
        verify(!raw.equals(report), "not normalized");
        verify(!raw.startsWith(Path.of("workspace", "reports", "2026")),
                "prefix before normalize");
        verify(normalized.startsWith(
                Path.of("workspace", "reports", "2026")),
                "prefix after normalize");

        System.out.println("report = " + show(report));
        System.out.println("startsWith base = "
                + report.startsWith(base));
        System.out.println("similar text prefix = "
                + lookalike.toString().startsWith(base.toString()));
        System.out.println("similar path prefix = "
                + lookalike.startsWith(base));
        System.out.println("endsWith filename = "
                + report.endsWith("summary.txt"));
        System.out.println("endsWith two components = "
                + report.endsWith(suffix));
        System.out.println("endsWith extension = "
                + report.endsWith(".txt"));
        System.out.println("relative suffix = "
                + show(base.relativize(report)));
        System.out.println("resolved back = "
                + base.resolve(base.relativize(report)).equals(report));
        System.out.println("sibling = "
                + show(report.resolveSibling("overview.md")));
        System.out.println("raw equals normalized = "
                + raw.equals(normalized));
        System.out.println("normalize equals report = "
                + normalized.equals(report));
        System.out.println("abs startsWith relative = "
                + report.toAbsolutePath().startsWith(base));
        System.out.println("abs startsWith abs = "
                + report.toAbsolutePath().startsWith(base.toAbsolutePath()));

        Path directory = Files.createTempDirectory("path-relations-");
        Path file = directory.resolve("entry.txt");
        try {
            Files.writeString(file, "ok", StandardCharsets.UTF_8);
            Path withDot = directory.resolve(".").resolve("entry.txt");
            System.out.println("path values equal = "
                    + file.equals(withDot));
            System.out.println("same filesystem file = "
                    + Files.isSameFile(file, withDot));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(directory);
        }
        System.out.println("checks = PASS");
    }
}
```

Compile and run:

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 PathRelationsDemo.java
java PathRelationsDemo
```

**Exact stdout in a test environment with a typical default file system:**

```text
report = workspace/reports/2026/summary.txt
startsWith base = true
similar text prefix = true
similar path prefix = false
endsWith filename = true
endsWith two components = true
endsWith extension = false
relative suffix = 2026/summary.txt
resolved back = true
sibling = workspace/reports/2026/overview.md
raw equals normalized = false
normalize equals report = true
abs startsWith relative = false
abs startsWith abs = true
path values equal = false
same filesystem file = true
checks = PASS
```

### 10.1. Why does the example print `show(path)` instead of `toString()` directly?

`show` only converts `\` in the **output string** to `/`, making the display readable on both Windows and Unix. Do not use its result to operate on real files. Every `startsWith`/`endsWith` and `resolve`/`relativize` call operates on the original **`Path` objects**.

### 10.2. Why is `similar text prefix = true` while `similar path prefix = false`?

`reports-old` shares leading characters with `reports`, yet **is not the same name element**. This is one of the most practical differences between `String.startsWith` and `Path.startsWith`.

### 10.3. Suffixes `summary.txt` and `.txt`

`report.endsWith("summary.txt")` is `true` because the final element matches by name. `report.endsWith(".txt")` is `false` because no final element is named literally `.txt`. When checking extensions, retrieve the final name and inspect the string per your application's filename contract.

### 10.4. Why does the temp file have `equals == false` yet `isSameFile == true`?

`file` and `withDot` hold different name values because `withDot` includes a `.` element. Once a real file is created, the provider resolves `.` and confirms both paths refer to the **same file object**. This concretely demonstrates that **equality of path values** does not necessarily correspond to **the same physical file**.

The temporary-file section requires I/O permissions; in an environment disallowing creating/writing/deleting temp files, those calls can throw `IOException`. The earlier path name calculations do not depend on whether `workspace/...` exists.

## 11. Security: Syntactically Valid Prefixes Do Not Guarantee Staying Inside an Allowed Directory

For user-supplied paths, a common bug is using simple string checks:

```java
// INSUFFICIENT to verify access permissions.
boolean allowed = candidate.toString().startsWith(root.toString());
```

It can falsely accept `uploads-old` as being inside `uploads`.

Component-based `Path.startsWith` **solves the character-prefix bug**, yet does not automatically eliminate `..` paths and does not protect against symbolic links or file system objects changing between operations.

An example lexical check step:

```java
Path root = Path.of("uploads").toAbsolutePath().normalize();
Path candidate = root.resolve(userSuppliedName).normalize();

boolean lexicallyInside = candidate.startsWith(root);
```

This is only an **illustrative snippet**, with `userSuppliedName` coming from an untrusted source. It checks whether the normalized name expression has the expected prefix, yet **is not enough to conclude the real file is safe**:

1. `userSuppliedName` may contain `..`, an absolute path, or special syntax.
2. A symbolic link inside `root` may point outside, even though the path expression still starts with `root`.
3. Another process may alter links, directories, or files between check time and open time (**TOCTOU**, time-of-check/time-of-use).
4. Across different providers, root rules, case sensitivity, and permissions can differ.

To protect real resources, you need a **directory ownership model**, permission controls, symbolic link policies, and safe file-opening practices. On supporting providers, APIs like `SecureDirectoryStream` can assist some directory-handle-based operations to reduce race risks; it must not be assumed to work everywhere by default. Control both paths and real I/O permissions rather than relying on a single `startsWith` boolean.

### Does `toRealPath` solve everything?

`Path.toRealPath()` can optionally resolve symbolic links and obtain the real path of an existing object, yet it performs I/O, can throw `IOException`, and **does not eliminate all race conditions after the check**.

For example, when inspecting an existing object:

```java
Path realRoot = root.toRealPath();
Path realCandidate = candidate.toRealPath();

boolean realPrefix = realCandidate.startsWith(realRoot);
```

This is an illustrative snippet in a method declaring `throws IOException`. It checks the relationship on **real paths at query time**, though objects may change afterward. For nonexistent files, `toRealPath()` is not a direct substitute for a safe file creation step.

## 12. Distinguishing Commonly Confused Path Relationships

| Question | Focus API | Must file exist? |
| --- | --- | --- |
| Does a path share leading components with another path? | `path.startsWith(prefix)` | No |
| Does a path share trailing components with another path? | `path.endsWith(suffix)` | No |
| Are two `Path` values equal per provider? | `a.equals(b)` | No |
| Need the final name element? | `getFileName()` | No |
| Need the parent part of a path value? | `getParent()` | No |
| Need a sibling path? | `resolveSibling(...)` | No |
| Need to append a child path onto a base? | `resolve(...)` | No |
| Need the relative route between two values? | `base.relativize(target)` | No, but must be compatible |
| Need to strip redundant `.` and `..` lexically? | `normalize()` | No |
| Need an absolute path in the current context? | `toAbsolutePath()` | Not necessarily |
| Need the real path, possibly resolving symlinks? | `toRealPath()` | Usually yes, performs I/O |
| Need to know if two names point to the same file? | `Files.isSameFile(a,b)` | May perform I/O, may throw errors |
| Need to check `.txt` filename suffix? | `getFileName().toString().endsWith(".txt")` with `null` check | No, name check only |

**Read the table properly:** path name comparisons and file system object identification do not substitute for one another. Use the operation suited to the business question and handle errors, permissions, and symbolic links when moving from the name layer to the real file layer.

## 13. Common Mistakes and Fixes

| Mistake | Why is it wrong? | Resolution |
| --- | --- | --- |
| Using `String.startsWith` to check whether a path is under `base` | Mistakes `reports-old` for `reports` | Use component-based `Path.startsWith` |
| Using `path.endsWith(".txt")` to check file extensions | `endsWith` checks name elements, not character suffixes | Use `getFileName()` and check the name string |
| Using `path.endsWith("*.txt")` as a wildcard | `endsWith` is not a matcher | Use an appropriate matching/name-parsing API |
| Assuming `startsWith`/`endsWith` normalize `..` automatically | Neither method simplifies name elements | Call `normalize` intentionally for lexical comparison |
| Using `normalize` to conclude two names target the same real file | Symlinks and file system state can differ | Consider `toRealPath` / `Files.isSameFile` |
| Mixing absolute and relative in `startsWith` | Roots do not match | Align path forms |
| Calling `getParent().resolve(...)` when parent is `null` | Can throw `NullPointerException` | Check the result first |
| Assuming `relativize` works on every pair of `Path`s | File systems and roots may be incompatible | Use compatible values |
| Thinking `resolveSibling` moves the file | It only constructs a path value | Use `Files.move` for real I/O |
| Treating `Path.equals` as same physical file | Symlinks/hard links allow multiple names for one file | Use `Files.isSameFile` when needed |
| Treating `Files.isSameFile` as guaranteeing the file won't change | The file system can change after checking | Design safe I/O and handle errors |
| Replacing all `Path`s with strings for comparison | Loses root/provider semantics, prone to separator/casing bugs | Use `Path` methods |
| Treating lexical prefix checks as a complete security sandbox | Leaves `..`, symlinks, races, and permissions exposed | Define a threat model and enforce at file system layer |
| Assuming a filename with a suffix is a regular file | Name might not exist or might be a directory | Use `Files` when validating files |

## 14. Exercises and Answers

### Exercise 1 — Character prefix vs `Path` prefix

```java
Path root = Path.of("data", "images");
Path other = Path.of("data", "images-old", "cover.png");
```

**Question:** What do `other.toString().startsWith(root.toString())` and `other.startsWith(root)` return on a typical default file system?

**Answer:** The string check returns `true` because `images-old` starts with `images`; the `Path` check returns `false` because the element `images-old` differs from `images`.

### Exercise 2 — Checking filename or extension?

```java
Path p = Path.of("data", "notes.txt");
```

**Question:** Do `p.endsWith("notes.txt")` and `p.endsWith(".txt")` produce the same result?

**Answer:** No. The first is `true` because the final name equals `notes.txt`; the second is `false` because the final element is not named `.txt`. To check trailing characters, inspect `p.getFileName().toString().endsWith(".txt")` after ensuring a final name exists.

### Exercise 3 — Multi-component suffix

Given `p = Path.of("a","b","c","file.csv")`, what do `p.endsWith(Path.of("c","file.csv"))` and `p.endsWith(Path.of("b","file.csv"))` return?

**Answer:** `true` and `false`. The last two components are `c` and `file.csv`, not `b` and `file.csv`.

### Exercise 4 — Relating `resolve` and `relativize`

```java
Path base = Path.of("a", "reports");
Path file = Path.of("a", "reports", "q1", "total.csv");
```

**Question:** What does `base.relativize(file)` return? Is `base.resolve(base.relativize(file)).equals(file)` true?

**Answer:** The result corresponds to `q1/total.csv`, and the equality check is `true` in this case. Both are compatible relative values requiring no real files to exist.

### Exercise 5 — Normalize before or after?

```java
Path raw = Path.of("a", "old", "..", "reports", "item.txt");
Path prefix = Path.of("a", "reports");
```

**Question:** Why can `raw.startsWith(prefix)` be `false` while `raw.normalize().startsWith(prefix)` is `true`?

**Answer:** `raw` contains `old` at the second position, which does not match `reports`. `normalize` syntactically removes `old/..`, making the result correspond to `a/reports/item.txt`. Do not treat this as proof that the real file lies under a safe root across all symbolic link structures.

### Exercise 6 — Absolute and relative

An application uses `Path.of("data","report.txt")` and its `toAbsolutePath()`. Should you check the absolute path's prefix against a relative `Path`?

**Answer:** Do not mix the two forms. To check prefixes, unify them to the same file system, root, and context. The absolute result depends on the launch environment, not a fixed name across all machines.

### Exercise 7 — Two names, one file

Two distinct `Path`s can point to the same file via a symbolic link. Which method is better for checking real file identity: `equals` or `Files.isSameFile`?

**Answer:** `Files.isSameFile(a,b)` when checking **the same existing file object**. It can access the file system, throw `IOException`, and reflects an observation at call time. `Path.equals` only compares **path values per provider**.

### Exercise 8 — Why is `Path.startsWith` insufficient to prevent path traversal?

**Answer:** Because it only evaluates **path name value** structure. If input contains `..`, absolute paths, symbolic links, or another actor alters directories/links between check time and open time, this comparison does not verify the real file location or permissions. You must combine purposeful normalization, a controlled root, symlink handling, safe I/O, and threat modeling.

### Exercise 9 — Sibling relationship

What does `Path.of("a","b","old.txt").resolveSibling("new.txt")` represent? Does it create `new.txt`?

**Answer:** It creates the **value** `a/b/new.txt`; it does not create any file on disk. Writing, renaming, or creating a real file requires `Files` and appropriate I/O handling.

### Exercise 10 — Multi-environment tests

You write a test comparing an absolute path against the string `"/home/user/data/file.txt"`. Is this suitable for cross-OS CI?

**Answer:** No. Roots, separators, working directories, and providers differ. Construct `Path`s from components and test meaningful relationships rather than hardcoding absolute strings. If a check truly targets one specific system, isolate platform-specific tests and document preconditions.

## 15. Checklist When Writing Path Relationship Checks

- [ ] Are you comparing **path components** or **filename characters**? Choose `Path.startsWith/endsWith` or string methods accordingly.
- [ ] Do the two paths share a compatible `FileSystem`, root, and absolute/relative form?
- [ ] Have you distinguished `getParent`, `getFileName`, and `getRoot` from real file inspection?
- [ ] If `.`/`..` exist, have you decided whether syntactic `normalize` is needed?
- [ ] Do not confuse `normalize` with `toRealPath` or file system object identity.
- [ ] Use `resolve` and `relativize` per contract on compatible values, without manual string concatenation.
- [ ] Test lookalike prefix names (`reports`/`reports-old`), multi-component suffixes, and file extensions.
- [ ] Test root/absolute vs relative and cases where `getParent() == null`.
- [ ] When same physical file is required, consider `Files.isSameFile` with `IOException` handling.
- [ ] Do not rely on `startsWith` alone as a security mechanism against untrusted input, symlinks, or races.
- [ ] Document the project's Java baseline: `Path` since Java 7, `Path.of` since Java 11, `Files.writeString` since Java 11.
- [ ] Do not infer from a `Path` relationship check that the file exists, is readable, or will not change.

## 16. Summary

To **check prefixes/suffixes**, prefer `Path.startsWith` and `Path.endsWith` over `String.startsWith`/`endsWith` on whole path strings. Both methods operate on **name elements**, avoiding bugs like confusing `reports` with `reports-old` or `endsWith(".txt")` with extension checks. To express **path relationships**, combine `getParent`, `resolveSibling`, `resolve`, `relativize`, and `normalize` according to your goal.

Always separate a **path as a value** from an **existing physical file**. `Path.equals` compares values per provider; `Files.isSameFile` verifies real file identity when appropriate and can trigger I/O. Prefix/suffix checks do not automatically secure directories, rule out symbolic links, or handle state mutations. These principles remain foundational in Java NIO.2 from Java 7 to modern Java.
