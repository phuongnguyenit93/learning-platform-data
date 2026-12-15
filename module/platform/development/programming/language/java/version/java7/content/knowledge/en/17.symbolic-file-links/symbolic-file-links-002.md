# Creating and Reading Symbolic Link Targets in Java

## 1. Overview: What Is a Symbolic Link?

In a filesystem, a **symbolic link** (symlink) is an entry carrying a **path reference to another entry**. A link can point to a file, a directory, another link, or even a path that **does not yet exist** at creation time.

Example:

~~~text
workspace/
├── original.txt
└── shortcut.txt -> original.txt
~~~

`shortcut.txt` is the link, and `original.txt` is the target. Two core Java NIO.2 APIs:

~~~java
Files.createSymbolicLink(link, target);
Path storedTarget = Files.readSymbolicLink(link);
~~~

These are two illustrative lines inside a method with `link` and `target` of type `Path`. **The parameter order on creation is `link` first, `target` second.**

Important distinctions:

- `Files.createSymbolicLink` creates a **link entry**; it does not copy file content and does not automatically create the target file.
- `Files.readSymbolicLink` reads the **stored target path** inside the link and returns a `Path`. It **does not read the target's content**.
- When opening `Files.readString(link, UTF_8)`, the system may **follow the link** to read the target file, which is a different operation from `readSymbolicLink`.
- Symlinks are a **FileSystem provider and OS permission-dependent** feature, not guaranteed to be creatable on every machine.

This lesson belongs to the **File Links** topic of Java 7. The two APIs above, `Path`, `LinkOption.NOFOLLOW_LINKS`, `Files.isSymbolicLink`, and `Files.isSameFile` have existed since **Java 7** and remain supported in modern Java. Complete programs in this lesson use **Java 17+** and Java 11+'s `Files.readString/writeString` to keep examples readable.

### 1.1. What Should You Master After This Lesson?

1. Create symbolic links using `Files.createSymbolicLink(link, target)` with either absolute or relative targets.
2. Read the target path using `Files.readSymbolicLink(link)`, without confusing it with reading file data.
3. Understand that a **relative target is resolved from the directory containing the link**, not from the process working directory.
4. Distinguish the link entry from the target file via `isSymbolicLink`, `exists(..., NOFOLLOW_LINKS)`, and `readAttributes`.
5. Know how to create/read **dangling links**, link chains, directory links, and deletion behavior.
6. Classify `NotLinkException`, `NoSuchFileException`, `FileAlreadyExistsException`, `UnsupportedOperationException`, and `IOException` errors.
7. Check whether "two `Path`s refer to the same real file" using `Files.isSameFile`, as distinct from `Path.equals()`.
8. Understand Windows/Linux/macOS limitations, symlink creation privileges, security risks, and TOCTOU.
9. Write runnable Java tests that report PASS only after actually creating and reading a link on a supporting filesystem.

**Testing note:** The programs were compiled with `javac -encoding UTF-8 --release 17` and ran successfully on OpenJDK 21/Linux permitting symlink creation. A separately tested Windows environment threw `FileSystemException` when creating a symlink. The programs include a `symlinkTest=SKIPPED` branch when link creation fails. **SKIPPED does not prove symlinks work on that runner.**

## 2. API Signatures and Contracts

### 2.1. Creating a Link

~~~java
public static Path createSymbolicLink(
        Path link,
        Path target,
        FileAttribute<?>... attrs
) throws IOException
~~~

This presents the API signature, not a standalone Java class. According to the Javadoc:

- **`link`:** The path of the new symbolic link entry.
- **`target`:** The path stored in the link; may be absolute or relative, and by contract does not need to exist yet.
- **`attrs`:** Optional varargs of attributes to set upon creation, if supported by the provider.
- **Return value:** the `link` path itself.
- If `link` already exists, the operation fails; `FileAlreadyExistsException` is one specific exception that may occur.
- This is an **optional operation**. If unsupported, it may throw `UnsupportedOperationException`. If permissions or the `FileStore` deny it, it may throw `IOException`.

Do not attempt to create a symlink by writing a `.txt` file containing a path. Such a text file does not have filesystem symbolic link semantics.

### 2.2. Reading the Stored Target

~~~java
public static Path readSymbolicLink(Path link)
        throws IOException
~~~

This method:

- Reads the target of a **symbolic link entry**.
- Returns a `Path` associated with the same `FileSystem` as `link`.
- **Does not require the target to exist**.
- Does not read the bytes/content of the target file.
- Does not automatically return the "final file" if the link points to **another symlink**.
- May throw `NotLinkException` if the path is not a symlink (an *optional* specific exception per Javadoc), or another `IOException`.
- May throw `UnsupportedOperationException` if the provider does not support it.

Current reference: [Oracle Java SE 26 — Files](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html).

### 2.3. Three Kinds of "Target" That Must Not Be Conflated

| Term | Meaning | How to determine |
| --- | --- | --- |
| **Stored** target | The path recorded inside the link entry, e.g., `../data.txt` | `Files.readSymbolicLink(link)` |
| Target **resolved against link parent** | The path formed after resolving against the directory containing the link | `link.getParent().resolve(stored).normalize()` for relative stored targets |
| **Actual file at check time** | The filesystem object that a path points to after following symlinks | `Files.isSameFile(link,target)`, `link.toRealPath()` |

Calling `resolve(...).normalize()` is **lexical path processing**, not a filesystem read, and does not guarantee the target exists or is safe from symbolic-link chains. `toRealPath` and `isSameFile` require filesystem interaction and can throw `IOException`; their results apply to the **moment of the call** and do not lock the filesystem.

## 3. Example 1 — Creating an Absolute Target

Problem: you have a file `original.txt` and want to create an entry `shortcut.txt` referencing the **absolute path** of that file.

Create `AbsoluteSymlinkDemo.java`:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;

public class AbsoluteSymlinkDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("absolute-link-");
        Path target = root.resolve("original.txt");
        Path link = root.resolve("shortcut.txt");

        try {
            Files.writeString(
                    target, "Xin chào Java", StandardCharsets.UTF_8);

            try {
                Files.createSymbolicLink(link, target.toAbsolutePath());
            } catch (IOException
                     | UnsupportedOperationException
                     | SecurityException ex) {
                System.out.println("symlinkTest=SKIPPED");
                return;
            }

            Path stored = Files.readSymbolicLink(link);
            System.out.println("isSymbolicLink=" +
                    Files.isSymbolicLink(link));
            System.out.println("storedAbsolute=" +
                    stored.isAbsolute());
            System.out.println("storedEqualsTarget=" +
                    stored.equals(target.toAbsolutePath()));
            System.out.println("sameFile=" +
                    Files.isSameFile(link, target));
            System.out.println("contentEqual=" +
                    "Xin chào Java".equals(
                            Files.readString(
                                    link, StandardCharsets.UTF_8)));
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(target);
            Files.deleteIfExists(root);
        }
    }
}
~~~

Save the source in UTF-8 and run:

~~~bash
javac -encoding UTF-8 --release 17 AbsoluteSymlinkDemo.java
java AbsoluteSymlinkDemo
~~~

Stdout verified on Linux supporting links:

~~~text
isSymbolicLink=true
storedAbsolute=true
storedEqualsTarget=true
sameFile=true
contentEqual=true
~~~

If a symbolic link cannot be created:

~~~text
symlinkTest=SKIPPED
~~~

**Explanation:**

1. `Files.createTempDirectory` creates an isolated test area without modifying project directories.
2. `Files.writeString` creates the target file using UTF-8.
3. `createSymbolicLink(link, target.toAbsolutePath())` creates a **link entry** containing an absolute target.
4. `readSymbolicLink(link)` reads back the stored target; `stored.isAbsolute()` confirms the stored path kind.
5. `isSameFile(link,target)` checks whether they refer to the same file entity on the filesystem. Do not replace it with `link.equals(target)`.
6. `Files.readString(link)` **follows the link** to read the target's content. It is not an API for reading the "link target."
7. `finally` deletes the link first, then the target and root. Deleting the link does not automatically delete the target.
8. If creation fails, the code prints `SKIPPED` and still runs `finally` to clean up the fixture.

**Drawback of absolute targets:** If the entire directory is moved to a new location, a link holding an old absolute target may break. Choose the target form based on data lifecycle rather than always forcing absolute paths.

## 4. Example 2 — Relative Target Resolved from the Directory Containing the Link

Structure:

~~~text
root/
├── data.txt
└── docs/
    └── shortcut.txt -> ../data.txt
~~~

The relative target `../data.txt` is interpreted from **`docs/`**, the directory containing `shortcut.txt`; **not from the Java process working directory**.

Create `RelativeSymlinkDemo.java`:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;

public class RelativeSymlinkDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("relative-link-");
        Path docs = Files.createDirectory(root.resolve("docs"));
        Path target = root.resolve("data.txt");
        Path link = docs.resolve("shortcut.txt");
        Path relativeTarget = Path.of("..", "data.txt");

        try {
            Files.writeString(target, "Tiếng Việt", StandardCharsets.UTF_8);

            try {
                Files.createSymbolicLink(link, relativeTarget);
            } catch (IOException
                     | UnsupportedOperationException
                     | SecurityException ex) {
                System.out.println("symlinkTest=SKIPPED");
                return;
            }

            Path stored = Files.readSymbolicLink(link);
            System.out.println("relativeStored=" + !stored.isAbsolute());
            System.out.println("storedUnchanged=" +
                    stored.equals(relativeTarget));
            System.out.println("lexicalTargetMatches=" +
                    link.getParent().resolve(stored)
                            .normalize().equals(target));
            System.out.println("sameFile=" +
                    Files.isSameFile(link, target));
            System.out.println("textEquals=" +
                    "Tiếng Việt".equals(
                            Files.readString(
                                    link, StandardCharsets.UTF_8)));
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(target);
            Files.deleteIfExists(docs);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 RelativeSymlinkDemo.java
java RelativeSymlinkDemo
~~~

Stdout on Linux capable of creating links:

~~~text
relativeStored=true
storedUnchanged=true
lexicalTargetMatches=true
sameFile=true
textEquals=true
~~~

If setup cannot create the link:

~~~text
symlinkTest=SKIPPED
~~~

**Explanation:**

- The link is at `docs/shortcut.txt`, while the real target is at `root/data.txt`.
- The stored path is `..` followed by `data.txt`, not automatically converted to absolute.
- `link.getParent().resolve(stored).normalize()` yields the target location matching the fixture.
- `Files.isSameFile` verifies that the link references the target file at call time.
- **Common mistake:** Calling `stored.toAbsolutePath()` and believing the result is the target. For a relative stored target, that method resolves from the working directory, not the directory containing the link.

### 4.1. Computing a Relative Target with `relativize`

When you already have both the link location path and target path on the same filesystem:

~~~java
Path link = docs.resolve("shortcut.txt");
Path target = root.resolve("data.txt");

Path relative = link.getParent().relativize(target);
Files.createSymbolicLink(link, relative);
~~~

This is a **snippet inside a method** with `docs` and `root` declared beforehand. The base must be `link.getParent()`, not the **link file** path itself. `relativize` may throw `IllegalArgumentException` if the two paths are incompatible in absolute/relative form or root.

Choose a relative target when the link and target are expected to maintain their **structural relationship** across moving the entire directory, but inspect cases where paths containing `..` could escape the allowed root.

## 5. Example 3 — Dangling Link: Target Does Not Exist Yet

Structure:

~~~text
root/
└── alias.txt -> future.txt
~~~

The entry `alias.txt` can exist even when `future.txt` does not exist yet. This is a **dangling/broken symlink**.

| Check | Before creating `future.txt` |
| --- | --- |
| `Files.isSymbolicLink(alias)` | Can be `true` |
| `Files.exists(alias)` | Usually `false` because it follows the link by default |
| `Files.exists(alias, NOFOLLOW_LINKS)` | Usually `true` because the link entry remains |
| `Files.readSymbolicLink(alias)` | Returns `future.txt` |
| `Files.readString(alias, UTF_8)` | Fails because the target does not exist yet |

**On specific filesystems**, `exists` calls may return `false` when existence cannot be determined due to permissions or I/O. Do not treat `false` as absolute proof.

Create `DanglingSymlinkDemo.java`:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;

public class DanglingSymlinkDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("dangling-link-");
        Path link = root.resolve("alias.txt");
        Path target = root.resolve("future.txt");

        try {
            try {
                Files.createSymbolicLink(link, Path.of("future.txt"));
            } catch (IOException
                     | UnsupportedOperationException
                     | SecurityException ex) {
                System.out.println("symlinkTest=SKIPPED");
                return;
            }

            System.out.println("linkIsSymbolic=" +
                    Files.isSymbolicLink(link));
            System.out.println("existsFollow=" + Files.exists(link));
            System.out.println("existsNoFollow=" +
                    Files.exists(link, LinkOption.NOFOLLOW_LINKS));
            System.out.println("storedTarget=" +
                    Files.readSymbolicLink(link));

            boolean readFailed = false;
            try {
                Files.readString(link, StandardCharsets.UTF_8);
            } catch (NoSuchFileException ex) {
                readFailed = true;
            }
            System.out.println("readBeforeTarget=" +
                    (readFailed ? "MISSING" : "OPENED"));

            Files.writeString(target, "ready", StandardCharsets.UTF_8);
            System.out.println("readAfterTarget=" +
                    Files.readString(link, StandardCharsets.UTF_8));
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(target);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 DanglingSymlinkDemo.java
java DanglingSymlinkDemo
~~~

Stdout verified on Linux:

~~~text
linkIsSymbolic=true
existsFollow=false
existsNoFollow=true
storedTarget=future.txt
readBeforeTarget=MISSING
readAfterTarget=ready
~~~

If link creation is not permitted:

~~~text
symlinkTest=SKIPPED
~~~

**Learning points:**

1. The Java API permits a non-existent target if the provider/OS supports creating that kind of link.
2. `readSymbolicLink` still reads the stored target because it reads the link entry without needing to open the target file.
3. Default `exists` differs from `exists(..., NOFOLLOW_LINKS)` for dangling links.
4. Once the target file is created at the location the link references, the existing link can immediately become usable without recreation.
5. Do not use `!Files.exists(alias)` to claim the link name does not exist yet: a dangling link returns `false` when *followed*, yet the entry **already exists** and creating with the same name can still report a duplicate.
6. `NoSuchFileException` in the demo is the specific type verified in testing; production code must still handle other `IOException`s when reading.

## 6. The Link Entry and Target Have Different Metadata

With the same link path, you can request **attributes of the link entry** or **attributes of the target file**.

~~~java
BasicFileAttributes linkAttrs = Files.readAttributes(
        link, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
BasicFileAttributes targetAttrs = Files.readAttributes(
        link, BasicFileAttributes.class);
~~~

This is a snippet inside a method with `link`; import `java.nio.file.attribute.BasicFileAttributes` and `java.nio.file.*`.

- `linkAttrs.isSymbolicLink()` can be `true`.
- `linkAttrs.isRegularFile()` can be `false`, because the entry itself is a link.
- `targetAttrs.isRegularFile()` can be `true`, because by default it followed the link to the regular file.
- `Files.isSymbolicLink(link)` provides a quick check of the entry type.
- When you need to distinguish I/O errors from "not a symbolic link," use `readAttributes`, because some boolean checks return `false` when attributes cannot be determined.

### 6.1. Example 4 — Deleting the Link Entry While Keeping the Target

Create `LinkTypeAndDeleteDemo.java`:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;

public class LinkTypeAndDeleteDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("type-link-");
        Path target = root.resolve("actual.txt");
        Path link = root.resolve("shortcut.txt");

        try {
            Files.writeString(target, "abc", StandardCharsets.UTF_8);

            try {
                Files.createSymbolicLink(link, target.toAbsolutePath());
            } catch (IOException
                     | UnsupportedOperationException
                     | SecurityException ex) {
                System.out.println("symlinkTest=SKIPPED");
                return;
            }

            BasicFileAttributes linkAttrs = Files.readAttributes(
                    link, BasicFileAttributes.class,
                    LinkOption.NOFOLLOW_LINKS);
            BasicFileAttributes targetAttrs = Files.readAttributes(
                    link, BasicFileAttributes.class);

            System.out.println("isLink=" + linkAttrs.isSymbolicLink());
            System.out.println("followIsRegular=" +
                    targetAttrs.isRegularFile());
            System.out.println("nofollowIsRegular=" +
                    linkAttrs.isRegularFile());

            Files.delete(link);
            System.out.println("targetSurvives=" +
                    Files.isRegularFile(target));
            System.out.println("linkGone=" +
                    !Files.exists(link, LinkOption.NOFOLLOW_LINKS));
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(target);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 LinkTypeAndDeleteDemo.java
java LinkTypeAndDeleteDemo
~~~

Stdout on Linux:

~~~text
isLink=true
followIsRegular=true
nofollowIsRegular=false
targetSurvives=true
linkGone=true
~~~

`Files.delete(link)` deletes the **link entry**; `target` remains a real file. Note, however: if you use the link path to **write data**, the I/O operation can **follow the link and modify the target**. Thus "deleting the entry does not delete the target" does not mean "every operation through the link name is harmless."

## 7. Example 5 — Chain of Multiple Symbolic Links

A chain:

~~~text
root/
├── payload.txt
├── middle -> payload.txt
└── outer  -> middle
~~~

`Files.readSymbolicLink(outer)` only reads **outer's target**, which is `middle`. It does not traverse through `middle` and return `payload.txt`. When you want to know whether two paths point to **the same final file**, you can use `Files.isSameFile(outer, target)` or `outer.toRealPath()` when path resolution is possible.

Create `LinkChainDemo.java`:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;

public class LinkChainDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("chain-link-");
        Path target = root.resolve("payload.txt");
        Path middle = root.resolve("middle");
        Path outer = root.resolve("outer");

        try {
            Files.writeString(
                    target, "chain works", StandardCharsets.UTF_8);

            try {
                Files.createSymbolicLink(middle, Path.of("payload.txt"));
                Files.createSymbolicLink(outer, Path.of("middle"));
            } catch (IOException
                     | UnsupportedOperationException
                     | SecurityException ex) {
                System.out.println("symlinkTest=SKIPPED");
                return;
            }

            System.out.println("immediateTarget=" +
                    Files.readSymbolicLink(outer));
            System.out.println("secondTarget=" +
                    Files.readSymbolicLink(middle));
            System.out.println("sameFile=" +
                    Files.isSameFile(outer, target));
            System.out.println("readWorks=" +
                    "chain works".equals(
                            Files.readString(
                                    outer, StandardCharsets.UTF_8)));
            System.out.println("realPathEquals=" +
                    outer.toRealPath().equals(target.toRealPath()));
        } finally {
            Files.deleteIfExists(outer);
            Files.deleteIfExists(middle);
            Files.deleteIfExists(target);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 LinkChainDemo.java
java LinkChainDemo
~~~

Stdout Linux:

~~~text
immediateTarget=middle
secondTarget=payload.txt
sameFile=true
readWorks=true
realPathEquals=true
~~~

If the filesystem does not allow creating links:

~~~text
symlinkTest=SKIPPED
~~~

**Do not write a naive link-following loop yourself:**

~~~java
Path current = link;
while (Files.isSymbolicLink(current)) {
    current = Files.readSymbolicLink(current);
}
~~~

This is an **unsafe/incomplete illustrative snippet**: relative targets must be resolved against the parent of the **current link**, not against the process working directory. A link chain can also form a **cycle**. If you only need the stored target, call `readSymbolicLink` **once**. If you need to determine the real file path at call time, prefer `toRealPath` or a filesystem identity check, accompanied by `IOException` handling.

## 8. Example 6 — `NotLink`, Missing, and Duplicate Errors

The cases:

- `readSymbolicLink(plain)` on a regular file may throw `NotLinkException`.
- `readSymbolicLink(absent)` on a non-existent path may throw `NoSuchFileException`.
- `createSymbolicLink(alias,target)` when `alias` already exists may throw `FileAlreadyExistsException`.
- `IOException` can arise due to permissions, missing parent, or filesystem errors; do not infer every error is a duplicate.

Create `SymlinkErrorsDemo.java`:

~~~java
import java.io.IOException;
import java.nio.file.*;

public class SymlinkErrorsDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("errors-link-");
        Path plain = root.resolve("plain.txt");
        Path alias = root.resolve("alias.txt");
        Path target = root.resolve("target.txt");

        try {
            Files.createFile(plain);
            Files.createFile(target);

            boolean notLink = false;
            try {
                Files.readSymbolicLink(plain);
            } catch (NotLinkException ex) {
                notLink = true;
            }
            System.out.println("plainNotLink=" + notLink);

            boolean missing = false;
            try {
                Files.readSymbolicLink(
                        root.resolve("absent.txt"));
            } catch (NoSuchFileException ex) {
                missing = true;
            }
            System.out.println("missingLink=" + missing);

            try {
                Files.createSymbolicLink(alias, target.toAbsolutePath());
            } catch (IOException
                     | UnsupportedOperationException
                     | SecurityException ex) {
                System.out.println("symlinkTest=SKIPPED");
                return;
            }

            boolean duplicateRejected = false;
            try {
                Files.createSymbolicLink(alias, target.toAbsolutePath());
            } catch (FileAlreadyExistsException ex) {
                duplicateRejected = true;
            }
            System.out.println("duplicateRejected=" + duplicateRejected);
            System.out.println("targetStillExists=" +
                    Files.isRegularFile(target));
        } finally {
            Files.deleteIfExists(alias);
            Files.deleteIfExists(target);
            Files.deleteIfExists(plain);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 SymlinkErrorsDemo.java
java SymlinkErrorsDemo
~~~

Stdout Linux when symlinks are supported:

~~~text
plainNotLink=true
missingLink=true
duplicateRejected=true
targetStillExists=true
~~~

If only the symlink creation phase failed, the program prints the first two results and then prints:

~~~text
plainNotLink=true
missingLink=true
symlinkTest=SKIPPED
~~~

**Handling rule:** Subclasses documented as *optional specific exceptions* in the Javadoc may vary across filesystem providers. Production code should classify by business needs and preserve the cause, without matching exception messages containing OS paths.

### 8.1. Do Not Use `exists` as a Race Guard

The following code is insufficient for a "create link only if absent" policy:

~~~java
if (!Files.exists(link)) {
    Files.createSymbolicLink(link, target);
}
~~~

**Two reasons:** link-following `exists(link)` can be `false` for a dangling link whose **entry already exists**; and the filesystem can change state between the check and the creation (**TOCTOU**). Simply call the link creation API designed to reject existing names and handle the result/error. Do not delete the old entry on a hunch to "fix" duplicate errors.

## 9. Example 7 — Link to a Directory and Impact on Traversal

Symbolic links do not only point to files. Suppose:

~~~text
root/
├── actual/
│   └── marker.txt
└── alias -> actual/
~~~

If the provider supports directory symlinks, `Files.isDirectory(alias)` can be `true` because it follows the target, whereas `Files.isDirectory(alias, NOFOLLOW_LINKS)` is `false` because the entry itself is a symlink.

Create `DirectorySymlinkDemo.java`:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.EnumSet;
import java.util.concurrent.atomic.AtomicInteger;

public class DirectorySymlinkDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("dir-link-");
        Path actual = Files.createDirectory(root.resolve("actual"));
        Path link = root.resolve("alias");
        Path marker = actual.resolve("marker.txt");

        try {
            Files.writeString(marker, "hello", StandardCharsets.UTF_8);
            try {
                Files.createSymbolicLink(link, Path.of("actual"));
            } catch (IOException
                     | UnsupportedOperationException
                     | SecurityException ex) {
                System.out.println("symlinkTest=SKIPPED");
                return;
            }

            System.out.println("linkIsDirectory=" +
                    Files.isDirectory(link));
            System.out.println("nofollowIsDirectory=" +
                    Files.isDirectory(link, LinkOption.NOFOLLOW_LINKS));
            System.out.println("readThroughLink=" +
                    "hello".equals(
                            Files.readString(
                                    link.resolve("marker.txt"),
                                    StandardCharsets.UTF_8)));

            AtomicInteger noFollowDirs = new AtomicInteger();
            AtomicInteger noFollowLinks = new AtomicInteger();

            Files.walkFileTree(root, new SimpleFileVisitor<>() {
                @Override
                public FileVisitResult preVisitDirectory(
                        Path p, BasicFileAttributes attrs) {
                    noFollowDirs.incrementAndGet();
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult visitFile(
                        Path p, BasicFileAttributes attrs) {
                    if (attrs.isSymbolicLink()) {
                        noFollowLinks.incrementAndGet();
                    }
                    return FileVisitResult.CONTINUE;
                }
            });

            AtomicInteger followDirs = new AtomicInteger();
            Files.walkFileTree(
                    root, EnumSet.of(FileVisitOption.FOLLOW_LINKS),
                    Integer.MAX_VALUE,
                    new SimpleFileVisitor<>() {
                @Override
                public FileVisitResult preVisitDirectory(
                        Path p, BasicFileAttributes attrs) {
                    followDirs.incrementAndGet();
                    return FileVisitResult.CONTINUE;
                }
            });

            System.out.println("nofollowDirs=" +
                    noFollowDirs.get());
            System.out.println("nofollowLinks=" +
                    noFollowLinks.get());
            System.out.println("followDirs=" +
                    followDirs.get());
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(marker);
            Files.deleteIfExists(actual);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 DirectorySymlinkDemo.java
java DirectorySymlinkDemo
~~~

Stdout Linux:

~~~text
linkIsDirectory=true
nofollowIsDirectory=false
readThroughLink=true
nofollowDirs=2
nofollowLinks=1
followDirs=3
~~~

Explanation:

- When not following symlinks, `walkFileTree` enters the two real directories `root` and `actual`, while `alias` is visited as a link entry.
- With `FOLLOW_LINKS`, the walker enters `actual` via the real path and via `alias`, resulting in three `preVisitDirectory` calls (`root` + `actual` + `alias`) in this fixture.
- Visiting the same target twice is **not automatically** a cycle; only a link pointing to a **current ancestor** triggers `FileSystemLoopException` when following.
- If symlink targets are not needed, keep the no-follow policy to avoid scanning outside `root` or unwanted loops.

## 10. Example 8 — Relative Links Keep Working When Moving the Entire Tree

When the link and target are in **the same directory** and the link stores a relative target, moving **the entire directory** to a new name preserves the relationship:

~~~text
Before:
root/before/
  real.txt
  alias.txt -> real.txt

After:
root/after/
  real.txt
  alias.txt -> real.txt
~~~

Create `MoveRelativeTreeDemo.java`:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;

public class MoveRelativeTreeDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("move-link-");
        Path before = Files.createDirectory(root.resolve("before"));
        Path link = before.resolve("alias.txt");
        Path target = before.resolve("real.txt");
        Path after = root.resolve("after");

        try {
            Files.writeString(
                    target, "stays relative", StandardCharsets.UTF_8);
            try {
                Files.createSymbolicLink(link, Path.of("real.txt"));
            } catch (IOException
                     | UnsupportedOperationException
                     | SecurityException ex) {
                System.out.println("symlinkTest=SKIPPED");
                return;
            }

            System.out.println("beforeMove=" +
                    "stays relative".equals(
                            Files.readString(
                                    link, StandardCharsets.UTF_8)));
            Files.move(before, after);
            System.out.println("afterMove=" +
                    "stays relative".equals(
                            Files.readString(
                                    after.resolve("alias.txt"),
                                    StandardCharsets.UTF_8)));
            System.out.println("storedTarget=" +
                    Files.readSymbolicLink(
                            after.resolve("alias.txt")));
        } finally {
            Files.deleteIfExists(after.resolve("alias.txt"));
            Files.deleteIfExists(after.resolve("real.txt"));
            Files.deleteIfExists(after);
            Files.deleteIfExists(link);
            Files.deleteIfExists(target);
            Files.deleteIfExists(before);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 MoveRelativeTreeDemo.java
java MoveRelativeTreeDemo
~~~

Stdout Linux:

~~~text
beforeMove=true
afterMove=true
storedTarget=real.txt
~~~

If creating the symlink fails:

~~~text
symlinkTest=SKIPPED
~~~

**Limitation:** The demo renames/moves a subdirectory within the same root and filesystem. It does not mean every move across volumes/providers preserves links or succeeds. Moving **only the link** without moving the target can make the relative path point to the wrong place; moving **only the target** does the same.

## 11. Choosing an Absolute or Relative Target?

| Criterion | Absolute target | Relative target |
| --- | --- | --- |
| Stored target | Full path | Path from the link's parent |
| Reading `readSymbolicLink` | Can be absolute | Can be relative |
| Moving both link + target together in the tree | May break due to old location | Usually preserved if path relationship is maintained |
| Moving only the link | May still reach the fixed target | May break |
| Moving only the target | May break | May break |
| Ability to point outside root | Yes | Yes, especially via `..` |
| Typical use case | Alias to a fixed, system-managed location | Self-contained data package with internal structure |

Choose based on **lifecycle and security boundaries**, not a rigid rule. In a distribution package that moves as a unit, relative paths are often suitable; if a fixed file is managed independently, an absolute path can be easier to pinpoint.

## 12. Related APIs: Do Not Confuse Their Purposes

| API | Returns | Characteristics |
| --- | --- | --- |
| `Files.readSymbolicLink(link)` | `Path` | **Stored target of a symlink entry** |
| `Files.isSymbolicLink(path)` | `boolean` | Checks whether `path` is a link entry |
| `Files.exists(path)` | `boolean` | Follows the link by default |
| `Files.exists(path, NOFOLLOW_LINKS)` | `boolean` | Checks the entry itself |
| `Files.readAttributes(path, BasicFileAttributes.class, NOFOLLOW_LINKS)` | attrs | Metadata of the link entry; may throw `IOException` |
| `Files.isSameFile(a,b)` | `boolean` | Whether two paths share the same file identity |
| `Path.normalize()` | `Path` | Lexical normalization of `.`/`..`; does not resolve symlinks |
| `Path.toAbsolutePath()` | `Path` | Absolute representation; not necessarily canonical |
| `Path.toRealPath()` | `Path` | Resolves filesystem path per policy; follows links by default |
| `Files.readString(path,UTF_8)` | `String` | Reads file content after following `path`, not the stored target |
| `Files.createLink(link, existing)` | `Path` | Hard link, **different** from symbolic link |

**A hard link is not a symlink:** `Files.createLink` adds another directory entry for an existing file, subject to provider/filesystem constraints; do not use `readSymbolicLink` to ask for the "stored target" of a hard link.

**Copy/move is not like read:** `Files.copy` and `Files.move` have their own options such as `NOFOLLOW_LINKS`/`REPLACE_EXISTING`. Do not use `readSymbolicLink` semantics to deduce whether a copy copies the link or the target content; read the API and test the exact overload.

## 13. Security and Consistency Risks

### 13.1. A Link Path Can Appear Inside Root While Its Target Lies Outside

~~~text
allowed/
└── alias -> ../../private/secret.txt
~~~

A path under `allowed/` by **character string** can follow a symlink to a file outside the area the application is permitted to access.

- Do not rely on `path.toString().startsWith(root.toString())` to guard against directory traversal.
- `link.getParent().resolve(stored).normalize()` only joins paths lexically; it does not eliminate all symlink-chain risks.
- `toRealPath()` can give the real location at call time, yet checking first and opening later remains vulnerable to **TOCTOU races** if someone has permission to swap entries.
- If a product does not need to follow links, prefer not following links in the appropriate APIs and protect filesystem permissions.
- For sensitive write/delete operations on untrusted directories, use proper permission/ownership controls and filesystem primitives, not just a single `Files.exists` or `isSameFile` call.

### 13.2. Links to Directories and Loops

A symlink to its own parent directory can create a cycle when traversing a tree with `FOLLOW_LINKS`. `Files.walkFileTree` does not follow links by default; if `FOLLOW_LINKS` is enabled, Java detects loops and reports `FileSystemLoopException` via `visitFileFailed`.

**Do not write an unbounded `while(readSymbolicLink(...))` loop** to try to find the final target file, because relative targets must be resolved from each link's parent and cycles can occur.

### 13.3. Deleting a Link Differs from Opening a Link to Write

- `Files.delete(link)` deletes the **link entry**, not the target the link references.
- Conversely, `Files.writeString(link, ...)` can follow the link and **modify the target's content**.
- Thus a link inside an allowed region does not make **every operation** through that path automatically safe.
- For user-supplied paths, define explicit policies on where links may point, who may modify them, and when following is permitted.

### 13.4. Do Not Infer File Identity from Path Text

Two different `Path`s can refer to the same target file. A `false` from `Path.equals` does not prove two files are different. Use `Files.isSameFile` when identity needs to be checked, keeping in mind the method may perform I/O and filesystem state can change after the check.

## 14. Portability: Linux, macOS, Windows, and Special Providers

**Symbolic links are an optional operation.** That means a valid program can still fail to create a link on a given system.

| Environment | Things to check |
| --- | --- |
| Linux | `FileStore`/mount, directory permissions, container restrictions, target path |
| macOS | Real filesystem, permissions, relative paths, move, and cleanup |
| Windows | Symlink creation privileges, OS policy/Developer Mode, and Java provider; test directly, do not guess |
| Network filesystem | Link/metadata support may differ from local disk |
| Other `FileSystem` providers | May completely lack symlink support or offer limited support |

In a Java test on the current Windows machine, `Files.createSymbolicLink` threw `FileSystemException`. This **only proves that environment could not create the link**, not that every Windows system lacks support. The Linux test suite with appropriate permissions created/read links successfully. To claim macOS/Windows support, run on a real runner with proper configuration.

### 14.1. Distinguishing PASS, FAIL, and SKIPPED

- **PASS:** Real link created and `readSymbolicLink`/follow/no-follow/cleanup checks succeeded.
- **FAIL:** The environment was verified to meet prerequisites, yet the call or assertion failed.
- **SKIPPED:** Prerequisites for creating symbolic links were not met, so the related runtime assertions did not run.
- **SETUP_ERROR:** Fixture failure, out of disk space, unexpected permissions, or unprepared environment; classify separately.

In example code, `catch(IOException | UnsupportedOperationException | SecurityException)` around creation is used so learners can run the program and **observe SKIPPED**; production code must not equate every `IOException` with "unsupported." Log the cause and decide retry/error/fallback according to contract.

## 15. Common Errors

| Error/misconception | Correct understanding |
| --- | --- |
| Swapping `link` and `target` | Correct order is `createSymbolicLink(link, target)` |
| Thinking creating a symlink creates the target file | Creates a **link entry**, does not create target content |
| Thinking `readSymbolicLink` reads file content | Returns the **stored target `Path`** |
| Thinking `readSymbolicLink` always returns an absolute path | It can return a relative path |
| Resolving relative target from working directory | Must resolve from **the link's parent** |
| Using `stored.toAbsolutePath()` without considering link parent | May reference the wrong location |
| Thinking a symlink must have an existing target | Target may not exist by contract |
| `exists(link)==false` means no entry exists | A dangling link may still be there |
| Using `Files.isRegularFile(link)` to prove it is not a link | Follows the link to the regular file by default |
| Calling `readSymbolicLink` on a plain file | May throw `NotLinkException` |
| Calling `createSymbolicLink` with an existing name expecting overwrite | The method is defined to fail |
| Thinking link `outer -> middle` automatically returns the final file | `readSymbolicLink` only returns **one step** |
| Following links manually with an unchecked `while` loop | Wrong relative base / potential loop |
| Trusting `Path.equals()` as an identity check | Use `Files.isSameFile` when appropriate |
| Trusting `normalize()` as a security resolver | Only normalizes lexical paths |
| Thinking deleting a link deletes the target | `Files.delete(link)` deletes the symlink entry |
| Thinking no operation via a link path affects the target | Opening for write normally follows the link and modifies the target |
| Trusting relative links always work after any move | Only remains valid if the relative relationship is preserved |
| Trusting every OS allows symlink creation identically | Link creation is optional/permission-dependent |
| Treating a `SKIPPED` symlink test as `PASS` | Must run on a runner capable of creating links |
| Checking root solely with string `startsWith` | Does not prevent link escape/TOCTOU |
| Catching every `IOException` and treating it as duplicate | Multiple causes exist; classify them |

## 16. Pre-Use Checklist in Applications

1. Have you correctly identified the **link entry** and **target path**, without swapping order?
2. Should the target be stored as **relative or absolute**? Why?
3. Is a relative target calculated **from the link's parent**?
4. Is the target allowed to not exist yet, or must it already exist?
5. Do the filesystem/OS support symbolic links and grant appropriate permissions?
6. If the link path already exists, does the code have an explicit rejection policy?
7. Are `NotLinkException`/missing/duplicate/I/O errors handled properly?
8. Is `readSymbolicLink` used for its intended purpose of reading the stored target?
9. Are `Files.readString/readAllBytes` used when you actually want the target's content?
10. Do you distinguish `exists(link)` from `exists(link, NOFOLLOW_LINKS)`?
11. Do you check `isSymbolicLink`/entry attributes when needed?
12. If file identity is needed, do you use `isSameFile` or `toRealPath` with error handling?
13. Do you avoid unbounded manual link-chain following?
14. Do you have a policy for directory links and `FOLLOW_LINKS` during tree traversal?
15. Do you validate the allowed root instead of trusting lexical path prefixes?
16. Do you protect against symlink modification between operations (TOCTOU) per your threat model?
17. Do you test deleting a link while the target remains intact?
18. Do you test moving both link and target when using stored relative targets?
19. Do you test on real Windows/Linux/macOS filesystems that must be supported?
20. Do you report **PASS / FAIL / SKIPPED** clearly without turning missing permissions into PASS?

## 17. Self-Check Questions

**1.** In `Files.createSymbolicLink(a,b)`, what are `a` and `b`?  
**Answer:** `a` is the new link entry path, and `b` is the stored target path.

**2.** Does `Files.readSymbolicLink(link)` return file content or a path?  
**Answer:** It returns the stored target `Path`; it does not read target bytes/content.

**3.** Where is `docs/shortcut -> ../data.txt` resolved from?  
**Answer:** From the `docs` directory containing the link.

**4.** Does `readSymbolicLink` automatically return an absolute canonical path?  
**Answer:** No; the stored target can be relative.

**5.** Does the Java API allow creating a symlink to a non-existent target?  
**Answer:** Yes by contract, if the provider/OS supports the operation.

**6.** Can a dangling link have `exists(link) == false` yet `exists(link, NOFOLLOW_LINKS) == true`?  
**Answer:** Yes, because the two checks target the resolved target versus the entry itself.

**7.** Link `outer -> middle -> file`: what does `readSymbolicLink(outer)` return?  
**Answer:** The `Path` `middle`, only one step.

**8.** What does `Files.isSameFile(link,target)` check?  
**Answer:** Whether two `Path`s share the same file identity at call time.

**9.** If `readSymbolicLink` is called on a regular file, what error might be thrown?  
**Answer:** `NotLinkException`.

**10.** If a link is created at an existing name, what happens?  
**Answer:** The operation fails, potentially with `FileAlreadyExistsException`.

**11.** Does deleting a symlink delete its target?  
**Answer:** No; it deletes the link entry, and the target remains.

**12.** Is a link to a directory treated as a directory by `Files.isDirectory(link)`?  
**Answer:** Possibly yes, because the API follows the link by default; with `NOFOLLOW_LINKS` it differs.

**13.** If an entire directory containing a relative link and its target is moved, can the link continue working?  
**Answer:** Yes, if the relative relationship is unchanged and the move succeeds.

**14.** Does compiling on JDK on Windows prove the runtime can create symlinks?  
**Answer:** No; permissions/FS support and real testing are required.

**15.** How should a test without permission to create links report?  
**Answer:** `SKIPPED` or setup failure, not `PASS`.

**16.** Why is `Path.normalize` insufficient to prevent symlink escape?  
**Answer:** It does not resolve the full symlink chain on the filesystem and does not prevent races.

**17.** Can `Files.readString(link,UTF_8)` change the link's content?  
**Answer:** It is a read-only file operation that reads the target content by following the link, distinct from `readSymbolicLink`.

**18.** Are hard links and symbolic links identical?  
**Answer:** No; a hard link is another directory entry with the same file identity and does not store a target path like a symbolic link.

## 18. Official Documentation Sources

- [Oracle Java SE 26 — Files.createSymbolicLink](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): creating symbolic links, absolute/relative targets, and permissions/optional operation.
- [Oracle Java SE 26 — Files.readSymbolicLink](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): reading stored targets, `NotLinkException`, and targets that may not exist.
- [Oracle Java SE 26 — Files.isSymbolicLink/exists/isSameFile](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): distinguishing link types, entries, and file identity.
- [Oracle Java SE 26 — Files.readAttributes](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): reading link attributes with `NOFOLLOW_LINKS`.
- [Oracle Java SE 26 — LinkOption](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/LinkOption.html): policy for not following symbolic links.
- [Oracle Java SE 26 — Path](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Path.html): `getParent`, `resolve`, `relativize`, `normalize`, and `toRealPath`.
- [Oracle Java SE 26 — BasicFileAttributes](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html): distinguishing `isSymbolicLink` and `isRegularFile`.
- [Oracle Java SE 26 — NotLinkException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/NotLinkException.html): case when an entry is not a symlink.
- [Oracle Java SE 26 — FileAlreadyExistsException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/FileAlreadyExistsException.html): creating a new entry at an existing name.
- [Oracle Java SE 26 — Files.walkFileTree](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): `FOLLOW_LINKS` and cycle handling during tree traversal.
- [Oracle Java SE 7 — Files](https://docs.oracle.com/javase/7/docs/api/java/nio/file/Files.html): source confirming the APIs originated in Java 7.
- [Oracle Java Tutorial — Links, Symbolic or Otherwise](https://docs.oracle.com/javase/tutorial/essential/io/links.html): foundational knowledge, used alongside current Javadoc.

**Takeaway:** `Files.createSymbolicLink(link,target)` creates a **link entry**, while `Files.readSymbolicLink(link)` returns the **stored target path**. Relative targets are interpreted from **the directory containing the link**, and can be read even when the target does not yet exist. Do not confuse the stored target with file content or the real path; properly handle `NOFOLLOW_LINKS`, duplicates, permission errors, and security when using symbolic links in applications.
