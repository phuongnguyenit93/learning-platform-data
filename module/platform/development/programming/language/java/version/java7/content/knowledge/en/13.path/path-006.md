# `Path` in Java: Creating Relative Paths with `relativize`

## 1. Objective: Creating a Path from a Base Location to a Target Location

In Java applications, we do not always want to store or display **absolute paths**. When creating links between files within the same project, packaging content, displaying resource locations, or moving directories, we often need to know:

> **Standing at path `base`, how do I navigate relatively to reach `target`?**

`java.nio.file.Path` provides the method:

```java
Path relative = base.relativize(target);
```

The result `relative` is a **relative `Path`** that can be combined with `base` via `resolve`. Example on a directory tree:

```text
workspace/
├── docs/
└── assets/
    └── images/
        └── logo.png

base:    workspace/docs
target:  workspace/assets/images/logo.png
relative from base to target: ../assets/images/logo.png
```

Java 17+ syntax:

```java
import java.nio.file.Path;

Path base = Path.of("workspace", "docs");
Path target = Path.of("workspace", "assets", "images", "logo.png");

Path relative = base.relativize(target);
System.out.println(relative);
```

On Linux/macOS, the example prints `../assets/images/logo.png`. On Windows, the separator may be a backslash: `..\assets\images\logo.png`. **The meaning of the components is the same**, while display formatting depends on the provider/operating system.

**Core point:** Call **`base.relativize(target)`**, not the reverse. This method has existed since Java 7 and remains standard API in modern Java. `Path.of(...)` is a factory supported from Java 11; this lesson uses Java 17+ for standalone runnable examples.

## 2. Understanding the Formula `base.relativize(target)` Correctly

### 2.1. `relativize` is the semantic inverse of `resolve`

The two methods form a natural pair:

- `base.relativize(target)`: finds a relative path describing how to go **from `base` to `target`**.
- `base.resolve(relative)`: appends the relative path back onto `base` to reconstruct a path to the target.

With compatible, normalized paths on the same file system:

```java
Path base = Path.of("workspace", "docs");
Path target = Path.of("workspace", "assets", "images", "logo.png");

Path relative = base.relativize(target);
Path reconstructed = base.resolve(relative).normalize();

boolean same = reconstructed.equals(target.normalize());
System.out.println(same); // true
```

This is an **illustrative snippet inside a method**, with `import java.nio.file.Path;`.

**Read `resolve` properly:** `base.resolve(relative)` treats `base` as **the directory path onto which** a child or relative path is appended. If `base` actually points to **a file**, recognize that the appropriate starting point is usually **the directory containing the file**, i.e., `base.getParent()`, not the path to the file itself.

### 2.2. Why does the result contain `..`?

Each `..` component is a step up by **one level** in the path name structure:

```text
base = workspace/docs
             └── go up 1 level → workspace

target = workspace/assets/images/logo.png
                  └── from workspace go down assets/images/logo.png

result = ../assets/images/logo.png
```

`..` is not inherently dangerous, an error, or invalid syntax. It is a valid relative path component, especially when two resources are **siblings** in the directory tree. However, when paths come from untrusted users, `..` must be handled under a security policy because it can allow access outside the intended directory.

### 2.3. `relativize` returns a `Path`, not a URL string

`Path` represents path names within **a file system/provider**. It is not a `URI`, not an HTTP URL, and does not enforce `/` separators across every operating system.

```java
Path relative = base.relativize(target);
String display = relative.toString();
```

If you need to send a path over an external protocol or store it in a format with its own rules, define the corresponding serialization contract. **Do not force every `Path` into a string with `replace("\\", "/")` and treat that as a universal conversion valid for every file system**. The demo program at the end of this lesson replaces separators solely to **normalize display output** for learning purposes, not to perform file access.

## 3. Essential Cases to Master

### 3.1. Target lies directly beneath the base directory

```java
Path base = Path.of("project", "docs");
Path target = Path.of("project", "docs", "java", "guide.md");

Path relative = base.relativize(target);
// java/guide.md  (in Unix-style display)
```

The two paths share the common prefix `project/docs`. The remainder after the prefix is `java/guide.md`, **requiring no `..`**.

### 3.2. Target is a file/directory in a sibling branch

```java
Path base = Path.of("project", "docs");
Path target = Path.of("project", "images", "logo.svg");

Path relative = base.relativize(target);
// ../images/logo.svg
```

Go up from `docs` to `project`, then down into `images/logo.svg`.

### 3.3. Target is a parent directory

```java
Path base = Path.of("project", "docs", "java");
Path parent = Path.of("project");

Path relative = base.relativize(parent);
// ../..
```

Go up two levels from `project/docs/java` back to `project`.

### 3.4. Both paths are equal

```java
Path base = Path.of("project", "docs");
Path same = base.relativize(base);

System.out.println(same.toString().isEmpty()); // true
```

Per the Java API, two equal `Path` objects yield an **empty path**, not a pre-populated `"."` string.

When displaying to users, you **may optionally** render `"."` instead of an empty string to mean "current location". However, distinguish **application-chosen presentation** from the actual value returned by `relativize`.

### 3.5. Target lies across multiple differing branches

```java
Path base = Path.of("root", "a", "b");
Path target = Path.of("root", "c", "d", "file.txt");

// Meaningful result: ../../c/d/file.txt
```

Find the **common portion by name elements**, not character prefixes. `root/a` and `root/archive` are different directories, even though the string `"root/a"` is a character prefix of `"root/archive"`.

**Quick deduction table** (`/` separator used for illustration only):

| `base` | `target` | `base.relativize(target)` |
| --- | --- | --- |
| `a/b` | `a/b/c.txt` | `c.txt` |
| `a/b` | `a/c.txt` | `../c.txt` |
| `a/b/c` | `a` | `../..` |
| `a/b` | `a/b` | empty path |
| `a/b` | `a/b/c/d` | `c/d` |
| `a/b` | `a/d/e` | `../d/e` |

These examples assume both paths share the same provider and relative kind, without unnormalized `..` elements.

## 4. Choosing the Right Starting Point: Directory or File Path?

One of the subtlest mistakes is calling `relativize` from **the path to a file**, and then using the result as though it were "relative to the directory containing the file".

Suppose:

```text
workspace/
├── docs/
│   └── guide.md
└── assets/
    └── logo.svg
```

We want to build a path from **the location of `guide.md`** to `logo.svg` to embed in Markdown. Normally links inside a document are resolved relative to the **directory containing `guide.md`**, without treating `guide.md` as a directory.

**Correct approach:**

```java
Path document = Path.of("workspace", "docs", "guide.md");
Path image = Path.of("workspace", "assets", "logo.svg");

Path relativeLink = document.getParent().relativize(image);
// ../assets/logo.svg
```

If you write:

```java
Path wrongBase = document.relativize(image);
// ../../assets/logo.svg
```

the calculation is still a **valid path transformation** at the name level, yet it computes from `workspace/docs/guide.md` as if that path were a **location you could descend under**. The result is wrong for use as a relative link inside `guide.md`.

**Rule:** If an API needs a path "relative to the directory containing a file", use `file.getParent()`. If the file path has only one name, such as `Path.of("guide.md")`, `getParent()` can return `null`. In that case, explicitly determine the working directory/project root or use `toAbsolutePath().getParent()` per application requirements; do not call `relativize` on `null`.

`Path.resolveSibling(...)` is also handy when replacing a filename in the same directory:

```java
Path renamed = document.resolveSibling("new-guide.md");
// workspace/docs/new-guide.md
```

However, **`resolveSibling` does not replace `relativize`** when computing a relative route to a resource in another branch.

## 5. Calling `normalize()` Before Computing Relative Paths

### 5.1. Why `.` and `..` in inputs cause surprises

`Path.normalize()` returns a new `Path` by removing redundant name elements according to *lexical* semantics. Example:

```java
Path raw = Path.of("workspace", "docs", ".", "..",
                   "assets", "logo.svg");

Path normalized = raw.normalize();
// workspace/assets/logo.svg
```

We want to compute the route from `workspace/docs` to target `workspace/assets/logo.svg`. With normalized input paths:

```java
Path base = Path.of("workspace", "docs").normalize();
Path target = raw.normalize();

Path relative = base.relativize(target);
// ../assets/logo.svg
```

Normalization makes results readable and round-trip checks easy to understand. Especially when inputs are built through multiple `resolve` steps, strip unnecessary `.` and `folder/..` elements **if lexical normalization fits the application's semantics**.

### 5.2. `normalize()` does not access the file system

`normalize()` does not require a real file or directory to exist. It operates on **path name structure**.

**However, there is an important symlink warning:** If `folder` is actually a symbolic link, lexically collapsing `folder/..` **can change the actual file pointed to** compared to stepping through the symlink at runtime. The Java API explicitly highlights this case.

Therefore:

- For paths used to compute internal links by name structure without needing symlink traversal, `normalize` is usually appropriate.
- For paths representing **real resources with symlinks**, never claim `normalize` means "symlinks have been resolved".
- When you need the **real physical path** of an existing file/directory, use `toRealPath(...)` per contract and handle `IOException`. That method can check existence and resolve links per options, which is fundamentally different from `normalize`.

### 5.3. Normalization does not automatically decide which paths are trustworthy

`normalize()` can eliminate `..`, yet **does not guarantee** the normalized path stays inside a directory permitted by the program.

```java
Path root = Path.of("workspace").toAbsolutePath().normalize();
Path outside = root.resolve(Path.of("..", "secret.txt")).normalize();

System.out.println(outside.startsWith(root)); // false in this example
```

This is a simple **lexical containment** check, not a complete sandbox mechanism. Symlinks, race conditions, and permissions must be handled separately (see section 11).

## 6. Two `Path`s Must Be Compatible in Absolute/Relative Kind and File System

### 6.1. Mixing a relative path with an absolute path

This is a common mistake:

```java
Path base = Path.of("workspace", "docs");          // relative
Path target = Path.of("workspace", "assets");       // relative
Path absoluteTarget = target.toAbsolutePath();     // absolute

// base.relativize(absoluteTarget); // IllegalArgumentException
```

Per the Java API, **a relative path cannot be constructed if one side has a root and the other does not**. With the default file system, mixing relative and absolute as above causes `relativize` to throw `IllegalArgumentException`.

**How to handle it:** consistently choose one of two options:

```java
// Option A: both relative
Path linkA = base.normalize().relativize(target.normalize());

// Option B: both absolute
Path linkB = base.toAbsolutePath().normalize()
        .relativize(target.toAbsolutePath().normalize());
```

When data arrives from different layers, do not call `toAbsolutePath()` on one side and forget the other. Relative paths converted to absolute use the process's working directory per provider rules; both must share **the same logical origin** for the application.

### 6.2. Both being absolute does not always mean they can be relativized

Two absolute paths may reside on **two incompatible roots**. For example, on Windows, a path on drive `C:\` and another on drive `D:\` typically **cannot** produce a relative path using `..` from one drive to the other. UNC shares and other file system providers also have their own rules.

In Java, whether two absolute paths with roots can be relativized is documented as **implementation-dependent**; therefore, never write algorithms assuming "any two absolute paths can always be relativized".

```java
static Path tryRelative(Path base, Path target) {
    try {
        return base.relativize(target);
    } catch (IllegalArgumentException ex) {
        // Real policy might return an error message,
        // return the absolute target, or use a URI per contract.
        throw new IllegalArgumentException(
                "Paths are not relativizable in this filesystem", ex);
    }
}
```

This is an **illustrative method** inside a class with `import java.nio.file.Path`. If the output format **strictly requires** a relative path, report an error or relocate the file rather than silently storing an absolute path instead.

### 6.3. Do not mix `Path`s from different file system providers

A `Path` may come from the default file system, a ZIP/JAR file system, or a custom provider. Two objects with identical text directory names might not share the same **file system**.

For example, an application might open a ZIP file system:

```java
// A Path belonging to a ZIP file system is not necessarily compatible
// with Path.of(...) belonging to the default file system.
```

Before relativizing paths from multiple sources, ensure they belong to the same file system/provider and that the calculation is valid. Do not replace `Path` with manually concatenated strings to work around incompatibility: doing so only produces **strings**, without proving they refer to a valid file in the target file system.

### 6.4. `Path.of(...)` and writing separators

`Path.of("workspace", "docs", "guide.md")` lets the provider build the path using the system separator. This is readable and avoids manually typing `/` or `\`.

`Path.of(...)` was added in Java 11, while **`Path.relativize(...)` has existed since Java 7** and remains supported. In Java 17+ code, using `Path.of` is the modern style rather than reverting to older APIs.

## 7. Relative Paths Do Not Check File Existence

`Path.relativize` is a **path name calculation**. It does not:

- Open files.
- Check whether directories/files exist.
- Check read/write permissions.
- Check whether a component is a symbolic link.
- Copy or move files.
- Automatically detect the application's allowed root.

```java
Path base = Path.of("__folder_not_created_123__");
Path target = base.resolve("missing.txt");

Path relative = base.relativize(target);
System.out.println(relative); // missing.txt
```

This code is valid **even if the directory and file do not exist**. Therefore, do not use `relativize` as a file existence check.

To work with real files, `java.nio.file.Files` provides operations like `Files.exists`, `Files.readString`, `Files.copy`, `Files.move`, etc. Use them per requirement, keeping race conditions in mind when checking existence before acting.

### 7.1. A result with `..` is not a file system operation

`base.relativize(target)` might return `../images/pic.png`. It **only returns a `Path` object**; it moves, deletes, or reads no files. Data effects only occur when the caller actually passes this path into I/O APIs or sends it to another system.

This is why `relativize` is well-suited for generating **link paths** or metadata without scanning the entire file tree.

## 8. Complete Java 17+ Program, Output Independent of OS Separators

The program below verifies:

1. The relative route from `workspace/docs` to `workspace/assets/images/logo.png`.
2. Calling `resolve + normalize` properly reconstructs the target path.
3. Paths to child files, identical paths, and paths containing `.`/`..`.
4. The difference between computing from the **containing directory** vs computing from the **file path itself**.
5. Compatible absolute/absolute pairs, and failure when mixing absolute and relative.
6. Lexical `startsWith(root)` checks and that `relativize` needs no existing files.
7. Assertions that fail the program if key outcomes are wrong.

File **`PathRelativizeDemo.java`**:

```java
import java.nio.file.Path;

public final class PathRelativizeDemo {

    // Only for portable demo printing; DO NOT use for file operations.
    static String portable(Path path) {
        return path.toString().replace('\\', '/');
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Path base = Path.of("workspace", "docs");
        Path target = Path.of(
                "workspace", "assets", "images", "logo.png");

        Path relative = base.relativize(target);

        System.out.println("base=" + portable(base));
        System.out.println("target=" + portable(target));
        System.out.println("relative=" + portable(relative));
        System.out.println("resolved="
                + portable(base.resolve(relative).normalize()));
        System.out.println("roundTrip="
                + base.resolve(relative).normalize()
                    .equals(target.normalize()));

        System.out.println("nested=" + portable(
                base.relativize(Path.of(
                        "workspace", "docs", "java", "guide.md"))));

        System.out.println("sameEmpty="
                + base.relativize(base).toString().isEmpty());

        Path raw = Path.of("workspace", "docs", ".", "..",
                "assets", "logo.svg");
        System.out.println("normalizedTarget="
                + portable(raw.normalize()));
        System.out.println("normalizedRelative="
                + portable(base.normalize().relativize(raw.normalize())));

        Path file = Path.of("workspace", "docs", "guide.md");
        Path image = Path.of("workspace", "assets", "logo.svg");

        System.out.println("fromFileParent=" + portable(
                file.getParent().relativize(image)));
        System.out.println("fileAsBase=" + portable(
                file.relativize(image)));

        Path absoluteBase = base.toAbsolutePath().normalize();
        Path absoluteTarget = target.toAbsolutePath().normalize();

        System.out.println("absoluteRelative="
                + portable(absoluteBase.relativize(absoluteTarget)));

        boolean rejected = false;

        try {
            base.relativize(target.toAbsolutePath());
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        System.out.println("mixedKindsRejected=" + rejected);

        Path sandbox = Path.of("workspace")
                .toAbsolutePath().normalize();
        Path inside = sandbox.resolve(
                Path.of("assets", "logo.svg")).normalize();
        Path outside = sandbox.resolve(
                Path.of("..", "secret.txt")).normalize();

        System.out.println("insideRoot="
                + inside.startsWith(sandbox));
        System.out.println("outsideRoot="
                + outside.startsWith(sandbox));

        System.out.println("noExistenceCheck=" + portable(
                Path.of("__no_such_root_123__").relativize(
                    Path.of("__no_such_root_123__", "x.txt"))));

        check(portable(relative).equals(
                "../assets/images/logo.png"), "relative");
        check(base.resolve(relative).normalize()
                .equals(target.normalize()), "round trip");
        check(rejected && !outside.startsWith(sandbox), "guards");

        System.out.println("checks=PASS");
    }
}
```

Compile and run with JDK 17+:

```bash
javac -encoding UTF-8 PathRelativizeDemo.java
java PathRelativizeDemo
```

**Exact stdout of the program:**

```text
base=workspace/docs
target=workspace/assets/images/logo.png
relative=../assets/images/logo.png
resolved=workspace/assets/images/logo.png
roundTrip=true
nested=java/guide.md
sameEmpty=true
normalizedTarget=workspace/assets/logo.svg
normalizedRelative=../assets/logo.svg
fromFileParent=../assets/logo.svg
fileAsBase=../../assets/logo.svg
absoluteRelative=../assets/images/logo.png
mixedKindsRejected=true
insideRoot=true
outsideRoot=false
noExistenceCheck=x.txt
checks=PASS
```

### 8.1. Explaining key output lines

- `relative=../assets/images/logo.png`: goes up one level and down into the `assets/images` branch.
- `resolved=workspace/assets/images/logo.png` and `roundTrip=true`: `resolve/normalize` reconstructs the exact target path name in the example.
- `nested=java/guide.md`: target is directly under base so there is no `..`.
- `sameEmpty=true`: two equal paths yield an empty path.
- `normalizedTarget` and `normalizedRelative`: strips `.` and `docs/..` before producing the result.
- `fromFileParent=../assets/logo.svg`: link computed from the directory containing the file; `fileAsBase=../../assets/logo.svg` shows why using the file path itself as base yields an unwanted result.
- `absoluteRelative=../assets/images/logo.png`: when both paths are converted to absolute under the same root, the relative components remain the same in this case.
- `mixedKindsRejected=true`: Java rejects an incompatible relative path and absolute path pair.
- `insideRoot=true`, `outsideRoot=false`: **lexical** containment check via `Path.startsWith`; not a safety guarantee against symlinks.
- `noExistenceCheck=x.txt`: `relativize` operates on path expressions without requiring real files.
- `checks=PASS`: all main assertions passed.

The `portable` helper is only for **readable demo output** on both Windows and Unix. In application code, keep the original `Path` object when calling `Files`, `resolve`, `relativize`, and other APIs; avoid converting to strings without a clear reason or contract.

## 9. Distinguishing `relativize`, `resolve`, `normalize`, and `toRealPath`

| API | Question the API answers | Accesses file system? |
| --- | --- | --- |
| `base.relativize(target)` | What relative route goes from `base` to `target`? | Not required |
| `base.resolve(child)` | How do I append another path onto `base`? | Not required |
| `path.normalize()` | How are redundant `.`/`..` elements removed structurally? | No |
| `path.toAbsolutePath()` | How is the path represented in absolute form per provider/environment? | Not a file validation op; resolution may depend on environment |
| `path.toRealPath()` | What is the real path name of an existing file/directory? | **Yes**, may throw `IOException` |
| `Files.isSameFile(a,b)` | Do two paths point to the same real file? | May access file system, may throw `IOException` |

This difference determines **when to use which API**.

### 9.1. `relativize` does not guarantee two paths point to the same real file

A `Path` can contain only names, with no physical object. Even when both paths exist, symlinks can make a path containing `..` after `resolve` lead somewhere unexpected. The `Path.relativize` documentation **explicitly notes that mapping to the same file when symlinks exist is implementation-dependent**.

If business logic needs to confirm **the same real file**, consider `Files.isSameFile` or `toRealPath` as appropriate given existence and permissions. Do not infer physical equivalence merely because normalized `Path` strings look identical.

### 9.2. `normalize` does not recognize symbolic links

Example on a file system with symlinks:

```text
real/
  photos/
  reports/

alias -> real/photos  (symlink, illustrative)
```

A path containing `alias/..` can have a different meaning from lexically stripping `alias/..`, depending on how the OS/provider traverses symlinks. Therefore, **a shorter lexical result does not imply a verified physical route**.

If symlinks exist, clarify the requirement: generating a **relative link by name** or finding a **route from one real resource to another real resource**.

### 9.3. File paths and web URIs differ

`Path.relativize` is an API on `java.nio.file.Path`, not `java.net.URI.relativize`. URIs have their own scheme, authority, and escaping syntax. For HTML/Markdown links wanting `/`, URL segments must be encoded properly per URI/URL contract; `Path.toString()` should not be treated as a portable URL across operating systems.

## 10. Practical Application: Storing Link Paths in a Project

Suppose a documentation generator has:

```text
site/
├── docs/
│   ├── intro.md
│   └── advanced/
│       └── setup.md
└── media/
    └── diagrams/
        └── architecture.png
```

Document `intro.md` needs to reference an image:

```java
Path page = Path.of("site", "docs", "intro.md");
Path picture = Path.of(
        "site", "media", "diagrams", "architecture.png");

Path relative = page.getParent().relativize(picture);
// ../media/diagrams/architecture.png
```

In Markdown links, paths are usually presented using the `/` separator. Still, **converting a `Path` into a relative URL** requires considering special-character encoding and target format rules. This example shows how to compute **name elements** first; it does not claim every `Path.toString()` string is a valid URL.

### 10.1. Storing paths in configuration and packaging projects

If configuration must travel along with a directory, you can store paths relative **to an application-defined root**:

```java
Path projectRoot = Path.of("site");
Path target = Path.of(
        "site", "media", "diagrams", "architecture.png");

Path stored = projectRoot.relativize(target);
// media/diagrams/architecture.png
```

Later, in another environment:

```java
Path newRoot = Path.of("copied-site");
Path restored = newRoot.resolve(stored).normalize();
// copied-site/media/diagrams/architecture.png
```

This is useful when **synchronizing relative structures** across environments. However, if actual configuration contains paths to external drives, different roots, or different file system providers, do not assume a relative path can always be constructed.

**Important convention:** Always document **what the base means** ("relative to project root", "relative to the file containing the link", etc.) in the contract. A string `../media/architecture.png` is incomplete without knowing where it starts from.

### 10.2. Displaying shorter paths for logs/CLI

When a file sits under the project root, logs can print a relative path instead of a long local machine path:

```java
Path root = Path.of("site").toAbsolutePath().normalize();
Path output = root.resolve("docs/intro.md").normalize();

if (output.startsWith(root)) {
    System.out.println(root.relativize(output));
}
```

This is **illustrative inside a method**. `startsWith(Path)` compares **Path components**, not simply `String.startsWith`. `root.relativize(output)` produces a shorter name and avoids writing full local paths to logs unnecessarily.

However, if files contain symlinks or inputs come from untrusted sources, the check above is strictly **lexical**; it should not be used alone as a safe file access guarantee.

### 10.3. Recomputing links between files after moving a directory tree

When both base and target reside under a parent directory that is moved intact, the relative path between them usually preserves its logical structure. However, if only one branch is moved or directories are renamed, relative paths may need recalculation. Thus, **storing relative paths helps portable projects**, rather than making every relative path automatically invariant to every structural change.

## 11. Security: `relativize` Is Not an Anti-Path-Traversal Tool

Generating relative paths and **restricting file access** are two separate problems.

Suppose an application lets users download files from an `uploads` root. An input like `../private/secret.txt` can escape root if the application appends and accesses it without controls. `relativize` **can validly emit `..` semantically**, because it was not designed as a security validator.

### 11.1. Checking prefixes at the `Path` level, not string level

For trusted data and **lexical** checking needs, an initial setup:

```java
Path root = Path.of("uploads")
        .toAbsolutePath().normalize();

Path candidate = root.resolve(userSuppliedPath).normalize();

if (!candidate.startsWith(root)) {
    throw new SecurityException("Path escapes allowed root");
}
```

This is an **illustrative snippet**; `userSuppliedPath` has type `Path` and must be sanitized/constrained per contract before I/O. `startsWith(Path)` distinguishes **path components**; `String.startsWith` can confuse `/data/app` with `/data/app-backup`.

You must also decide whether **absolute paths** from users are allowed: per `Path.resolve`, if the argument is already absolute, the result can be the argument itself rather than joined under `root`. Input `isAbsolute()` checks and containment must align with policy.

### 11.2. Lexical checks cannot block all symlink escapes

If `uploads/link` is a symbolic link leading to an external directory, a path named `uploads/link/file.txt` still starts with `root` lexically, yet actually accesses outside `root`.

For **existing** paths, you can call `toRealPath()` on root and candidate to inspect the real path after resolving symlinks, while handling `IOException`. Even this **does not eliminate all race conditions**: files/symlinks can change between check time and open time.

When handling untrusted paths in environments prone to concurrent modifications, design safe file opening per provider, OS permissions, and appropriate mechanisms (e.g., `SecureDirectoryStream` on supporting file systems) rather than treating `normalize`/`relativize` as a sandbox.

### 11.3. Do not ban all `..` if the application needs valid links

For a Markdown generator, `../images/logo.svg` is a valid relative route. Banning all `..` would break link generation.

For an endpoint serving files **strictly within uploads**, `..` must be controlled against root and real paths. **Same notation, different policies depending on purpose.**

## 12. Diagnosing Errors by Scenario

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Result contains `..` | Two paths lie on different branches | Normal; verify whether base is correct |
| Result has too many `..` | Used file path as base instead of containing directory | `file.getParent().relativize(target)` |
| `IllegalArgumentException` | Mixed absolute/relative, incompatible roots/providers | Align path kinds and verify file system |
| `relativize` succeeds yet file doesn't exist | It is a name operation, does no I/O | Use `Files` when real-file verification is needed |
| `base.resolve(relative)` does not equal raw target | Contains `.`/`..` or unnormalized paths | Compare `normalize`d Paths when appropriate |
| Result prints `\` on Windows | File-system separator differs from Unix | Keep Path; normalize display only if needed |
| Result is an empty path | Both paths are equal | Display `"."` in UI if desired |
| Used `String.startsWith` to check root | Compares characters rather than Path components | Use `Path.startsWith(Path)` |
| Real resource differs with symlinks | `normalize`/`relativize` process names per provider | Check real paths/ownership when needed |
| Thought `Path.relativize` returns a ready-to-use URL | Path and URI have different contracts | Convert explicitly for target format |
| Stored relative path without base contract | Later callers don't know what to resolve against | Document a fixed base in configuration |
| Mixed ZIP file system path with default file system | Different providers/roots | Process within same provider or another format |

## 13. Testing `relativize` Accurately

A good test suite should verify **results and round-trip relationships**, rather than comparing strings for a single OS.

### 13.1. Testing with positions in a directory tree

Create **virtual paths in memory**, without creating physical files:

```java
Path base = Path.of("a", "b");
Path child = Path.of("a", "b", "c.txt");
Path sibling = Path.of("a", "d.txt");

assert base.relativize(child).equals(Path.of("c.txt"));
assert base.relativize(sibling)
        .equals(Path.of("..", "d.txt"));
```

This is an **illustrative snippet**, not a standalone program; Java's `assert` keyword requires running the JVM with `-ea` for assertions to execute. In real unit tests, use JUnit assertions or a `check` helper that actively throws `AssertionError` as in section 8's program.

Comparing with `Path.of("..", "d.txt")` instead of the string `"../d.txt"` generally avoids separator differences between Windows and Linux.

### 13.2. Testing same path, parent/child, sibling, and normalized paths

Cover:

- `base == target` → empty path.
- Target is a direct child of base → child name.
- Target is nested several levels deep → multi-level descending path.
- Target is in another branch → contains `..`.
- Target is a parent directory → one or more `..`.
- Base given as a file path → verify `getParent()` is used.
- Target contains `.`, `..` → clarify contract on whether to normalize first.
- Both absolute → works under compatible roots.
- One absolute, one relative → verify error.
- Paths on different roots/providers → verify fallback policy per supported environment.

**Do not hardcode roots like `C:\` in tests meant to run on Linux**, and do not assume `Path.toString()` always uses `/`.

### 13.3. Testing does not equate to symlink testing

Unit tests with `Path.of` verify path name computations. If the application has symlink requirements, add **integration tests** on a real file system with symlinks/permissions controlled by the test environment, skipping/adapting when the provider does not support symlinks. Avoid creating arbitrary symlinks outside test directories or requiring unnecessary administrator privileges.

## 14. Self-Check Questions

**Question 1.** Given `base = a/b` and `target = a/c.txt`, what does `base.relativize(target)` yield?  
**Answer:** `../c.txt`: up from `b` to `a`, then to `c.txt`.

**Question 2.** Is `target.relativize(base)` equivalent to `base.relativize(target)`?  
**Answer:** No. Reversing the order swaps origin and destination, producing a completely different path.

**Question 3.** A Markdown file at `docs/guide.md` wants to embed image `images/logo.svg` in a sibling branch; what base should be used?  
**Answer:** The directory containing the document, e.g., `Path.of("docs","guide.md").getParent()`, against the image path from the same origin. Do not treat `guide.md` as a directory to resolve from.

**Question 4.** When two paths are equal, does `relativize` return `"."` or an empty string?  
**Answer:** Per the Java API, it returns an **empty path**. An application can display `"."` if desired, which is a presentation choice.

**Question 5.** Why can `relativeBase.relativize(absoluteTarget)` throw an error?  
**Answer:** Because one side has no root while the other has a root. Java cannot construct a valid relative path under this rule.

**Question 6.** Does `normalize()` guarantee a path does not escape root or traverse a symlink?  
**Answer:** No. It is a structural name transformation, without checking real paths or permissions.

**Question 7.** Does `Path.relativize` check whether target exists?  
**Answer:** No. It performs no I/O and can compute relative paths for nonexistent filenames.

**Question 8.** To verify a computed link is correct, what formula can you check?  
**Answer:** For compatible paths, check `base.resolve(base.relativize(target)).normalize().equals(target.normalize())`, while recognizing lexical and symlink limitations.

**Question 9.** On Windows, is the result `..\assets\logo.png` wrong because it lacks `/`?  
**Answer:** No. `Path.toString()` uses the provider's representation. For file system operations, keep the `Path` object rather than comparing raw strings.

**Question 10.** Can `relativize` be used as the sole mechanism to block path traversal?  
**Answer:** No. It can validly emit `..` and does not detect symlinks, race conditions, or permissions. Security requires checking roots and real paths/OS contracts per scenario.

## 15. Project Application Checklist

- [ ] Clearly distinguish whether `base` is a **directory** or a path to a file.
- [ ] Call `base.relativize(target)` in the right order.
- [ ] Use `Path` objects instead of manually counting `../` with strings.
- [ ] Both paths share compatible relative/absolute kind and provider for relativizing.
- [ ] Use `normalize()` only when aligned with lexical requirements and after considering symlinks.
- [ ] Verify correctness via `base.resolve(relative).normalize()` when appropriate.
- [ ] For links from files, use `getParent()` and handle possible `null`.
- [ ] Document the root against which relative paths are interpreted.
- [ ] Do not treat `relativize` as a file existence check.
- [ ] Do not use `relativize` in place of access control, symlink handling, or path traversal defense.
- [ ] Test child/sibling/parent/same, mixed absolute-relative, and normalized cases.
- [ ] Convert `Path` results to URLs/strings only after the target format and separator rules are defined.
- [ ] Avoid tests tied to Windows drives, separators, or specific working directories.

## 16. Conclusion and Official Documentation

**`Path.relativize(target)` computes a relative path from a base `Path` to a target `Path`.** It pairs naturally with `resolve`, allowing links between resources to be described without hardcoding their absolute locations.

Three things determine implementation quality:

1. **Right starting point:** from a directory or the directory containing a file, without mistaking the file itself for a directory.
2. **Right path kinds:** relative and absolute must be compatible; roots and providers must allow relativizing. Normalize lexically when appropriate.
3. **Right trust boundaries:** relativizing path names does not equate to checking file existence, resolving symlinks, or granting access permissions.

### Official Oracle Documentation Still Applicable

- [Java SE 17 API — `java.nio.file.Path`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): `relativize`, `resolve`, `normalize`, `getParent`, `toAbsolutePath`, `toRealPath`, and root/provider rules.
- [Java SE 17 API — `java.nio.file.Files`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): APIs for performing I/O, `isSameFile`, `exists`, and handling real resources.
- [Java SE 17 API — `java.nio.file.SecureDirectoryStream`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SecureDirectoryStream.html): directory-stream-based operations capable of reducing certain race conditions on supporting file systems.
- [Java SE 17 API — `java.nio.file.Path.of`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html#of(java.lang.String,java.lang.String...)): creating paths per provider on Java 17+.
