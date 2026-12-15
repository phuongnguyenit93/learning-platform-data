# Distinguishing Hard Links and Symbolic Links in Java (Hard Link vs Symbolic Link)

> **Topic:** Understand the nature of **hard links** and **symbolic links** (often called *symlinks*), their similarities and differences regarding object identity, paths, content, deletion/renaming, non-existent files, filesystem limits, and access permissions. Use current NIO.2 APIs: `Files.createLink`, `Files.createSymbolicLink`, `Files.readSymbolicLink`, `Files.isSymbolicLink`, `Files.isSameFile`, and `LinkOption.NOFOLLOW_LINKS`. The core link APIs have existed since **Java 7** and are still used in Java 17+. The programs below compile with **JDK 17** to use the `Path.of` and `Files.readString/writeString` utilities (added in Java 11).

## 1. Two Link Types Answer Two Different Questions

When working with a filesystem, do not confuse a **pathname** with the **actual object/resource** behind that name. A file can be accessed through multiple names. However, those two names can relate to each other in completely different ways.

A **hard link** is **another directory entry/name for the same file object** in the filesystem. On a system that supports hard links for regular files, two hard link names reference the data of the **same file**. There is no inherent "original file" just because one name was created first; both names are entries pointing to the same object.

A **symbolic link** is **a link entry containing/representing a path to a target**. When a program uses the link in *follow links* mode, the system attempts to resolve the target path. If the target is deleted, relocated, or the link path is wrong, the link can become a **broken/dangling symlink**.

Conceptual model diagram:

```text
HARD LINK (same object, multiple names)

folder/
  report.txt   ─────┐
  alias.txt    ─────┴────> file object X ───> bytes/data

SYMBOLIC LINK (an entry carrying a path reference)

folder/
  report.txt   ───────────> file object X ───> bytes/data
  shortcut.txt ──"report.txt"──> resolves name report.txt
```

This is a **conceptual diagram**, not how every filesystem implements this on disk at the inode/reparse point level. The term "inode" is common in Unix/POSIX but is not a mandatory portable concept in the Java API. Focus on the **`Files`/`Path` contract and file-system provider capabilities**.

### 1.1. Similarities

- Both allow a program to reach a resource through another pathname.
- Both exist within the filesystem directory structure if the provider supports them.
- Both can be involved in reading, writing, renaming, deleting, and accessing metadata.
- Both are provided with clear APIs by NIO.2 in `java.nio.file.Files`.
- Both must still obey filesystem permissions; being able to create a link does not mean having permission to access every target.
- Neither is automatically an **independent backup copy** of the content.

### 1.2. Decisive Differences

- With a hard link, **changing content through one name** is typically observed through the other name because it is the same object.
- With a symbolic link, **renaming/deleting the target** can cause the link to point to a name that is no longer valid.
- A hard link normally requires the target file to **already exist** and be on the same filesystem.
- A symbolic link can be created with a **non-existent target**; the symlink itself is a separate entry.
- Deleting a hard-link name removes **one name**, but the object remains accessible through the remaining hard-link names.
- Deleting a symbolic-link name normally deletes **the link itself**, not the file it points to.

## 2. Quick Comparison Table

| Criterion | Hard link | Symbolic link |
| --- | --- | --- |
| Creation API | `Files.createLink(link, existing)` | `Files.createSymbolicLink(link, target)` |
| Nature | Another name/directory entry for the same file | An entry containing a path reference to a target |
| Must target exist at creation? | **Yes** | **Not required** |
| Is data copied? | Does not create a normal content copy | Does not create a content copy; the link carries target info |
| Changing content via link name | Same data as the file's other name | When following the link, operations act on the file resolved at the target |
| Deleting the original target name | Remaining hard link can still access the file | May become a dangling link |
| Moving the target name to another name | Remaining hard links still share the same file | May break if the link path no longer leads to the target |
| Referencing a directory | Often prohibited/not portable | May be supported depending on OS, provider, and permissions |
| Across different filesystems/volumes | Normally **no** | Can point elsewhere, depending on the system and path |
| Can read raw target path? | No symlink-style "raw target path" | `Files.readSymbolicLink(link)` |
| `Files.isSymbolicLink(...)` | `false` for a regular hard link | `true` if the entry is a symlink |
| `Files.exists(link)` when target disappears | Link name remains an entry to the file | Defaults to `false` because it follows the link |
| Determining the same file | `Files.isSameFile(a,b)` is usually `true` | `isSameFile(link,target)` can be `true` when the link is valid |
| Limitations | FileStore/provider, permissions, object type | Provider, link creation permissions, resolution behavior, link loops |

The table above describes the **typical model** and NIO.2 contracts. Filesystems may differ regarding per-directory-entry attributes, file types allowed for hard links, privilege handling, and links to other storage locations. Do not assume a Linux characteristic applies to every Windows/macOS/network filesystem without testing.

## 3. Java NIO.2 APIs for Working with Links

Commonly used imports:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.LinkOption;
import java.nio.file.StandardCopyOption;
import java.nio.file.attribute.BasicFileAttributes;
```

Core APIs:

```java
Path hardLink = Files.createLink(newHardLinkPath, existingFilePath);

Path softLink = Files.createSymbolicLink(
        newSymbolicLinkPath, targetPath);

Path storedTarget = Files.readSymbolicLink(softLink);

boolean isSoft = Files.isSymbolicLink(softLink);

boolean sameFile = Files.isSameFile(existingFilePath, hardLink);

boolean entryExists = Files.exists(softLink, LinkOption.NOFOLLOW_LINKS);
```

These are **snippets**, not a standalone runnable class: `Path` variables must be declared and I/O operations must handle or declare `IOException`.

### 3.1. Parameter Order Matters

`Files.createLink(link, existing)` takes:
- `link`: **the new name** to create.
- `existing`: **the existing file** to add another name to.

`Files.createSymbolicLink(link, target)` takes:
- `link`: **the new symlink name** to create.
- `target`: **the path stored/referenced** by the symlink, which can be absolute or relative.

Do not swap the two parameters. For a symbolic link, a relative `target` is interpreted **relative to the directory containing the link**, not always relative to the process's working directory later on.

### 3.2. Java 7 or Java 17?

`Files.createLink`, `Files.createSymbolicLink`, `Files.readSymbolicLink`, `Files.isSymbolicLink`, `Files.isSameFile`, `Files.exists`, `LinkOption.NOFOLLOW_LINKS`, and `Path` are all part of NIO.2 introduced in Java 7.

Examples run with Java 17 use:
- `Path.of(...)`: added in Java 11. For code that must compile on Java 7–10, use `java.nio.file.Paths.get(...)`.
- `Files.writeString(...)` and `Files.readString(...)`: since Java 11. For Java 7, use `Files.write(...)`, `Files.readAllBytes(...)`, or streams with an explicit charset.
- `Files.readString` defaults to UTF-8 decoding; the examples use short ASCII strings so output does not depend on console settings.

This **does not turn the NIO.2 hard/symlink APIs into Java 17-only knowledge**; it simply chooses a modern, easy-to-run style for learning.

## 4. Hard Link: Two Names, Same File Object

For an existing regular file:

```java
Path original = Path.of("data", "report.txt");
Path alias = Path.of("data", "other-name.txt");

Files.createLink(alias, original);
```

This is a snippet; it requires the `original` file to exist and the provider to allow hard link creation. Afterward, in the usual filesystem model, both `original` and `alias` are directory entries pointing to the **same file**. There is no full-byte duplication step like `Files.copy`.

### 4.1. Updating Content Through One Name

Suppose `report.txt` and `other-name.txt` are valid hard links to the same file. If you open `other-name.txt` and overwrite its content, then read `report.txt`, the newly written content is visible through the other name.

**Distinguish two operations:**

- **Writing to the referenced file** through a hard-link name → the same file object changes.
- **Replacing a directory entry with a new file** (for example, moving a new file onto the name `report.txt`) → the name `report.txt` may point to a **new object**, while the hard link `other-name.txt` still references the **old object**.

Therefore, the rule "two hard links always keep content synchronized forever" is stated without its required condition. It is true **as long as both names remain linked to the same file object**; replacement with a different object can end that relationship.

### 4.2. Hard Links Have No Concept of a "Readable Target Path"

With a symbolic link, `Files.readSymbolicLink` returns a `Path` representing the target. With a hard link, **there is no equivalent information for "what was the original name"** in the Java model.

Do not try to call `Files.readSymbolicLink(hardLink)` to find the "original file" name. It is not a symbolic link; the method may throw `NotLinkException` or a corresponding `IOException`. To check whether two names point to the same file, use `Files.isSameFile`.

### 4.3. A Hard Link's Target Must Exist

`Files.createLink(alias, original)` requires `original` to be a path to an existing file; it is not designed to create a "promise that a filename will appear in the future." If `existing` does not exist, the operation may throw `NoSuchFileException`/`IOException`.

Additionally, **the new `alias` name** must not already be occupied by a file, directory, or other entry. If the name already exists, you typically receive `FileAlreadyExistsException`. This is an `IOException` subclass; do not catch every `IOException` and assume it is only due to a name conflict.

## 5. Program 1: Creating a Hard Link, Writing Through the Alias, and Deleting the Original Name

Save as `HardLinkBasicsDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class HardLinkBasicsDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("hard-basics-");
        Path original = dir.resolve("original.txt");
        Path alias = dir.resolve("alias.txt");
        try {
            Files.writeString(original, "HELLO", StandardCharsets.UTF_8);
            try {
                Files.createLink(alias, original);
            } catch (IOException | UnsupportedOperationException | SecurityException error) {
                System.out.println("hardLink=SKIPPED");
                return;
            }
            System.out.println("hardLink=CREATED");
            System.out.println("sameFile=" + Files.isSameFile(original, alias));
            System.out.println("aliasIsSymbolic=" + Files.isSymbolicLink(alias));
            Files.writeString(alias, "UPDATED", StandardCharsets.UTF_8);
            System.out.println("originalContent=" +
                    Files.readString(original, StandardCharsets.UTF_8));
            Files.delete(original);
            System.out.println("aliasSurvives=" + Files.exists(alias));
            System.out.println("aliasContent=" +
                    Files.readString(alias, StandardCharsets.UTF_8));
        } finally {
            Files.deleteIfExists(alias);
            Files.deleteIfExists(original);
            Files.deleteIfExists(dir);
        }
    }
}
```

Compile/run with JDK 17:

```bash
javac -encoding UTF-8 --release 17 HardLinkBasicsDemo.java
java HardLinkBasicsDemo
```

Stdout **run and verified on a filesystem supporting hard links**:

```text
hardLink=CREATED
sameFile=true
aliasIsSymbolic=false
originalContent=UPDATED
aliasSurvives=true
aliasContent=UPDATED
```

If the current filesystem/provider/permissions do not allow creating hard links, the program intentionally reports:

```text
hardLink=SKIPPED
```

### 5.1. Line-by-Line Explanation

- `Files.createLink(alias, original)` adds the name `alias.txt` for the file at `original.txt`.
- `Files.isSameFile(original, alias)` returns `true`: the two `Path`s lead to the **same file** on the test machine.
- `Files.isSymbolicLink(alias)` is `false`: **a hard link is not a symbolic link**.
- `Files.writeString(alias,"UPDATED")` updates the **shared file**; reading back through `original` also receives `UPDATED`.
- `Files.delete(original)` deletes one directory entry. `alias` still exists and its content can still be read, because it remains a valid name for that file.

**Do not conclude** that "any file deleted via its first name can always be recovered thanks to a hard link": this is only true if **another hard-link name still exists and is accessible**. If all names are deleted, accessibility and space reclamation depend on the filesystem and open file handles.

### 5.2. Why Not Print the Full Temporary Path?

`Files.createTempDirectory` creates a name with a random suffix; displaying the full path causes output to differ across runs and operating systems. The example prints **semantic properties** along with known content, making self-verification convenient.

### 5.3. What Does `SKIPPED` Mean?

`SKIPPED` does not mean "Java lacks the API." It states that **the test environment could not execute the hard link creation operation** due to provider, permissions, or I/O errors. In production, you must report the actual cause and treat `SKIPPED` as a test status that has not proven the capability, not a PASS for link behavior.

In the demo, `catch (IOException | UnsupportedOperationException | SecurityException)` is used to exit gracefully because the lesson does not require link creation to succeed on the learner's machine. An application that requires hard links for business correctness **must not silently ignore every `IOException`**; it must distinguish permission errors, existing names, missing files, device errors, and unsupported operations.

## 6. A Hard Link Is Not a Copy: Comparison with `Files.copy`

A data copy and a hard link may initially read the same string, yet their relationship is different.

`Files.copy(source, copy)` creates **a new target file/object** containing the copied data in the normal case. By contrast, `Files.createLink(hard, source)` creates **another name for the same existing file**. If the source content is updated afterward, the hard link sees the change while an independent copy **does not update automatically**.

### 6.1. Program 2: Hard Link vs Copy

Save as `HardLinkVsCopyDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class HardLinkVsCopyDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("hard-copy-");
        Path original = dir.resolve("source.txt");
        Path alias = dir.resolve("hard.txt");
        Path copy = dir.resolve("copy.txt");
        try {
            Files.writeString(original, "V1", StandardCharsets.UTF_8);
            Files.copy(original, copy);
            try {
                Files.createLink(alias, original);
            } catch (IOException | UnsupportedOperationException | SecurityException error) {
                System.out.println("hardLink=SKIPPED");
                return;
            }
            Files.writeString(original, "V2", StandardCharsets.UTF_8);
            System.out.println("original=" + Files.readString(original));
            System.out.println("hard=" + Files.readString(alias));
            System.out.println("copy=" + Files.readString(copy));
            System.out.println("hardIsSameFile=" + Files.isSameFile(original, alias));
            System.out.println("copyIsSameFile=" + Files.isSameFile(original, copy));
        } finally {
            Files.deleteIfExists(alias);
            Files.deleteIfExists(copy);
            Files.deleteIfExists(original);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 HardLinkVsCopyDemo.java
java HardLinkVsCopyDemo
```

Stdout **verified when hard links are supported**:

```text
original=V2
hard=V2
copy=V1
hardIsSameFile=true
copyIsSameFile=false
```

If creating the hard link fails, the test prints `hardLink=SKIPPED` and skips the identity comparison branch.

### 6.2. Common Pitfall: Two Files with Identical Bytes Are Not Necessarily the Same File

`Files.readString(a).equals(Files.readString(b))` only proves that **the read string contents are identical** at the times they were read. It does not prove `a` and `b` are hard links.

`Files.isSameFile(a,b)` answers a different question: whether two `Path`s currently **locate the same file** according to the filesystem/provider. A copy can have equal content yet be a different object, so `isSameFile` is typically `false`. Conversely, hard links to the same file can point to data being modified; two reads might differ due to concurrency even though their identity is the same.

### 6.3. Is a Hard Link a Backup?

No. If an application overwrites or corrupts a file's bytes through **any hard-link name**, all names referencing that content are affected. A hard link is not a copy that protects against corruption or accidental updates.

If you want an independent backup, you need copy/snapshot/versioning with explicit content verification, permissions, and recovery policies. A copy also needs protection against concurrent modifications during copying, but it has a separate identity.

## 7. An Important Surprise: Replacing a Name Can "Detach" Hard Links

Because a hard link is a **directory entry**, writing content through an existing name is different from **replacing the directory entry with a new file object**.

Suppose two names `current.txt` and `saved-hard.txt` both reference object OLD. If an application creates another file NEW and calls `Files.move(replacement, current, REPLACE_EXISTING)`, the `current.txt` entry may be replaced to point to file NEW; meanwhile `saved-hard.txt` still points to OLD.

Do not assume hard links permanently share the same content after **every** kind of operation on a filename.

### 7.1. Program 3: Hard Link Keeps the Old Object After Replacement

Save as `HardLinkReplaceDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public class HardLinkReplaceDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("hard-replace-");
        Path original = dir.resolve("current.txt");
        Path hard = dir.resolve("saved-hard.txt");
        Path replacement = dir.resolve("replacement.tmp");
        try {
            Files.writeString(original, "OLD", StandardCharsets.UTF_8);
            try {
                Files.createLink(hard, original);
            } catch (IOException | UnsupportedOperationException | SecurityException error) {
                System.out.println("hardLink=SKIPPED");
                return;
            }
            Files.writeString(replacement, "NEW", StandardCharsets.UTF_8);
            System.out.println("beforeSameFile=" + Files.isSameFile(original, hard));
            Files.move(replacement, original, StandardCopyOption.REPLACE_EXISTING);
            System.out.println("afterSameFile=" + Files.isSameFile(original, hard));
            System.out.println("current=" + Files.readString(original));
            System.out.println("oldHard=" + Files.readString(hard));
        } finally {
            Files.deleteIfExists(replacement);
            Files.deleteIfExists(hard);
            Files.deleteIfExists(original);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 HardLinkReplaceDemo.java
java HardLinkReplaceDemo
```

Stdout verified on the test machine's file store:

```text
beforeSameFile=true
afterSameFile=false
current=NEW
oldHard=OLD
```

### 7.2. Analyzing the Result

**Before move:** `current.txt` and `saved-hard.txt` locate the same file; `Files.isSameFile` returns `true`.

**After move:** the name `current.txt` is replaced with the entry of the file from `replacement.tmp`, while `saved-hard.txt` remains a hard link to the old file. Therefore:
- `current=NEW`;
- `oldHard=OLD`;
- `afterSameFile=false`.

This distinguishes **modifying content** from **replacing a name**. It also explains why a hard link should not be viewed as a flexible pointer that "always follows the original name later."

**Scope warning:** move/replace operations have provider, permission, and target state constraints. The program was tested on the default file store; we do not claim every environment supports the exact same replace behavior in all scenarios, especially with open files or special providers. `REPLACE_EXISTING` also **does not automatically guarantee atomicity**.

## 8. A Symbolic Link Is an Entry Referencing a Path

Creation API:

```java
Path symbolicLink = Files.createSymbolicLink(
        Path.of("data", "shortcut.txt"),
        Path.of("report.txt")
);
```

This is a snippet. With `link` at `data/shortcut.txt` and relative `target` `report.txt`, the filesystem interprets `target` relative to **the directory containing the symbolic link**, i.e. `data/report.txt` in this example. It does not use the current working directory as the default base of the link's relative target after creation.

### 8.1. A Symlink Can Point to a File or a Directory

Depending on the provider/OS/permissions, a symbolic link can point to a **regular file** or a **directory**. When a link points to a directory and a program follows the link, descending into the path can lead into another tree.

This is a major difference from hard links to directories: **hard links to directories are typically restricted/prohibited on common filesystems** to avoid hard-to-manage structures. Java `Files.createLink` does not promise portable hard link addition to every directory.

### 8.2. A Symlink Can Contain a Non-Existent Target

`Files.createSymbolicLink(link, target)` does not require the target to exist at creation time. You can create a link to `future.txt` before `future.txt` appears; once the file appears at the right location, the link can begin resolving successfully.

Conversely, a hard link must add a directory entry for **an existing file**. This is a structural difference, not merely an exception choice.

### 8.3. A Symlink Does Not Automatically Create Target Data

Creating a link named `shortcut.txt` does not mean creating a byte copy of `report.txt`. When `Files.readString(shortcut)` is called in follow-link mode and the target exists and is valid, the application reads the target file that the link path resolves to.

Distinguish:
- **Path of the link:** the location of the shortcut entry.
- **Target path stored in the link:** returned by `readSymbolicLink`.
- **Real path of the resolved object:** can be obtained via `toRealPath()` when the real file exists and permissions/provider allow it.

These three `Path`s do not necessarily have the same string content.

## 9. Program 4: Creating, Reading, and Identifying a Symbolic Link

Save as `SymbolicLinkBasicsDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

public class SymbolicLinkBasicsDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("symlink-basics-");
        Path target = dir.resolve("data.txt");
        Path link = dir.resolve("shortcut.txt");
        try {
            Files.writeString(target, "HELLO", StandardCharsets.UTF_8);
            try {
                Files.createSymbolicLink(link, Path.of("data.txt"));
            } catch (IOException | UnsupportedOperationException | SecurityException error) {
                System.out.println("symbolicLink=SKIPPED");
                return;
            }
            System.out.println("symbolicLink=CREATED");
            System.out.println("storedTarget=" + Files.readSymbolicLink(link));
            System.out.println("linkDetected=" + Files.isSymbolicLink(link));
            System.out.println("followRegular=" +
                    Files.readAttributes(link, BasicFileAttributes.class).isRegularFile());
            System.out.println("noFollowSymbolic=" +
                    Files.readAttributes(link, BasicFileAttributes.class,
                            LinkOption.NOFOLLOW_LINKS).isSymbolicLink());
            System.out.println("sameFile=" + Files.isSameFile(link, target));
            System.out.println("readThroughLink=" + Files.readString(link));
            Files.delete(target);
            System.out.println("followExistsAfterDelete=" + Files.exists(link));
            System.out.println("linkEntryExists=" +
                    Files.exists(link, LinkOption.NOFOLLOW_LINKS));
            System.out.println("linkStillSymbolic=" + Files.isSymbolicLink(link));
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(target);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 SymbolicLinkBasicsDemo.java
java SymbolicLinkBasicsDemo
```

**If the system supports creating symlinks and grants permissions**, expected output:

```text
symbolicLink=CREATED
storedTarget=data.txt
linkDetected=true
followRegular=true
noFollowSymbolic=true
sameFile=true
readThroughLink=HELLO
followExistsAfterDelete=false
linkEntryExists=true
linkStillSymbolic=true
```

**Actual result on the Windows test machine where symlink creation was not permitted:**

```text
symbolicLink=SKIPPED
```

**Honesty about test results:** the entire class compiled and ran successfully, but **the symlink creation branch was not tested with a real link on this machine**. The output in the supported branch is the expected result according to the API on a normally functioning file store; it must be run on a system with the required permissions/capabilities if you want integration verification.

### 9.1. Reading Output in Order

- `Files.readSymbolicLink(link)` returns the raw target path `data.txt`; it **does not open the content file**.
- `Files.isSymbolicLink(link)` inspects the directory entry itself, so it is `true` when the link is created.
- `Files.readAttributes(link, BasicFileAttributes.class)` follows the symlink by default and sees a regular file.
- `readAttributes(..., NOFOLLOW_LINKS)` requests metadata of the **symlink entry**.
- `Files.isSameFile(link,target)` can be `true` because upon resolution, both `Path`s locate the same existing file.
- `Files.readString(link)` reads data through the link and returns `HELLO`.

When deleting the **target file** with `Files.delete(target)`:
- By default `Files.exists(link)` can return `false` because following the link cannot reach the target.
- `Files.exists(link, NOFOLLOW_LINKS)` checks the **link entry** and is usually `true` if the link still exists.
- `Files.isSymbolicLink(link)` remains `true`.
- `Files.readString(link)`, if attempted next, can no longer read `HELLO` through a valid target.

### 9.2. `false` When Checking Existence Does Not Always Prove "Absent"

The Javadoc states that `Files.exists` can return `false` even when the existence status **cannot be determined** (for example, due to permission restrictions). When handling broken symlinks, combine follow/no-follow checks, `IOException` handling when opening the real file, and the permission model; do not design security logic relying on a single boolean as "absolute proof."

## 10. Relative Symbolic Links: Calculated from the **Directory Containing the Link**

This is a common link-creation bug: a program might create a link in one directory, then pass a relative `Path` calculated **from the working directory**, resulting in a wrong link.

Suppose the tree is:

```text
root/
  shared/
    report.txt
  views/
    latest.txt -> ../shared/report.txt
```

The intended target of `views/latest.txt` is `shared/report.txt`. A sensible raw target is `../shared/report.txt`, because it **starts at `views/`, not at root/cwd**.

### 10.1. Correct Calculation

```java
Path parent = link.getParent();
Path relativeTarget = parent.relativize(existingFile);
Files.createSymbolicLink(link, relativeTarget);
```

This is a snippet where `link` and `existingFile` are compatible `Path`s. `relativize` creates a relative path from the link's parent to the existing file. To keep examples portable, use `Path` to compute it instead of concatenating `/` or `\` strings.

**Note:** `parent.relativize(existingFile)` requires compatible `Path`s regarding absolute/relative form and provider. If they have different roots/drives, creating a relative target may be invalid; in that case, review your policy and consider using an absolute target.

### 10.2. Program 5: Properly Positioned Relative Symlink

Save as `RelativeSymbolicLinkDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class RelativeSymbolicLinkDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("relative-link-");
        Path shared = root.resolve("shared");
        Path views = root.resolve("views");
        Path file = shared.resolve("report.txt");
        Path link = views.resolve("latest.txt");
        try {
            Files.createDirectory(shared);
            Files.createDirectory(views);
            Files.writeString(file, "REPORT", StandardCharsets.UTF_8);
            try {
                Files.createSymbolicLink(link,
                        Path.of("..", "shared", "report.txt"));
            } catch (IOException | UnsupportedOperationException | SecurityException error) {
                System.out.println("symbolicLink=SKIPPED");
                return;
            }
            Path stored = Files.readSymbolicLink(link);
            System.out.println("storedIsRelative=" + !stored.isAbsolute());
            System.out.println("storedTarget=" +
                    stored.toString().replace('\\', '/'));
            System.out.println("resolvedMatches=" +
                    link.getParent().resolve(stored).normalize().equals(file));
            System.out.println("sameFile=" + Files.isSameFile(link, file));
            System.out.println("content=" + Files.readString(link));
            Files.delete(link);
            System.out.println("targetSurvives=" + Files.exists(file));
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(file);
            Files.deleteIfExists(views);
            Files.deleteIfExists(shared);
            Files.deleteIfExists(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 RelativeSymbolicLinkDemo.java
java RelativeSymbolicLinkDemo
```

**Expected branch on a filesystem supporting symlinks:**

```text
storedIsRelative=true
storedTarget=../shared/report.txt
resolvedMatches=true
sameFile=true
content=REPORT
targetSurvives=true
```

**Observed branch on the current test machine:**

```text
symbolicLink=SKIPPED
```

### 10.3. Why Is `replace('\\','/')` Used?

It only helps **print** paths in a consistent format when practicing on Windows/Unix. All actual operations construct `Path`s using `Path.of` and `resolve`, without hardcoding separator characters in I/O logic.

**Do not use the string output after `replace` as a way to pass native paths.** On Windows, Unix, ZIP filesystems, or other providers, provider-specific parsing can differ.

### 10.4. What Is the Advantage of Relative Paths?

If you **move the entire directory structure preserving the same relative relationships** without changing the distance between the link and the target, a relative symbolic link can keep working. However, if you move **only the link** or **only the target**, the raw target may no longer lead to the right place.

A symlink stores **the meaning of a path**; it does not have an "immutable identity bond" like a hard link. That is why many installers/package managers use symlinks to name "current/latest", yet must carefully manage targets/versions and permissions.

## 11. Broken/Dangling Symlink: The Entry Exists, but Does Not Follow to a Target

A "dangling" symlink is a symlink whose directory entry exists, but **its target path cannot be resolved to an existing file** in the environment at the time of inspection. This can happen because:
- The target was never created.
- The target was deleted.
- The target was renamed/moved to another location.
- The link's relative path was miscalculated.
- Permission is missing on a component, or there is a filesystem issue.

Three queries must be distinguished:

```java
boolean followsToSomething = Files.exists(link);

boolean entryItselfExists =
        Files.exists(link, LinkOption.NOFOLLOW_LINKS);

boolean entryIsSymbolicLink = Files.isSymbolicLink(link);
```

These are snippets. When the link is valid and points to an accessible file, all values are typically `true`. When the target is deleted while the link entry remains:
- `Files.exists(link)` is typically `false` because it follows the link by default.
- `Files.exists(link, NOFOLLOW_LINKS)` is typically `true`.
- `Files.isSymbolicLink(link)` is typically `true`.

Do not treat `Files.exists(link)==false` as sufficient guarantee that **the pathname has no entry yet**. A dangling link may occupy that name; `Files.createFile(link)` or creating a new symlink with the same name may fail with `FileAlreadyExistsException`.

### 11.1. `readSymbolicLink` Does Not Need the Target to Exist

`Files.readSymbolicLink(link)` reads **the target path stored in the link**. If the target has been deleted, the method can still return that `Path` because it reads link metadata without needing to open the target file. Therefore, it is the right tool to diagnose "where the link points" even when the link is broken.

However, if the **link entry** does not exist or is not actually a symlink, the method may throw `IOException`/`NotLinkException` or another provider-dependent error. `readSymbolicLink` is an optional operation in the API.

### 11.2. Do Not Fix a Broken Link by Blindly Deleting It

A maintenance operation may want to replace a dangling link with a new target. Before calling `Files.delete(link)` or replacing it:
- Verify the correct path scope and application ownership permissions.
- Check whether the link is being modified by another actor.
- Know the policy for handling races/overwrites.
- Avoid the situation where you think a name is a broken symlink, but it has become a real file or belongs to someone else when the delete executes.

Existence-check APIs do not lock directory entries. In hostile environments, design operations around permissions and handles, not just "check then delete."

## 12. `Files.isSameFile`, `Path.equals`, and Content Comparison Are Three Different Questions

| Comparison | Question | Notes |
| --- | --- | --- |
| `a.equals(b)` | Do two `Path` objects have the same `Path` representation according to the provider? | Path comparison; does not require opening files |
| `Files.isSameFile(a,b)` | Do two `Path`s locate the **same file**? | May require I/O; can throw `IOException` |
| Comparing bytes/content | Are the current contents equal? | Does not prove file identity |
| `Files.isSymbolicLink(path)` | Is the entry at `Path` a symlink? | Does not detect hard links as a separate file type |

### 12.1. Why Can `Path.equals` Be `false` for Hard Links?

`original.txt` and `alias.txt` are **two different names**, so the two `Path`s may not be equal according to syntax/path semantics. Yet `Files.isSameFile(original,alias)` can be `true` because they locate the same object.

Conversely, two independent files with identical content can still yield `isSameFile=false`.

### 12.2. An Edge Case of `Files.isSameFile`

The Javadoc states that when **two `Path` objects are equal**, the method may return `true` **without checking if the file exists**. Therefore, do not call `Files.isSameFile(path,path)` and treat it as proof that the real file exists.

With two different `Path`s, the provider may need I/O to verify identity and can throw `IOException`. This method is a file identity test, **not a promise that the file remains immutable** after the call.

### 12.3. When a Symlink Points to a Valid Target

When a link works normally, `Files.isSameFile(link, target)` is usually `true` because resolution leads to the same file. Distinguish:
- **The link entry** is a separate object/entry with a raw target path.
- When **following the link**, the link `Path` locates the target file.
- Metadata of the link itself retrieved with `NOFOLLOW_LINKS` differs from metadata of the target.

Thus `isSameFile(link,target)==true` does not mean the link is a hard link. Use `isSymbolicLink` to determine whether the entry itself is a symbolic link.

## 13. `BasicFileAttributes` and `NOFOLLOW_LINKS`

`Files.readAttributes(path, BasicFileAttributes.class)` **follows symbolic links** by default where the API/provider supports it. To read attributes of the **symlink entry**, pass `LinkOption.NOFOLLOW_LINKS`.

Example:

```java
BasicFileAttributes followed =
        Files.readAttributes(link, BasicFileAttributes.class);

BasicFileAttributes own =
        Files.readAttributes(
            link,
            BasicFileAttributes.class,
            LinkOption.NOFOLLOW_LINKS
        );
```

This is a snippet assuming `Path link` and `IOException` handling in the enclosing method.

If `link` points to a regular file:
- `followed.isRegularFile()` is typically `true`.
- `own.isSymbolicLink()` is typically `true`.

A **hard link to a regular file** is not a symbolic link: `Files.readAttributes(hard, BasicFileAttributes.class, NOFOLLOW_LINKS).isRegularFile()` is typically `true` and `isSymbolicLink()` is `false`.

### 13.1. Can `fileKey()` Be Used to Identify Hard Links?

`BasicFileAttributes.fileKey()` returns a file-identifying key **if the provider supports it**, but is permitted to return `null`. Key semantics depend on the filesystem/provider and are not a portable business ID.

If a system has a reliable `fileKey` in the right context, hard links to the same file can share the same key; however, do not rely on `fileKey` as a guarantee across filesystems, after copy/backup, after delete/recreate, or across all providers.

To ask whether two paths currently locate the same file, `Files.isSameFile` is the more purposeful API, though it still requires `IOException`/race handling.

### 13.2. Is There a `Files.isHardLink` Method?

There is no standard `Files.isHardLink(path)` method in NIO.2 analogous to `Files.isSymbolicLink`.

A hard link is a **normal name for a file**, so looking at a single `Path` alone does not necessarily tell you whether other names exist for the same file.

On some Unix-like filesystems, metadata such as `unix:nlink` can expose the hard link count:

```java
Object linkCount = Files.getAttribute(path, "unix:nlink");
```

This snippet is **not portable**; the `unix` attribute view is not guaranteed on Windows or other providers. Do not make it a mandatory part of a cross-platform Java library. If unsupported, the provider may throw `UnsupportedOperationException`/`IllegalArgumentException` or `IOException` depending on the API.

## 14. Program 6: Inspecting Attributes of a Hard Link and a Symlink

Save as `LinkAttributesDemo.java`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.LinkOption;
import java.nio.file.attribute.BasicFileAttributes;

public class LinkAttributesDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("link-attributes-");
        Path file = dir.resolve("original.bin");
        Path hard = dir.resolve("hard.bin");
        Path soft = dir.resolve("soft.bin");
        try {
            Files.write(file, new byte[] {1, 2, 3});
            try {
                Files.createLink(hard, file);
            } catch (IOException | UnsupportedOperationException | SecurityException error) {
                System.out.println("hardLink=SKIPPED");
                return;
            }
            BasicFileAttributes attrs =
                    Files.readAttributes(hard, BasicFileAttributes.class,
                            LinkOption.NOFOLLOW_LINKS);
            System.out.println("hardIsRegular=" + attrs.isRegularFile());
            System.out.println("hardIsSymbolic=" + attrs.isSymbolicLink());
            System.out.println("hardSharesIdentity=" + Files.isSameFile(file, hard));
            try {
                Files.createSymbolicLink(soft, Path.of("original.bin"));
                BasicFileAttributes linkAttrs =
                        Files.readAttributes(soft, BasicFileAttributes.class,
                                LinkOption.NOFOLLOW_LINKS);
                System.out.println("softIsSymbolic=" + linkAttrs.isSymbolicLink());
                System.out.println("softSharesTargetIdentity=" +
                        Files.isSameFile(file, soft));
            } catch (IOException | UnsupportedOperationException | SecurityException error) {
                System.out.println("soft=SKIPPED");
            }
        } finally {
            Files.deleteIfExists(soft);
            Files.deleteIfExists(hard);
            Files.deleteIfExists(file);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 LinkAttributesDemo.java
java LinkAttributesDemo
```

Stdout **verified on a machine supporting hard links but disallowing symbolic link creation**:

```text
hardIsRegular=true
hardIsSymbolic=false
hardSharesIdentity=true
soft=SKIPPED
```

When the environment permits creating symlinks, after the three hard link lines you can expect:

```text
softIsSymbolic=true
softSharesTargetIdentity=true
```

The `soft...` lines are **expected results**, not output observed on the current machine. Test in a CI environment with symlink creation permissions if the application depends on real links.

### 14.1. Why Is a Hard Link Not Detected by `isSymbolicLink`?

A hard-link name represents the same file object, **not an entry holding a target path that must be followed**. Thus for a regular file, `BasicFileAttributes` read without following still reports regular, while `isSymbolicLink` is `false`.

### 14.2. Metadata May Match, but It Is Not an Absolute Rule

The `Files.createLink` Javadoc notes that whether attributes are maintained **per file** or **per directory entry** is a filesystem detail. Do not claim that all timestamps/ACLs of two hard-link names are always stored/displayed identically on every provider, even when they locate the same content.

In applications requiring security or metadata accuracy, verify behavior on the specific file store in use and never use a timestamp as an object ID.

## 15. Deletion Behavior: Deleting a Name vs Deleting the Target File

### 15.1. Deleting a Hard-Link Name

Suppose `original` and `hard` are hard links to the same file; calling:

```java
Files.delete(original);
```

removes the **directory entry `original`**. The file remains accessible through `hard` if the hard link remains and access permissions allow it.

There is no rule saying "deleting the original file causes hard links to disappear too." The term "original name" is usually just how humans refer to the name created first.

When the last name is deleted, the filesystem may reclaim the data once no references or open file handles remain; exact storage release timing depends on the OS/filesystem.

### 15.2. Deleting a Symbolic-Link Name

Suppose `shortcut` is a symlink to `report`:

```java
Files.delete(shortcut);
```

By the `Files.delete` contract, if the path is a symbolic link, it deletes **the symbolic link itself**, **not the final target** the link leads to.

Therefore after deleting `shortcut`, `report` can still exist. Remember this behavior when cleaning up "latest/current" version links.

### 15.3. Deleting a Symbolic Link's Target

If `Files.delete(report)` is called, the target file disappears. The `shortcut` link remains a directory entry that can still exist, becoming dangling, and `Files.exists(shortcut, NOFOLLOW_LINKS)` may still be `true`.

### 15.4. Do Not Use `Files.deleteIfExists` on Unverified Paths

Even though `deleteIfExists` looks safe because it does not error when no entry exists, it **is still a data-deletion operation**. If a user can control part of the path, verify scope/authorization and races/permissions. Do not use link-following `exists` and assume the intended object will be what gets deleted in a subsequent operation.

## 16. Renaming and Moving Links

`Files.move(source, target, options...)` moves/renames an entry.

For a **symbolic link**, the Javadoc specifies that if `source` is a symlink, the move operation moves **the link itself**, not the target file it points to.

This creates an interesting situation:

- A symlink has a **relative** target, such as `../data/file.txt`.
- If you move **only the symlink** from directory A to directory B, the same relative target string is now interpreted from **B**.
- If B has a different layout, the symlink may no longer point to the right file.
- You must recompute the relative target or use a locating strategy compatible with the move operation.

For hard links, renaming one of the directory entries normally does not cause the other hard links to stop referencing the existing file. However, if an entry is replaced **by another file object**, the identity relationship can change as shown in `HardLinkReplaceDemo`.

### 16.1. Separate `move` from `copy`

`Files.copy` has its own semantics when `source` is a symlink:
- By default, if `source` is a symbolic link and the provider supports it, copying usually copies the **final target file** rather than creating a new symlink.
- With `LinkOption.NOFOLLOW_LINKS` in copy options, the API requests **not following the symlink**, potentially copying **the link itself** if the provider supports it; copying link attributes depends on the implementation.
- `Files.move` with a symlink source moves the link entry, not the target.

Do not assume `copy` and `move` share the same rules just because both take `Path`.

### 16.2. Adding `REPLACE_EXISTING` Does Not Remove the Need for Permission Checks

If the move/copy target already exists, `REPLACE_EXISTING` may replace the target entry per contract. This operation can destroy data or switch a public name to another object. It does not grant overwrite permission to the caller and does not provide atomicity by itself. For sensitive operations, enforce ownership/authorization policies and handle errors appropriately.

## 17. Filesystem Limits: Hard Links Normally Require the Same File Store

Hard links on common filesystems usually require **every directory entry for a file to reside on the same filesystem**. You typically cannot create a hard link from volume A to a file on volume B, even if both are visible under one path tree.

A symlink can hold an absolute `Path` to another location, such as another volume/mount, **if the OS/provider and permissions allow it**. However, whether the target resolves successfully at runtime still depends on the environment.

### 17.1. Does Checking `FileStore` Guarantee Hard Link Creation Succeeds?

No. `Files.getFileStore(path)` helps identify the storage of an existing path or parent directory, but **being on the same `FileStore` is not enough** to guarantee:
- the provider supports hard link creation;
- the caller has sufficient permissions;
- the target is an allowed file type;
- the link name is not already occupied;
- the filesystem has no special constraints.

Call `Files.createLink` and handle actual errors. Avoid asserting a capability solely from `System.getProperty("os.name")`.

### 17.2. Directory Hard Links

Do not create hard links to directories as a portable step in this lesson. Most common filesystems restrict hard links to directories to protect tree structure; some specialized providers or environments have different rules. If an application just needs an alias to a directory, a symbolic link may be suitable **when the environment supports it and security policy permits it**.

### 17.3. Windows and Symbolic Link Creation Permissions

The ability to create symbolic links on Windows can depend on special privileges, system policies, and environment configuration. Thus a Java application can compile cleanly yet `Files.createSymbolicLink` still throws `IOException` on a specific machine.

This is not a reason to instruct learners to disable machine protections or needlessly alter system policies. Test in an environment with appropriate permissions, or handle `UNSUPPORTED/SKIPPED` explicitly.

### 17.4. Network Filesystems, ZIP, and Other Providers

A `Path` does not always come from the local OS filesystem. Some providers represent ZIP archives or virtual systems; not all support symlinks/hard links. A similar-looking path does not prove the provider supports links.

If a library needs portability:
- identify the file-system provider that the `Path` belongs to;
- handle `UnsupportedOperationException`/`IOException` with proper classification;
- perform feature detection via a safe probe in an application-owned temporary directory if needed;
- do not assume system permissions/semantics outside the application's control.

## 18. Symlinks to Directories and Loops During Tree Traversal

A symbolic link can point back to an **ancestor** or lead somewhere that loops back to it, creating a cycle:

```text
project/
  src/
    back -> ../          (link pointing back to project/)
```

If a tree-traversal tool **follows symlinks** without cycle control, traversal can loop or escape scope.

Java `Files.walkFileTree` defaults to **not following symbolic links**. When `FileVisitOption.FOLLOW_LINKS` is selected, the walker has loop detection; `visitFileFailed` can receive `FileSystemLoopException`.

Example snippet:

```java
Files.walkFileTree(
        root,
        java.util.EnumSet.of(FileVisitOption.FOLLOW_LINKS),
        Integer.MAX_VALUE,
        visitor
);
```

This is a snippet with `Path root` and `visitor` already declared. Do not use this mode on untrusted data without a symlink/containment policy and proper error handling.

**Distinction from hard links:** a hard link to a regular file does not cause a directory tree traversal to suddenly encounter a new directory subtree to descend into. However, disk-usage tools can **double-count data** when two hard-link names are listed separately. If you want to compute the size of *unique file objects*, use an appropriate file-identity strategy rather than summing the size of every `Path`.

## 19. Hard Link Count and Storage Usage

On some filesystems, a file object has a **link count** describing how many directory entries reference it. Creating a hard link usually increments the count; deleting a name usually decrements it.

Standard Java has **no** portable `Files.getHardLinkCount(path)` method. Some Unix providers support the dynamic attribute `unix:nlink`; treat that as **provider-specific** data.

### 19.1. Do Hard Links Double Storage Usage?

Adding a hard-link name **normally does not copy all the bytes of the file**. It adds an entry referencing existing data. However, metadata space and storage allocation policies depend on the filesystem; do not claim that adding a hard link costs **exactly 0 bytes** under every measurement method.

Conversely, creating an independent copy normally requires a separate file object, though filesystems supporting copy-on-write/reflink/deduplication may optimize physical storage. Therefore, do not identify hard links solely by bytes of storage increasing or decreasing.

### 19.2. Why Should Storage-Reporting Tools Care?

If a directory contains `original.txt` and `hard.txt` pointing to the same 1 GiB file, summing `Files.size` for each `Path` yields **2 GiB of cumulative logical sizes**, even though both names may share the same on-disk data.

If the goal is to count file entries, that sum may match the definition. If the goal is unique-object storage, double counting must be avoided via provider `fileKey`/identity or another mechanism. Clearly state the metric definition and handle hard links within scope.

## 20. Security: Symbolic Links Can Lead Paths Outside Allowed Directories

Suppose an application is only allowed to read inside `/srv/app/uploads`. A user with creation permissions creates a symlink:

```text
/srv/app/uploads/public.txt -> /srv/app/private/secret.txt
```

A **lexical** check:

```java
Path base = allowedRoot.toAbsolutePath().normalize();
Path candidate = base.resolve(relativeUserPath).normalize();
boolean lexicalInside = candidate.startsWith(base);
```

This is a snippet. It can return `true` because the name `public.txt` is under `base`, **even though the symlink target lies outside `base`**. `normalize()` only processes `.`/`..` structure; it does not resolve symlinks.

When evaluating **an existing object** and policy allows following links, you can use:

```java
Path realBase = allowedRoot.toRealPath();
Path realTarget = candidate.toRealPath();

if (!realTarget.startsWith(realBase)) {
    throw new SecurityException("outside allowed directory");
}
```

This is a snippet inside a method handling `IOException`. It checks the **real path at call time**, not an absolute sandbox mechanism.

### 20.1. TOCTOU Limitations

After checking `realTarget.startsWith(realBase)`, an actor with permission to modify directory entries can swap the link or an ancestor before the program opens the file. This is a **time-of-check to time-of-use** risk. Therefore:
- Control permissions to create/modify symlinks in the root and parent directories.
- When strong guarantees are required, consider operations based on directory handles, such as `SecureDirectoryStream` if the provider supports it.
- Do not let a high-privilege process arbitrarily follow user-controlled links outside its intended scope.
- Distinguish user/document authorization from path-location containment.

### 20.2. `NOFOLLOW_LINKS` Is Not a Magic Shield

`LinkOption.NOFOLLOW_LINKS` instructs supported APIs **not to follow symbolic links** in the relevant context. However, adding one option to a single call does not guarantee that all **parent components** of the path lack symlinks. API and provider details matter.

If symlinks must be forbidden, design per-component traversal/validation and appropriate filesystem permissions instead of calling `Files.isSymbolicLink(candidate)` once and trusting all ancestors.

### 20.3. Hard Link Security Is Not Automatic Either

Hard links can create **additional paths accessing the same data**, so permission policies must account for data having multiple names. On many systems, hard link permissions are restricted to prevent certain ownership-exploitation behaviors.

Do not use hard links to "bypass" filesystem permissions, and do not assume a name under a trusted directory implies data ownership belongs exclusively to that directory. All read/write/delete operations must align with permissions and application goals.

## 21. Errors to Anticipate When Creating Links

| Situation | Relevant API | Error type or result to handle |
| --- | --- | --- |
| New link name already exists | `createLink`, `createSymbolicLink` | Typically `FileAlreadyExistsException`, or provider-specific `IOException` |
| Hard link to non-existent file | `createLink` | `NoSuchFileException`/`IOException` depending on provider |
| Hard link across file stores | `createLink` | Typically `IOException` because the filesystem cannot create cross-store hard links |
| Provider does not support hard links | `createLink` | `UnsupportedOperationException` or I/O errors per contract/environment |
| Provider does not support symbolic links | `createSymbolicLink` | `UnsupportedOperationException` or I/O/permission errors |
| Insufficient permission to create link | Creation APIs | `IOException`, `AccessDeniedException`, or corresponding security error |
| Reading raw target of non-symlink entry | `readSymbolicLink` | `NotLinkException` if used by provider, or `IOException` |
| Symlink target deleted | `exists(link)`, `readString(link)` | Following `exists` may return `false`; reading content may fail |
| Link forms a cycle | Follow operations | Possible `FileSystemLoopException`/`IOException` depending on API |
| Source/target paths on incompatible providers | Multi-`Path` APIs | `UnsupportedOperationException`/`ProviderMismatchException`/`IOException` depending on method |
| Data modified concurrently | Sequential operations | TOCTOU; state may differ between checks |

### 21.1. Why Not Catch Every `IOException` and Ignore It?

In **educational** link-creation programs, the `SKIPPED` branch lets learners run the rest of the checks on unsupported or restricted machines. In a real application, however:
- If a hard link is a mandatory requirement, **never silently fall back** to copying because the semantics differ.
- If a symlink is optional, report the distinct fallback mode to the caller.
- Do not treat `FileAlreadyExistsException` as unsupported: the name may belong to someone else's data and must not be overwritten.
- If retrying is needed, inspect whether the target/link already exists or changed since the previous attempt.
- Do not automatically delete an existing destination on link creation failure.

A network/permission error must not automatically be interpreted as "provider unsupported." Error messages should be clear without exposing internal raw full paths to untrusted clients.

## 22. When to Choose Hard Link, Symlink, or Copy?

| Need | Option typically considered | Reason |
| --- | --- | --- |
| Want two names locating the same regular file | **Hard link** if same filesystem and provider supports it | Adds a directory entry for the same file without normal content duplication |
| Want a "latest/current" alias by changeable path | **Symlink** if OS/provider/permissions allow | Link carries a path reference; target path can be managed |
| Want a link to a directory | **Symlink** is usually more suitable | Directory hard links are not portable |
| Need a target path that may not exist yet | **Symlink** | Target can be created later |
| Need links across volumes/file stores | **Symlink** if supported and target resolves | Hard links usually require the same filesystem |
| Need an independent data copy | **Copy/backup** | Hard/symlinks do not replace having a separate content copy |
| Want to replace a public filename with a new version | New file + move/rename per policy | Old hard link may retain the old object; symlink needs target management |
| Need consistent cross-provider compatibility | **Capability probe + defined fallback strategy** | No guarantee every environment supports links |
| Need to prevent user paths from escaping root | Permissions/containment/authorization | Choosing a link type does not solve security alone |

### 22.1. Do Not Automatically Convert a Failed Hard Link to a Symlink

The two types have different deletion/renaming, target, and identity semantics. If a product requires **the same file object even if the first name is deleted**, falling back to a symlink can **violate the requirement**. Conversely, if a product wants an alias by a target name that can be replaced, a hard link does not automatically follow subsequent entry replacements at the target name.

Every fallback must be documented in the contract, tested, and reported to the caller.

### 22.2. Do Not Use a Symlink as a Transaction Mechanism

Switching a "current" symlink to a new version can be one part of a versioned-files architecture, but how the new link is created, how the old link is replaced, and metadata atomicity/durability depend on the provider and open/move policies. A symlink alone does not guarantee multi-file transactions, power-loss protection, or race prevention between writers and readers.

## 23. Common Pitfalls

| Mistake | Why it is wrong | Correct understanding |
| --- | --- | --- |
| Thinking a hard link is a "file shortcut" storing a target path | It is a directory entry to the same file | Use `createLink` and understand file identity |
| Thinking a symlink is a hard link by another name | It carries a path reference and can break | Use `createSymbolicLink`/`readSymbolicLink` |
| Assuming two files with the same content are hard links | A copy also has identical content | Use `Files.isSameFile` |
| Thinking a hard link's "original file" is always the first name created | All names equally reference the file | "Original" is just program variable naming |
| Thinking creating a hard link copies all bytes | It adds a filename, not a normal copy | Distinguish `createLink` from `copy` |
| Using a hard link as an independent backup | Editing through one name edits the same data | Use copy/snapshot/versioning |
| Thinking deleting the original name makes the hard link unreadable | The hard link still has a name and data | `HardLinkBasicsDemo` |
| Thinking a hard link always tracks a path that gets replaced | Replacement can make the two names point to different objects | `HardLinkReplaceDemo` |
| Thinking a symlink target must exist at creation time | The API allows a non-existent target | Handle dangling symlinks |
| Using `Files.exists(link)` to decide whether a symlink entry exists | Follows the link by default; dangling can be `false` | `exists(..., NOFOLLOW_LINKS)` when needed |
| Calling `readSymbolicLink` on a hard link | Hard links do not store a raw target path | `isSameFile`, attribute/provider APIs |
| Thinking relative symlinks depend on CWD whenever opened | They depend on the directory containing the link | Compute relative paths from `link.getParent()` |
| Manually concatenating `"/"` to compute targets on every OS | Parsing differs by provider | `Path.resolve`/`relativize` |
| Thinking directory symlinks are always followed in `walkFileTree` | Not followed by default | Explicitly evaluate `FOLLOW_LINKS` |
| Enabling `FOLLOW_LINKS` without loop/root-escape controls | Can cause loops or escape scope | Explicit policy, handle `FileSystemLoopException` |
| Assuming `NOFOLLOW_LINKS` in one place protects all ancestors | Links may exist in parent directories | Check full traversal and permissions |
| Using `Path.equals` instead of `isSameFile` for hard-link identity | Compares `Path` representation, not file identity | `Files.isSameFile` |
| Using `isSameFile(path,path)` as an existence check | May return `true` without I/O | Appropriate `Files` call + `IOException` handling |
| Using `isSymbolicLink==false` to conclude "not a hard link" | Hard links are normally not distinguished by this method | Identity and policy goals |
| Using `unix:nlink` and assuming it exists on Windows | Provider-specific | Do not rely on Unix attrs for portable APIs |
| Using hard links across multiple volumes without checking | Usually unsupported | Create on the same `FileStore` or use another strategy |
| Seeing a symbolic test `SKIPPED` and marking behavior `PASS` | Supported branch never executed | Test on a machine/CI with permissions |
| Deleting links without checking scope/ownership | Can affect other entries or data | Validation/authorization |
| Inferring access permissions from link types | Filesystem permissions are not bypassed | Check OS and application permissions |

## 24. Link-Handling Code Review Checklist

1. Is the goal **the same file object**, **an alias to a path**, or **an independent copy**?
2. Did you correctly distinguish `createLink(link,existing)` and `createSymbolicLink(link,target)`?
3. For a hard link, does the `existing` file exist and reside on a supporting filesystem?
4. Could the new link name already be taken? Is there a policy for `FileAlreadyExistsException`?
5. Are directory hard links prohibited or controlled for portability?
6. If a symlink target is relative, is it computed from **the directory containing the link**?
7. If the target is deleted/renamed, does the application handle dangling links?
8. When using `Files.exists`, is `NOFOLLOW_LINKS` needed to query the link entry itself?
9. Is it understood that `isSymbolicLink` does not detect hard links as a special type?
10. Is `Files.isSameFile` used when file identity truly needs to be compared?
11. Is it understood that `isSameFile(path,path)` does not prove the file exists?
12. If a symlink is moved, does the relative target path remain valid from the new location?
13. If a hard-link name is moved/replaced, can remaining names retain the old object?
14. If copying from a symlink, is follow/no-follow explicitly defined?
15. If traversing a tree with symlinks, have loops and outside-root scope been addressed?
16. If accepting user input, are root boundaries, permissions, authorization, and TOCTOU addressed?
17. When computing storage usage, could multiple hard-link entries point to the same data?
18. Do tests create resources inside a program-owned temporary directory?
19. Is the case where the OS/provider does not grant symlink creation permissions handled?
20. Are **SKIPPED** results distinguished from verified behavior branches?
21. Are Java 7 NIO.2 core APIs and Java 11 utility APIs clearly noted in JDK 17 examples?
22. Does cleanup avoid deleting real user files?

## 25. Review Questions with Answers

**Q1.** Where do hard links and symbolic links fundamentally differ?  
**Answer:** A hard link is another directory entry for **the same file object**; a symbolic link is an entry referencing **a target path** that must be resolved upon use.

**Q2.** Which method creates a hard link in Java?  
**Answer:** `Files.createLink(link, existing)`; `existing` is an already-existing file.

**Q3.** Which method creates a symbolic link in Java?  
**Answer:** `Files.createSymbolicLink(link, target)`; `target` can be absolute or relative and does not yet need to exist.

**Q4.** If reading `original` and `hard` yields the same bytes, is that enough to conclude they are hard links?  
**Answer:** No. A copy can also have the same bytes. Use `Files.isSameFile` to check file identity when the objects exist.

**Q5.** If the `original` name of a hard link is deleted, can `hard` still be read?  
**Answer:** In the usual regular-file hard link model, yes, because `hard` remains a directory entry to that file.

**Q6.** If `original` is replaced with a new file via `Files.move(..., REPLACE_EXISTING)`, does `hard` automatically point to the new file?  
**Answer:** No. It can still locate the old file object. See `HardLinkReplaceDemo`.

**Q7.** Can a symlink be created before its target exists?  
**Answer:** Yes. It can exist as a dangling symlink until the target path becomes valid.

**Q8.** For `views/latest -> ../shared/report.txt`, where is the relative target calculated from?  
**Answer:** From the `views` directory containing the link, not from the cwd when the program runs later.

**Q9.** Why can `Files.exists(link)` be `false` even when the link entry still exists?  
**Answer:** Because it follows the symlink by default; the target may have disappeared or be inaccessible. Use `exists(link,NOFOLLOW_LINKS)` to query the entry when appropriate.

**Q10.** Does `Files.readSymbolicLink` require the target to exist?  
**Answer:** No. The method reads the raw target `Path` stored by the link without opening the target file.

**Q11.** Does `Files.isSymbolicLink(hard)` return `true` for a hard link to a regular file?  
**Answer:** No. A hard link is not a symlink; this method only detects symbolic link entries.

**Q12.** Does `Files.isSameFile(link,target)` returning `true` prove that `link` is a hard link?  
**Answer:** No. A valid symbolic link that is followed can also locate the same target.

**Q13.** Does `Files.delete(symlink)` delete the link or the target file?  
**Answer:** By contract, it deletes the symbolic link itself, not the final target.

**Q14.** Can a hard link point to a file on a different volume?  
**Answer:** Normally no. Directory entries of a hard-linked file must usually reside on the same filesystem.

**Q15.** Can a symbolic link be created to a directory?  
**Answer:** Yes on many systems, depending on provider, OS, and permissions; capability must be verified.

**Q16.** Why should a hard link not be used as an independent backup?  
**Answer:** Both names refer to the same object; writing or corrupting data through one name affects data observed through the other name.

**Q17.** Does `Files.walkFileTree` follow symbolic links automatically?  
**Answer:** Not by default. When enabling `FOLLOW_LINKS`, cycles and permissions outside root must be considered.

**Q18.** Does `NOFOLLOW_LINKS` always eliminate all symbolic link escape risks?  
**Answer:** No. Individual API semantics, ancestor links, permissions, and TOCTOU must be considered.

**Q19.** Can hard link count be determined portably using `Files.getAttribute(path,"unix:nlink")`?  
**Answer:** No; `unix` is provider-specific and may be unavailable.

**Q20.** Symlink programs compile and run, but print `SKIPPED` due to missing permissions. Can we report "real link path tested and passed"?  
**Answer:** No. It must be documented that the symlink branch was not empirically verified and tested on an OS/provider with the capability.

### Exercise A — Modifying Content Through One Name

Run `HardLinkBasicsDemo`, change the string `UPDATED` to `SECOND`, and verify that reading through `original` sees the new content when the hard link is created successfully.

### Exercise B — Distinguishing Hard Link and Copy

Run `HardLinkVsCopyDemo`, add another content edit through `hard`, then read `original` and `copy`. Explain the two different results in terms of file identity.

### Exercise C — Replacing a Directory Entry

Run `HardLinkReplaceDemo`. Verify `isSameFile` is `true` before the move and `false` after. Predict the outcome if you only used `Files.writeString(original,"NEW")` instead of a move replacement.

### Exercise D — Relative Link

On an environment allowing symlink creation, run `RelativeSymbolicLinkDemo`, then move `latest.txt` to another directory without **modifying the raw target**. Observe what happens to target resolution and explain why.

### Exercise E — Dangling Link

In `SymbolicLinkBasicsDemo`, after deleting the target, add `Files.readSymbolicLink(link)` and compare the result with `Files.exists(link)` and `Files.exists(link,NOFOLLOW_LINKS)`. Do not attempt to read a `String` from a broken link without handling `IOException`.

### Exercise F — Attributes

Run `LinkAttributesDemo`. Note that `hardIsSymbolic=false` even though `hardSharesIdentity=true`. If symlinks are available, observe `softIsSymbolic=true` and `softSharesTargetIdentity=true`.

### Exercise G — Provider Support

Run the programs on a different file store if permissions allow. Record the `CREATED/SKIPPED` outcome and error reason observed in the test environment, without inferring from the OS name.

### Exercise H — Counting Files with Duplicate Identities

Create a temporary directory with two hard-link names pointing to the same 100-byte file and one separate copy. Compare the total entry count, total `Files.size` of entries, unique file object count via `Files.isSameFile`, and unique size when there are no concurrent changes.

### Exercise I — Symlinks and Path Safety

Build a temporary tree with a symlink from a directory inside `root` to another directory, if the system permits. Compare lexical `startsWith(base)` with `toRealPath().startsWith(realBase)`. Note that real-path checks still do not prevent all TOCTOU races.

### Exercise J — Fallback Policy

Design a function that creates a hard link "if supported" without **automatically substituting a symbolic link or copy** when the contract requires file identity. Return explicit outcomes `CREATED`, `UNSUPPORTED`, or `FAILED` based on categorized exceptions.

## 26. Official Java Documentation

- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `createLink`, `createSymbolicLink`, `readSymbolicLink`, `isSymbolicLink`, `isSameFile`, `exists`, `delete`, `copy`, `move`, and exception semantics.
- [Java SE 17 — Path](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): `resolve`, `relativize`, `normalize`, `toRealPath`, and path structure.
- [Java SE 17 — LinkOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/LinkOption.html): `NOFOLLOW_LINKS` and APIs supporting this option.
- [Java SE 17 — BasicFileAttributes](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html): `isSymbolicLink`, `isRegularFile`, and `fileKey`.
- [Java SE 17 — FileVisitOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileVisitOption.html): `FOLLOW_LINKS` in traversal.
- [Java SE 17 — FileSystemLoopException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystemLoopException.html): loop reporting when resolving links.
- [Java SE 17 — FileStore](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileStore.html): file store characteristics related to portability.
- [Java SE 17 — StandardCopyOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/StandardCopyOption.html): `REPLACE_EXISTING` and file operation options.
- [Dev.java — File System API](https://dev.java/learn/api/io/java-io/file-system/): modern Java learning documentation on filesystems and NIO.2.

**Conclusion:** A hard link is **another name for the same file**, whereas a symbolic link is **an entry referencing a path to a target**. They differ in deletion, renaming, directory-entry replacement, link following, cross-filesystem behavior, backup, and security. In Java, use `Files.createLink` for hard links; `createSymbolicLink`/`readSymbolicLink` for symlinks; `Files.isSameFile` to query identity; and `NOFOLLOW_LINKS` to inspect the link itself when needed. Always account for provider/OS/permissions, distinguish `SKIPPED` output from real tests, and never treat an alias as an independent backup or authorization guarantee.
