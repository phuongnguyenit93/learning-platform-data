# `java.nio.file.Path` — Paths as File System Values in Java

## 1. Core Mindset: `Path` Is a Location Value, Not the File Itself

In Java, when you want to express the location of a file or directory, you should use **`java.nio.file.Path`** instead of concatenating arbitrary string segments. `Path` is an interface in Java NIO.2, introduced in **Java 7**, used to represent a path according to the rules of **a file system (`FileSystem`)**.

For example:

```java
import java.nio.file.Path;

Path document = Path.of("projects", "docs", "notes.txt");
```

These are **illustrative statements inside a method**. `Path.of(...)` was added in **Java 11** and is used in Java 17+; if you need compatibility with Java 7/8, use `Paths.get("projects", "docs", "notes.txt")`. Both approaches create a `Path` object against the default file system.

**Key takeaway:** The `Path` creation statement above **does not create the `notes.txt` file**, does not open the file, does not write data, and does not confirm that the file exists.

Distinguish three layers of meaning:

| Concept | Example | What it represents |
| --- | --- | --- |
| Path value | `Path.of("projects", "docs", "notes.txt")` | A named location according to `FileSystem` rules |
| File system object | The actual file or directory at that location | May exist, be deleted, replaced, renamed, or be inaccessible |
| I/O operation | `Files.readString(path)`, `Files.writeString(path, text)` | Accesses the actual state of the file system |

`Path` is designed as an **immutable value object**: operations such as `resolve` or `normalize` return a path value without modifying the original object. However, an *immutable path value* **does not mean** that the file it references is immutable: file contents, permissions, or links can change outside the program.

The goal of this lesson is to understand how to construct, interpret, compare, and transform paths; and to know when an operation is merely **path name processing** and when it actually accesses the file system.

## 2. How Do `Path`, `FileSystem`, and `Files` Differ?

Java NIO.2 organizes responsibilities fairly clearly:

- **`Path`**: represents a path within a `FileSystem`. Provides operations such as `getFileName`, `getParent`, `resolve`, `relativize`, `normalize`, `toAbsolutePath`, and `toRealPath`.
- **`FileSystem`**: defines the file system and its rules for separators, roots, providers, representation, and path comparison. A JVM can work with the default file system and other providers.
- **`Files`**: `static` methods for reading/writing, creating/deleting, copying/moving, retrieving attributes, checking status, and opening streams of files.

```java
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("data", "report.txt"); // Constructs a path value.
boolean exists = Files.exists(file);       // Queries file status at call time.
```

This snippet is **illustrative code inside a method**; there is no guarantee that `data/report.txt` exists. `Files.exists(file)` may return `false` if the file does not exist **or if its status cannot be determined with certainty in some situations**. Do not infer `false` as absolute proof that the file does not exist or can be safely created.

The same `Path` can be used to open a file multiple times at different points in time. Between two calls, the file may have been deleted or its contents modified. Therefore, do not treat `Path` as a "snapshot" of file contents, an open file handle, or a guarantee that the file still exists.

### `Path` is an interface, not a file type

`Path` objects are returned by a **file-system provider**. When creating:

```java
Path value = Path.of("archive", "2026", "index.txt");
```

you receive an implementation matching the default `FileSystem`. Do not write logic that relies on internal implementation class names (which may differ on Windows/Linux or other providers). Always program against the `Path` interface and public `Files` APIs.

**Note:** `java.io.File` is still a supported Java API; seeing `File` does not automatically mean broken code. For new code needing NIO.2, `Path` is usually the clearer choice. `File.toPath()` and `Path.toFile()` can assist with interoperability with code using `java.io.File`; note that `Path.toFile()` is not a valid conversion for every `Path` from a non-default provider.

## 3. Creating `Path` Properly and Java Version Notes

### 3.1. Java 11+ — `Path.of(...)`

```java
Path relative = Path.of("workspace", "docs", "readme.md");
Path absoluteOrRelative = Path.of("settings.json");
```

Path segments are passed **by component**. The provider uses the separator rules of the corresponding file system. On Unix, the default separator is typically `/`; on Windows, it is typically `\`.

`Path.of` is **not** part of the original Java 7 API, even though the `Path` interface has existed since Java 7. In documentation for applications running on Java 17+, `Path.of` is a clean and valid choice.

### 3.2. Java 7+ — `Paths.get(...)`

```java
import java.nio.file.Path;
import java.nio.file.Paths;

Path report = Paths.get("workspace", "docs", "readme.md");
```

`Paths.get` has existed since Java 7 and still works. This is the appropriate form when a project still supports a Java 7/8 baseline. There is no reason to use `Path.of` in a project compiled for Java 7 if the compiler does not support it.

### 3.3. Creating from a URI when interoperating with other systems

```java
import java.net.URI;
import java.nio.file.Path;

URI uri = URI.create("file:///tmp/example.txt");
Path path = Path.of(uri);
```

This illustrates a **`file:` URI on a suitable system**; `/tmp` should not be assumed to be an available location on Windows. `Path.of(URI)` has existed since Java 11; `Paths.get(URI)` is the form available since Java 7. Scheme support is determined by the **installed providers**: not every URI string can be converted into a path on every file system.

Do not arbitrarily use `URI.create` as a replacement for `Path.of(String)` when the input is merely **a path name of the current file system**. URIs and plain path names have different escaping and separator rules.

### 3.4. Paths may be invalid in other environments

`Path.of(...)` can throw `InvalidPathException` if a string cannot represent a path according to the provider's rules. Allowed characters, reserved names, length limits, root forms, and case sensitivity can all differ across operating systems.

**Best practice:** construct paths from `Path` components, do not assume a name accepted on Linux will be valid on Windows, and do not use custom-concatenated separator strings across all environments.

## 4. Analyzing the Components of a `Path` Value

Consider:

```java
Path p = Path.of("workspace", "assets", "logo.png");
```

This is a **relative path** with three name elements. Several methods only inspect the value:

| API | Meaning | Value for example |
| --- | --- | --- |
| `p.getFileName()` | Final name element | `logo.png` |
| `p.getParent()` | Parent path part (if any) | `workspace/assets` in unified display notation |
| `p.getRoot()` | Root component, if any | `null` for this relative path |
| `p.getNameCount()` | Number of name elements | `3` |
| `p.getName(0)` | Name element at index 0 | `workspace` |
| `p.subpath(0, 2)` | Names in index range `[0,2)` | `workspace/assets` |
| `p.isAbsolute()` | Is it an absolute path? | `false` |

Here `workspace/assets` is shown with the `/` separator for readability; `p.getParent().toString()` on Windows typically uses `\`. `getName` and `subpath` operate on **name elements**, without reading file contents.

**Null traps:**

- `Path.of("logo.png").getParent()` can return `null` because a relative value with only one name has no parent.
- `getRoot()` returns `null` for paths without a root.
- `getFileName()` can return `null` for a root-only path.

Do not blindly call `p.getParent().resolve(...)` or `p.getRoot().toString()` without knowing that the result is non-`null`.

### The final name does not tell you the actual file type

`getFileName()` only reads the **final name in the path**. It does not check whether it is a file, directory, symbolic link, or a nonexistent name. A path ending in `.txt` can still point to a directory or to no object at all.

To query the file system, use APIs such as `Files.isRegularFile`, `Files.isDirectory`, or `Files.readAttributes` as appropriate; each observation can still be invalidated by operations from another process.

## 5. `resolve`: Joining Paths Using `FileSystem` Semantics

This is the standard operation for building child paths:

```java
Path base = Path.of("workspace", "assets");
Path logo = base.resolve("logo.png");
```

The `logo` value corresponds to `workspace/assets/logo.png` on a system using `/`. These two statements **have not created any directory or file**.

### 5.1. `resolve` differs from string concatenation

Do not concatenate:

```java
String file = directory + "/" + name;
```

in code where `directory` and `name` are conceptually paths: manually concatenating separators makes it hard to handle OS differences, absolute path arguments, and name structure. Instead, convert to `Path` early and use `resolve`:

```java
Path directory = Path.of("workspace", "assets");
Path file = directory.resolve("logo.png");
```

In this example, `resolve` takes a **relative name**. If the argument is an **absolute** `Path`, the standard rule is that the result resolves to the absolute argument rather than forcing it beneath `directory`. Therefore, never rely on `base.resolve(userInput)` as an automatic mechanism to confine user input inside an allowed directory.

### 5.2. `resolveSibling`: sibling path

```java
Path logo = Path.of("workspace", "assets", "logo.png");
Path readme = logo.resolveSibling("readme.md");
```

`readme` corresponds to `workspace/assets/readme.md`. That operation is based on the **parent** of `logo`. If the current path has no parent, `resolveSibling` behaves according to the provided argument, so do not assume a parent directory structure in every case.

### 5.3. Using `resolve` with output structure

```java
Path outputDirectory = Path.of("exports", "daily");
Path destination = outputDirectory.resolve("summary.csv");
```

This organizes the path before writing the file. To actually create parent directories or write content, you need calls such as `Files.createDirectories(outputDirectory)` and `Files.writeString(destination,...)`, with appropriate I/O error handling.

## 6. `relativize`: Describing the Route from One `Path` to Another

`relativize` returns a **relative path** between two compatible path values:

```java
Path base = Path.of("workspace", "assets");
Path logo = Path.of("workspace", "assets", "logo.png");

Path relative = base.relativize(logo);
// relative corresponds to "logo.png".
```

In the example above, you can verify:

```java
Path roundTrip = base.resolve(relative);
boolean same = roundTrip.equals(logo); // true for these values.
```

To express "going up from a subdirectory and across to another directory":

```java
Path from = Path.of("workspace", "assets");
Path to = Path.of("workspace", "docs", "readme.md");

Path steps = from.relativize(to);
// steps consists of: .. / docs / readme.md
```

Here `..` is a **path name element**, not an indication that the program has moved files or traversed directories on disk.

**Limitations to remember:**

- You generally cannot relativize between an absolute `Path` and a relative `Path`; doing so can throw `IllegalArgumentException`.
- Two `Path` instances belonging to incompatible file systems/providers also do not have a valid relative computation.
- `relativize` computes based on the provider's interpretation of path names; it does not replace checking actual objects when symbolic links exist.
- `from.relativize(to)` is **not** equivalent to `to.relativize(from)`.

If application inputs can arrive in different forms, normalize their representation (e.g., both relative to a known base, or both absolute on the same file system) before calling `relativize`.

## 7. `normalize`: Syntactic Normalization, Not Existence Verification

`normalize()` removes redundant name elements such as `.` and resolves `name/..` pairs according to **syntactic path rules**.

```java
Path raw = Path.of("workspace", "docs", "..", "assets", "logo.png");
Path normalized = raw.normalize();
```

You can visualize this as:

```text
raw        = workspace/docs/../assets/logo.png
normalized = workspace/assets/logo.png
```

This method does not need to open files, read directory entries, or check whether `workspace/docs` actually exists.

**Important point:** `normalize` **does not guarantee** that the normalized path references the same file object in all cases, especially if an intermediate component is a **symbolic link**. For example, `link/../file` may be interpreted by the file system differently from lexically removing the `link/..` pair.

Therefore:

- Use `normalize` to **clean up/unify path name expressions** when appropriate.
- Do not call it a real-path verification mechanism or a sufficient security measure.
- Do not conclude from `raw.normalize().equals(other)` that two values definitely point to the same file on disk.

### `normalize` vs `toAbsolutePath`

`toAbsolutePath()` returns an absolute path based on context and file system rules. If the input is relative, it is typically resolved against the program's **current working directory** or corresponding file system context. It **does not need to check whether the file exists** and does not guarantee symbolic link resolution.

```java
Path relative = Path.of("docs", "readme.md");
Path absolute = relative.toAbsolutePath();
```

The printed value of `absolute` depends on the machine, drive, launch directory, and provider; **there is no fixed cross-platform stdout** for this example.

Also, do not assume `toAbsolutePath()` will remove all `.` and `..` elements. If you want a cleaner syntactic expression, you can use `toAbsolutePath().normalize()`, while still understanding this does not verify the real object.

## 8. `toRealPath`: Real Paths and the Impact of Symbolic Links

When you need the real path of **an existing file system object**, `toRealPath(...)` can normalize, convert to absolute, and resolve symbolic links according to the provider's rules.

```java
import java.io.IOException;
import java.nio.file.Path;

static Path existingRealPath(Path input) throws IOException {
    return input.toRealPath();
}
```

This is an **illustrative method** placed inside a Java class. Unlike `normalize`, `toRealPath` interacts with the file system and can throw `IOException`, for example if the file does not exist or cannot be accessed.

By default, `toRealPath()` **follows symbolic links**. When the contract requires not following links, you can consider:

```java
import java.nio.file.LinkOption;
import java.nio.file.Path;

Path path = Path.of("some", "entry");
Path realWithoutFollowingLinks =
        path.toRealPath(LinkOption.NOFOLLOW_LINKS);
```

This is **illustrative code inside a method that can throw `IOException`**. You cannot deduce the resulting path or status without knowing the real file system. `NOFOLLOW_LINKS` alters the symbolic link handling policy per the API contract; exact behavior may depend on the provider.

| Operation | Primarily name processing? | May require a real object? | Symbolic links |
| --- | --- | --- | --- |
| `getFileName` / `getParent` | Yes | No | Not resolved |
| `resolve` / `relativize` | Yes | No | Not resolved |
| `normalize` | Yes | No | Not actually resolved |
| `toAbsolutePath` | Converts to absolute by context | Not necessarily | Does not replace `toRealPath` |
| `toRealPath` | Not just names: performs I/O | Yes, per contract | Follows links by default; has options |
| `Files.isSameFile(a,b)` | Checks file identity | May perform I/O and throw errors | Can check if two names refer to the same file object |

**Do not equate `normalize` with `toRealPath`**: looking similar on a simple example does not guarantee they share the same semantics in directories containing symlinks, virtual names, or other providers.

## 9. `Path` `equals` and `hashCode`: Comparing Path Values

Because `Path` is a value object, it can be used as a key in maps/sets or to compare paths:

```java
Path first = Path.of("workspace", "assets", "logo.png");
Path second = Path.of("workspace", "assets").resolve("logo.png");

boolean equal = first.equals(second); // true in this example.
```

`Path` values should be compared using the **`equals`/`hashCode` rules of the implementation and file system itself**. Do not replace them with `toString().equals(...)`, which creates a custom comparison contract that can fail on separators, casing, or providers.

### Is comparing `Path` values the same as comparing "the same real file"?

**Not necessarily.** Two different path values can reference the same file object via symbolic links or hard links. Conversely, even a fixed `Path` value can point to different file objects over time if the file is replaced.

For two existing objects, `Files.isSameFile(a,b)` is the appropriate API when asking whether they are **the same file** according to the file system:

```java
import java.nio.file.Files;
import java.nio.file.Path;

// Illustrative snippet; a and b must be declared as Path.
boolean sameFile = Files.isSameFile(a, b);
```

This method can perform I/O and throw `IOException`, and is not always needed or appropriate to call. It differs from asking whether two **path values** satisfy `equals`.

### What does `normalize` before comparing mean?

```java
Path raw = Path.of("workspace", "docs", "..", "assets", "logo.png");
Path normalized = raw.normalize();

boolean sameValue = raw.equals(normalized); // false in this example.
```

The raw path has the `docs/..` components that the normalized value no longer has. The comparison result in this illustrative example on a typical default provider is `false`. Do not generalize this into a guarantee that every provider distinguishes every spelling of a path the same way: `equals` rules, case sensitivity, and root handling can depend on the `FileSystem`.

If you need to use `Path` as a cache key, decide the **key contract** upfront: relative or absolute form, whether to normalize lexically, whether a real path is required, which file system, and whether the cache depends on existing file state.

## 10. Complete Java 17+ Code: Testing Path Values and File Operations Separately

The standalone example below deliberately separates **pure `Path` value operations** from **I/O via `Files`**. The program only creates a sample file in a system-provided temporary directory, then deletes the file and temporary directory. Every stdout message can be verified without depending on the current directory name.

Create the file **`PathValueDemo.java`**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class PathValueDemo {
    private static String display(Path path) {
        return path.toString().replace('\\', '/');
    }

    private static void check(boolean condition, String description) {
        if (!condition) throw new AssertionError(description);
    }

    public static void main(String[] args) throws IOException {
        Path raw = Path.of("workspace", "docs", "..", "assets", "logo.png");
        Path normalized = raw.normalize();
        Path base = Path.of("workspace", "assets");
        Path target = base.resolve("logo.png");

        check(normalized.equals(target), "normalized equality");
        check(normalized.startsWith(base), "component prefix");
        check(!Path.of("workspace", "assets-old", "x").startsWith(base),
                "prefix is not string prefix");
        check(!raw.equals(normalized), "lexical equality differs");
        check(normalized.getRoot() == null, "relative has no root");

        System.out.println("raw = " + display(raw));
        System.out.println("normalized = " + display(normalized));
        System.out.println("normalized equals target = " + normalized.equals(target));
        System.out.println("raw equals normalized = " + raw.equals(normalized));
        System.out.println("parent = " + display(normalized.getParent()));
        System.out.println("file name = " + normalized.getFileName());
        System.out.println("relative has no root = " + (normalized.getRoot() == null));
        System.out.println("relative to base = " + display(base.relativize(target)));
        System.out.println("sibling = " + display(target.resolveSibling("readme.md")));
        System.out.println("component prefix = " + target.startsWith(base));
        System.out.println("false string prefix = "
                + Path.of("workspace", "assets-old", "x").startsWith(base));

        Path directory = Files.createTempDirectory("path-value-demo-");
        Path file = directory.resolve("sample.txt");
        try {
            System.out.println("exists before = " + Files.exists(file));
            Files.writeString(file, "Hello Path", StandardCharsets.UTF_8);
            System.out.println("regular file after = " + Files.isRegularFile(file));
            System.out.println("content = "
                    + Files.readString(file, StandardCharsets.UTF_8));
            System.out.println("real path exists = " + Files.exists(file.toRealPath()));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(directory);
        }
        System.out.println("cleanup complete");
    }
}
```

Compile and run with JDK 17+:

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 PathValueDemo.java
java PathValueDemo
```

**Verified stdout:**

```text
raw = workspace/docs/../assets/logo.png
normalized = workspace/assets/logo.png
normalized equals target = true
raw equals normalized = false
parent = workspace/assets
file name = logo.png
relative has no root = true
relative to base = logo.png
sibling = workspace/assets/readme.md
component prefix = true
false string prefix = false
exists before = false
regular file after = true
content = Hello Path
real path exists = true
cleanup complete
```

### 10.1. Why use `display`?

`display` converts `\` characters in `toString()` output to `/` **solely to print the same presentation format** on Windows and Unix. This is **not** a way to manipulate paths for opening files. All `resolve`, `normalize`, `relativize`, and `Files` calls still receive the **original `Path`**. Do not use `display` as a normalization method in place of the `Path` API.

### 10.2. Two distinct verification parts

The first part only processes `workspace/...` path names:

- `normalize` turns `workspace/docs/../assets/logo.png` into `workspace/assets/logo.png`.
- `resolve("logo.png")` builds a child path under `base`.
- `relativize` returns `logo.png` when computed from `base` to `target`.
- `resolveSibling` replaces the final name element with `readme.md`.
- `startsWith` recognizes path components, not just string prefixes; `assets-old` is not under the `assets` branch.
- Neither creates nor requires any `workspace/...` file to exist.

The second part **performs real I/O** in a temporary directory:

- `Files.createTempDirectory` creates an actual directory.
- `directory.resolve("sample.txt")` only creates a **path value**, so `exists before` is `false`.
- `Files.writeString` creates/writes file contents, then `Files.isRegularFile` confirms the observed attribute at call time.
- `Files.readString` reads the exact content `Hello Path`.
- `file.toRealPath()` succeeds because the file actually exists.
- `finally` attempts to delete the sample resources to avoid leaving behind temporary files.

`Files.createTempDirectory` may choose a different temporary directory name on each run; the example **does not print the absolute path**, so stdout does not depend on random name strings. If the system denies creating/writing/deleting temporary files due to permissions or lack of disk space, the program may throw `IOException`; that is an I/O environment condition, not instability in `Path` value transformations.

## 11. Cross-Platform Considerations: Path Names Must Follow File System Rules

### 11.1. Environment-dependent separators

`Path.of("a", "b", "c.txt")` is more portable across operating systems than concatenating a string with hardcoded `/` or `\` across all providers. `Path.toString()` output is not meant to be a universal interchange format across systems.

- On Linux/macOS, the default separator is usually `/` and the root is `/`.
- On Windows, drive forms, UNC paths, and different root rules exist; the default separator is usually `\`.
- A specialized file system provider may have yet another representation.

If an application needs to exchange data across systems, choose a **clear protocol format**, such as a proper URI for appropriate resources or storing **logical name elements**, rather than arbitrarily exchanging `Path.toString()` strings and expecting every machine to interpret them identically.

### 11.2. Do not manually change letter case

Some default file systems are case-insensitive when looking up names, while others are case-sensitive. Do not write:

```java
String key = path.toString().toLowerCase();
```

and treat it as a universal `Path` normalization. This approach can wrongly merge two genuinely distinct names or be incompatible with locale and provider rules. Use the provider's `Path` comparison rules; if a custom policy is needed, define it explicitly over the application's logical data domain.

### 11.3. Do not confuse `URI` with a path string

`Path.toUri()` provides a representative `URI` per the provider contract, typically represented based on an absolute path for default file system `Path` values. It differs from plain string casting and has different encoding rules.

Values like `file:///...`, `C:\...`, and `docs/notes.txt` are not three freely interchangeable notations. If working with URIs received from the network, you must validate the **scheme/provider** and allowed policy; avoid manually replacing slashes and treating that as a safe parser.

## 12. `Path`, Path Security, and Untrusted Input

Suppose a server receives a file name from a user:

```java
Path root = Path.of("uploads").toAbsolutePath().normalize();
Path candidate = root.resolve(userSuppliedName).normalize();
```

This is **illustrative code**, where `userSuppliedName` is untrusted data. These two statements can produce a path value, but **do not automatically block path traversal attacks**:

- Values like `../outside.txt` can escape the intended directory.
- Absolute values can cause `resolve` to no longer stay under `root` as the programmer assumed.
- Symbolic links inside `root` can lead to external locations during real access.
- Between the check step and the file-open step, path components may be changed by another process (**TOCTOU**, time-of-check vs time-of-use).

### Lexical checks are only one layer of defense

A component-level check might use:

```java
Path candidate = root.resolve(userSuppliedName).normalize();
boolean lexicallyInside = candidate.startsWith(root);
```

`startsWith` inspects **path components**, which is better than `candidate.toString().startsWith(root.toString())` that easily confuses `uploads` with `uploads-old`. Still, the **lexicallyInside** check is not a complete security boundary and **does not validate** actual access permissions.

When paths are untrusted and the system has adversaries capable of modifying directories/links, design according to a threat model: system-controlled roots, permission checks, symbolic link handling, restricting operations via directory handles or APIs like `SecureDirectoryStream` where supported by the provider, and avoiding the assumption that a single `toRealPath` eliminates all race conditions.

**Do not solve the problem by thinking "just calling `normalize` makes it safe"**. `normalize` processes names, not file system security.

### Why is `Files.exists` before opening insufficient?

```java
if (Files.exists(candidate)) {
    // State may change before the actual read/write operation.
}
```

In a multi-process system, an `exists` result is only a point-in-time observation. A file can be deleted or replaced immediately afterward. Let the actual I/O operation report failures and handle `IOException`; when you need to prevent overwriting, use appropriate file creation options such as `StandardOpenOption.CREATE_NEW` per contract, rather than checking `exists` and then creating the file in two non-atomic steps.

## 13. Common Mistakes

| Misconception | Why it is wrong or dangerous | Correct understanding |
| --- | --- | --- |
| "Creating a `Path` creates a file." | `Path.of`/`Paths.get` only creates a path name value | Use `Files` for real I/O |
| Using `Path.of` in a Java 7 compiled project | `Path.of` was added in Java 11 | Use `Paths.get` if Java 7 is the baseline |
| Treating `getFileName()` as proof "it is a file" | It only extracts the final name | Use `Files` to query actual object type |
| Calling `getParent().resolve(...)` on a single name | `getParent()` can be `null` | Check for `null` |
| Confusing `normalize` with `toRealPath` | One is mainly lexical, the other performs I/O and resolves links | Use each for its intended purpose |
| Thinking `toAbsolutePath` guarantees the file exists | It only converts to an absolute path by context | Perform I/O and handle errors if needed |
| Comparing two `Path`s via lowercased strings | Does not fit all providers/case rules | Rely on the `Path` contract |
| Concluding `p.equals(q)` means same physical file | Symlinks/hard links may exist or the file may have changed | Use `Files.isSameFile` when needed and appropriate |
| Treating `resolve(base, userInput)` as a sandbox | Absolute/`..`/symlink inputs can escape scope | Use layered validation and threat modeling |
| Assuming `relativize` always works between absolute and relative | Can throw `IllegalArgumentException` | Use compatible paths |
| Storing `Path.toString()` as a universal cross-OS format | Separators/roots/providers may differ | Define an explicit interchange format |
| Assuming a filename ending in `.txt` is a regular file | It could be a directory, symlink, or nonexistent | Read actual attributes |
| Using `Files.exists` as a lasting guarantee | Observations can race | Perform real I/O and handle errors |
| Relying on `normalize` to handle all symlinks | Does not access the file system | Consider `toRealPath` and security APIs |
| Manually tweaking slashes on paths to operate on them | Does not address provider semantics | Use `Path.resolve` and path name APIs |

## 14. Practice Exercises and Answers

### Exercise 1 — Does creating a path create a file?

```java
Path p = Path.of("data", "archive.zip");
```

**Question:** After the statement above, does `archive.zip` definitely exist?

**Answer:** No. The statement only creates a **`Path` value**. To inspect status at a point in time, you can call `Files.exists(p)`, though the check is still subject to permissions and changing state. Creating a file requires an appropriate I/O call.

### Exercise 2 — Normalization

```java
Path p = Path.of("a", "b", "..", "c", "file.txt");
```

**Question:** What name elements does `p.normalize()` have?

**Answer:** `a/c/file.txt` in illustrative slash notation. Removing `b/..` is lexical processing, **not** checking the file system for a `b` directory.

### Exercise 3 — Relative paths

Given `base = Path.of("a","reports")` and `target = Path.of("a","reports","2026.csv")`, what does `base.relativize(target)` return?

**Answer:** `2026.csv`. Calling `base.resolve(base.relativize(target))` reconstructs `target` in this case.

### Exercise 4 — `resolveSibling`

What location does `Path.of("a","b","old.txt").resolveSibling("new.txt")` represent?

**Answer:** `a/b/new.txt`. It replaces the final name within the same parent directory; it has not renamed a real file.

### Exercise 5 — Two kinds of comparison

Must two paths with different names that reference the same file via a symbolic link have `equals` return `true`?

**Answer:** No. `equals` compares **`Path` values** according to the provider contract. To check whether two paths currently reference the same real file, use an API like `Files.isSameFile` when appropriate, accounting for possible I/O and exceptions.

### Exercise 6 — Absolute paths

Will `Path.of("docs","a.txt").toAbsolutePath()` print the same output on every machine? Does the file need to exist to use this operation?

**Answer:** No: the absolute path depends on the working directory, OS, and provider. `toAbsolutePath` does not require the file to exist. Do not write unit tests asserting a fixed absolute string across multiple environments.

### Exercise 7 — Boundary of `getParent`

What can `Path.of("notes.txt").getParent()` be?

**Answer:** It can be `null`, because a relative path with a single name element has no parent. Check before calling methods on the result.

### Exercise 8 — Prefix checking

Why is `Path.of("root","uploads-old","x").startsWith(Path.of("root","uploads"))` `false`?

**Answer:** `Path`'s `startsWith` compares **name elements**, not character string prefixes. `uploads-old` is not the same component as `uploads`. However, this lexical check is **not enough for a security sandbox** when symlinks or race conditions exist.

### Exercise 9 — When to use `toRealPath`?

In a workflow that needs to determine the real location of an existing file, why is `toRealPath` more appropriate than `normalize`?

**Answer:** `toRealPath` interacts with the file system and can optionally resolve symbolic links, while throwing `IOException` if inaccessible. `normalize` only removes redundant components by name. Even so, a `toRealPath` result is not a guarantee that state will not change in the future.

### Exercise 10 — Java 7 and Java 17

Choose a way to create a `Path` compatible with Java 7 and the concise syntax on Java 17.

**Answer:**

```java
Path compatibleWithJava7 =
        java.nio.file.Paths.get("a", "b", "c.txt");

Path java17Style =
        Path.of("a", "b", "c.txt");
```

Both represent paths in their respective default file systems; `Path.of` has existed only since Java 11, whereas `Paths.get` works from Java 7.

## 15. Checklist for Using `Path` in Real Applications

- [ ] Identified the **`FileSystem`/provider** and input path format.
- [ ] Understood that **creating a `Path` does not create a file** and does not guarantee existence.
- [ ] Selected `Path.of` (Java 11+) or `Paths.get` (Java 7+) according to the supported baseline.
- [ ] Used `resolve`, `relativize`, and `resolveSibling` instead of manual string concatenation when representing paths.
- [ ] Checked `null` possibilities for `getParent` and `getRoot` before further access.
- [ ] Distinguished **relative, absolute, normalized, and real paths**.
- [ ] Did not confuse `Path.equals` value comparison with identifying the **same physical file**.
- [ ] Handled `IOException` and race conditions during I/O; did not rely on `Files.exists` as a permanent guarantee.
- [ ] Applied appropriate **path traversal, symbolic link, permission, and root** policies to user-supplied paths.
- [ ] Did not assume `Path.toString()` strings carry the same meaning across all OSes/providers.
- [ ] Tested the program on supported environments, especially separators, absolute/relative paths, Unicode names, and nonexistent files/paths.

## 16. Summary

`java.nio.file.Path` represents **a path value belonging to a file system**, not a physical file object or an I/O operation. This structure enables semantic path handling via APIs: `resolve` to join, `relativize` to compute relative routes, `getFileName`/`getParent` to inspect, `normalize` to simplify syntax, and `toAbsolutePath` to convert to an absolute path.

When you need to verify real state, switch to **`Files`** operations or `toRealPath` and account for I/O errors. Remember the differences between a **`Path` value**, an **existing file object**, a **real path with symbolic links**, and **untrusted input**. From Java 7 to modern Java, the `Path` interface remains a foundational part of Java NIO.2; using it properly makes file reading/writing code clearer, easier to test, and less tied to OS-specific string concatenation.
