# Relative Paths Stored in Java Symbolic Links

**Topic:** Java 7 — File Links  
**Lesson:** Relative paths stored in links  
**Practice:** Java 17+ with NIO.2, specifically `Files.createSymbolicLink`, `Files.readSymbolicLink`, `Files.isSymbolicLink`, `LinkOption.NOFOLLOW_LINKS`, `Path.resolve`, `Path.relativize`, and `Path.toRealPath`. All of these are current APIs; this lesson does not rely on obsolete Java techniques.

## 1. The Core Issue: What Does a Symbolic Link Store?

A **symbolic link** (often called a *symlink*) is a filesystem entry carrying information pointing to another path. With NIO.2, you can create links, read back the stored target path, and instruct the filesystem to access through the link.

There are two kinds of targets:

- **Absolute target:** a path with a root, for example `/srv/app/data/report.txt` on Unix. This path is tied to an absolute filesystem location that has meaning at the time of use.
- **Relative target:** a path without a root, for example `../data/report.txt`. **The origin for interpreting this path is the directory containing the symbolic link**, not the JVM's working directory, not the project directory, not the `.java` source location, and not necessarily the directory where you run a terminal command.

Imagine the structure:

```text
workspace/
├── data/
│   └── report.txt          (actual file)
└── links/
    └── latest.txt          (symbolic link)
        ↳ ../data/report.txt
```

`latest.txt` stores the relative path `../data/report.txt`. When a program opens `workspace/links/latest.txt`, the filesystem starts from **`workspace/links/`**, interprets `..` up to `workspace/`, and continues to `data/report.txt`.

Diagram:

```text
Link path:     workspace/links/latest.txt
Link parent:   workspace/links/
Stored target: ../data/report.txt
Interpret:     workspace/links/ + ../data/report.txt
Lexical result: workspace/data/report.txt
```

**That is the semantics of a relative target in a symlink.** Do not take `../data/report.txt` and resolve it against `System.getProperty("user.dir")` to conclude where the symlink points.

> Remember: `Files.readSymbolicLink(link)` returns the **stored target path**; to understand what a relative target means, you need to know **the location of the link itself**.

## 2. Two Different `Path`s: The Link's Path and the Stored Path

Primary API signatures:

```java
Path Files.createSymbolicLink(
        Path link,
        Path target,
        FileAttribute<?>... attrs) throws IOException;

Path Files.readSymbolicLink(Path link)
        throws IOException;
```

These are shortened signatures for study; the actual signatures are static methods on `java.nio.file.Files`.

- `link` specifies **where to create the symbolic link entry** in the filesystem.
- `target` is the target path **stored inside the entry**. It can be absolute or relative; in principle, it does not need to exist when created.
- `attrs` are optional attributes supported by the provider to set upon symlink creation.
- `readSymbolicLink(link)` returns a `Path` carrying the target stored by `link`, belonging to the same filesystem as `link`. The method does not guarantee the target exists.
- Creating a symlink is an **optional operation**: the provider, filesystem, or OS permissions may disallow it. It can throw `UnsupportedOperationException` or `IOException`.

Creation example:

```java
Path link = Path.of("workspace", "links", "latest.txt");
Path storedTarget = Path.of("..", "data", "report.txt");

Files.createSymbolicLink(link, storedTarget);
```

This is only a snippet inside a method handling `IOException`. The parent directory of `link` must exist; the example does not automatically create the directory tree or the target file. Passing a relative `storedTarget` does not cause the JVM to write it as an absolute path.

**Important:** a relative link can make a project layout easier to *move together*. If the entire `workspace` directory is moved while keeping the internal `links/` and `data/` layout intact, the `../data/report.txt` relationship can remain valid. If **only the symlink entry** is moved to another directory, its interpretation can change completely.

### 2.1. A Symlink Is Not a Java Object Alias

`Path` only models a pathname. A symlink is a **real entry in the filesystem**; it can exist even without a target. Calling:

```java
Path a = Path.of("links", "latest.txt");
Path b = Path.of("data", "report.txt");
```

merely creates two `Path` objects; it **does not create a symbolic link**. `Files.createSymbolicLink(a,b)` is the operation asking the filesystem to create the link with target `b`. And because `b` is relative, it is interpreted from **`a`'s directory**, not from the working directory when you called `Path.of`.

Do not conflate:

- **A `Path` value:** a pathname representation.
- **A symbolic link entry:** a filesystem object carrying a stored target.
- **The real file the link points to:** may exist, disappear, be replaced, or lie outside application scope.
- **A hard link:** adds a directory entry to the same file object; it **does not store a relative target path string** like a symbolic link.

## 3. Pre-Computing a Relative Target with `Path.relativize`

If you have a known `Path link` and `Path target`, the standard way to find the relative path **from the link's directory to the target** is:

```java
Path link = root.resolve("links").resolve("latest.txt");
Path target = root.resolve("data").resolve("report.txt");

Path storedTarget =
        link.getParent().relativize(target);
```

This is a snippet; `root` is a suitable absolute/normalized `Path`, and the paths must belong to the same compatible filesystem/provider. The result in the diagram is `../data/report.txt`.

**Why `link.getParent()`, not `link.relativize(target)`?** Because a relative target is interpreted starting from **the directory containing the link**. Taking the relative path from the pathname `latest.txt` itself (a file entry) chooses the conceptually wrong origin.

**Why is compatibility required?** `relativize` is only defined on compatible `Path`s. Absolute and relative paths, or paths from two different filesystems, cannot arbitrarily be relativized. In complex layouts containing symlinks in parent paths, the calculation is **lexical** and does not necessarily preserve the physical filesystem object upon resolution.

### 3.1. Fully Cross-Platform Runnable Example: Path Calculation Only

Create `RelativeTargetPlanningDemo.java`:

```java
import java.nio.file.Path;

public class RelativeTargetPlanningDemo {
    static String portable(Path p) {
        return p.toString().replace('\\', '/');
    }

    public static void main(String[] args) {
        Path root = Path.of("workspace")
                .toAbsolutePath().normalize();

        Path link = root.resolve("links")
                .resolve("latest.txt");
        Path target = root.resolve("data")
                .resolve("report.txt");

        Path stored = link.getParent().relativize(target);
        Path interpreted = link.getParent()
                .resolve(stored).normalize();

        Path wrongFromWorkspace =
                root.resolve(stored).normalize();

        System.out.println("stored=" + portable(stored));
        System.out.println(
                "stored-relative=" + !stored.isAbsolute());
        System.out.println(
                "interpreted-right="
                + interpreted.equals(target));
        System.out.println(
                "wrong-from-root="
                + wrongFromWorkspace.equals(target));
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all RelativeTargetPlanningDemo.java
java RelativeTargetPlanningDemo
```

**Exact stdout on Windows/Linux/macOS:**

```text
stored=../data/report.txt
stored-relative=true
interpreted-right=true
wrong-from-root=false
```

This test works purely with `Path` in memory, **creates no symlinks**, and **needs no real files to exist**. `portable` only normalizes separators when printing to stdout so results are easy to verify across OSes; it does not alter paths used for I/O.

Analysis: if `stored` is mistakenly resolved from `root` instead of `link.getParent()`, the result differs. This is the root cause of many bugs when programmers call `Files.readSymbolicLink` and then resolve against `user.dir`.

### 3.2. No Need to Build Relative Paths by String Concatenation

Avoid:

```java
String stored = "../../" + name;
```

when the program already has two compatible `Path`s. String concatenation with separators can make wrong platform assumptions and easily miscount `..` levels. Instead, consider `link.getParent().relativize(target)` on normalized paths with matching semantics.

Even so, **do not automatically normalize a target path obtained from an untrusted source and assume it is safe**. Calculating the right path and authorizing access are two distinct problems. Section 13 explains that.

## 4. Reading the Stored Target with `Files.readSymbolicLink`

Once the symlink exists:

```java
Path stored = Files.readSymbolicLink(link);
```

`stored` is the **link's target path**. The method does not open the final file to read its content, does not convert it to absolute, and does not validate the business appropriateness of the target location.

If `stored.isAbsolute() == false`, a **syntactic** way to interpret it for display or layout inspection is:

```java
Path parent = link.toAbsolutePath().getParent();

Path candidate = stored.isAbsolute()
        ? stored
        : parent.resolve(stored);

Path lexicalLocation = candidate.normalize();
```

This is a snippet. When `link` is already absolute, `link.getParent()` can be used directly. If `link` is relative, using `toAbsolutePath()` here merely determines the symlink's directory location under the working directory; **it does not check whether the link exists**.

**More importantly:** `lexicalLocation` is the result of pathname arithmetic. When the filesystem contains symlinks in other components, `normalize()` can alter the meaning of a path containing `..`. To determine the **actual existing** object, use `toRealPath()` or the appropriate I/O operation per contract and handle `IOException` — though a single check still does not eliminate TOCTOU.

### 4.1. Runnable Example: Creating and Reading a Relative Link

Create `RelativeSymlinkDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class RelativeSymlinkDemo {
    static String portable(Path p) {
        return p.toString().replace('\\', '/');
    }

    public static void main(String[] args)
            throws IOException {
        Path root = Files.createTempDirectory("rel-symlink-");
        Path data = root.resolve("data");
        Path links = root.resolve("links");
        Path file = data.resolve("report.txt");
        Path link = links.resolve("latest.txt");
        Path storedTarget =
                Path.of("..", "data", "report.txt");

        try {
            Files.createDirectories(data);
            Files.createDirectories(links);
            Files.writeString(
                    file, "HELLO", StandardCharsets.UTF_8);

            try {
                Files.createSymbolicLink(link, storedTarget);
            } catch (IOException
                    | UnsupportedOperationException
                    | SecurityException ex) {
                System.out.println("symlink=unavailable");
                return;
            }

            Path stored = Files.readSymbolicLink(link);

            System.out.println("symlink=created");
            System.out.println(
                    "stored=" + portable(stored));
            System.out.println(
                    "stored-relative=" + !stored.isAbsolute());
            System.out.println(
                    "interpreted-target="
                    + link.getParent().resolve(stored)
                        .normalize().equals(file));
            System.out.println(
                    "read-through="
                    + Files.readString(
                        link, StandardCharsets.UTF_8));
            System.out.println(
                    "same-file=" + Files.isSameFile(link, file));
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(file);
            Files.deleteIfExists(links);
            Files.deleteIfExists(data);
            Files.deleteIfExists(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all RelativeSymlinkDemo.java
java RelativeSymlinkDemo
```

**stdout when the filesystem allows creating symlinks:**

```text
symlink=created
stored=../data/report.txt
stored-relative=true
interpreted-target=true
read-through=HELLO
same-file=true
```

**stdout when the provider/permissions disallow link creation:**

```text
symlink=unavailable
```

On some Windows configurations, creating symbolic links may require special privilege conditions or Developer Mode. The example **does not require privilege escalation**; it simply notes that the test could not run the link-creation branch in that environment. Do not catch all `IOException`s and report "success" in a real application if symlinks are a mandatory feature; here it is only used to make the example portable.

**What is verified when the creation branch succeeds:**

1. `Files.createSymbolicLink(link, storedTarget)` stores the relative target.
2. `Files.readSymbolicLink(link)` reads back the corresponding target, without returning an absolute target by default.
3. `link.getParent().resolve(stored).normalize()` matches the real file path in the demo-created layout.
4. `Files.readString(link, UTF_8)` follows the link to read the target file's content.
5. `Files.isSameFile(link,file)` confirms both paths reference the same file in the set-up scenario.
6. Cleanup deletes the **symlink first**, then deletes the target file and directories.

Note: if a provider returns a different yet filesystem-equivalent pathname representation, do not require every character byte from `readSymbolicLink` to match the original raw text string; use `Path` and the provider's contract for comparisons.

## 5. Relative Paths Are Not Always Based on `user.dir`

A very common mistake:

```java
Path stored = Files.readSymbolicLink(link);

// Wrong origin if stored is a symlink's relative target:
Path wrong = stored.toAbsolutePath();
```

`stored.toAbsolutePath()` uses the process working directory (per provider), **not the directory containing the link**. The `wrong` path may point to a different file or not exist at all.

Proper pattern to compute the syntactic layout:

```java
Path absoluteLink = link.toAbsolutePath();
Path stored = Files.readSymbolicLink(absoluteLink);

Path candidate = stored.isAbsolute()
        ? stored
        : absoluteLink.getParent().resolve(stored);
```

This is a snippet. `candidate` is still only a derived pathname; if you must be certain the file exists and where the link actually leads at check time, perform an operation with filesystem access and handle errors.

### 5.1. Two Levels of "Relative" to Separate

For instance, the `link` you pass to `Files.createSymbolicLink` can itself be relative:

```java
Path link = Path.of("links", "latest.txt");
Path target = Path.of("..", "data", "report.txt");
Files.createSymbolicLink(link, target);
```

There are **two distinct relationships**:

- `link` is a relative pathname when the application specifies where to **create the link entry**; in the default filesystem, it is resolved relative to the process's current working directory.
- `target` is a relative pathname **stored inside the link entry**; afterward, when accessed through the link, it is interpreted from **the link's parent**.

If the working directory changes later or a user opens the link from a different shell, the relative target **does not shift to follow the opener's working directory**. The origin remains the symlink entry's location in the filesystem.

### 5.2. Targets with Multiple Levels and Dot Segments

Suppose the layout is:

```text
app/
├── shared/
│   └── config.yml
└── modules/
    └── billing/
        └── config-link.yml -> ../../shared/config.yml
```

The link at `app/modules/billing/config-link.yml` stores `../../shared/config.yml`:

- One `..` from `billing` up to `modules`.
- Another `..` from `modules` up to `app`.
- Then down into `shared/config.yml`.

If you computed `../shared/config.yml`, it would point to `app/modules/shared/config.yml`, which is wrong. Calling `relativize` from `link.getParent()` avoids level-counting mistakes when both `Path`s share a logical root.

## 6. When Moving a Link, the Target Can Change Even Though the Stored String Does Not

This is the most important consequence of relative symlinks: **the target is interpreted relative to the link entry's current location**.

Initial example:

```text
project/
├── from/
│   ├── data.txt       content FROM
│   └── shortcut.txt -> data.txt
└── to/
    └── data.txt       content TO
```

If only `shortcut.txt` is moved from `from/` to `to/` via `Files.move`, the link still stores `data.txt`. However, it now resides in `to/`, so it points to `to/data.txt` and reads content `TO`.

**`Files.move` did not rewrite the stored string; the link's parent location changed.**

### 6.1. Runnable Example: Moving a Link Changes the File Pointed To

Create `RelativeLinkMoveDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class RelativeLinkMoveDemo {
    public static void main(String[] args)
            throws IOException {
        Path root = Files.createTempDirectory("move-link-");
        Path from = root.resolve("from");
        Path to = root.resolve("to");
        Path firstData = from.resolve("data.txt");
        Path secondData = to.resolve("data.txt");
        Path originalLink = from.resolve("shortcut.txt");
        Path movedLink = to.resolve("shortcut.txt");

        try {
            Files.createDirectory(from);
            Files.createDirectory(to);
            Files.writeString(
                    firstData, "FROM", StandardCharsets.UTF_8);
            Files.writeString(
                    secondData, "TO", StandardCharsets.UTF_8);

            try {
                Files.createSymbolicLink(
                        originalLink, Path.of("data.txt"));
            } catch (IOException
                    | UnsupportedOperationException
                    | SecurityException ex) {
                System.out.println("symlink=unavailable");
                return;
            }

            Path before = Files.readSymbolicLink(originalLink);
            String contentBefore = Files.readString(
                    originalLink, StandardCharsets.UTF_8);

            Files.move(originalLink, movedLink);

            Path after = Files.readSymbolicLink(movedLink);
            String contentAfter = Files.readString(
                    movedLink, StandardCharsets.UTF_8);

            System.out.println("symlink=created");
            System.out.println("before=" + contentBefore);
            System.out.println("stored-after=" + after);
            System.out.println("after=" + contentAfter);
            System.out.println(
                    "stored-unchanged=" + before.equals(after));
        } finally {
            Files.deleteIfExists(movedLink);
            Files.deleteIfExists(originalLink);
            Files.deleteIfExists(firstData);
            Files.deleteIfExists(secondData);
            Files.deleteIfExists(from);
            Files.deleteIfExists(to);
            Files.deleteIfExists(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all RelativeLinkMoveDemo.java
java RelativeLinkMoveDemo
```

**stdout if symlink creation succeeds:**

```text
symlink=created
before=FROM
stored-after=data.txt
after=TO
stored-unchanged=true
```

**stdout if symlinks cannot be created:**

```text
symlink=unavailable
```

The example uses two files with different content to prove **the resolved target object changed**. `Files.move` moves **the symlink entry itself**, not the file `from/data.txt`. Within the same filesystem and under permitted conditions, the stored relative target remains `data.txt`.

When implementing build/package/deploy systems, **do not move individual relative symlinks without accounting for the new parent location**. If the goal is to keep the link pointing to a specific file, you may need to **recreate the symlink with a new relative target** computed from the new parent or choose an absolute target suited to the environment.

### 6.2. When Moving the Entire Directory Tree

If you move the entire `project` tree while **preserving the relationship between links and targets**, internal relative symlinks usually retain their meaning because the relative paths between entries have not changed. However, links pointing **outside the tree** or links with ancestor symlinks/different mounts can break or change target objects.

Only use relative symlinks as a technique for relocatable layouts when you have adequate control over the **directory structure, packaging, and lifecycle**. There is no promise that "every relative symlink remains valid no matter where it is moved."

## 7. Link Exists Yet Target Does Not: Dangling Symlink

A **dangling symlink** (or broken symlink) is a link entry that still exists, while its target path does not resolve to an existing/accessible object. This occurs when:

- The target is deleted after creating the link.
- The link is moved to a different parent.
- A relative path was miscalculated.
- The target lies on an unmounted volume/mount.
- The path forms a symlink loop or cannot be resolved.
- Provider/permissions prevent the target from being determined.

Because `Files.createSymbolicLink` allows a **non-existent** target, a link can be dangling at the moment of creation on a suitable filesystem.

### 7.1. Two Different Ways to Ask "Does It Exist?"

`Files.exists(link)` **follows symbolic links** by default, meaning it asks about the state of the resolved target. For a dangling symlink, it typically returns `false`.

`Files.exists(link, LinkOption.NOFOLLOW_LINKS)` queries the state **of the link entry itself** without following; if the link entry exists and can be determined, it returns `true`.

In addition:

- `Files.isSymbolicLink(link)` checks whether the path is a symbolic link entry; if undetermined, it can return `false`.
- `Files.readSymbolicLink(link)` can return the stored target **even when the target does not exist**.
- `Files.isRegularFile(link)` follows the link by default, so a dangling link is not treated as a regular file via its target.
- `Files.readString(link)` needs to open the actual target; it can throw `NoSuchFileException` or another provider error when the target does not exist.

**Do not treat `Files.exists(link)==false` as proof that "another entry with that name can be created without conflict."** A dangling symlink can still occupy the pathname, causing `createFile`/`createSymbolicLink` to fail with already-exists.

### 7.2. Runnable Example: A Relative Target That Does Not Exist Yet

Create `DanglingRelativeLinkDemo.java`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

public class DanglingRelativeLinkDemo {
    public static void main(String[] args)
            throws IOException {
        Path root = Files.createTempDirectory("dangling-");
        Path link = root.resolve("shortcut.txt");
        Path stored = Path.of("missing.txt");

        try {
            try {
                Files.createSymbolicLink(link, stored);
            } catch (IOException
                    | UnsupportedOperationException
                    | SecurityException ex) {
                System.out.println("symlink=unavailable");
                return;
            }

            System.out.println("symlink=created");
            System.out.println(
                    "is-link=" + Files.isSymbolicLink(link));
            System.out.println(
                    "follows-exists=" + Files.exists(link));
            System.out.println(
                    "nofollow-exists="
                    + Files.exists(
                        link, LinkOption.NOFOLLOW_LINKS));
            System.out.println(
                    "stored=" + Files.readSymbolicLink(link));
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all DanglingRelativeLinkDemo.java
java DanglingRelativeLinkDemo
```

**stdout on a provider capable of creating dangling symlinks:**

```text
symlink=created
is-link=true
follows-exists=false
nofollow-exists=true
stored=missing.txt
```

**stdout when symlinks cannot be created:**

```text
symlink=unavailable
```

**Limitation of `Files.exists`:** returning `false` can also mean the status could not be determined due to I/O/permissions, not absolute proof of non-existence. For workflows needing clear differentiation, use `Files.readAttributes(..., NOFOLLOW_LINKS)` and handle checked `IOException`.

### 7.3. Link's `Path` and Target's `Path` Are Not One

In the example above:

- `link` has an absolute pathname inside the temp directory.
- `stored` equals `missing.txt` and **is relative**.
- `link.getParent().resolve(stored)` is a pathname under the temp directory.
- No real file exists at that pathname, yet **the symlink entry can still exist**.

When a broken link must be removed, `Files.deleteIfExists(link)` deletes that link entry without trying to delete a non-existent target.

## 8. How Do `normalize`, `toAbsolutePath`, and `toRealPath` Differ?

`Path` methods serve different purposes:

| API | Meaning | Needs real target? |
| --- | --- | --- |
| `normalize()` | Removes `.`/`..` according to provider **syntax** | No |
| `toAbsolutePath()` | Converts pathname to absolute per provider/working dir | Not necessarily |
| `resolve(other)` | Joins/resolves pathnames per `Path` rules | No |
| `relativize(other)` | Computes relative path from one path to another | No |
| `Files.readSymbolicLink(link)` | Reads target **stored** in symlink entry | **Link** must exist and be a symlink; target may not exist |
| `toRealPath()` | Finds real path of an existing entry; follows symlinks by default | Yes; may throw `IOException` |
| `toRealPath(NOFOLLOW_LINKS)` | Gets real path requesting not to resolve symlinks per option | Needs to locate real entry; provider-dependent |
| `Files.isSameFile(a,b)` | Checks whether two paths point to the same real file per contract | Usually needs filesystem access; may throw `IOException` |

**Specifically:** `normalize()` can change the filesystem object pointed to if the component before `..` is a symlink. Therefore, **do not treat lexical normalization as a full substitute for `toRealPath`**.

### 8.1. Runnable Example: `toRealPath` Following the Link vs Link Attributes

Create `LinkRealPathDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

public class LinkRealPathDemo {
    public static void main(String[] args)
            throws IOException {
        Path root = Files.createTempDirectory("realpath-link-");
        Path target = root.resolve("real.txt");
        Path link = root.resolve("alias.txt");

        try {
            Files.writeString(
                    target, "REAL", StandardCharsets.UTF_8);

            try {
                Files.createSymbolicLink(
                        link, Path.of("real.txt"));
            } catch (IOException
                    | UnsupportedOperationException
                    | SecurityException ex) {
                System.out.println("symlink=unavailable");
                return;
            }

            BasicFileAttributes linkAttrs =
                    Files.readAttributes(
                        link, BasicFileAttributes.class,
                        LinkOption.NOFOLLOW_LINKS);

            System.out.println("symlink=created");
            System.out.println(
                    "lexical-different="
                    + !link.normalize().equals(
                        target.normalize()));
            System.out.println(
                    "follow-same-real="
                    + link.toRealPath().equals(
                        target.toRealPath()));
            System.out.println(
                    "nofollow-is-link="
                    + linkAttrs.isSymbolicLink());
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(target);
            Files.deleteIfExists(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all LinkRealPathDemo.java
java LinkRealPathDemo
```

**stdout if symlink creation succeeds:**

```text
symlink=created
lexical-different=true
follow-same-real=true
nofollow-is-link=true
```

**stdout if symlink creation fails:**

```text
symlink=unavailable
```

`link.normalize()` and `target.normalize()` are two distinct pathnames, whereas `toRealPath()` called on `link` **follows** to the target by default and thus shares the same real location. `BasicFileAttributes` with `NOFOLLOW_LINKS` describes the **link entry**, not the file `real.txt`.

When code only needs the **stored target** to record in a link report, use `Files.readSymbolicLink`. When code needs to know **which file is pointed to and the target must exist**, use filesystem access and `toRealPath`/`Files.isSameFile` as needed, handling exceptions and concurrent changes.

## 9. Symlinks Pointing to Directories Follow the Same Principle

A symlink can store a relative target pointing to a **directory**, not just a regular file:

```text
workspace/
├── data/
│   └── guide.txt
└── links/
    └── current -> ../data
```

Here `links/current` points to directory `data`. When requesting `links/current/guide.txt`, the filesystem traverses the link entry to access `data/guide.txt` via the relationship.

Do not confuse:

- `Files.isDirectory(link)` follows the link by default, so it can return `true`.
- `Files.isDirectory(link, NOFOLLOW_LINKS)` inspects the link entry, so it does not treat it as a directory when it is a symlink.
- `Files.isSymbolicLink(link)` distinguishes the link entry.
- `Files.readSymbolicLink(link)` returns the stored target `../data`; not the full target tree.
- `Files.walkFileTree` does not follow symbolic links by default unless `FOLLOW_LINKS` is requested per contract.

### 9.1. Runnable Example: Relative Link to a Directory

Create `RelativeDirectoryLinkDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

public class RelativeDirectoryLinkDemo {
    static String portable(Path p) {
        return p.toString().replace('\\', '/');
    }

    public static void main(String[] args)
            throws IOException {
        Path root = Files.createTempDirectory("dir-link-");
        Path data = root.resolve("data");
        Path links = root.resolve("links");
        Path guide = data.resolve("guide.txt");
        Path link = links.resolve("current");

        try {
            Files.createDirectory(data);
            Files.createDirectory(links);
            Files.writeString(
                    guide, "GUIDE", StandardCharsets.UTF_8);

            try {
                Files.createSymbolicLink(
                    link, Path.of("..", "data"));
            } catch (IOException
                    | UnsupportedOperationException
                    | SecurityException ex) {
                System.out.println("symlink=unavailable");
                return;
            }

            System.out.println("symlink=created");
            System.out.println(
                    "stored="
                    + portable(Files.readSymbolicLink(link)));
            System.out.println(
                    "follow-directory=" + Files.isDirectory(link));
            System.out.println(
                    "nofollow-directory="
                    + Files.isDirectory(
                        link, LinkOption.NOFOLLOW_LINKS));
            System.out.println(
                    "nested-read="
                    + Files.readString(
                        link.resolve("guide.txt"),
                        StandardCharsets.UTF_8));
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(guide);
            Files.deleteIfExists(data);
            Files.deleteIfExists(links);
            Files.deleteIfExists(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all RelativeDirectoryLinkDemo.java
java RelativeDirectoryLinkDemo
```

**stdout if symlink creation succeeds:**

```text
symlink=created
stored=../data
follow-directory=true
nofollow-directory=false
nested-read=GUIDE
```

**stdout when provider/permissions disallow:**

```text
symlink=unavailable
```

Windows may have specific symlink type requirements for files versus directories; therefore the demo creates an **actual target directory** before creating the link. In production programs, do not assume every filesystem/provider allows creating links to directories, and handle permissions/exceptions appropriately.

## 10. Copying a Symlink with a Relative Target: Follow or Copy the Link Itself?

`Files.copy(source,target)` has two important behaviors when `source` is a symlink:

- **Default:** follows the source symlink and copies the pointed-to file's content if possible.
- **With `LinkOption.NOFOLLOW_LINKS`:** requests copying the **symbolic link entry itself** instead of the target; the destination provider must support creating symlinks.

**Consequence of copying the symlink itself:** the stored target may remain `data.txt`, yet **the copied entry resides in a different parent directory**, so it can point to a different file or become a dangling link.

Do not equate copying a symlink with `NOFOLLOW_LINKS` to copying target content; and do not treat `Files.copy` as a tool that automatically rewrites relative paths when the destination changes.

### 10.1. Runnable Example: Two Copy Modes Yield Two Different Results

Create `CopyRelativeLinkDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

public class CopyRelativeLinkDemo {
    public static void main(String[] args)
            throws IOException {
        Path root = Files.createTempDirectory("copy-link-");
        Path from = root.resolve("from");
        Path to = root.resolve("to");
        Path fromData = from.resolve("data.txt");
        Path toData = to.resolve("data.txt");
        Path original = from.resolve("shortcut.txt");
        Path contentCopy = to.resolve("content.txt");
        Path linkCopy = to.resolve("link-copy.txt");

        try {
            Files.createDirectory(from);
            Files.createDirectory(to);
            Files.writeString(
                    fromData, "FROM", StandardCharsets.UTF_8);
            Files.writeString(
                    toData, "TO", StandardCharsets.UTF_8);

            try {
                Files.createSymbolicLink(
                    original, Path.of("data.txt"));
            } catch (IOException
                    | UnsupportedOperationException
                    | SecurityException ex) {
                System.out.println("symlink=unavailable");
                return;
            }

            Files.copy(original, contentCopy);
            Files.copy(
                    original, linkCopy,
                    LinkOption.NOFOLLOW_LINKS);

            System.out.println("symlink=created");
            System.out.println(
                    "content-copy-is-link="
                    + Files.isSymbolicLink(contentCopy));
            System.out.println(
                    "content-copy-text="
                    + Files.readString(
                        contentCopy, StandardCharsets.UTF_8));
            System.out.println(
                    "link-copy-is-link="
                    + Files.isSymbolicLink(linkCopy));
            System.out.println(
                    "link-copy-stored="
                    + Files.readSymbolicLink(linkCopy));
            System.out.println(
                    "original-text="
                    + Files.readString(
                        original, StandardCharsets.UTF_8));
            System.out.println(
                    "link-copy-text="
                    + Files.readString(
                        linkCopy, StandardCharsets.UTF_8));
        } finally {
            Files.deleteIfExists(linkCopy);
            Files.deleteIfExists(contentCopy);
            Files.deleteIfExists(original);
            Files.deleteIfExists(fromData);
            Files.deleteIfExists(toData);
            Files.deleteIfExists(from);
            Files.deleteIfExists(to);
            Files.deleteIfExists(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CopyRelativeLinkDemo.java
java CopyRelativeLinkDemo
```

**stdout when provider supports creating and copying symlinks:**

```text
symlink=created
content-copy-is-link=false
content-copy-text=FROM
link-copy-is-link=true
link-copy-stored=data.txt
original-text=FROM
link-copy-text=TO
```

**stdout when the initial symlink cannot be created:**

```text
symlink=unavailable
```

Because `to/data.txt` contains `TO`, the copied link with stored target `data.txt` at `to/link-copy.txt` points to **the file in the `to` directory**, not `from/data.txt`. Meanwhile, the default copy creates content file `content.txt` containing `FROM`, which is **not a symlink**.

**Portability:** if a provider allows creating the initial link yet does not support copying links with `NOFOLLOW_LINKS` on the destination filesystem, the second copy can throw `IOException`/`UnsupportedOperationException`. The demo lets that error propagate rather than silently pretending success; real applications must pick an explicit policy (materialize target bytes, report unsupported, or recreate the link for the new location).

### 10.2. Copying a Link into a Dangling Link

If `to/data.txt` does **not** exist, the copy `to/link-copy.txt` can still exist as a symbolic link with stored target `data.txt`, yet default following will not find a target. `Files.exists(toLink,NOFOLLOW_LINKS)` can be `true` while `Files.exists(toLink)` is `false`.

**Do not "fix a link" by taking raw `readSymbolicLink` and calling `toAbsolutePath()`**: doing so uses the working directory instead of the source link's parent. If you need to preserve the exact target object, determine the source link target properly, then compute a new relative path **from the destination link's parent**.

## 11. Deleting a Symbolic Link Does Not Delete the Target File

`Files.delete(link)` or `Files.deleteIfExists(link)` deletes the **symbolic link entry**, not the content of the final file the link points to. This is crucial for cleanup and managing dangling symlinks.

### 11.1. Runnable Example: Unlink and the Real File Remains

Create `DeleteRelativeLinkDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

public class DeleteRelativeLinkDemo {
    public static void main(String[] args)
            throws IOException {
        Path root = Files.createTempDirectory("delete-link-");
        Path target = root.resolve("file.txt");
        Path link = root.resolve("alias.txt");

        try {
            Files.writeString(
                    target, "SAFE", StandardCharsets.UTF_8);

            try {
                Files.createSymbolicLink(
                    link, Path.of("file.txt"));
            } catch (IOException
                    | UnsupportedOperationException
                    | SecurityException ex) {
                System.out.println("symlink=unavailable");
                return;
            }

            System.out.println("symlink=created");
            Files.delete(link);

            System.out.println(
                    "link-removed="
                    + !Files.exists(
                        link, LinkOption.NOFOLLOW_LINKS));
            System.out.println(
                    "target-preserved="
                    + Files.readString(
                        target, StandardCharsets.UTF_8)
                        .equals("SAFE"));
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(target);
            Files.deleteIfExists(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all DeleteRelativeLinkDemo.java
java DeleteRelativeLinkDemo
```

**stdout if symlink creation succeeds:**

```text
symlink=created
link-removed=true
target-preserved=true
```

**stdout if symlink creation is unavailable:**

```text
symlink=unavailable
```

Do not confuse this with `Files.delete(link.resolve("child.txt"))` if `link` points to a **directory**: that operation acts on the `child.txt` entry under the target directory after traversing through the link, rather than only deleting the directory link. When cleaning up untrusted directory trees, use a visitor with a clear follow-link policy instead of constructing pathnames under a link and calling delete blindly.

## 12. Symlinks Differ from Hard Links and Application Shortcuts

**Symbolic link:** stores a target pathname; the target may be relative/absolute, may not exist, and may change meaning when the link changes parent.

**Hard link:** another directory entry pointing to the same file object. `Files.createLink(newLink,existing)` uses the hard-link mechanism when supported by the provider. It does not store a pathname string like `"`../data/real.txt`"` to be re-resolved on every use. Thus, the "stored relative path" model in this lesson **does not apply to hard links**.

**Application shortcut/alias:** for example, a Windows `.lnk` file is its own format, not a filesystem symbolic link recognized by `Files.isSymbolicLink`. Do not confuse `.lnk` files with NIO.2 symlink entries.

**Do not infer equivalence merely from user interfaces:** file managers may display arrow icons for several different kinds of links. In Java, choose APIs based on the actual entry type.

| Characteristic | Symbolic link | Hard link |
| --- | --- | --- |
| Stores target pathname to resolve? | Yes | Not under the symlink model |
| Can target pathname be relative? | Yes | No corresponding concept of stored target path |
| Target missing at creation? | Possible | No; hard links require an existing file object |
| Changing link's parent affects stored relative path? | Can change the resolved target | No stored-target mechanism |
| `Files.readSymbolicLink` works? | Yes, if provider supports it | Not a symlink; usually fails |
| `Files.delete(link)` | Deletes link entry | Deletes directory entry; data may remain via other hard links |

## 13. Security: Relative Targets Can Escape Root

Suppose an application allows creating symlinks in `uploads/links` and a client can supply a target like `../data/report.txt`. Without validation, a client could supply more `..` segments, an absolute path, or a link into sensitive areas.

A minimal **lexical check** for illustration:

1. The trusted root is an absolute, normalized `Path`.
2. The symlink entry is expected to reside under root per application structure.
3. If policy allows only relative targets, reject `stored.isAbsolute()`.
4. Resolve `stored` **from the link's parent**, not from the JVM working directory.
5. Normalize the result **for syntactic checking** and use component-wise `Path.startsWith(root)`, not `String.startsWith`.

### 13.1. Runnable Example: Lexical Path Check, No Symlink Permission Needed

Create `RelativeLinkBoundaryDemo.java`:

```java
import java.nio.file.Path;

public class RelativeLinkBoundaryDemo {
    static boolean lexicalInside(
            Path trustedRoot,
            Path link,
            Path storedTarget) {
        Path root = trustedRoot
                .toAbsolutePath().normalize();
        Path location = link
                .toAbsolutePath().normalize();

        if (!location.startsWith(root)
                || storedTarget.isAbsolute()) {
            return false;
        }

        Path candidate = location.getParent()
                .resolve(storedTarget).normalize();
        return candidate.startsWith(root);
    }

    public static void main(String[] args) {
        Path root = Path.of("sandbox")
                .toAbsolutePath().normalize();
        Path link = root.resolve("links")
                .resolve("current.txt");

        Path within = Path.of(
                "..", "data", "report.txt");
        Path escapes = Path.of(
                "..", "..", "private.txt");
        Path absolute = root.resolve("secret.txt");

        System.out.println(
                "inside-lexically="
                + lexicalInside(root, link, within));
        System.out.println(
                "escape-lexically="
                + lexicalInside(root, link, escapes));
        System.out.println(
                "absolute-lexically="
                + lexicalInside(root, link, absolute));
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all RelativeLinkBoundaryDemo.java
java RelativeLinkBoundaryDemo
```

**Exact stdout on all operating systems:**

```text
inside-lexically=true
escape-lexically=false
absolute-lexically=false
```

**Crucial limitation:** this function inspects **path names syntactically** only. It **does not prove** subsequent I/O stays inside `root` when:

- A parent component of the link/target is a symlink pointing outside.
- Another process swaps an entry between check and file open (TOCTOU).
- The filesystem has mount points, junctions/reparse points, hard links, or identity aliases.
- The caller has higher privileges and can cross other security boundaries.
- The target sits at a lexically accepted root location yet resolves through another symlink.

With untrusted data, **do not use the check above as a complete sandbox**. A real solution must restrict process privileges, operate only within server-managed directories, verify real locations per policy, consider directory-handle-based primitives such as `SecureDirectoryStream` when supported by the provider, and prevent races. For most services, **avoiding letting clients create arbitrary symlinks** is much easier to control.

### 13.2. Do Not Trust `NOFOLLOW_LINKS` to Solve Everything

`LinkOption.NOFOLLOW_LINKS` adjusts how certain specific operations handle the **final symlink** or attributes. It does not guarantee all **parent directories** in the pathname are ordinary paths and does not eliminate TOCTOU.

For example, `Files.readAttributes(link, BasicFileAttributes.class, NOFOLLOW_LINKS)` can report that the final entry is a symlink. Yet if the parent `uploads/links` is a symlink controlled by another actor, looking up the entry already traversed that parent per provider rules.

Understand **each overload**: `NOFOLLOW_LINKS` does not mean the same thing in every API. Do not pass it indiscriminately to every method and claim outside-root paths are blocked.

### 13.3. Avoid String-Prefix Comparisons

Wrong:

```java
boolean allowed = candidate.toString()
        .startsWith(root.toString());
```

`/data/private-extra` has the text prefix `/data/private`, yet is not an entry under directory `/data/private`. `Path.startsWith(root)` compares by provider **name elements**, which is better suited for lexical checks. **Filesystem-level symlink and race controls are still required.**

## 14. Create, Move, Copy, and Delete: Behavior Comparison Table

| Task | Method | Effect on stored relative target |
| --- | --- | --- |
| Create link | `Files.createSymbolicLink(link, stored)` | Stores relative/absolute target per provider capability |
| Read link | `Files.readSymbolicLink(link)` | Returns stored target; does not require target to exist |
| Read content through link | `Files.readString(link, UTF_8)` | Follows link to read target file content |
| Check link entry | `Files.isSymbolicLink(link)` | Checks whether pathname is a symlink |
| Default existence check | `Files.exists(link)` | Follows link; dangling is usually `false` |
| No-follow existence check | `Files.exists(link, NOFOLLOW_LINKS)` | Checks link entry; dangling is usually `true` |
| Read attributes without following | `Files.readAttributes(link, BasicFileAttributes.class, NOFOLLOW_LINKS)` | Attributes of the link entry |
| Default real path calculation | `link.toRealPath()` | Follows link; requires target to exist |
| Default copy | `Files.copy(link,dest)` | Copies **target content** if possible |
| No-follow copy | `Files.copy(link,dest,NOFOLLOW_LINKS)` | Copies **link entry** if provider supports; stored relative target may change meaning |
| Move link | `Files.move(link,dest)` | Moves link entry; does not automatically recompute relative target |
| Delete link | `Files.deleteIfExists(link)` | Deletes link entry, not the final file |
| Create hard link | `Files.createLink(newEntry,existingFile)` | Does not store a symlink-style target pathname |

**Choose the API according to your actual goal**: do you want to copy file content, copy the link entry, preserve a relocatable relative relationship, or keep the final file intact? Those four goals are not identical.

## 15. Portability on Windows, Unix, and Other Providers

Symlinks are a **filesystem/provider feature**, not a Java API guaranteed to create links everywhere. The same program may encounter:

- `UnsupportedOperationException`: implementation does not support symbolic links.
- `IOException`/`FileSystemException`: filesystem, permissions, link creation conditions, or I/O disallow it.
- `FileAlreadyExistsException`: link name already has an entry; usually a subtype of `IOException`.
- `NotLinkException`: attempting `readSymbolicLink` on a non-symlink entry, on providers reporting this subtype.
- `NoSuchFileException`: link entry does not exist or following the target cannot find the file.
- `SecurityException`: permission policy related to provider/JVM operation.
- `FileSystemLoopException` or other I/O error: symlink chain has a cycle when attempting resolution.

**Windows:** may require specific OS privileges/settings to create symlinks. Java demos must not require learners to elevate to administrator just to run an example. If an environment lacks privileges, you can study pathname calculations on any machine and run integration tests on a suitable Linux/POSIX environment, or configure Windows according to organizational policy.

**Unix/Linux:** symlinks are usually supported on common filesystems, though permissions, mount policies, namespaces/containers, and special filesystems can still cause link creation/reading to fail.

**ZIP/JAR filesystems:** do not assume every provider has symbolic link entries or stores targets like the default provider. Test support on actual filesystems and let unsupported errors propagate to the proper layer.

### 15.1. Test Features Instead of Hardcoding OS Names

Do not write:

```java
if (System.getProperty("os.name").contains("Windows")) {
    // Always no symlinks.
}
```

Different Windows configurations can allow symlinks, while a POSIX OS may have a restricted file store. Instead, for **integration tests**, attempt creating a link inside a temporary directory on the actual target filesystem, handle exceptions, clean up safely, and **distinguish skipped tests from verified functionality**.

If symlinks are a **mandatory product requirement**, the application should fail explicitly when creation fails, rather than silently falling back to copying files or creating `.lnk` shortcuts and treating them as equivalent semantics.

## 16. Application Scenarios

### 16.1. Relocatable Deployment Layout

A package has:

```text
release/
├── versions/
│   └── 2026-11/
│       └── config.json
└── config-current.json -> versions/2026-11/config.json
```

The relative link captures an internal relationship, so when `release` is moved with its structure intact, it can continue working. However, version changes, access permissions, and atomic publishing policies must still be managed; a symlink does not automatically become a transaction or backup.

### 16.2. Plugins with Shared Libraries

`plugins/example/resources` may store a relative target like `../../shared/resources`. When copying only that single plugin to another directory, the relative path may point to the wrong place. Packaging tools must decide whether to copy **target content**, copy the **link entry**, or recompute the relative target from the new location.

### 16.3. Development Workspace

A `current` symlink can point to the current build so scripts do not have to change paths on every build. If only the target file changes, the symlink still stores the relative pathname; if the link's parent changes, the same stored target acquires a different meaning. When updating a link, consider creating a temporary entry and renaming per filesystem contract rather than deleting the link and leaving an unmanaged gap.

### 16.4. Backup and Archive

If a backup stores only the **target content** of every symlink, restoring will not preserve the link topology. If a backup stores the **stored relative target**, restoring into a different directory layout can create dangling links or links pointing to unintended files. Define the backup contract explicitly: content, metadata, link topology, root mapping, and security policy.

**Do not assume a symlink automatically duplicates files**: a link does not duplicate target content on disk.

## 17. Common Mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Reading `readSymbolicLink(link)` then calling `toAbsolutePath` | Resolves from working directory instead of link parent | Relative stored targets must be interpreted from `link.getParent()` |
| Computing target via `link.relativize(target)` | Picks wrong origin vs the directory containing the link | Use `link.getParent().relativize(target)` |
| Concatenating `"../"` repeatedly with `String` | Easy to miscount levels and OS separators | Use `Path`/relativize on compatible paths |
| Thinking `Files.createSymbolicLink` also creates the target file | It only creates the link entry | Create the target separately if business logic requires it |
| Thinking the target must exist when creating a link | Can create dangling symlinks | Decide whether the product permits dangling links |
| Thinking `Files.exists(link) == false` means the entry name is free | A dangling link may exist | Check `NOFOLLOW_LINKS` and handle create conflicts |
| Thinking stored targets are always absolute | Links can store relative targets | Check `stored.isAbsolute()` |
| Thinking moving a link does not change where it points | New parent alters the relative target's meaning | Revalidate/rewrite relative targets after move if needed |
| Thinking copying a link always preserves the link by default | Default copy usually follows source links | Pass `NOFOLLOW_LINKS` when intending to copy the link entry |
| Thinking NOFOLLOW link copy always keeps the same final file | The copied link's parent differs from the original parent | Recompute relative targets for the new location if needed |
| Thinking `Files.delete(link)` deletes the target | Deletes the link entry | Distinguish deleting an alias from deleting the real file |
| Thinking `normalize()` is a realpath | `normalize` is purely lexical; can change semantics across symlink + `..` | Use filesystem operations when real verification is required |
| Thinking `NOFOLLOW_LINKS` blocks symlinks in every parent | Option scope depends on the method | Design boundary/permissions/TOCTOU controls separately |
| Thinking Windows never supports symlinks | Capability depends on privileges, configuration, and file store | Test on real filesystems rather than inferring from OS name |
| Treating a hard link as a symlink storing a pathname | Hard links do not store relative targets | Use `createLink`/`createSymbolicLink` according to intent |
| Passing an `http:` URI to `createSymbolicLink` as a local file | URIs are not corresponding filesystem `Path`s | Create `Path`s in an appropriate provider; HTTP is not a local file link |
| Putting a client-supplied symlink target under root and trusting lexical prefix | Symlinks + TOCTOU can escape root | Restrict capabilities, verify real boundaries, and enforce OS permissions |

## 18. Code Review Checklist

1. Where does the **link entry** reside? Is `link` absolute, and is its parent clear?
2. Is the stored target **relative or absolute**? Is there a rationale for this choice?
3. Is a relative target computed **from the link's parent**, not from `user.dir`?
4. Is `Path.relativize` used on two paths sharing a compatible root/provider?
5. Is the link created inside an existing parent directory controlled by the application?
6. Are `UnsupportedOperationException`, `IOException`, and symlink creation permissions handled?
7. Do you distinguish link-entry existence from final-file existence with `NOFOLLOW_LINKS` when needed?
8. Is `Files.readSymbolicLink` used to read the stored target rather than guessing via `toRealPath`?
9. If verifying the real file is needed, are `toRealPath` and check timing handled?
10. When moving/copying a link to a new parent, is the relative target updated/revalidated?
11. For `Files.copy`, is following the target vs `NOFOLLOW_LINKS` chosen per contract?
12. When deleting a link, do you avoid deleting real files by operating mistakenly beneath a directory link?
13. Are multi-layer symlink chains, loops, or dangling targets accounted for?
14. Are symbolic links distinguished from hard links and application shortcuts?
15. Are symbolic link entries handled properly in backup/restore and package deployment?
16. Are process permissions restricted to prevent link traversal into sensitive areas?
17. Are TOCTOU and symlinks in parent paths mitigated with appropriate filesystem-level design?
18. Are there passing tests on a symlink-supporting provider and tests for lacking permissions?
19. Are target Windows/macOS/Linux filesystems and mounts tested per actual support?
20. Are skips due to environment limits distinguished from QA of properly executed Java behavior?

## 19. Exercises

**Exercise 1 — Compute relative target.** Run `RelativeTargetPlanningDemo`, changing the layout to `app/modules/billing/link` and `app/shared/config.yml`. Predict the stored target by counting `..`, then verify with `link.getParent().relativize(target)`.

**Exercise 2 — Create a link with a relative target.** Run `RelativeSymlinkDemo` on a filesystem permitting symlinks, verifying `Files.readSymbolicLink` returns a relative `Path` and `Files.readString(link)` reads the real file's content.

**Exercise 3 — Move link.** Run `RelativeLinkMoveDemo` and explain why the stored target `data.txt` stays unchanged while the content read through the symlink changes. Try moving the entire directory tree and analyze how the internal relationship is preserved.

**Exercise 4 — Dangling link.** Run `DanglingRelativeLinkDemo`. Compare `Files.exists(link)`, `Files.exists(link,NOFOLLOW_LINKS)`, and `Files.isSymbolicLink(link)`. Create the real target afterward and predict the results.

**Exercise 5 — Realpath.** Run `LinkRealPathDemo`; find the difference between `link.normalize()` and `link.toRealPath()`. Explain why a lexical path is insufficient as proof of a security boundary.

**Exercise 6 — Link to directory.** Run `RelativeDirectoryLinkDemo`. Try creating a nested directory under `data` and reading through `links/current`. Why does `Files.isDirectory(link,NOFOLLOW_LINKS)` disagree with `Files.isDirectory(link)`?

**Exercise 7 — Copy target vs copy link.** Run `CopyRelativeLinkDemo`; delete `to/data.txt` in the setup, copy the symlink with `NOFOLLOW_LINKS`, and analyze why the copied link becomes dangling while the default content copy remains `FROM`.

**Exercise 8 — Delete link.** Run `DeleteRelativeLinkDemo`. Explain why deleting the symlink does not delete the target file, and why deleting a child file under a directory symlink can affect the real directory.

**Exercise 9 — Security.** Run `RelativeLinkBoundaryDemo`. Add input `../../../secrets.txt` and explain why the lexical guard rejects it, yet still cannot prevent parent symlinks or concurrent replacement.

**Exercise 10 — Package design.** A build tool copies folder `plugins/feature` containing symlink `resources -> ../../shared/resources` to another location. Design the options: copy content, preserve link topology, or recompute relative targets; state policies when the target does not exist and when the filesystem does not support symlinks.

**Exercise 11 — Support matrix.** Write an integration test on Windows and Linux; use a temp directory on a real file store and test creating/reading/deleting symlinks. When symlink creation fails due to permissions, report **SKIPPED_UNAVAILABLE** for optional tests, yet **fail clearly** if the product feature is mandatory.

## 20. Conclusion

- **A relative symlink stores a rootless pathname**, such as `../data/report.txt`.
- **The filesystem interprets a relative target from the symlink's own directory**, not from the JVM working directory or where a user opens the link.
- **`Files.createSymbolicLink(link,target)`** creates a link entry if provider/permissions allow; the target may not exist yet.
- **`Files.readSymbolicLink(link)`** returns the stored target without guaranteeing target existence or returning a realpath.
- **`link.getParent().relativize(target)`** is usually the sensible way to compute a stored relative target when two `Path`s are compatible; `link.getParent().resolve(stored)` interprets it syntactically when needed.
- **Moving/copying a symlink entry to a different parent can change the meaning of its relative target** even though the stored string remains identical.
- **A dangling symlink** can make `Files.exists(link)` return `false` while `Files.exists(link,NOFOLLOW_LINKS)` returns `true`.
- **`normalize` differs from `toRealPath`**; lexical checks do not replace symlink, permission, TOCTOU, and actual access controls.
- **`NOFOLLOW_LINKS`** is useful for checking/copying link entries, yet is not a comprehensive security solution.
- **Java 17+ uses current NIO.2 APIs**; symlink creation is optional, so test provider capability and distinguish unprivileged branches rather than treating them as Java obsolescence.

## Official Documentation

- [Files — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html): `createSymbolicLink`, `readSymbolicLink`, `isSymbolicLink`, `exists`, `copy`, `move`, and `delete`.
- [Path — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Path.html): `getParent`, `resolve`, `relativize`, `normalize`, and `toRealPath`.
- [LinkOption — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/LinkOption.html): `NOFOLLOW_LINKS`.
- [BasicFileAttributes — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html): `isSymbolicLink` and entry attributes.
- [FileVisitOption — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/FileVisitOption.html): `FOLLOW_LINKS` in tree traversal.