# Reading Root, File Name, Parent Directory, and Name Elements with `Path` (Java 7+)

> **Topic:** `java.nio.file.Path` describes a path in a file system. This lesson focuses on five structural inspection operations: `getRoot()`, `getFileName()`, `getParent()`, `getNameCount()`, and `getName(int)`, along with iterating over elements using a `for-each` loop. These `Path` component APIs have existed since Java 7 and are still used in Java 17+. Examples run on JDK 17 so they can use `Path.of(...)` (added in Java 11); when Java 7 source compatibility is required, use `Paths.get(...)` for path creation.

## 1. What Do You Need to Know Before Dissecting a Path?

A path may contain:

- **Root:** the starting point of a rooted path, such as `/` on Unix-style systems or a drive/network share on Windows.
- **Name elements:** the components following the root, typically corresponding to directory names or the final name.
- **File name:** the final name component of the path, if present; the final name **can be a directory name**, not necessarily a regular file.
- **Parent:** the path preceding the final name component, if any; `getParent()` does not go read file system metadata.

Model example:

```text
Unix-style absolute path:

/home/lan/projects/report.txt
^-------------------------- entire Path
^                              root: /
 ^-- home    (name[0])
      ^-- lan        (name[1])
          ^-- projects      (name[2])
                   ^-- report.txt     (name[3])

fileName = report.txt
parent   = /home/lan/projects
root     = /
nameCount = 4
```

This is a **diagram in Unix path syntax**, not a claim that the actual file exists. On Windows, the root may be a drive letter or network share, and the path separator is usually `\`. The exact values of components depend on the **file-system provider** that owns the `Path`.

### 1.1. `Path` is not the file itself

`Path` is an object **representing a path**. Calling `getFileName()` or `getParent()` only reads the components of that representation; it **does not require the file to exist**, does not open the file, does not read data, does not access metadata, and does not check permissions.

Example:

```java
Path path = Path.of("project", "missing-folder", "missing.txt");
System.out.println(path.getFileName()); // missing.txt
```

This is a snippet with `import java.nio.file.Path`. Even when `missing.txt` does not exist yet, the statement still returns the final name; it is inspecting **names in the path**, not asking the file system whether it is a file.

If you need real verification, use APIs from `java.nio.file.Files` such as `exists`, `isRegularFile`, `isDirectory`, or `readAttributes` as needed. `Files.exists` returning false does not always prove "definitely does not exist", because access may be restricted; do not use these methods in place of a proper I/O error-handling strategy.

## 2. Component API Reference Table

| Method | Return type | Meaning | Special cases |
| --- | --- | --- | --- |
| `getRoot()` | `Path` or `null` | Root component if the path has a root | Simple relative paths usually return `null` |
| `getFileName()` | `Path` or `null` | **Final name element**, excluding root | Root-only paths can return `null` |
| `getParent()` | `Path` or `null` | Path part before the final name element, if any | A single standalone name usually has `null` parent |
| `getNameCount()` | `int` | Number of name elements, **excluding root** | Root-only paths usually yield 0 |
| `getName(i)` | `Path` | Name element at index `i` from 0 | `i` outside `0..nameCount-1` throws an error |
| `iterator()` | `Iterator<Path>` | Iterates sequentially over name elements | Root does not appear as a name element |
| `subpath(begin,end)` | `Path` | Consecutive name elements, excluding root | `end` is an **exclusive** index |
| `isAbsolute()` | `boolean` | Whether the Path is absolute per provider | Independent of whether the file exists |

Note: `getFileName()`, `getParent()`, and `getRoot()` return **`Path`**, not `String`. If you want to display them, use `toString()`; if you want to join paths, prefer `Path` methods like `resolve` instead of concatenating strings with separators.

### 2.1. Do not infer the root from the first name

With `Path.of("data", "reports", "q4.txt")`:

- `getRoot() == null`.
- `getName(0).toString().equals("data")`.
- `getFileName().toString().equals("q4.txt")`.
- `getParent()` is `data/reports` (displayed with native separator).
- `getNameCount() == 3`.

`"data"` is the **first name element**, **not a root**. A relative path can have multiple names without having a root.

### 2.2. Individual names contain no separators

`getName(i)` returns a relative `Path` representing **one name element**. For example, `path.getName(1)` returns `reports`, not `data/reports`. If you need multiple name elements, use `subpath` or `getParent` depending on your goal.

## 3. Complete Java 17 Example: Decomposing a Relative Path

Save as `PathComponentsDemo.java`:

```java
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

public class PathComponentsDemo {
    static String slash(Path path) {
        return path == null ? "null" : path.toString().replace('\\', '/');
    }

    public static void main(String[] args) {
        Path path = Path.of("projects", "reports", "q4.txt");

        System.out.println("relative=" + !path.isAbsolute());
        System.out.println("root=" + slash(path.getRoot()));
        System.out.println("fileName=" + path.getFileName());
        System.out.println("parent=" + slash(path.getParent()));
        System.out.println("nameCount=" + path.getNameCount());

        List<String> names = new ArrayList<>();
        for (int i = 0; i < path.getNameCount(); i++) {
            System.out.println("name[" + i + "]=" + path.getName(i));
            names.add(path.getName(i).toString());
        }
        System.out.println("iteration=" + String.join(" | ", names));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 --release 17 PathComponentsDemo.java
java PathComponentsDemo
```

Verified stdout with JDK 17:

```text
relative=true
root=null
fileName=q4.txt
parent=projects/reports
nameCount=3
name[0]=projects
name[1]=reports
name[2]=q4.txt
iteration=projects | reports | q4.txt
```

### 3.1. Reading the output structurally

`relative=true` indicates `path.isAbsolute() == false`, not a file existence check result.

`root=null` is correct because the path was constructed from relative names with no root. `fileName=q4.txt` is the final name part. `parent=projects/reports` is the path leading to the preceding name element.

`nameCount=3` covers `projects`, `reports`, `q4.txt`. The loop uses bounds `0 <= i < path.getNameCount()` to avoid out-of-bounds access. `iteration` is just a formatted display joining the three names for observation; it **does not alter the Path**.

### 3.2. Why is there a `slash(Path)` helper?

On Windows, `Path.toString()` typically uses `\` as the separator; on Unix, `/` is typically used. The `slash` method only **normalizes display formatting in the example** so stdout is consistent. It is not a solution for converting file paths across operating systems and **the replaced string should not be used as a universal file system path**. In real logic, keep the `Path` object and use `resolve`, `getParent`, `getName`, etc.

### 3.3. Iterating over name elements with `for-each`

`Path` implements `Iterable<Path>`, so iteration can be written more concisely:

```java
for (Path name : path) {
    System.out.println(name);
}
```

This is a snippet where `path` is already declared. It iterates over each name element in order, excluding any root. For `projects/reports/q4.txt`, the printed lines are `projects`, `reports`, and `q4.txt`.

Do not use `String.split("/")` to do this job. Native separators can differ, and `Path` follows parsing rules per file-system provider (including drive roots/UNC on Windows). Iterating over `Path` is safer for actual Path structures.

## 4. `getRoot()`: How Does the Root Component Differ from the Parent Path?

**Root** describes the special starting part of a path according to the file system. **Parent** describes the path before the final name element. The two concepts are not synonymous.

For a Unix-style absolute path:

```text
Path:      /home/lan/docs/report.pdf
root:      /
parent:    /home/lan/docs
fileName:  report.pdf
names:     home, lan, docs, report.pdf
```

For a Windows-style absolute path (illustrating Windows syntax, **not cross-platform code**):

```text
Path:      C:\work\docs\report.pdf
root:      C:\
parent:    C:\work\docs
fileName:  report.pdf
names:     work, docs, report.pdf
```

These lines only explain **structure**, without asserting that the file exists. For UNC paths on Windows, the root may involve the server/share name. Certain path forms such as **drive-relative** on Windows have their own root and absolute rules; therefore, do not deduce all behavior solely from the presence of a `:` character.

### 4.1. What happens with a Path without a root?

`Path.of("reports", "2026.txt")` is a relative example. In a typical default provider:

```java
Path relative = Path.of("reports", "2026.txt");
System.out.println(relative.getRoot()); // null
```

Having no root **is not an error**. It means the path must be interpreted relative to a context (usually the working directory or a supplied base Path) when performing I/O.

### 4.2. Verifying root without depending on drive names or working directories

```java
Path absolute = Path.of(".").toAbsolutePath();
Path root = absolute.getRoot();
System.out.println(root != null);
```

This is a snippet with `java.nio.file.Path`. On a typical default provider, the result is `true`. **Do not print the full absolute path as fixed stdout** when you want a reproducible example, because the working directory and drive letter depend on the machine.

`Path.toAbsolutePath()` can rely on the process's current directory, yet **does not check whether the file exists**; it converts to an absolute representation per provider. If the path contains `.` or `..` segments, keep in mind that `normalize()` is a separate operation.

### 4.3. Does a root-only Path have a fileName/parent?

For a Path containing only a root, the root itself is the entire Path; there are no **name elements** following it. Therefore:

- `getNameCount() == 0`.
- `getFileName() == null`.
- `getParent() == null`.
- `getRoot() != null`.

This is an important case when writing code that calls `getFileName().toString()`: if the input can be a root, check for null before dereferencing.

## 5. `getFileName()`: The Final Name, Not a Certificate of Being a File

The method is named "file name", yet it **does not determine the object type on disk**.

Example:

```java
Path folder = Path.of("data", "archive");
System.out.println(folder.getFileName()); // archive
```

If `archive` is a directory on the file system, `getFileName()` still returns `archive`. If that path does not exist yet, the result is the same. The method only looks at the **final name element**.

### 5.1. Does the file name include the extension?

Yes. For `Path.of("report.tar.gz")`, `getFileName()` returns a `Path` whose representation is `report.tar.gz`. It **does not automatically split** into stem, extension, or MIME type.

If an application needs to parse extensions, that is a separate rule. Names like `.gitignore`, `report.`, or `archive.tar.gz` have many edge cases; do not assume `getFileName()` knows the "file extension".

### 5.2. Paths ending with a separator

In many default providers, `Path.of("projects/reports/")` is syntactically normalized on input so that the final name element remains `reports`, rather than creating an extra empty name element as manual string splitting would.

Even so, **do not use a trailing `/` to decide "this is definitely a directory"**. True file/directory type requires `Files` APIs and metadata checks.

### 5.3. Where must null be handled?

When Path data comes from external APIs, `getFileName()` can return null in cases like a root-only Path. Therefore, when preparing a name for display:

```java
Path name = path.getFileName();
String displayName = name == null ? "(root)" : name.toString();
```

This is a snippet with an existing `Path path`. Do not write `path.getFileName().toString()` directly when the input is not guaranteed to have a name element.

## 6. `getParent()`: Syntactic Parent, Not a File System Lookup

`getParent()` retrieves **the path preceding the final name element**, if one exists.

With:

```java
Path path = Path.of("a", "b", "c.txt");
System.out.println(path.getParent()); // a/b or a\b depending on OS
```

It returns `a/b` structurally. No check is made as to whether directories `a` or `b` exist. Even a path containing `..` is inspected according to its current name elements.

### 6.1. With only one name element, parent is null

`Path.of("report.txt")` has one name element; it has no parent represented **within that relative Path**. Thus `getParent()==null`.

This does not mean `report.txt` "is not in any directory". When performing I/O, a relative Path may be interpreted against the current working directory. `getParent` only answers **how many elements the written path has before the file name**, without automatically prepending the current working directory.

If you need an absolute representation per provider, you can use:

```java
Path absolute = Path.of("report.txt").toAbsolutePath();
Path parent = absolute.getParent();
```

This is a snippet. `parent` here is usually the current directory inferred when creating the absolute Path. This still does not guarantee the file exists; querying real files requires appropriate `Files` calls.

### 6.2. Parent can contain `.` and `..`

Consider `work/./drafts/../note.txt`. Initially `getParent()` yields `work/./drafts/..`, **without automatically collapsing** to `work`. To process `.`/`..` elements syntactically, call `normalize()` and then read the parent of the new Path. Note section 8 regarding the difference between lexical normalization and real traversal through symbolic links.

## 7. Boundary Cases: Single Name, Empty Path, Dot, and Root

Different inputs can look similar if printed only as strings, yet component methods return different results.

Save as `PathBoundaryDemo.java`:

```java
import java.nio.file.Path;

public class PathBoundaryDemo {
    public static void main(String[] args) {
        Path single = Path.of("report.txt");
        Path empty = Path.of("");
        Path dot = Path.of(".");
        Path root = Path.of(".").toAbsolutePath().getRoot();

        System.out.println("single.root=" + single.getRoot());
        System.out.println("single.parent=" + single.getParent());
        System.out.println("single.fileName=" + single.getFileName());
        System.out.println("single.count=" + single.getNameCount());

        System.out.println("empty.root=" + empty.getRoot());
        System.out.println("empty.parent=" + empty.getParent());
        System.out.println("empty.fileName='" + empty.getFileName() + "'");
        System.out.println("empty.count=" + empty.getNameCount());

        System.out.println("dot.fileName=" + dot.getFileName());
        System.out.println("dot.count=" + dot.getNameCount());

        System.out.println("root.present=" + (root != null));
        if (root != null) {
            System.out.println("root.isAbsolute=" + root.isAbsolute());
            System.out.println("root.parent=" + root.getParent());
            System.out.println("root.fileName=" + root.getFileName());
            System.out.println("root.count=" + root.getNameCount());
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 PathBoundaryDemo.java
java PathBoundaryDemo
```

Stdout **verified on the JDK 17 default system provider**:

```text
single.root=null
single.parent=null
single.fileName=report.txt
single.count=1
empty.root=null
empty.parent=null
empty.fileName=''
empty.count=1
dot.fileName=.
dot.count=1
root.present=true
root.isAbsolute=true
root.parent=null
root.fileName=null
root.count=0
```

### 7.1. A surprise: an empty Path has one empty name

`Path.of("")` represents an **empty path**. On the typical tested provider, `getNameCount()==1` and `getFileName()` is an empty Path with `toString().equals("")`. This **differs** from a root-only Path: a root-only path has **0 name elements** and `getFileName()==null`.

Therefore:

- `Path.of("")` has no root, yet has an empty name element in the API representation.
- `Path.of(".")` has name `"."`, a name element consisting of a dot.
- `Path.of("report.txt")` has one ordinary name element.
- `root` has a root, yet has no name elements.

This case should be tested when handling paths taken from user input. **Do not detect an empty Path by checking `getNameCount()==0`.** Use explicit input constraints when an application disallows empty paths.

### 7.2. `null` is not the same as an empty Path

`Path.of((String) null)` will not create a valid empty Path; the API requires non-null inputs. Meanwhile `Path.of("")` is the empty path representation. When a method accepts a `Path`, do not treat `null`, `Path.of("")`, `Path.of(".")`, and a root-only Path as the same state.

### 7.3. Why print the actual root using boolean checks?

Root names can vary between machines running Linux, macOS, and Windows, or across drives on Windows environments. The example only prints `root.present`, `root.isAbsolute`, `root.parent`, `root.fileName`, and `root.count` to focus on **API properties** rather than tying tests to a fixed drive name.

## 8. Which Components Do `.`, `..`, and `normalize()` Affect?

In a Path, `.` and `..` can appear as name elements:

- `.` typically denotes the current location.
- `..` typically denotes the parent level under path resolution rules.
- `getNameCount()` and `getName(i)` can **count and return them** before normalization.
- `getParent()` initially returns the path before the final name **according to the current representation**.
- `normalize()` creates a new Path by removing redundant segments syntactically, where possible; it does not access the file system.

Save as `PathLexicalDemo.java`:

```java
import java.nio.file.Path;

public class PathLexicalDemo {
    static String slash(Path p) {
        return p == null ? "null" : p.toString().replace('\\', '/');
    }

    public static void main(String[] args) {
        Path raw = Path.of("work", ".", "drafts", "..", "note.txt");
        Path clean = raw.normalize();

        System.out.println("raw=" + slash(raw));
        System.out.println("raw.parent=" + slash(raw.getParent()));
        System.out.println("raw.fileName=" + raw.getFileName());
        System.out.println("raw.count=" + raw.getNameCount());
        System.out.println("raw.name1=" + raw.getName(1));
        System.out.println("raw.name3=" + raw.getName(3));
        System.out.println("normalized=" + slash(clean));
        System.out.println("normalized.parent=" + slash(clean.getParent()));
        System.out.println("normalized.count=" + clean.getNameCount());
    }
}
```

```bash
javac -encoding UTF-8 --release 17 PathLexicalDemo.java
java PathLexicalDemo
```

Verified stdout:

```text
raw=work/./drafts/../note.txt
raw.parent=work/./drafts/..
raw.fileName=note.txt
raw.count=5
raw.name1=.
raw.name3=..
normalized=work/note.txt
normalized.parent=work
normalized.count=2
```

### 8.1. Analysis before and after normalization

Before `normalize()` there are **five** name elements: `work`, `.`, `drafts`, `..`, `note.txt`. Therefore:

- `getNameCount() == 5`.
- `getName(1)` returns `.`.
- `getName(3)` returns `..`.
- `getParent()` keeps `work/./drafts/..`.

After `normalize()`, `.` and `drafts/..` are collapsed syntactically, leaving `work/note.txt`. Then `getNameCount() == 2` and `getParent()` is `work`.

**Important:** `normalize()` does not verify whether `work/drafts` exists. With symbolic links, collapsing `name/..` can be **non-equivalent** to how the real file system resolves links. When you need the real path of an existing object, `toRealPath()` is a separate operation that performs I/O and can throw `IOException`.

### 8.2. Should every Path be normalized immediately upon receipt?

Not always. If an application needs to preserve the **verbatim representation** for display or auditing, normalizing can erase traces of the original input. If the application needs to compare/inspect a lexical path structure, normalizing can be helpful.

Determine the goal first: displaying input, joining paths, parsing syntax, or accessing a real object. Do not normalize merely to print a filename.

## 9. `getNameCount()` and `getName(i)`: 0-Based Indexing

With three name elements `data`, `reports`, `2026.txt`:

```java
Path report = Path.of("data", "reports", "2026.txt");
int count = report.getNameCount(); // 3

Path a = report.getName(0); // data
Path b = report.getName(1); // reports
Path c = report.getName(2); // 2026.txt
```

This is a snippet. Each call to `getName(i)` returns a Path with **one name segment**. The root is not counted; if the input is absolute, name segments are still indexed starting at 0 **after the root**.

If `i < 0` or `i >= getNameCount()`, `getName(i)` throws an index exception. Therefore always iterate using:

```java
for (int i = 0; i < path.getNameCount(); i++) {
    Path segment = path.getName(i);
    // Use segment per contract.
}
```

This is a snippet with `Path path` already declared. Do not use `<= path.getNameCount()`; the upper bound is **exclusive**.

### 9.1. How does `subpath` differ from `getName`?

`getName(i)` retrieves **one segment**, whereas `subpath(beginIndex, endIndex)` retrieves a **contiguous sequence** of segments. `endIndex` is an **exclusive** index.

With `Path.of("data","reports","2026.txt")`:

- `subpath(0, 2)` yields `data/reports`.
- `subpath(1, 3)` yields `reports/2026.txt`.
- `getName(2)` yields `2026.txt`.
- `subpath(0, getNameCount())` retrieves all name elements **without the root** if the Path has a root.

`subpath` also returns a relative `Path`, not a joined String, and does not query the file system. Indices must satisfy API constraints; `beginIndex == endIndex` does not produce a valid empty subpath.

### 9.2. Iterating via iterator

`Path` can appear directly in `for (Path segment : path)` because it is an `Iterable<Path>`. This makes code cleaner when indices are unnecessary. If you need index positions for UI or breadcrumbs, a `for (int i=0; ...)` loop is more suitable.

## 10. `resolve` and `resolveSibling` Help Join Instead of Concatenating Strings

Reading names/parents/roots often goes hand-in-hand with building new paths. Use `Path.resolve` when appending a relative segment to a base:

```java
Path base = Path.of("data", "reports");
Path file = base.resolve("2026.txt");
```

`file` has name elements `data`, `reports`, `2026.txt`. There is no need to write `base + "/" + "2026.txt"`, because paths should follow the file-system provider and avoid separator bugs.

`resolveSibling` replaces the final name element with a sibling relative name against the current path's parent:

```java
Path next = file.resolveSibling("2027.txt");
```

If `file` is `data/reports/2026.txt`, `next` has structure `data/reports/2027.txt`.

### 10.1. Runnable example: resolve, relativize, sibling, and subpath

Save as `PathResolveDemo.java`:

```java
import java.nio.file.Path;

public class PathResolveDemo {
    static String slash(Path p) {
        return p == null ? "null" : p.toString().replace('\\', '/');
    }

    public static void main(String[] args) {
        Path base = Path.of("data", "reports");
        Path report = base.resolve("2026.txt");

        System.out.println("base=" + slash(base));
        System.out.println("report=" + slash(report));
        System.out.println("fileName=" + report.getFileName());
        System.out.println("parent=" + slash(report.getParent()));
        System.out.println("root=" + report.getRoot());
        System.out.println("relativeToBase=" + slash(base.relativize(report)));
        System.out.println("sibling=" + slash(report.resolveSibling("2027.txt")));
        System.out.println("firstTwoNames=" + slash(report.subpath(0, 2)));
        System.out.println("report.count=" + report.getNameCount());
    }
}
```

```bash
javac -encoding UTF-8 --release 17 PathResolveDemo.java
java PathResolveDemo
```

Verified stdout:

```text
base=data/reports
report=data/reports/2026.txt
fileName=2026.txt
parent=data/reports
root=null
relativeToBase=2026.txt
sibling=data/reports/2027.txt
firstTwoNames=data/reports
report.count=3
```

**Explaining the relationships among methods:**

- `base` contains only two name elements, while `report` contains three.
- `resolve("2026.txt")` appends the final name segment onto `base`; `getFileName()` reads the newly appended segment.
- `getParent()` takes the two segments before the final name, matching `base`.
- `base.relativize(report)` creates the relative path `2026.txt` from `base` to `report` (the two Paths must be compatible in provider/root kind). For different roots or incompatible absolute/relative paths, relativization may be invalid.
- `report.resolveSibling("2027.txt")` creates a Path with the same parent but a different final name.
- `report.subpath(0,2)` retrieves the first two name elements; it differs from `getParent()` in that `subpath`'s result is **a relative path by names**, not preserving the original Path's root if present.

### 10.2. Do not call `relativize` between two arbitrary Paths

`relativize` is designed to compute a relative Path between two compatible Paths. On Unix, an absolute Path and a relative Path cannot always be relativized directly. On Windows, roots on different drives also have specific restrictions. Ensure matching kind/path provider/compatible roots before calling it.

If you only need to read the file name or parent, there is no need to call `relativize`.

## 11. Relative and Absolute Paths: Which One Has a Root?

### 11.1. Relative Path

`Path.of("assets", "icons", "logo.png")` can be evaluated relative to the working directory. It contains no root in its representation. `getFileName()` is `logo.png`; `getParent()` is `assets/icons`; `getNameCount()` is 3.

### 11.2. Absolute Path

`Path.of("assets", "icons", "logo.png").toAbsolutePath()` can be converted to absolute form using provider rules and the process's current working directory. On the default provider, an absolute path usually has a root.

**Do not hardcode the full output of `toAbsolutePath()` in portable unit tests**, because the concrete value depends on the machine, project working directory, drive, build tool directory, and user.

### 11.3. Windows has more complex root syntax

On Windows, besides drive examples like `C:\work\report.txt`, there is UNC form pointing to network shares. A form like `C:report.txt` **differs** from `C:\report.txt` in drive-related path semantics; do not infer absoluteness merely from the presence of `C:`.

On Unix, the backslash `\` can be a normal character in a filename rather than a separator. Thus `Path.of("a\\b")` is not a portable pattern for creating two name elements. Prefer `Path.of("a", "b")` when individual components are known.

### 11.4. Different file-system providers

A `Path` can come from the default file system, a virtual file system, or another provider such as a ZIP file system depending on application configuration. Analyzing roots and names must respect that provider's semantics. Do not assume every Path has a Windows/Unix-like root, and do not mix Paths from different providers in `resolve`/`relativize` without checking constraints.

## 12. Path and the Real File System: Checking with `Files` When Needed

When you only need to **read names**, use methods on `Path`. When you need to **create files, read files, or check object types**, use `Files`. The two API levels have separate responsibilities.

Save as `PathFilesystemDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class PathFilesystemDemo {
    public static void main(String[] args) throws IOException {
        Path directory = Files.createTempDirectory("path-demo-");
        Path file = directory.resolve("notes.txt");

        try {
            Files.writeString(file, "ok", StandardCharsets.UTF_8);

            System.out.println("fileName=" + file.getFileName());
            System.out.println("parentMatches=" + file.getParent().equals(directory));
            System.out.println("absolute=" + file.isAbsolute());
            System.out.println("rootPresent=" + (file.getRoot() != null));
            System.out.println("exists=" + Files.isRegularFile(file));
            System.out.println("content=" +
                    Files.readString(file, StandardCharsets.UTF_8));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(directory);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 PathFilesystemDemo.java
java PathFilesystemDemo
```

Stdout in a test environment that permits creating temporary files:

```text
fileName=notes.txt
parentMatches=true
absolute=true
rootPresent=true
exists=true
content=ok
```

**Distinguishing the steps:**

1. `Files.createTempDirectory` **actually creates** a temporary directory. The directory name has a random suffix, so the example does not print the specific name.
2. `directory.resolve("notes.txt")` only **builds a Path**, **without creating a file**.
3. `Files.writeString` creates/writes the file content in UTF-8. This method was added in **Java 11**.
4. `file.getFileName()`, `getParent()`, `getRoot()`, and `isAbsolute()` describe Path structure; they do not need to read the file to return results.
5. `Files.isRegularFile(file)` performs a check on the real file system, while `Files.readString` reads content.
6. `finally` cleans up the file and directory **created by the program itself**, avoiding leaving temporary data behind after the demo.

**Do not apply this temporary-file deletion block to user-chosen paths.** Only delete resources that your code actively created and owns.

### 12.1. How do `Path.of` and `Paths.get` differ by version?

`Path` and `Paths.get(...)` have existed since Java 7, part of NIO.2. `Path.of(...)` was added in **Java 11**, providing more convenient syntax in modern code. These two lines serve the same purpose on the default provider:

```java
Path modern = Path.of("data", "reports", "2026.txt"); // Java 11+.
Path older = java.nio.file.Paths.get("data", "reports", "2026.txt"); // Java 7+.
```

This is a snippet, not two different Path systems. For projects using Java 17+, prefer the appropriate API consistently per project conventions; **there is no need to go back to `java.io.File` just to read names/paths**. `java.io.File` still converts to `Path` via `File.toPath()` when integrating older APIs, though in modern NIO code `Path` is the clearer type.

## 13. `getParent()`, `normalize()`, and Symbolic Links Do Not Replace `toRealPath()`

A common mental error: "The parent is `a/b`, so the real directory on disk must be `a/b`." In reality, `getParent()` only returns **path syntax**. If part of the path is a symbolic link, how the system resolves to the physical object can differ from the name structure.

Three operations have distinct natures:

| Operation | Performs I/O to query file system? | Purpose |
| --- | --- | --- |
| `getParent()` | No | Gets the name part preceding the final name |
| `normalize()` | No | Collapses `.` and `..` segments per lexical rules |
| `toAbsolutePath()` | Does not query file existence | Converts path to absolute representation per provider |
| `toRealPath()` | Yes | Resolves to real path via the file system; may throw `IOException` |

`toRealPath()` by default follows symbolic links per contract and requires the real object to exist. If links must not be followed, check `LinkOption.NOFOLLOW_LINKS` and its specific behavior in the API documentation. Do not use it everywhere when you only need the final name, as it changes cost and failure conditions.

### 13.1. Validating user paths and path traversal risks

If an application accepts a user-supplied path and combines it with an allowed root directory, do not just call `getFileName()` or `normalize()` and declare it safe. A string containing `..`, an absolute path, or a path going through a symbolic link can escape the intended scope if mishandled.

A lexical check can be a **first step** when validating normalized input, but it does not guarantee safety against concurrent file system mutations or symbolic links. For sensitive operations, you need access-permission policies, removal/restriction of unwanted roots, symlink handling, and safe file-opening mechanisms suitable for the environment.

This lesson teaches **reading Path structure**, not a complete workflow for defending file uploads/downloads against directory traversal. Do not turn the final name of a path into a "safe path" without proper permission design and isolation.

## 14. Common Scenarios and Which API to Use

| Goal | API | Note |
| --- | --- | --- |
| Get root/drive/share base | `path.getRoot()` | Can be `null` if Path has no root |
| Get final name for display | `path.getFileName()` | Can be `null`; does not promise a regular file |
| Get parent path | `path.getParent()` | Can be `null` for a single name or root |
| Count name elements | `path.getNameCount()` | Excludes root |
| Get the `i`-th name | `path.getName(i)` | Index starts at 0 |
| Iterate over all names | `for (Path name : path)` | Yields each component `Path` |
| Get leading or middle range of names | `path.subpath(begin,end)` | End-exclusive, excludes root |
| Join base and child name | `base.resolve(name)` | Keeps as Path, without manual separator joining |
| Replace final name with sibling | `path.resolveSibling(name)` | Useful for renaming within the same structural parent |
| Convert to absolute | `path.toAbsolutePath()` | Does not prove file exists |
| Collapse `.`/`..` | `path.normalize()` | Lexical only |
| Get real path | `path.toRealPath()` | Performs I/O and errors per file system |
| Check if file/dir exists | `Files.exists`/`Files.isDirectory` | Question about real file system |

### 14.1. Which API should be used when building breadcrumbs?

To display directory segments in order, use `getNameCount` and `getName(i)`. If you need a full breadcrumb starting from the root, **handle the root separately** with `getRoot()`, then iterate through the name elements. If there is no root, represent it as a relative path chain according to product design.

Conceptual pattern:

```java
Path root = path.getRoot();
if (root != null) {
    // Display root if UI needs it.
}
for (Path name : path) {
    // Display each name element in order.
}
```

This is a snippet with an existing `path`. In real UIs, each breadcrumb also needs to track the cumulative Path corresponding to its link, rather than just concatenating display strings.

### 14.2. The final name of a directory is also `getFileName()`

If a user picks `/home/lan/photos` as a **directory**, `getFileName()` returns `photos`. The method name merely inherits file system terminology without enforcing object type. To display "file" vs "folder" differently, an application needs metadata or information already known from the UI/file chooser.

## 15. Common Mistakes to Avoid

| Mistake | Why it is wrong | Right approach |
| --- | --- | --- |
| Thinking `getRoot()` is the first name segment | Root and name elements are distinct components | Read root separately; names start at `getName(0)` |
| Thinking `getFileName()` is always a file on disk | It is just the final segment, possibly a directory or nonexistent | Use `Files` when object type is needed |
| Calling `getFileName().toString()` on a root-only path | `getFileName()` can be null | Check for null |
| Thinking `getParent()==null` means no physical directory | A single relative name simply omits the current working directory | Use base/`toAbsolutePath` when needed |
| Thinking `getParent()` automatically normalizes `..` | It returns the current name structure | Call `normalize()` intentionally |
| Calling `getName(0)` on a root-only path | Root is not a name element, `nameCount=0` | Check `getNameCount()` first |
| Using loop condition `i <= getNameCount()` | Exceeds the last index | Use `i < getNameCount()` |
| Using `subpath(0,0)` to get an empty Path | Invalid indices per subpath contract | Follow the end-exclusive constraint |
| Assuming `Path.of("")` has `nameCount()==0` | Empty Path typically has one empty name element | Distinguish empty Path from root-only Path |
| Splitting strings manually on `"/"` | Separators/providers differ | Use `Path` and its methods |
| Printing an absolute path and expecting identical stdout on all machines | Working directories/roots differ | Assert properties instead of fixed absolute names |
| Thinking `Path.of` existed in Java 7 | `Path.of` is from Java 11 | In Java 7 use `Paths.get` |
| Confusing `toAbsolutePath` with `toRealPath` | One changes form, the other queries the file system | Pick based on intent |
| Treating lexical normalize as a complete security measure | Symlinks/TOCTOU and providers still matter | Add permission checks and safe file-opening design |
| Manually concatenating `File.toString()`/Path strings for child paths | Prone to separator or absolute override bugs | Use `resolve`, `getParent`, `getName` |
| Ignoring null cases in UI | Root or a single name can lack fileName/parent | Explicitly design states without that component |

## 16. Checklist When Reviewing Code Using `Path`

1. Can the input be **relative**, **absolute**, **empty Path**, **root-only**, or a single standalone name?
2. When calling `getRoot()`, is `null` handled without guessing a wrong root?
3. When calling `getFileName()`, is a root-only path considered?
4. When calling `getParent()`, is lexical parent confused with an existing directory?
5. When indexing `getName(i)`, is the range `0 <= i < getNameCount()` used?
6. If a root is needed in a breadcrumb list, is the root handled **separately** rather than treated as name index 0?
7. If using `subpath`, did you remember the end index is exclusive and root is excluded from the result?
8. If the path contains `.` or `..`, did you decide whether `normalize()` is needed before presentation?
9. If accessing a real file, did you use `Files` or `toRealPath()` as required?
10. Are you concatenating with manual string separators? Can it be replaced with `resolve`?
11. Are Windows paths hardcoded in code meant for Unix or vice versa?
12. When receiving user paths, are root/permissions/symlinks restricted under an appropriate security policy?
13. If targeting Java 7–10, did you avoid `Path.of` and use `Paths.get`?
14. When displaying paths, do you distinguish the final name from the actual file/directory type?
15. Do tests cover 0, 1, multiple name elements, and root-only boundaries?

## 17. Self-Check Exercises with Answers

**Question 1.** What are the root, parent, fileName, and nameCount of `Path.of("a", "b", "c.txt")`?  
**Answer:** Root `null`; parent `a/b`; fileName `c.txt`; nameCount `3`.

**Question 2.** What is `getName(0)` of `Path.of("projects", "logs", "app.log")`?  
**Answer:** `projects`, i.e., the first name segment; not the root.

**Question 3.** Does `getName(2)` in the example above return a String or a Path?  
**Answer:** It returns a relative `Path` representing `app.log`. Use `toString()` if a String is needed for display.

**Question 4.** Why is `getParent()` of `Path.of("report.txt")` null?  
**Answer:** The current Path consists of only one name element and represents no preceding parent segment. This does not prove the file is not inside the working directory during I/O.

**Question 5.** What is `getNameCount()` for a root-only Path?  
**Answer:** Typically `0` because root is not counted as a name element; `getFileName()` and `getParent()` are null.

**Question 6.** How does `Path.of("")` differ from a root-only Path?  
**Answer:** An empty Path typically has one empty name element (`nameCount=1`) and no root; a root-only Path has a root and no name elements.

**Question 7.** What is the final name of `Path.of(".")`?  
**Answer:** `"."`, a dot name segment; it can be handled during normalization depending on context.

**Question 8.** Does `getParent()` check the directory on disk?  
**Answer:** No. It is a structural operation on Path, not a metadata lookup.

**Question 9.** For `work/./drafts/../note.txt`, before normalization how many name elements are there and what is the parent?  
**Answer:** Five name elements; parent is `work/./drafts/..`. After normalization, the Path becomes `work/note.txt`, with two name elements and parent `work`.

**Question 10.** What does `subpath(0,2)` on `data/reports/2026.txt` return?  
**Answer:** `data/reports`, comprising name indices 0 and 1; end index 2 is excluded.

**Question 11.** Does `base.resolve("2026.txt")` open or create a file?  
**Answer:** No. It only creates a new Path. You must use `Files` or another I/O API to work with real files.

**Question 12.** What structure does `resolveSibling("2027.txt")` on `data/reports/2026.txt` produce?  
**Answer:** `data/reports/2027.txt`, a Path under the same parent location with the final name changed.

**Question 13.** Can `Path.of("foo").toAbsolutePath().getParent()` differ from `Path.of("foo").getParent()`?  
**Answer:** Yes. The absolute Path can add prefixes from the working directory per provider; the parent of the original single-name relative Path was null.

**Question 14.** If a directory named `photos` exists on the file system, does `getFileName()` on a path to it return `photos`?  
**Answer:** Yes. The method reads the final name regardless of whether it is a real file or directory.

**Question 15.** In Java 7, should you write `Path.of(...)` or `Paths.get(...)`?  
**Answer:** `Paths.get(...)`. `Path.of` is a utility added in Java 11, though methods like `getRoot/getParent/getName` have existed since Java 7.

**Question 16.** Does calling `normalize()` prove a path is safe when a user provides input?  
**Answer:** No. Lexical normalization does not address all symlinks, permissions, and concurrent file system changes.

### Practice A — Five components

Update `PathComponentsDemo` to use `Path.of("src", "main", "java", "App.java")`. Predict `root`, `parent`, `fileName`, `nameCount`, and `getName(2)`, then verify with the program.

### Practice B — Root-only and empty Path

Run `PathBoundaryDemo`, adding checks for `getFileName()==null` on root-only, `getFileName().toString().isEmpty()` on empty Path, and the number of name elements in each case.

### Practice C — Out-of-bounds index

Call `Path.of("a","b").getName(2)` inside a `try/catch` for index errors, observe the exception, then fix the loop to `i < getNameCount()`. Never call this method with index equal to count in production code.

### Practice D — Normalize before or after getting parent?

Create `Path.of("a", ".", "b", "..", "c.txt")`. Compare `raw.getParent()`, `raw.normalize().getParent()`, and all name elements before/after. Explain why `getParent()` does not automatically remove `..`.

### Practice E — Extracting names with Path instead of String

Write a function taking a `Path` and returning a `List<String>` containing each `getName(i).toString()`. Test with a relative path, empty Path, and root-only Path; do not use `String.split`.

### Practice F — Breadcrumb

Write a function that processes the root separately and then iterates over names, creating cumulative Paths with `resolve` so a UI application can display each path level. Test on the current OS's default provider without hardcoding separator characters.

### Practice G — Real file I/O

Run `PathFilesystemDemo`, then change `notes.txt` to another name; verify `getFileName()` updates accordingly, `getParent()` still matches the temp directory, and `Files.readString` reads the expected content. Clean up the temp directory after the test.

### Practice H — User data

Simulate a user sending `../secret.txt` and inspect it with `Path.of(input).getNameCount()` and `getName(i)`. Explain why knowing `..` is present is only one check and is not enough to protect a file upload directory from symlinks/path traversal.

## 18. Official Documentation

- [Java SE 17 — Path](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): `getRoot`, `getFileName`, `getParent`, `getNameCount`, `getName`, `subpath`, `iterator`, `resolve`, `relativize`, `normalize`, and `toAbsolutePath`.
- [Java SE 17 — Paths](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Paths.html): `Paths.get` from Java 7.
- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): real file system operations, checking/reading/writing/creating files.
- [Java SE 17 — FileSystem](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystem.html): path syntax/provider and separators.
- [Java SE 17 — LinkOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/LinkOption.html): option for handling symbolic links when accessing metadata/real paths.
- [Java SE 17 — FileSystems](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystems.html): obtaining the default file system and other providers.

**Takeaway:** `getRoot()` asks "what root part does the path have?", `getFileName()` asks "what is the final name?", `getParent()` asks "what precedes the final name?", and `getNameCount()` and `getName(i)` access each name element after the root. These methods inspect **Path structure**, without verifying the real file system. Check for null on root/fileName/parent, remember root is excluded from the name count, and use `Files` when the task shifts from "inspecting names" to "operating on files".
