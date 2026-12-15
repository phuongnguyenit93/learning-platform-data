# Java 7 — Path: Joining with resolve, resolveSibling

## 1. Lesson Objective

`java.nio.file.Path` is an abstraction representing **a path to a file or directory** in a `FileSystem`. It was introduced with NIO.2 in Java 7 and remains the standard API, widely used in Java 17+.

The two most easily confused methods when joining paths are:

- **`resolve(other)`:** appends `other` **to the end of the current Path** as if the current Path were a directory. Commonly used to build child paths, such as `directory.resolve("report.csv")`.
- **`resolveSibling(other)`:** appends `other` **against the parent directory** of the current Path, conceptually replacing the final name component with another name or path. Commonly used to build sibling paths such as backup files, renamed files, or another directory under the same parent.

Example:

```java
Path directory = Path.of("workspace", "reports");
Path source = directory.resolve("report.txt");

Path child = directory.resolve("summary.csv");
Path sibling = source.resolveSibling("report.bak");
```

This is a **snippet to be placed inside a method** after `import java.nio.file.Path;`. On a system using `/` to separate components, `child` represents `workspace/reports/summary.csv` and `sibling` represents `workspace/reports/report.bak`.

**Most important point:** These two joining operations are primarily **operations on Path objects**; they do not create files, open directories, or move/rename files on disk. To work with real data, you must use APIs such as `Files.createDirectories`, `Files.copy`, `Files.move`, `Files.readString`, etc. with appropriate permissions and exception handling.

In this lesson, the main example runs on JDK 17+ and produces consistent output between Windows and Linux/macOS by normalizing **separators only when printing logs**. Do not modify the real Path to force the OS to use `/`.

## 2. Path Is a Path Object, Not Manually Concatenated Strings

The declaration:

```java
Path base = Path.of("workspace", "reports");
```

creates a **relative** Path consisting of two components: `workspace` and `reports`. On Windows, its string representation may be `workspace\reports`; on Linux/macOS, it may be `workspace/reports`. Both represent the same **relative** structure in the corresponding environment's default file system.

**Distinctions:**

- A `Path` can be **relative** (e.g., `reports/2026.csv`) or **absolute** (e.g., `/srv/reports/2026.csv` on UNIX systems, or `C:\reports\2026.csv` on a Windows system).
- `Path.of(...)` and `Paths.get(...)` create Path objects according to the provider's syntax.
- `Path.of(...)` appeared in **Java 11**; if maintaining Java 7 code in the historical sense, `Paths.get(...)` is the equivalent API available since Java 7. In Java 17+ code, use `Path.of(...)` where appropriate.
- `Path` only describes a location; **it does not guarantee that the file/directory exists**. `Files.exists(path)` or specific I/O operations actually interact with the file system.
- A `Path` object is **immutable**, meaning joining operations return a resulting Path without modifying the original object.

An example that is clearer than string concatenation:

```java
Path report = Path.of("data", "reports").resolve("annual.csv");
```

instead of:

```java
String reportName = "data" + "/" + "reports" + "/" + "annual.csv";
```

The second snippet is just a string; it has no awareness of roots, name elements, file system-specific separators, or how providers parse paths. When building file system paths, prefer `Path` and its methods.

## 3. API Signatures to Remember

Methods on `java.nio.file.Path`:

```java
Path resolve(Path other);
Path resolve(String other);

Path resolveSibling(Path other);
Path resolveSibling(String other);
```

These are **abbreviated signatures for learning**, not code you need to redeclare.

The `String` overloads convert the string name/path to a `Path` using the receiver's file system and then perform the corresponding join. The `Path` overloads are useful when you already have a Path or want to join multiple components that were explicitly constructed.

Two quick rules of thumb:

```text
base.resolve(other)          ≈ base / other

file.resolveSibling(other)   ≈ file.getParent() / other
                               if file has a parent
```

The `/` symbol here is a **structural illustration**, not a Java operator. The second line has an important exception: if `file.getParent() == null`, `resolveSibling(other)` returns `other` itself (see section 6).

Cases where `other` is absolute or has special root components must be understood per the `Path` contract; `resolve` cannot be treated as "concatenating two Strings" in all situations.

## 4. resolve(): Joining a Child Path from a Base Directory

### 4.1. Basic mechanism

```java
Path directory = Path.of("workspace", "reports");
Path file = directory.resolve("summary.csv");
```

If `other` is relative and has no special root component, `resolve` returns a path containing `directory`'s components followed by `other`'s components. Using `/` notation, the result is:

```text
workspace/reports/summary.csv
```

The method **does not check whether `workspace/reports` is actually a directory**. It merely treats the current Path as the base for joining. If the current Path points to a real file, `file.resolve("nested.txt")` still builds a Path with structure `file/nested.txt`; errors will only occur during subsequent I/O operations.

### 4.2. Joining a Path with multiple components

```java
Path root = Path.of("workspace", "reports");
Path nested = root.resolve(Path.of("2026", "q1.csv"));
```

The resulting structure is:

```text
workspace/reports/2026/q1.csv
```

You can also chain calls:

```java
Path nested = root.resolve("2026").resolve("q1.csv");
```

The component-wise result is equivalent when `other` consists only of ordinary relative components. Chaining is useful when each level is computed from a separate value.

### 4.3. resolve() does not automatically normalize dots

```java
Path root = Path.of("workspace", "reports");
Path raw = root.resolve("..").resolve("private.txt");

System.out.println(raw.normalize());
```

This is a snippet inside a method. `raw` still contains the `..` component right after joining. `normalize()` removes redundant components according to the provider's *lexical* rules, e.g., yielding structure `workspace/private.txt`. **`resolve()` does not call `normalize()` automatically.**

If the Path involves symbolic links, removing `..` in the path string can change which file it points to; therefore, `normalize()` must not be treated as a physical security check against the file system.

### 4.4. resolve() receiving an absolute Path

Per the `Path.resolve(Path)` contract, if `other.isAbsolute() == true`, then **the result is `other`**, without appending onto `base`.

```java
Path base = Path.of("workspace", "reports");
Path absolute = base.toAbsolutePath().getRoot().resolve("fixed.txt");

System.out.println(base.resolve(absolute).equals(absolute)); // true
```

This is a snippet inside a method. `getRoot()` from an absolute path of the default file system in this example produces a suitable root; the goal is testing behavior, not printing the actual drive or working directory.

**Design consequence:** if you accept a path from a user and call `trustedRoot.resolve(userSuppliedPath)`, an **absolute** input can **completely replace `trustedRoot`**. Do not treat `resolve` as a mechanism that automatically confines all child paths under a safe root.

Beyond fully absolute paths, some providers (especially Windows with drive-relative or root-relative syntax) have Path types that carry a root without being fully absolute. Javadoc states that resolving this kind **is implementation-dependent**; do not apply POSIX assumptions to every provider.

## 5. resolveSibling(): Joining from the Parent Directory

### 5.1. Replacing a filename in the same directory

```java
Path source = Path.of("workspace", "reports", "report.txt");
Path backup = source.resolveSibling("report.bak");
```

In this relative path example:

```text
source = workspace/reports/report.txt
backup = workspace/reports/report.bak
```

Place it next to `resolve` to see the difference:

```java
Path child = source.resolve("report.bak");
Path sibling = source.resolveSibling("report.bak");
```

Result in `/` notation:

```text
child   = workspace/reports/report.txt/report.bak
sibling = workspace/reports/report.bak
```

Because `resolve` treats **all of `source`** as the base directory, whereas `resolveSibling` takes **`source`'s parent** as the base. If `source` represents a file, `resolve("...")` is rarely what you want when renaming a file; use `resolveSibling`.

### 5.2. `other` does not have to be just a single filename

```java
Path source = Path.of("workspace", "reports", "report.txt");
Path archived = source.resolveSibling(Path.of("archive", "report.txt"));
```

The result is `workspace/reports/archive/report.txt` (in `/` form). Here `other` is a **two-component relative path**, joined from `source`'s parent. Thus the accurate description of `resolveSibling` is **resolve `other` against parent**, rather than "only replace the filename".

### 5.3. The current Path can be a directory

```java
Path directory = Path.of("workspace", "drafts");
Path otherDirectory = directory.resolveSibling("final");
```

The result corresponds to `workspace/final`. `resolveSibling` works for **any Path**, without requiring the Path to have a file extension, be a real file, or exist.

### 5.4. An absolute argument still wins

When `other` is absolute, `source.resolveSibling(other)` returns `other`. Do not use this method as a mechanism to constrain input paths: it has the same "absolute input escapes root" risk as `resolve`.

## 6. Special Cases: `parent == null`, Empty Path, and Root

### 6.1. No parent: resolveSibling returns other

Per Javadoc, if the receiver **has no parent**, `resolveSibling(other)` returns `other` itself. Example:

```java
Path simple = Path.of("report.txt");
Path renamed = simple.resolveSibling("renamed.txt");

System.out.println(renamed); // renamed.txt
```

This is a snippet inside a method. `simple.getParent() == null` because there is only one relative name element, so the method cannot join against a nonexistent parent. It simply returns the argument `renamed.txt`.

Beginners sometimes expect the result to be `./renamed.txt`. As an address in the working directory, the two representations might point to the same location, but **the object returned per API rules** is `other` itself.

### 6.2. `resolve` with an empty path

Per contract, if `other` is an **empty Path**, `base.resolve(other)` returns `base`.

```java
Path base = Path.of("workspace", "reports");
Path unchanged = base.resolve(Path.of(""));

System.out.println(unchanged.equals(base)); // true
```

This is a snippet inside a method. `Path.of("")` is used as an empty Path example; it is **not null**.

### 6.3. `resolveSibling` with an empty path

This case is easy to overlook:

```java
Path file = Path.of("workspace", "reports", "report.txt");
Path parent = file.resolveSibling(Path.of(""));
```

Per Javadoc, the result of `resolveSibling(empty Path)` is the **parent of `file`** if one exists; in the example above, `workspace/reports`. If the receiver has no parent, the result is an **empty Path**. This is not a good replacement for `getParent()` in clear code, but it is a property to understand if the argument might be empty.

### 6.4. Root-only Path

A Path representing just the file system root may have no parent, so `resolveSibling(other)` may simply return `other`. When working with roots, check `getParent()` and business logic rather than assuming every Path has a parent.

## 7. Complete Java 17+ Program, Without Creating Files

The following program only creates and compares **Path objects**, without creating files or writing to disk. It uses the `portable` method to convert `\` to `/` **solely when printing to the screen**, giving stdout the same structure on Windows and Linux/macOS (with typical default file systems).

Create the file **`PathComposeDemo.java`**:

```java
import java.nio.file.Path;

public class PathComposeDemo {
    private static String portable(Path path) {
        return path.toString().replace('\\', '/');
    }

    public static void main(String[] args) {
        Path directory = Path.of("workspace", "reports");
        Path source = directory.resolve("report.txt");

        System.out.println("resolve name = " +
                portable(directory.resolve("summary.csv")));
        System.out.println("resolve nested = " +
                portable(directory.resolve(Path.of("2026", "q1.csv"))));
        System.out.println("resolve chained = " +
                portable(directory.resolve("2026").resolve("q1.csv")));

        System.out.println("sibling file = " +
                portable(source.resolveSibling("report.bak")));
        System.out.println("sibling nested = " +
                portable(source.resolveSibling(Path.of("archive", "report.txt"))));
        System.out.println("no parent = " +
                portable(Path.of("report.txt").resolveSibling("renamed.txt")));

        Path absolute = directory.toAbsolutePath().getRoot().resolve("fixed.txt");
        System.out.println("absolute replaces base = " +
                directory.resolve(absolute).equals(absolute));
        System.out.println("absolute sibling = " +
                source.resolveSibling(absolute).equals(absolute));
        System.out.println("empty keeps base = " +
                directory.resolve(Path.of("")).equals(directory));

        Path withParentTraversal = directory.resolve("..").resolve("private.txt");
        System.out.println("before normalize = " + portable(withParentTraversal));
        System.out.println("after normalize = " + portable(withParentTraversal.normalize()));

        Path allowedRoot = directory.toAbsolutePath().normalize();
        Path outside = allowedRoot.resolve("..").resolve("secret.txt").normalize();
        System.out.println("outside allowed root = " +
                !outside.startsWith(allowedRoot));
    }
}
```

Compile/run:

```bash
javac --release 17 PathComposeDemo.java
java PathComposeDemo
```

**Stdout on common Windows/Linux/macOS default file systems:**

```text
resolve name = workspace/reports/summary.csv
resolve nested = workspace/reports/2026/q1.csv
resolve chained = workspace/reports/2026/q1.csv
sibling file = workspace/reports/report.bak
sibling nested = workspace/reports/archive/report.txt
no parent = renamed.txt
absolute replaces base = true
absolute sibling = true
empty keeps base = true
before normalize = workspace/reports/../private.txt
after normalize = workspace/private.txt
outside allowed root = true
```

**Explanation:**

1. The first three lines demonstrate `resolve` appending a relative name/path onto the `workspace/reports` directory itself.
2. The two `sibling` lines use **`source`'s parent** (`workspace/reports`), yielding a new sibling filename or a nested relative path computed from the parent.
3. `no parent` shows that `Path.of("report.txt")` has no parent, so `resolveSibling` returns the argument Path.
4. The two `absolute` lines illustrate an absolute argument returning itself without being attached under base.
5. `empty keeps base` shows `base.resolve(Path.of(""))` adds no components.
6. `normalize()` lexically collapses `reports/..` to the upper-level path. It **does not check directory existence or resolve symbolic links in the file system sense**.
7. The last line builds a Path with `..` and normalizes it; `startsWith(allowedRoot)` shows the **lexical prefix** has been escaped in the example. This is only a simple detection illustration, **not a complete file system sandbox safe against symlinks/races**.

The example does not print specific root drives or working directories, because those values are machine-dependent. It tests boolean comparisons instead of putting unstable absolute paths into stdout.

## 8. Quick Comparison Table of resolve and resolveSibling

Suppose:

```java
Path p = Path.of("root", "docs", "a.txt");
Path directory = Path.of("root", "docs");
```

The table below displays results using `/`; actual separators depend on the operating system.

| Expression | Illustrative result | Why |
| --- | --- | --- |
| `directory.resolve("b.txt")` | `root/docs/b.txt` | Joined onto `directory` |
| `p.resolve("b.txt")` | `root/docs/a.txt/b.txt` | Treats all of `p` as base |
| `p.resolveSibling("b.txt")` | `root/docs/b.txt` | Joined onto `p`'s parent |
| `p.resolveSibling(Path.of("archive","b.txt"))` | `root/docs/archive/b.txt` | `other` has multiple relative components |
| `Path.of("a.txt").resolveSibling("b.txt")` | `b.txt` | Receiver has no parent |
| `directory.resolve(Path.of(""))` | `root/docs` | `other` is empty Path |
| `p.resolveSibling(Path.of(""))` | `root/docs` | Empty sibling → parent |
| `directory.resolve(Path.of("..","secret.txt"))` | `root/docs/../secret.txt` (unnormalized) | `resolve` does not automatically strip `..` |
| `directory.resolve(Path.of("..","secret.txt")).normalize()` | `root/secret.txt` | Lexical normalization |
| `p.resolveSibling(absolute)` | `absolute` | Absolute `other` overrides parent |

This is a **Path semantics table**, with no file read/write step and no requirement that paths actually exist. If an argument contains provider-specific root syntax, the result can be provider-dependent; do not generalize the POSIX table to every Windows path case.

## 9. Using resolve for Configuration or Output Directory Trees

A fitting scenario is an application having a system-defined base directory:

```java
Path dataDirectory = Path.of("data", "exports");
Path reportFile = dataDirectory.resolve("monthly.csv");
Path archiveDirectory = dataDirectory.resolve("archive");
Path archivedReport = archiveDirectory.resolve("monthly.csv");
```

This is a snippet inside a method. The advantage is that every child path shares a common starting point without string concatenation. However, these statements **have not created any directories**.

When you actually want to create the directory and write the file:

```java
Files.createDirectories(dataDirectory);
Files.writeString(
        reportFile,
        "report contents",
        StandardCharsets.UTF_8);
```

This is **illustrative code** with imports for `java.nio.file.Files` and `java.nio.charset.StandardCharsets`, placed in a method handling `IOException`. `Files.createDirectories` performs I/O and can fail due to permissions, an existing file colliding with the path, or system errors. `Files.writeString` writes actual content; the snippet should be adapted to the project's overwrite/atomicity policy. Do not confuse it with creating a `Path`.

### 9.1. Where is the current directory evaluated?

`Path.of("data","exports")` is a **relative Path**. When used for I/O with the default file system, the location is interpreted relative to the environment's working directory. If the application runs from different directories, output files may appear in different places. For services or scheduled tasks, you can choose an explicitly configured absolute root and verify permissions rather than relying on an uncontrolled working directory.

## 10. Using resolveSibling to Compute Backup, Rename, and Target Filenames

### 10.1. Computing a backup path

```java
Path original = Path.of("data", "exports", "report.csv");
Path backup = original.resolveSibling("report.csv.bak");
```

The structural result is:

```text
original = data/exports/report.csv
backup   = data/exports/report.csv.bak
```

**This is only path computation.** The file `report.csv.bak` does not automatically exist yet. If you need to actually create a copy:

```java
Files.copy(original, backup);
```

This is a snippet inside a method with `Files` imported and `IOException` handled. You must decide whether overwriting an existing backup file is allowed; `Files.copy`'s default behavior does not necessarily replace an existing target file. For critical backups, also consider partial writes, permissions, and data consistency.

### 10.2. Actually renaming a file requires Files.move

```java
Path current = Path.of("data", "exports", "draft.csv");
Path renamed = current.resolveSibling("final.csv");

// Only the following call performs the move/rename on the file system.
Files.move(current, renamed);
```

The snippet above sits inside a method, with `java.nio.file.Files` imported and `IOException` handled. `resolveSibling` only computes the target. `Files.move` is the I/O action; it can fail if source does not exist, target is blocked, permissions are missing, or the file system does not support a requested operation.

**Do not assume `Files.move` is always atomic.** If business requirements demand an atomic operation, check and use the appropriate option/contract, such as `StandardCopyOption.ATOMIC_MOVE` when supported by the system, and handle `AtomicMoveNotSupportedException`.

### 10.3. Is replacing a file extension safe?

Taking a filename and using string manipulation to replace a suffix like `".txt"` is a **filename convention**, not a built-in "replace extension" feature of `Path`. If code wants to produce `report.bak`, you can compute the new name and call `resolveSibling(newName)`. Explicitly handle filenames with no dots, filenames starting with a dot, multiple dots, or special name cases per project requirements. `resolveSibling` does not infer extension rules.

## 11. Combining with getParent, getFileName, and normalize

Some commonly paired APIs:

```java
Path p = Path.of("root", "docs", "report.txt");

System.out.println(p.getFileName()); // report.txt
System.out.println(p.getParent());   // root/docs (in '/' notation)
```

This is a snippet inside a method. `getParent()` can return `null`; do not call `p.getParent().resolve(name)` without considering that case. If the intent is replacing the name at the same level, `p.resolveSibling(name)` already defines behavior for a null parent.

`normalize()` removes redundant components like `.` or `name/..` pairs in the *lexical* manner supported by the implementation; **it does not require accessing the file system**. `toAbsolutePath()` converts the representation to absolute per environment/provider; **it does not require the file to exist**. Conversely, `toRealPath()` requires the file to exist and interacts with the file system, potentially following symbolic links and throwing `IOException`.

| API | Purpose | Is it I/O? |
| --- | --- | --- |
| `p.resolve(other)` | Join onto `p` itself | No |
| `p.resolveSibling(other)` | Join onto `p`'s parent | No |
| `p.getParent()` | Get parent in terms of path components | No |
| `p.getFileName()` | Get the final name element | No |
| `p.normalize()` | Collapse redundant elements lexically | No |
| `p.toAbsolutePath()` | Get an absolute Path per environment | Usually does not check file existence; may depend on provider |
| `p.toRealPath()` | Find the real path of an existing file | **Yes**, may fail with I/O error |
| `Files.move(p, target)` | Move/rename on the file system | **Yes** |

**Do not treat `normalize()` as confirmation of a safe path or confirmation of a real path.** Comparing path strings before interacting with the file system alone may miss symbolic links or file system changes at runtime.

## 12. Distinguishing resolve from relativize

`resolve` and `relativize` are not the same operation:

- `base.resolve(relative)`: **appends** a relative path under `base`.
- `base.relativize(target)`: computes a **relative path from `base` to `target`**, when the two Paths are compatible.

Example:

```java
Path base = Path.of("workspace", "reports");
Path target = Path.of("workspace", "reports", "2026", "q1.csv");

Path relative = base.relativize(target);
// relative corresponds to 2026/q1.csv
Path rebuilt = base.resolve(relative);
// rebuilt corresponds to workspace/reports/2026/q1.csv
```

This is a snippet inside a method. `relativize` can fail if the Paths are incompatible, such as one being absolute and the other relative, or differing providers/drives depending on the system. For compatible normalized Paths, there is a useful inverse relationship between `resolve` and `relativize`; however, it **does not replace** existence checks or symlink resolution.

If the task is replacing a filename in the same directory, there is no need for a complicated `relativize`: `resolveSibling` expresses the intent directly.

## 13. Security: resolve() Does Not Block Path Traversal

A common scenario: a server has an allowed directory `/srv/uploads` and wants to build a Path from a user-submitted filename. An unsafe implementation:

```java
Path target = uploadRoot.resolve(userInput);
```

This is **illustrative code** with `Path uploadRoot` and `Path userInput`. If `userInput` is absolute, `resolve` can return that absolute path itself. If it contains `..`, the normalized result can point **outside** `uploadRoot`. `resolve` is **not a security boundary**.

### 13.1. Lexical containment checking is one layer of defense, not enough for all cases

An example **illustrating lexical checking** for an application accepting only child filenames; do not treat this as a complete secure upload solution:

```java
static Path checkLexicalPath(Path root, Path userRelativePath) {
    if (userRelativePath.isAbsolute()) {
        throw new IllegalArgumentException("Absolute path is not allowed");
    }

    Path normalizedRoot = root.toAbsolutePath().normalize();
    Path candidate = normalizedRoot.resolve(userRelativePath).normalize();

    if (!candidate.startsWith(normalizedRoot)) {
        throw new IllegalArgumentException("Path escapes allowed root");
    }
    return candidate;
}
```

The method above is valid in a class with `import java.nio.file.Path`. It checks for absolute paths and for `..` taking the normalized Path outside `root` **by Path names/components**. Use `Path.startsWith(Path)` instead of `candidate.toString().startsWith(root.toString())`: string matching can be fooled by directory names sharing a prefix, like `/safe/data` and `/safe/database`.

**Security limitations:**

- `normalize()` does not traverse the file system and does not resolve symbolic links.
- A subdirectory can be a symlink pointing outside `root`; lexical `startsWith` does not prove the real file stays within `root`.
- The file system can change between check time and open time (*time-of-check/time-of-use race*).
- If arbitrary user-controlled subpaths are permitted, you need explicit component/filename policies, handling casing, roots, special characters, and provider interpretation.
- For existing targets, `toRealPath()` can help verify canonical/real paths per an appropriate symlink policy; however, **check-then-open alone** is not enough to prevent all races.
- For sensitive security scenarios, consider operations relative to a directory file descriptor/handle and APIs like `SecureDirectoryStream` where supported by the file system provider, combined with safe file creation mechanisms and proper OS permissions.

Do not use the lexical check example above as a "sufficiently secure sandbox for public uploads" without designing for symlinks, races, and system-level permissions.

### 13.2. resolveSibling also carries risks from untrusted input

`source.resolveSibling(userProvidedName)` can use `source`'s parent **or return a user-supplied absolute path directly**. If the goal is merely renaming a sibling file, it is better to **validate a single filename**, disallowing separators, absolute paths, and `.`/`..` components per provider rules, rather than accepting an arbitrary Path.

For document-handling applications, the right mindset is: **"Which files am I authorized to create?"** first, and only then choose `resolve` or `resolveSibling` to compute the location.

## 14. Compatibility Across Windows, Linux, macOS, and FileSystem Providers

`Path` helps avoid hardcoding separators, yet **it does not erase OS differences**:

1. Windows typically uses `\` in `Path.toString()`; UNIX typically uses `/`.
2. Windows has drive letters, UNC paths, and root-relative/drive-relative forms; not every path with a root is fully absolute.
3. Case sensitivity rules, invalid filename characters, reserved names, and symbolic link behavior can differ.
4. A Path created by a zip file system or another provider has its own rules; joining Paths from two providers should not be assumed valid.
5. `Path.of("a", "b")` uses the default provider's syntax; there is no need to manually pass `File.separator` between elements.
6. In unit tests, prefer comparing **Path to Path** or printing with an illustrative convention rather than hardcoding `/` in `toString()` assertions for all machines.

An example you can use:

```java
Path expected = Path.of("data", "reports", "result.txt");
Path actual = Path.of("data", "reports").resolve("result.txt");

System.out.println(actual.equals(expected)); // true with the default provider
```

This is a snippet inside a method. Comparing Paths is clearer than comparing strings with separators; still, `Path` `equals` depends on the provider and path naming rules, and does not mean "two paths point to the exact same physical file" in all cases. If you need to determine whether two Paths correspond to the same real file, use `Files.isSameFile` and handle the associated I/O exceptions.

### 14.1. Do not confuse `Path` with URL

The `/` in URLs and file system paths are two different domains. If you need to build an HTTP URL from path segments, do not use `Path.resolve` by default; it applies file system syntax, may introduce `\`, and treats drives differently. Use an appropriate URI/URL API for URLs while properly encoding URI path segments.

## 15. Common Mistakes When Joining Paths

**Mistake 1 — Using `file.resolve("backup.txt")` when intending a sibling file.** It treats the old filename as a directory, creating `file/backup.txt`. Use `file.resolveSibling("backup.txt")`.

**Mistake 2 — Thinking `resolveSibling` renames the file on disk.** No. It only returns the target Path; `Files.move` performs the rename/move.

**Mistake 3 — Thinking `resolve` creates directories.** No. Call `Files.createDirectories` if you need to create actual directories.

**Mistake 4 — Ignoring `getParent() == null`.** A single-element path like `report.txt` has no parent; `resolveSibling("new.txt")` returns `new.txt`.

**Mistake 5 — Joining an absolute Path and expecting it to stay under base.** In `base.resolve(absolute)`, `absolute` wins; never treat `resolve` as an access restriction mechanism.

**Mistake 6 — Expecting `resolve` to strip `.` and `..`.** No. If lexical simplification is needed, call `normalize()` intentionally.

**Mistake 7 — Treating `normalize()` as `toRealPath()`.** Wrong. `normalize` does not access the file system; symbolic links and real paths require separate handling.

**Mistake 8 — Using `String.startsWith` to enforce staying inside a safe directory.** String prefix is not Path component prefix. Use `Path.startsWith` for lexical checks, and still address symlinks/races when security matters.

**Mistake 9 — Assuming all Paths use `/`.** No. `toString()` depends on provider/OS. Choose `Path.of("a","b")` and compare Paths.

**Mistake 10 — Using `resolveSibling` with a new name containing directories and expecting only the final name to be replaced.** `other` can be a multi-part relative path; it is joined against the parent.

**Mistake 11 — Comparing `Path.equals` to assert the same physical file.** Not guaranteed; `equals` does not access the file system or follow symbolic links. For that requirement, consider `Files.isSameFile`.

**Mistake 12 — Using `Path.of(...)` and calling it Java 7 syntax.** `Path` is from Java 7, whereas the `Path.of` factory is from Java 11; JDK 17+ supports it. For Java 7 source code, `Paths.get` was used.

**Mistake 13 — Assuming `resolveSibling(empty)` returns the original file.** For a Path with a parent, it returns the parent; for a Path with no parent, it returns an empty Path.

**Mistake 14 — Ignoring Windows drive-relative/root-relative cases.** Paths with a root that are not fully absolute have implementation-dependent behavior. Test with the real provider if your application receives such data.

**Mistake 15 — Accepting arbitrary user input as a Path and only calling normalize.** Symlinks, races, file permissions, and special formats can render lexical checks insufficient.

## 16. Code Review Checklist

- [ ] Is the task **appending a child under a directory** or **replacing an entry under the same parent**? Pick `resolve` or `resolveSibling` accordingly.
- [ ] Is `base` genuinely intended as a directory? Could it be a file or an empty Path?
- [ ] Could `getParent() == null` occur? What is the desired outcome of `resolveSibling` in that case?
- [ ] Is `other` relative, absolute, empty, or using a special root? Could it replace `base`?
- [ ] Is `normalize()` needed? If so, remember it is lexical only and does not replace `toRealPath()`.
- [ ] Did you distinguish **creating a Path** from **creating/renaming/copying a real file**?
- [ ] If `other` comes from untrusted input, is there an explicit allowlist/policy for filenames/paths?
- [ ] If confining under a root, do you inspect Path structure instead of a String prefix?
- [ ] If security is a real requirement, have symlinks, races, file system permissions, and providers been evaluated?
- [ ] Are separators or Windows/UNIX paths hardcoded? Prefer `Path.of(segments...)`.
- [ ] Do tests use Path equality to avoid separator dependence when printing is not needed?
- [ ] Are single-segment Paths, empty Paths, absolute Paths, `..`, nonexistent Paths, and null parents tested?
- [ ] Do real I/O operations have proper `IOException` handling, overwrite policy, and ownership?
- [ ] Is `relativize` confused with `resolve`, or are URLs being built with Path APIs?
- [ ] If the project compiles on Java 17+, is `Path.of` valid; if targeting something else, is API release compatibility checked?

## 17. Self-Check Questions

**1.** What structure does `Path.of("a","b").resolve("c.txt")` have? — **`a/b/c.txt`** in `/` display notation.

**2.** `Path.of("a","b","old.txt").resolveSibling("new.txt")`? — **`a/b/new.txt`**.

**3.** `Path.of("a","b","old.txt").resolve("new.txt")`? — **`a/b/old.txt/new.txt`**. `resolve` treats the receiver as base.

**4.** `Path.of("old.txt").resolveSibling("new.txt")`? — **`new.txt`**, because `old.txt` has no parent.

**5.** Does `base.resolve(absolutePath)` keep `base`? — **No**. Per contract, it returns `absolutePath`.

**6.** What does `base.resolve(Path.of(""))` return? — **`base`**, because `other` is an empty Path.

**7.** `Path.of("a","b","c.txt").resolveSibling(Path.of(""))`? — **`a/b`** in typical structure.

**8.** Does `resolveSibling("backup.txt")` automatically create the backup file? — **No**; you must use a file manipulation API, such as `Files.copy`.

**9.** What is needed to rename a real file from `old.txt` to `new.txt`? — Compute the target with `resolveSibling`, then call **`Files.move`** with proper error handling and options.

**10.** `Path.of("a","b").resolve("..").resolve("secret").normalize()`? — **`a/secret`** lexically on a typical default provider.

**11.** Does `normalize()` guarantee the Path does not traverse a symlink outside root? — **No**, because it does not access the file system.

**12.** Why does `Files.isSameFile` differ from `Path.equals`? — Because `Files.isSameFile` checks real file identity per I/O contract, while `Path.equals` compares Paths per provider.

**13.** With JDK 17+, can you use `Path.of`? — **Yes**. However, this factory was added in Java 11, not Java 7.

**14.** Can a Path pointing to a directory `drafts` call `resolveSibling("final")`? — **Yes**; the method does not require the receiver to be a file.

**15.** When checking a root directory, why should `candidate.startsWith(root)` be used instead of String prefix matching? — Because `Path.startsWith` compares **path components**, avoiding confusing prefixes like `data` and `database`; even so, it still does not handle symlinks/races.

## Official Documentation Still Applicable

- [Java SE 17 API — Path](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): `resolve`, `resolveSibling`, `getParent`, `normalize`, `toRealPath`, `relativize`, plus absolute, empty, and no-parent cases.
- [Java SE 17 API — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): real I/O operations such as `move`, `copy`, `createDirectories`, and `isSameFile`.
- [Java SE 17 API — SecureDirectoryStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SecureDirectoryStream.html): race-sensitive directory operations where supported by the provider.
- [Java SE 17 API — Paths](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Paths.html): the `Paths.get` factory used since Java 7; new JDK 17+ code can use `Path.of`.

**Remember:** `resolve()` appends `other` from the **current Path itself**; `resolveSibling()` appends `other` from the **parent of the current Path**. Neither **performs file operations**. Account for absolute `other`, a receiver with no parent, and `..`; use `normalize()` for *lexical* normalization, and never treat it as path traversal protection on a real file system.
