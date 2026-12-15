# Dangling Links and Reference Cycles in Java NIO.2

> **Topic:** Identify, diagnose, and handle **dangling/broken symbolic links** (symbolic links whose targets cannot be resolved) and **symbolic-link cycles** (circular link references). The focus is on current Java NIO.2 APIs: `Files.createSymbolicLink`, `Files.readSymbolicLink`, `Files.isSymbolicLink`, `Files.exists` / `Files.notExists` with `LinkOption.NOFOLLOW_LINKS`, `Files.readAttributes`, `Path.toRealPath`, along with `Files.walkFileTree` and `FileSystemLoopException` when traversing a tree with `FOLLOW_LINKS`. NIO.2 has existed since **Java 7** and still applies in Java 17+. Examples run with **JDK 17** and explicitly note cases where the operating system does not allow creating symbolic links.

## 1. The Problem: The Link Name Remains, but the Target Is Unreachable

Imagine a program storing a link to a document:

```text
workspace/
  final.txt                [has data]
  latest.txt -> final.txt  [symbolic link]
```

When `final.txt` exists, the application reads `latest.txt` and the filesystem locates the target file. What happens if `final.txt` is deleted or renamed?

```text
workspace/
  latest.txt -> final.txt  [link entry still exists]
  final.txt                [deleted]
```

At this point, the `latest.txt` entry may **still exist**, yet when following the link, the system cannot find the target file. This is the classic form of a **dangling symbolic link**.

Another situation:

```text
workspace/
  a -> b
  b -> a
```

Following `a`'s target leads to `b`, from `b` back to `a`, and so on. This is a **reference cycle**. Depending on the API, filesystem provider, and operating system, following operations may throw an `IOException` or a specific subclass, or Java may report a loop when traversing a tree with `FOLLOW_LINKS`.

Key point to grasp: **directory entry existence**, **ability to resolve to a target**, and **validity/safety of an I/O operation** are three different questions.

## 2. Recap of Symbolic Link vs Hard Link Nature

### 2.1. Symbolic Links Store a Path Reference

`Files.createSymbolicLink(link, target)` creates a **symbolic link entry** at `link`. The target can be an absolute or relative `Path`; in the NIO.2 model, the target does not have to exist upon creation.

A symbolic link can:
- Point to a regular file or directory, depending on the provider.
- Point to a target name that **does not currently exist**.
- Point to another entry that is also a symbolic link.
- Point through a chain of multiple symbolic links.
- Point to itself or into a cycle of multiple links.
- Point to a location lacking access permissions.
- Be moved, causing a relative target to change meaning.

### 2.2. Hard Links Have No "Target by Name" to Break Like a Symlink

`Files.createLink(newName, existing)` creates another directory entry to **the same existing file object**, when supported by the provider. If you delete `existing` while `newName` remains, `newName` itself remains a direct name to the file. It **does not become dangling just because the first-created name disappeared**.

Example:

```text
HARD LINK:
original.txt ──┐
alias.txt ─────┴──> same file object

Delete original.txt:
alias.txt ─────────> same file object (still accessible)

SYMBOLIC LINK:
original.txt ──────> file object
alias.txt --"original.txt"--> target name

Delete original.txt:
alias.txt --"original.txt"--> target not found
```

This is a conceptual diagram. A hard link can still be unreadable due to permissions or device failure; the point here is simply that **it does not need to resolve a separate target path** like a symbolic link.

### 2.3. Scope of This Lesson

Focus on **unresolvable symbolic links and reference cycles**. Hard links appear only as a contrasting case to avoid the misconception that "deleting the original file breaks every kind of link."

## 3. Three Different States: Valid Link, Dangling, and Cycle

| State | Visualization | Normal target read | What to inspect |
| --- | --- | --- | --- |
| **Valid link** | `shortcut -> data.txt`, target accessible | Usually succeeds | Raw target, file type, permissions |
| **Dangling/missing target** | `shortcut -> missing.txt`, target missing or deleted | Usually fails | Does link entry remain, what is target path |
| **Circular reference** | `a -> b -> a` | Does not resolve to a final file | Step count, loop detection, and `IOException` |
| **Insufficient permission** | Link/ancestor exists, but info unreadable | May fail | Filesystem permissions, `IOException` subtype |
| **Target outside allowed scope** | Link under root but target lies outside root | May succeed at I/O yet forbidden by business rules | Real-path containment and authorization |

**Critically important:** "cannot read the target" **does not automatically prove** the link is dangling. It could be insufficient permissions, a network error, a cycle, an unsupported provider, or concurrent filesystem changes. In business logs and APIs, distinguish **TARGET_MISSING**, **UNRESOLVED_IO**, **LOOP**, and **UNKNOWN** when sufficient information is available.

## 4. How Filesystems Resolve Symbolic Links

When a program opens `link` in default follow mode, the filesystem attempts to substitute the link entry with the target represented by the link. If that target is also a symlink, the process can continue.

Diagram of a normal chain:

```text
app/latest -> versions/current -> versions/2026/report.txt

Follow "app/latest"
  -> "versions/current"
  -> "versions/2026/report.txt"
  -> regular file
```

When the target is absent:

```text
app/latest -> versions/current -> versions/2027/report.txt (missing)

Follow link
  -> ... 
  -> cannot find final target
```

When there is a cycle:

```text
app/latest -> a
a -> b
b -> a
```

A cycle has no final regular file to return. Operating systems and providers are not allowed to follow links infinitely; the operation may fail upon detecting a cycle or after exceeding an internal follow-links limit.

**Do not assume every API throws specifically `FileSystemLoopException`**. Java documents that exception most explicitly for **traversal with `Files.walkFileTree(..., FOLLOW_LINKS, ...)` upon encountering a directory-to-ancestor cycle**. For `Path.toRealPath()` or reading a file through a link chain, the exact `IOException` subtype may vary by provider.

## 5. Relative-Target Links Are Interpreted from Where the Link Resides

Suppose:

```text
workspace/
  shared/
    report.txt
  views/
    latest.txt -> ../shared/report.txt
```

Entry `views/latest.txt` holds raw target `../shared/report.txt`. That path is interpreted **from the `views` directory containing the link**, not from whatever arbitrary working directory the application uses when opening the link.

Interpreting with `Path`:

```java
Path storedTarget = Files.readSymbolicLink(link);
Path resolvedFromParent =
        link.getParent().resolve(storedTarget).normalize();
```

This is a snippet where `Path link` is a real symlink, inside a method handling `IOException`. `resolvedFromParent` is the **lexical** result of joining; it does not yet prove the real file exists or that no other symbolic links exist in ancestors/targets.

### 5.1. Why Can a Symlink Break After Moving?

If only `views/latest.txt` is moved to `archive/2026/latest.txt` while keeping raw target `../shared/report.txt`, the raw target is now interpreted from `archive/2026`, leading to `archive/shared/report.txt`. If no file exists at that location, the link becomes dangling.

Java does not automatically "rewrite the target inside the link" during a move; the target remains a relative path, now with a **different anchor point**.

### 5.2. Are Absolute Paths Always Safer?

No. An absolute target avoids shifting with the link's parent directory, yet can be less portable when moving an entire tree to another machine, volume, or container environment. It can also lead an application outside the allowed root when a user controls the link.

Choosing absolute vs relative is a **design decision**, not a security measure in itself.

## 6. Program 1: Resolving a Relative Raw Target Without Real Symlinks

Save as `LinkPathSemanticsDemo.java`:

```java
import java.nio.file.Path;

public class LinkPathSemanticsDemo {
    static String unixStyle(Path path) {
        return path.toString().replace('\\', '/');
    }

    public static void main(String[] args) {
        Path root = Path.of("workspace").toAbsolutePath().normalize();
        Path link = root.resolve(Path.of("views", "latest.txt"));
        Path rawTarget = Path.of("..", "shared", "report.txt");
        Path originalDestination = link.getParent().resolve(rawTarget).normalize();

        Path movedLink = root.resolve(Path.of("archive", "2026", "latest.txt"));
        Path movedDestination = movedLink.getParent().resolve(rawTarget).normalize();

        System.out.println("rawIsRelative=" + !rawTarget.isAbsolute());
        System.out.println("rawTarget=" + unixStyle(rawTarget));
        System.out.println("originalTarget=" +
                unixStyle(root.relativize(originalDestination)));
        System.out.println("afterMovingOnlyLink=" +
                unixStyle(root.relativize(movedDestination)));
        System.out.println("meaningChanged=" + !originalDestination.equals(movedDestination));
    }
}
```

Compile/run with JDK 17:

```bash
javac -encoding UTF-8 --release 17 LinkPathSemanticsDemo.java
java LinkPathSemanticsDemo
```

Verified stdout:

```text
rawIsRelative=true
rawTarget=../shared/report.txt
originalTarget=shared/report.txt
afterMovingOnlyLink=archive/shared/report.txt
meaningChanged=true
```

This is pure **`Path` arithmetic**, creating no real symlinks so it still runs when the OS disallows symbolic link creation. It proves that the meaning of a raw relative target changes when **the directory containing the link** changes.

**Limitation:** `normalize()` here is only a lexical operation. If an ancestor such as `views` or `archive` is a symlink, the meaning of `..` when resolved by the real filesystem can differ from lexical normalization. Therefore, do not use the snippet above as a comprehensive security check.

## 7. Most Important APIs for Detection and Diagnosis

| Method | Question | Follows symbolic link? |
| --- | --- | --- |
| `Files.isSymbolicLink(path)` | Is the entry at `Path` a symlink? | Inspects the link entry; no need to open final target |
| `Files.readSymbolicLink(link)` | What raw target is stored in the link entry? | Does not require target to exist |
| `Files.exists(path)` | Under default semantics, does the file exist? | Follows the link by default |
| `Files.exists(path, NOFOLLOW_LINKS)` | Does the entry at `path` exist? | Does not follow the final link per option |
| `Files.notExists(path)` | Can it be verified that the file does not exist? | Follows the link by default |
| `Files.readAttributes(path, BasicFileAttributes.class, NOFOLLOW_LINKS)` | What is the metadata of the entry? | Inspects the link/entry itself |
| `Files.readAttributes(path, BasicFileAttributes.class)` | What is the metadata of the resolved target? | Follows the link by default |
| `path.toRealPath()` | Real path of the existing real file? | Resolves symlinks by default |
| `path.toRealPath(NOFOLLOW_LINKS)` | Obtain real path under a no-symlink-resolution policy? | Does not follow links; semantics differ |
| `Files.walkFileTree(root, FOLLOW_LINKS, depth, visitor)` | Traverse tree while following symbolic links | Follows links and detects directory cycles |

`Files.exists` / `Files.notExists` and `Files.isSymbolicLink` return booleans for convenience. **Booleans do not replace I/O error handling** when you genuinely need to distinguish insufficient permissions, I/O errors, and missing targets.

### 7.1. Common Imports

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.FileSystemLoopException;
import java.nio.file.FileVisitOption;
import java.nio.file.FileVisitResult;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.EnumSet;
```

All main APIs in this list belong to NIO.2 since Java 7; `Path.of` has existed since Java 11, so the JDK 17 snippets use modern syntax. For projects targeting Java 7, use `Paths.get` to construct `Path`s.

## 8. Biggest Trap: `exists` and `notExists` Are Not Always Negations of Each Other

For a broken link whose entry still exists, in a typical environment where metadata reads succeed:

```java
boolean follows = Files.exists(link);
boolean ownEntry = Files.exists(link, LinkOption.NOFOLLOW_LINKS);
boolean knownMissing = Files.notExists(link);
```

You **might** observe:

```text
follows      = false
ownEntry     = true
knownMissing = true
```

However, the Javadoc notes a vital nuance: `Files.exists` and `Files.notExists` **are not logical inverses in every case**. When existence status cannot be determined, **both can be `false`**. For example, permission denied or broken I/O.

| `Files.exists(path)` | `Files.notExists(path)` | Possible interpretation |
| --- | --- | --- |
| `true` | `false` | Confirmed path currently exists under the check mode |
| `false` | `true` | Confirmed path does not exist under the check mode |
| `false` | `false` | Status **could not be determined** |
| `true` | `true` | Not a consistent result for a single state; can result from changes between the two calls or wrong assumptions |

The two methods are called **separately**, without a shared atomic snapshot. When files are changing concurrently, the results may no longer describe the same point-in-time state.

### 8.1. Why Is `Files.exists(link)==false` Not Enough to Call a Link Dangling?

Because of at least these possibilities:

- **No `link` entry exists at all** at that path.
- The entry is a symlink, yet the target does not exist.
- The target exists, yet permission to traverse an ancestor is missing.
- The metadata query encountered an I/O error.
- The link was replaced/deleted during the check.
- Following the link fell into a reference cycle.
- The provider cannot determine existence.

To classify properly, start by reading the **entry without following links**, then inspect/resolve the target separately with explicit exception handling.

### 8.2. Is `Files.isSymbolicLink(link)` Absolute Proof?

When it returns `true`, it identifies a link entry. When it returns `false`, it does not necessarily prove "the entry is a regular file"; it could be a directory, another file type, a non-existent entry, or undetermined due to I/O/permissions. When detailed diagnosis is needed, use `Files.readAttributes(..., NOFOLLOW_LINKS)` and handle `IOException`.

## 9. `readSymbolicLink` Reads the Raw Target Even When the Target Does Not Exist

`Files.readSymbolicLink(link)` returns the `Path` that the symlink stores as its reference; the method **does not open the final target's content**.

Example:

```java
Path stored = Files.readSymbolicLink(link);
System.out.println("storedTarget=" + stored);
```

This is a snippet inside a method declaring/handling `IOException`, with `link` being a real symbolic link. If target `future.txt` does not exist yet while the link entry was created properly, the method can still return `future.txt`.

### 9.1. When the Link No Longer Exists or Is Not a Symbolic Link

If the entry does not exist, you may encounter `NoSuchFileException` or a corresponding `IOException`. If the entry is not a symlink, you may encounter `NotLinkException` or another `IOException` depending on the provider. The Javadoc classifies `readSymbolicLink` as an **optional operation**, so also plan for unsupported environments.

**Do not write:**

```java
Path target = Files.readSymbolicLink(anyFile);
```

and assume every valid `Path` is a symlink. This is only a **snippet illustrating missing preconditions**, not a production pattern; verify the entry type and handle errors.

### 9.2. Raw Target Does Not Equal Final Target

If `a -> b` and `b -> final.txt`:
- `readSymbolicLink(a)` returns `b`;
- it does not automatically return `final.txt`, because the method **only reads one link**;
- `a.toRealPath()` (following by default) is what attempts to resolve the full chain to the existing final file.

When there is a cycle or inaccessible target, `toRealPath()` can throw `IOException`. That is the difference between **link metadata** and **accessing the target file**.

## 10. Program 2: Dangling Link, Recovering When Target Appears, and Breaking Again

Save as `DanglingLinkDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

public class DanglingLinkDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("dangling-");
        Path target = dir.resolve("future.txt");
        Path link = dir.resolve("shortcut.txt");
        try {
            try {
                Files.createSymbolicLink(link, Path.of("future.txt"));
            } catch (IOException | UnsupportedOperationException | SecurityException unsupported) {
                System.out.println("symlink=SKIPPED");
                return;
            }
            System.out.println("isSymbolic=" + Files.isSymbolicLink(link));
            System.out.println("storedTarget=" + Files.readSymbolicLink(link));
            System.out.println("existsFollow=" + Files.exists(link));
            System.out.println("existsNoFollow=" +
                    Files.exists(link, LinkOption.NOFOLLOW_LINKS));
            System.out.println("notExistsFollow=" + Files.notExists(link));
            try {
                link.toRealPath();
                System.out.println("realPath=UNEXPECTED");
            } catch (IOException expected) {
                System.out.println("realPath=UNRESOLVED");
            }
            Files.writeString(target, "READY", StandardCharsets.UTF_8);
            System.out.println("existsAfterCreate=" + Files.exists(link));
            System.out.println("readAfterCreate=" +
                    Files.readString(link, StandardCharsets.UTF_8));
            Files.delete(target);
            System.out.println("danglingAgain=" + !Files.exists(link));
            Files.delete(link);
            System.out.println("linkRemoved=" +
                    Files.notExists(link, LinkOption.NOFOLLOW_LINKS));
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(target);
            Files.deleteIfExists(dir);
        }
    }
}
```

Compile/run with JDK 17:

```bash
javac -encoding UTF-8 --release 17 DanglingLinkDemo.java
java DanglingLinkDemo
```

**When the filesystem allows creating symlinks**, expected output in a normal temporary directory:

```text
isSymbolic=true
storedTarget=future.txt
existsFollow=false
existsNoFollow=true
notExistsFollow=true
realPath=UNRESOLVED
existsAfterCreate=true
readAfterCreate=READY
danglingAgain=true
linkRemoved=true
```

**Actual result run on the current Windows test machine:**

```text
symlink=SKIPPED
```

The supported branch is described per the Java contract and assumes the temp directory is not modified/locked by another actor; **we do not claim to have tested it on a permission-restricted machine**. To verify real links, run the same program in an environment with symlink creation permissions.

### 10.1. Step-by-Step Progression

1. Create a private temporary directory owned by the program.
2. Create symlink `shortcut.txt` with raw target `future.txt`, **without creating the target immediately**.
3. `readSymbolicLink` inspects the raw target. `exists(..., NOFOLLOW_LINKS)` can confirm the link entry remains, even though `exists(link)` cannot follow to a file yet.
4. `link.toRealPath()` fails because the target does not exist at that time; the demo **does not** enforce one specific `IOException` subclass across all providers.
5. Create file `future.txt` with content `READY`, without modifying the link.
6. The now-existing link **starts resolving to the target**, so reading through `shortcut` yields `READY`.
7. Deleting the target makes `shortcut` **dangling again**.
8. Delete the link entry itself and clean up the temporary directory.

**Design implication:** a symlink does not store a "broken state" as a permanent flag; the outcome depends on **target resolvability at the moment of the call**.

### 10.2. Why Use `Files.createSymbolicLink(link, Path.of("future.txt"))`?

A relative raw target is interpreted from the directory containing `link`. With `link` and `target` in the same temp directory, `future.txt` is the exact name. There is no need to hardcode the full path of the temp directory, which has a random suffix.

### 10.3. Why Does Cleanup Have Separate `deleteIfExists(link)` and `deleteIfExists(target)`?

If the symlink was created successfully while the target does not yet exist, `Files.deleteIfExists(link)` must delete the **link entry**, not the target file. For an existing link, `Files.delete`/`deleteIfExists` operates on the link entry per contract. The demo cleans up only **the names it created itself**, never deleting user-supplied paths.

## 11. Classifying State with `readAttributes(..., NOFOLLOW_LINKS)`

To distinguish "no entry exists" from "the entry is a symlink whose target cannot be resolved," start with metadata of **the entry itself**:

```java
BasicFileAttributes attrs =
        Files.readAttributes(
                path,
                BasicFileAttributes.class,
                LinkOption.NOFOLLOW_LINKS);

if (attrs.isSymbolicLink()) {
    Path raw = Files.readSymbolicLink(path);
    // Next steps depend on policy: try toRealPath, check permissions, etc.
}
```

This is a **snippet** inside a method handling `IOException`. An exception from `readAttributes` is a fact to handle; do not quietly turn it into a boolean `false` making the caller think the entry definitely does not exist.

### 11.1. Sound Decision Tree

```text
Start with an authorized Path to inspect
     |
     v
readAttributes(path, BasicFileAttributes.class, NOFOLLOW_LINKS)
     |
     +-- NoSuchFileException --> ENTRY_MISSING_NOW
     |
     +-- Other IOException --> ENTRY_UNREADABLE/UNKNOWN
     |
     +-- attrs.isSymbolicLink()==false --> NOT_SYMLINK
     |
     +-- attrs.isSymbolicLink()==true
              |
              v
            path.toRealPath() [default follow]
              |
              +-- Success --> LINK_RESOLVES_NOW
              +-- NoSuchFileException --> LINK_TARGET_MISSING_NOW
              +-- Other IOException --> LINK_UNRESOLVED_IO
```

This is a **point-in-time classification**, not a security certification. Handle `SecurityException` with its own policy if a security environment can throw that runtime exception.

### 11.2. Why Do the States Include "NOW"?

Because the filesystem can change immediately after the method returns:
- The target is deleted or created.
- A symlink is changed to another target.
- Parent directory permissions are changed.
- A path is replaced with a different file or link.

Never promise that "returning `LINK_RESOLVES_NOW` guarantees every future open will succeed." To access data, open the file according to policy and handle `IOException` on **the open operation itself**.

## 12. Program 3: A Classifier Handling Missing Entries and I/O

Save as `LinkStateInspectorDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

public class LinkStateInspectorDemo {
    static String inspect(Path path) {
        try {
            BasicFileAttributes own =
                    Files.readAttributes(path, BasicFileAttributes.class,
                            LinkOption.NOFOLLOW_LINKS);
            if (!own.isSymbolicLink()) return "NOT_SYMLINK";
            try {
                path.toRealPath();
                return "LINK_RESOLVES_NOW";
            } catch (NoSuchFileException missing) {
                return "LINK_TARGET_MISSING_NOW";
            } catch (IOException failure) {
                return "LINK_UNRESOLVED_IO";
            }
        } catch (NoSuchFileException missingEntry) {
            return "ENTRY_MISSING_NOW";
        } catch (IOException failure) {
            return "ENTRY_UNREADABLE";
        }
    }

    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("inspect-link-");
        Path ordinary = dir.resolve("ordinary.txt");
        Path absent = dir.resolve("absent.txt");
        Path target = dir.resolve("target.txt");
        Path link = dir.resolve("link.txt");
        try {
            Files.writeString(ordinary, "DATA", StandardCharsets.UTF_8);
            System.out.println("ordinary=" + inspect(ordinary));
            System.out.println("missing=" + inspect(absent));
            try {
                Files.createSymbolicLink(link, Path.of("target.txt"));
            } catch (IOException | UnsupportedOperationException | SecurityException unavailable) {
                System.out.println("symlink=SKIPPED");
                return;
            }
            System.out.println("beforeTarget=" + inspect(link));
            Files.writeString(target, "NOW", StandardCharsets.UTF_8);
            System.out.println("afterTarget=" + inspect(link));
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(target);
            Files.deleteIfExists(ordinary);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 LinkStateInspectorDemo.java
java LinkStateInspectorDemo
```

**Observed stdout on the current machine:**

```text
ordinary=NOT_SYMLINK
missing=ENTRY_MISSING_NOW
symlink=SKIPPED
```

**Additional expected branch if the provider allows creating symlinks:**

```text
beforeTarget=LINK_TARGET_MISSING_NOW
afterTarget=LINK_RESOLVES_NOW
```

These two lines are only **expectations for the supported branch**, not labeled as actually tested in an unprivileged Windows environment.

### 12.1. Interpreting Error Classes

- `ENTRY_MISSING_NOW` is returned when the entry cannot be found and the provider reports `NoSuchFileException` during the **no-follow** attribute read.
- `NOT_SYMLINK` is an existing entry without the symbolic-link flag; it may be a regular file, directory, or another file type.
- `LINK_TARGET_MISSING_NOW` is a verified symlink entry where `toRealPath()` following the link reports the target path did not exist at that moment.
- `LINK_UNRESOLVED_IO` covers remaining `IOException`s when following: potentially loops, permissions, or provider errors. Do not blindly label them dangling.
- `ENTRY_UNREADABLE` is an I/O error reading metadata of the entry itself.

The state names are **conventions of this demo program**, not built-in Java SE enums. A real application can use an `enum`/sealed hierarchy/Result object instead of `String` and should log failure causes to a controlled logging channel.

### 12.2. Should This Demo Method Be Used as an Authorization Function?

No. It does not verify path containment/authorization, does not protect against races between operations, and can return a status right before the filesystem changes. When access control matters, separate **classification for diagnostics** from **secure access policy**.

## 13. Distinguishing Broken Targets from Permission Errors

Suppose the target **actually exists**, yet the application account is not allowed to traverse a parent directory. From the application's perspective, some APIs may fail to confirm existence or resolve the real path.

If code writes:

```java
if (!Files.exists(link)) {
    System.out.println("Link is broken");
}
```

then the message can be **wrong**: `false` can mean missing permissions rather than certainty that the target was deleted.

### 13.1. Designing More Accurate Messages

- When `readAttributes(..., NOFOLLOW_LINKS)` confirms the link entry exists and `toRealPath()` throws `NoSuchFileException`: you can report "target not found at time of check" with a race caveat.
- When `toRealPath()` throws `AccessDeniedException`: report "no permission to verify/access target."
- When encountering `FileSystemLoopException` or the corresponding OS error: report "cannot resolve due to cycle/follow limit."
- When indeterminate: report "link cannot be resolved," **without asserting the target was definitely deleted**.
- Do not expose full server paths or sensitive target paths to public clients.

### 13.2. Can You Read the Raw Target Without Being Able to Read the Target Content?

Yes. `Files.readSymbolicLink(link)` only reads the link's metadata; following the link to open the final file is a separate operation that can fail due to permissions, a missing target, or a reference cycle.

Thus a link-inspection tool can display the raw target to an authorized administrator while still separating "raw target known" from "target accessible."

## 14. `Path.toRealPath()` and `NOFOLLOW_LINKS` Have Different Semantics

`path.toRealPath()` is designed to obtain the **real path of an existing file**, resolving symbolic links to the final target by default.

```java
Path finalTarget = link.toRealPath();
```

This is a snippet with `link` as a `Path` inside a method handling `IOException`.

By contrast:

```java
Path linkPath = link.toRealPath(LinkOption.NOFOLLOW_LINKS);
```

requests **not resolving symbolic links** per the method's policy. It can return the path to the existing **link entry**, even when the final target does not yet exist, depending on the provider and path structure. Do not mistake `toRealPath(NOFOLLOW_LINKS)` for "a way to recover a lost target file." It does not follow through to the target.

### 14.1. `normalize()` Does Not Detect Broken Links or Cycles

`link.normalize()` only operates on `Path` name structure: eliminating `.`, `..` segments per provider rules. It **does not access the filesystem**, so it cannot know:
- Whether the link entry exists.
- Where the link points.
- Whether the target exists.
- Whether a target is itself another link.
- Whether a reference chain has a cycle.

To know those things, real I/O or a dedicated data model is needed. Specifically, `normalize()` can alter a path's meaning when removing `..` following a symbolic-link component; thus never use `normalize` as a "real link resolver."

### 14.2. `toAbsolutePath()` Does Not Resolve Links Either

`toAbsolutePath()` gives an absolute representation in the filesystem context, usually based on the working directory. It does not require the target to exist and does not determine the final file object. When you need to follow links to a real target, `toRealPath()` is completely different.

## 15. Reference Cycles: Self-Reference, Two Links, Multiple Links, and Directory Ancestors

### 15.1. Self-Referencing Cycle

```text
self -> self
```

The entry is a link and its raw target can be read. However, following the link never reaches a final regular file. Follow APIs must stop according to OS/provider rules instead of looping forever.

### 15.2. Two-Link Cycle

```text
a -> b
b -> a
```

This is a very intuitive cycle. Each entry `a` and `b` exists under `NOFOLLOW_LINKS`, yet there is no final target. `readSymbolicLink(a)` returns `b` and `readSymbolicLink(b)` returns `a`. Calling `toRealPath` through them will not resolve to a normal real file.

### 15.3. Three- or Multi-Link Cycle

```text
a -> b
b -> c
c -> a
```

If you traverse an **independent metadata graph** (not the real filesystem), you can detect cycles using a `visited` set. However, real filesystems can have aliases, directory links, relative targets, and concurrently changing permissions; "following a chain of raw names" has limitations absent in simple graphs.

### 15.4. Cycle Back to a Directory Ancestor

```text
root/
  branch/
    back -> ..  [points back to root]
```

If traversing `root` with `FOLLOW_LINKS` enabled, the walker enters `branch` and encounters a link to `root`, a directory **already an ancestor** of the current traversal position. This is the scenario where `Files.walkFileTree` detects a cycle and reports `FileSystemLoopException` to `visitFileFailed` per API contract.

**Distinction:** `FileSystemLoopException` is explicitly specified in the traversal API when `FOLLOW_LINKS` creates a cycle to a directory ancestor; not every other operation on simple symlink cycles is required to throw that exact exception.

## 16. Program 4: Cycle `a -> b -> a` with Two Symbolic Links

Save as `TwoLinkCycleDemo.java`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

public class TwoLinkCycleDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("cycle-two-");
        Path a = dir.resolve("a");
        Path b = dir.resolve("b");
        try {
            try {
                Files.createSymbolicLink(a, Path.of("b"));
                Files.createSymbolicLink(b, Path.of("a"));
            } catch (IOException | UnsupportedOperationException | SecurityException unavailable) {
                System.out.println("symlink=SKIPPED");
                return;
            }
            System.out.println("aEntry=" +
                    Files.exists(a, LinkOption.NOFOLLOW_LINKS));
            System.out.println("bEntry=" +
                    Files.exists(b, LinkOption.NOFOLLOW_LINKS));
            System.out.println("aTarget=" + Files.readSymbolicLink(a));
            System.out.println("bTarget=" + Files.readSymbolicLink(b));
            System.out.println("aIsSymbolic=" +
                    Files.readAttributes(a, BasicFileAttributes.class,
                            LinkOption.NOFOLLOW_LINKS).isSymbolicLink());
            try {
                a.toRealPath();
                System.out.println("follow=UNEXPECTED");
            } catch (IOException expected) {
                System.out.println("follow=UNRESOLVED");
            }
        } finally {
            Files.deleteIfExists(a);
            Files.deleteIfExists(b);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 TwoLinkCycleDemo.java
java TwoLinkCycleDemo
```

**Expected branch on a provider allowing symlink creation**:

```text
aEntry=true
bEntry=true
aTarget=b
bTarget=a
aIsSymbolic=true
follow=UNRESOLVED
```

**Actual result on the Windows test machine lacking symlink creation permissions:**

```text
symlink=SKIPPED
```

Two separate paths `a` and `b` in the demo point to each other. `Files.readSymbolicLink` still reads each entry's raw target, yet `toRealPath()` cannot reach a final regular file. The demo catches `IOException` instead of demanding a fixed exception subtype to avoid relying on provider-specific messages and capabilities.

### 16.1. What If the Second Symlink Creation Fails?

`finally` cleans up both `a` and `b` if they were partially created. Two `createSymbolicLink` steps cannot be treated as a single transaction. In real applications, when creating a multi-step **link chain**, design cleanup/rollback on failure and avoid leaving misleading entries behind.

### 16.2. Why Not Use `Files.exists(a)` to Conclude a Cycle?

Because `Files.exists(a)==false` can have many causes. To diagnose a cycle, you must inspect at least **the raw target and resolution behavior**, or let a tree-traversal API report directory cycles where appropriate. Never build a monitoring system relying solely on a boolean.

## 17. Tree Traversal with `FOLLOW_LINKS` and `FileSystemLoopException`

`Files.walkFileTree` is the Java 7 API still widely used for callback-based traversal. Basic form:

```java
Files.walkFileTree(root, visitor);
```

**Does not follow symbolic links by default.** A symlink may be passed to `visitFile` with `BasicFileAttributes.isSymbolicLink()==true`.

When explicitly enabling follow:

```java
Files.walkFileTree(
        root,
        EnumSet.of(FileVisitOption.FOLLOW_LINKS),
        Integer.MAX_VALUE,
        visitor
);
```

The walker must track directories visited along the current ancestor branch. When following a link leads back to an ancestor directory, Java detects the loop and calls `visitFileFailed` with `FileSystemLoopException`.

### 17.1. Properly Handling the Callback

```java
@Override
public FileVisitResult visitFileFailed(Path file, IOException failure)
        throws IOException {
    if (failure instanceof FileSystemLoopException) {
        System.err.println("Loop encountered");
        return FileVisitResult.CONTINUE;
    }
    throw failure;
}
```

This is a snippet inside `SimpleFileVisitor<Path>`. Returning `CONTINUE` only makes sense when the application **intentionally skips the failing branch** and reports a partial scan. If creating a backup or performing an operation requiring all files, rethrowing may be more appropriate.

### 17.2. How the Walker Detects Cycles

The Javadoc states that when `FOLLOW_LINKS` is enabled, the walker tracks visited directories on the current branch: using `fileKey` when supported by the provider or `Files.isSameFile` to determine whether a directory matches an **ancestor**.

Thus a link cycle back to a directory ancestor is reported with `FileSystemLoopException`. However, do not overgeneralize that every broken symlink chain becomes `FileSystemLoopException`: when a target's attributes cannot be read, the walker also has a fallback to read attributes of the symlink itself and call `visitFile`, rather than necessarily calling `visitFileFailed`.

### 17.3. A Trap: Broken Symlinks Can Appear as File Entries Even with `FOLLOW_LINKS` Enabled

By the `walkFileTree` contract, if `FOLLOW_LINKS` is enabled yet **the target's attributes cannot be read**, the walker attempts to read `BasicFileAttributes` of **the link itself**. If readable, it **may call `visitFile` with the symlink's attributes**. Therefore, do not assume every broken symlink goes through `visitFileFailed`.

If a visitor needs to count dangling links, design around **entry type, followability, and policy**, rather than merely counting exceptions.

## 18. Program 5: Directory Cycle During Tree Traversal

Save as `DirectoryCycleWalkDemo.java`:

```java
import java.io.IOException;
import java.nio.file.FileSystemLoopException;
import java.nio.file.FileVisitOption;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.EnumSet;

public class DirectoryCycleWalkDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("cycle-walk-");
        Path branch = root.resolve("branch");
        Path backlink = branch.resolve("back");
        try {
            Files.createDirectory(branch);
            try {
                Files.createSymbolicLink(backlink, Path.of(".."));
            } catch (IOException | UnsupportedOperationException | SecurityException unavailable) {
                System.out.println("symlink=SKIPPED");
                return;
            }
            int[] seenLinks = {0};
            Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult visitFile(Path file, BasicFileAttributes attrs) {
                    if (attrs.isSymbolicLink()) seenLinks[0]++;
                    return FileVisitResult.CONTINUE;
                }
            });
            System.out.println("defaultLinkEntries=" + seenLinks[0]);

            int[] loops = {0};
            Files.walkFileTree(root, EnumSet.of(FileVisitOption.FOLLOW_LINKS),
                    Integer.MAX_VALUE, new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult visitFileFailed(Path file, IOException failure)
                        throws IOException {
                    if (failure instanceof FileSystemLoopException) {
                        loops[0]++;
                        return FileVisitResult.CONTINUE;
                    }
                    throw failure;
                }
            });
            System.out.println("loopsDetected=" + loops[0]);
        } finally {
            Files.deleteIfExists(backlink);
            Files.deleteIfExists(branch);
            Files.deleteIfExists(root);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 DirectoryCycleWalkDemo.java
java DirectoryCycleWalkDemo
```

**Expected branch on a provider supporting symlink creation**:

```text
defaultLinkEntries=1
loopsDetected=1
```

**Observed result on the current machine:**

```text
symlink=SKIPPED
```

The difference:
- The first pass has `FOLLOW_LINKS` off → sees `back` as a symbolic link entry without following into the cycle.
- The second pass has `FOLLOW_LINKS` on → link `back -> ..` leads back to `root`, which is an ancestor. The walker detects the cycle and invokes `visitFileFailed`.
- The example **only** skips `FileSystemLoopException`; other I/O errors are rethrown so read failures are not disguised as a "complete scan" report.

### 18.1. Why Not Ignore Every `IOException`?

If permission is denied, a disk disconnects, or a directory stream fails, ignoring all errors can trick a program into thinking it scanned the entire tree. A security/backup system should report a partial scan or fail fast per contract.

### 18.2. Should `FOLLOW_LINKS` Be Enabled by Default for Cleanup Tools?

Usually no. If a user creates a symlink in the cleaned tree whose target lies outside the tree, following links can send traversal where it was never meant to operate. For a resource-deletion tool, access permissions and containment must be analyzed even more carefully than cycle detection.

## 19. Graph Simulation Algorithm to Understand the Nature of Cycles

One way to study reference cycles without symlink creation privileges is representing an alias chain via `Map<String,String>`. Example:

```text
short -> long -> data.txt  (regular file)
dangling -> missing.txt   (file does not exist)
a -> b -> a               (cycle)
self -> self              (cycle)
```

Typical algorithm:

1. Start at the requested name.
2. Record the current name in `visited`.
3. If the name is already in `visited` → cycle in the **simulated graph**.
4. If there is no alias edge and the name is a known regular file → resolved successfully.
5. If there is no alias edge and the name does not exist → missing.
6. If the number of follow steps exceeds a safety limit → stop for hop limit.

**This is a conceptual learning model, not a production filesystem resolver**. Real filesystems have `Path` components, relative targets, directory symlinks, provider-specific normalization, permissions, mount points, and concurrent data changes.

## 20. Program 6: Simulating Cycle/Missing/Hop Limit Without Symbolic Links

Save as `LinkGraphSimulationDemo.java`:

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public class LinkGraphSimulationDemo {
    static String follow(String start, Map<String, String> aliases,
                         Set<String> files, int hopLimit) {
        Set<String> visited = new HashSet<>();
        String name = start;
        int linksFollowed = 0;
        while (true) {
            if (!visited.add(name)) return "CYCLE";
            String next = aliases.get(name);
            if (next == null) {
                return files.contains(name) ? "RESOLVED:" + name : "MISSING:" + name;
            }
            if (linksFollowed >= hopLimit) return "HOP_LIMIT";
            name = next;
            linksFollowed++;
        }
    }

    public static void main(String[] args) {
        Map<String, String> links = new HashMap<>();
        links.put("short", "long");
        links.put("long", "data.txt");
        links.put("dangling", "missing.txt");
        links.put("a", "b");
        links.put("b", "a");
        links.put("self", "self");
        Set<String> files = Set.of("data.txt");

        System.out.println("chain=" + follow("short", links, files, 8));
        System.out.println("dangling=" + follow("dangling", links, files, 8));
        System.out.println("cycle=" + follow("a", links, files, 8));
        System.out.println("self=" + follow("self", links, files, 8));
        System.out.println("limit=" + follow("short", links, files, 1));
        System.out.println("missingEntry=" + follow("unknown", links, files, 8));
    }
}
```

```bash
javac -encoding UTF-8 --release 17 LinkGraphSimulationDemo.java
java LinkGraphSimulationDemo
```

Stdout **independently compiled and tested, requiring no symbolic link permissions**:

```text
chain=RESOLVED:data.txt
dangling=MISSING:missing.txt
cycle=CYCLE
self=CYCLE
limit=HOP_LIMIT
missingEntry=MISSING:unknown
```

### 20.1. Explanation

- `short -> long -> data.txt` hits a name in the existing-files set, returning `RESOLVED:data.txt`.
- `dangling -> missing.txt` ends at a non-link name absent from simulated files, returning `MISSING:missing.txt`.
- `a -> b -> a` encounters `a` a second time, forming a cycle.
- `self -> self` hits `self` again on the very next step.
- `hopLimit=1` permits following only one link, whereas the `short -> long -> data` chain needs two steps, returning `HOP_LIMIT`.
- `unknown` has no alias edge and is not in `files`, yielding `MISSING:unknown`.

### 20.2. Distinguishing `CYCLE` from `HOP_LIMIT`

Exceeding the follow-links limit does not automatically prove a cycle. There can be a **long non-cyclic chain**, or a provider may impose a link limit lower than the chain length. Thus `HOP_LIMIT` is a distinct state from `CYCLE`.

Conversely, a cycle can be detected early via a `visited` set in simple graphs with stable nodes/names. Enforcing a hop limit remains a **resource-protection safeguard**, not proof of cycle absence in a real filesystem.

### 20.3. Should This Algorithm Be Applied Directly to Real Paths?

Not directly. If an application must resolve real symlink chains, it must also handle:
- Relative targets from each link's parent.
- Links sitting at a **directory component**, not only the final filename.
- Different names pointing to the same directory/file.
- `..` following a symbolic component having different semantics from lexical `normalize`.
- Races between `isSymbolicLink` and `readSymbolicLink`.
- Permissions, file stores, providers, and capability support.
- Long or continuously changing chains.

Use built-in APIs like `Path.toRealPath()`, `Files.readAttributes`, and `Files.walkFileTree` when suitable; if resolution under special security policies is required, design and test on the target provider, never advertising a `Map`-based resolver as a secure filesystem resolver.

## 21. Why Is a Reference Cycle Not Necessarily a "Non-Existent" Entry?

In the cycle `a -> b -> a`, **both directory entries `a` and `b` can exist**. What fails is **the follow process to find a final file**.

Therefore:
- `Files.exists(a, NOFOLLOW_LINKS)` can be `true`.
- `Files.isSymbolicLink(a)` can be `true`.
- `Files.readSymbolicLink(a)` can return `b`.
- `Files.exists(a)` can return `false` if the provider cannot resolve it, yet that is not a cycle-specific diagnosis.
- `a.toRealPath()` can throw `IOException`, with the specific type depending on the provider.

Do not write logic like "if `!Files.exists(a)` then delete `a`" without distinguishing the entry, target, and link-modification permissions.

## 22. What Happens When a Link Is Fixed or the Target Is Created Later?

A symlink does not remember "having once been broken." When the target appears at the right path, the link can begin working. When the target disappears, the link can break again. When the entry is replaced, its raw target can change.

```text
T0: shortcut -> future.txt; future.txt absent   → cannot follow
T1: create future.txt                           → can follow
T2: delete future.txt                           → cannot follow again
T3: create future.txt with different data       → follows to new object
```

**Identity lesson:** a symlink tracks a **path**, rather than holding an immutable identity bond to the object pointed to at T1. Thus a "latest/current" link can switch target files when the name is updated, and the application must enforce version/authorization checks.

### 22.1. Why Not Fix Changing Targets with Check-and-Use?

A program using:

```java
if (Files.exists(link)) {
    String data = Files.readString(link);
}
```

is a snippet that **does not guarantee** the read succeeds. The target can be deleted or the link swapped between check and read. Handle `IOException` at `readString` and maintain appropriate filesystem permissions. For sensitive data, a file-opening design based on directory handles or similar mechanisms may be needed to reduce TOCTOU.

### 22.2. A Link Target Can Appear with a Different Type

A path that was previously a regular file can be deleted and replaced with a **directory** or another entry type. A symlink can still follow to that path, yet `Files.readString` on a directory will fail. **"Target exists" does not mean "target is a regular file suitable for the operation."**

When resource type matters, read attributes and check `isRegularFile`/`isDirectory` per policy; handle races occurring after the check.

## 23. Program 7: A Hard Link Remains After Deleting the First Name

Save as `HardLinkNotDanglingDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class HardLinkNotDanglingDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("hard-no-dangling-");
        Path original = dir.resolve("original.txt");
        Path hard = dir.resolve("alias.txt");
        try {
            Files.writeString(original, "STILL HERE", StandardCharsets.UTF_8);
            try {
                Files.createLink(hard, original);
            } catch (IOException | UnsupportedOperationException | SecurityException unavailable) {
                System.out.println("hardLink=SKIPPED");
                return;
            }
            System.out.println("sameBefore=" + Files.isSameFile(original, hard));
            Files.delete(original);
            System.out.println("originalGone=" + Files.notExists(original));
            System.out.println("hardStillExists=" + Files.exists(hard));
            System.out.println("hardContent=" + Files.readString(hard));
        } finally {
            Files.deleteIfExists(hard);
            Files.deleteIfExists(original);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 HardLinkNotDanglingDemo.java
java HardLinkNotDanglingDemo
```

Stdout **verified on a machine supporting hard links**:

```text
sameBefore=true
originalGone=true
hardStillExists=true
hardContent=STILL HERE
```

If the provider/permissions disallow creating hard links, the demo prints:

```text
hardLink=SKIPPED
```

The result emphasizes a foundational point: **deleting a hard-link name** does not create a dangling link in the symbolic-link sense. It only deletes one directory entry, while the remaining hard-link name still references the file object. Once the very last name is deleted, resource reclamation depends on the OS and open file handles.

### 23.1. Should Hard Links Replace Symbolic Links to Avoid Dangling?

Not automatically. The two types have different business properties:
- Hard links require an existing file, usually the same filesystem, and are not portable for directories.
- Symbolic links can point across file stores and carry targets that do not yet exist.
- Hard links bind to the **object**, whereas symbolic links bind to the **target path**.
- Hard links are unsuitable if you want a "latest" alias tracking a target name that gets replaced with a new file.

If an application needs to track versions by name, symlinks may fit better, provided broken states and access permissions are managed. If identical file identity is required, hard links may fit when supported by the provider.

## 24. Permission and File-System Provider Limitations

### 24.1. Why Can Valid Java Code Still Fail to Create Symlinks?

`Files.createSymbolicLink` is a standard API, yet the operation requires **OS/provider permission**. On some Windows setups, creating symbolic links may require specific privileges, system policies, or environment configuration. Other providers may not support symlinks at all.

Therefore:
- `UnsupportedOperationException` indicates the optional operation is not supported by the provider.
- `IOException` can describe link-creation failure, permission issues, existing names, or other conditions.
- `SecurityException` can reflect a security policy.
- A **demo test** can report `SKIPPED` when unable to create links.
- A **production service** must not swallow every `IOException` and silently treat the operation as successful.

### 24.2. Where Must Testing Be Done?

If a real application must manage symbolic links, test on:
- OS/versions supported by the product.
- The actual file stores/providers to be used, including network mounts if any.
- Permissions of **the service runtime account**, not just a developer's admin account.
- Scenarios with missing targets, long chains, directory loops, and denied permissions.
- Relative path rules after move/rename.
- Cleanup/recovery when an operation only partially completes.

A program printing `symlink=SKIPPED` still **compiles and exits cleanly**, yet it does not prove symlink-supported branches work in that environment.

### 24.3. Do Not Weaken Machine Security Just to Test

Disabling protections or granting unnecessary privileges on a real workstation is discouraged. Use a CI runner, container, or test VM with appropriate capabilities, or have administrators grant permissions per organizational policy when required.

## 25. Distinguishing Link Cycles from Directory Loops in `walkFileTree`

You can have an `a -> b -> a` chain involving no traversed directory ancestor, and you can have a `branch/back -> ..` link pointing back to the root being walked. Both cause following to fail, yet **how APIs report errors can differ**.

| Situation | Appropriate inspection API | Expected outcome |
| --- | --- | --- |
| `a -> b -> a` at final filename | `readSymbolicLink` to inspect raw links; `toRealPath` to test final target | Unresolvable; provider-dependent `IOException` |
| Directory `back -> ancestor` with walker `FOLLOW_LINKS` on | `Files.walkFileTree` + `visitFileFailed` | `FileSystemLoopException` per traversal contract |
| Link's target deleted | `readAttributes(..., NOFOLLOW_LINKS)`, `toRealPath` | Entry remains; target missing or I/O error |
| Link pointing outside allowed root | `toRealPath`/authorization per policy | May resolve successfully yet be denied by permissions |
| Excessively long link chain | Provider/JDK path resolution | Possible `IOException` or internal limit; not necessarily a cycle |

**Do not use exception names as the sole evidence to distinguish all scenarios.** The permission model, operation type, raw link entries, and filesystem state together determine the real meaning.

## 26. Security: Broken Links, Cycles, and Traversal Do Not Replace Access Control

### 26.1. A Symlink Can Point Outside the Allowed Root

Suppose an application is only allowed to read under `/srv/app/uploads`, yet a user can create `uploads/shortcut -> /srv/private`. Lexical path `uploads/shortcut/file.txt` lies under root, yet the real target may be outside.

```java
Path realBase = allowedRoot.toRealPath();
Path realTarget = candidate.toRealPath();
if (!realTarget.startsWith(realBase)) {
    throw new SecurityException("outside allowed directory");
}
```

This is a snippet inside a method with `allowedRoot`/`candidate` variables and `IOException` handling. It **checks real containment at call time**, not a complete security measure if an attacker has permission to alter the filesystem between check and use.

### 26.2. TOCTOU: A Link Can Be Swapped Between Inspection and File Open

Example:

```text
T1: check shortcut -> safe.txt
T2: authorized actor modifies shortcut to point to secret.txt
T3: application opens shortcut
```

Even `toRealPath` beforehand does not guarantee a subsequent open **will not reach a different object**. Required measures:
- Trusted ownership/permissions on parent directories and root.
- Do not let untrusted actors modify symlink entries during sensitive operations.
- Consider directory-handle-relative APIs like `SecureDirectoryStream` when supported by the provider.
- Limit privileges of the application process.
- Enforce user/document-level authorization separately; path containment does not replace role/ACL checks.

### 26.3. Protecting Cleanup and Backup Tools

When walking a tree to delete files or perform backups, enabling `FOLLOW_LINKS` can cause the walker to touch directories outside root or hit cycles. For cleanup, usually **do not follow symbolic links**, handle link entries directly when needed, and verify the authorized scope.

**Note:** in `Files.walkFileTree`, not following links is the default, yet it does not create a snapshot or prevent all races. If the source tree can be modified concurrently, individual read/copy/delete operations still require policies and exception handling.

## 27. Designing a Link-Diagnosis API with a Clear Contract

Instead of an ambiguous `boolean isBroken(Path p)` function, use a result expressing the state:

```java
enum LinkStatus {
    NOT_FOUND,
    NOT_SYMLINK,
    RESOLVED,
    TARGET_MISSING,
    LOOP_OR_HOP_ERROR,
    ACCESS_DENIED,
    UNKNOWN_IO
}
```

This is an **enum snippet**, not a standalone runnable application. State meanings must be thoroughly documented:

- `NOT_FOUND`: entry verified non-existent at the time of read.
- `NOT_SYMLINK`: entry exists but is not a symlink.
- `RESOLVED`: symlink followed successfully at check time.
- `TARGET_MISSING`: link metadata exists, yet the target at the path was not found.
- `LOOP_OR_HOP_ERROR`: link resolution failed due to a cycle/limit, with appropriate evidence.
- `ACCESS_DENIED`: permissions forbid verification or reading.
- `UNKNOWN_IO`: remaining unclassifiable errors.

### 27.1. Distinguish Display APIs from Authorization APIs

An admin UI can accept `UNKNOWN_IO` and display "could not verify." However, code that actually **reads/writes/deletes files** must perform controlled operations and handle `IOException` on the operation itself.

Do not cache a `RESOLVED` result as a "certificate" that all later operations blindly trust. Links can change over time.

### 27.2. Do Not Let Debug Endpoints Leak Raw Paths

`readSymbolicLink` can return paths pointing to internal structures. When logging errors:
- Keep sufficient diagnostic detail in controlled logs.
- Do not send full server paths, private user info, or raw stack traces to clients.
- Use sanitized IDs/relative names in public responses when needed.

## 28. Common Mistakes and Fixes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| `!Files.exists(link)` → conclude entry is gone | Dangling link may still have an entry | `NOFOLLOW_LINKS` and attributes |
| Thinking `exists` and `notExists` are always opposites | Both can be `false` when unknown | Design an `UNKNOWN` state |
| Thinking `readSymbolicLink` must be able to follow the target | Method only reads the raw target | Use `toRealPath` when final target is needed |
| Treating `isSymbolicLink==false` as a regular file | Many entry types/errors exist | `BasicFileAttributes` |
| Thinking `normalize` detects broken links or loops | It only processes lexical paths | Metadata I/O and resolution |
| Confusing relative target base as CWD | Relative is based on the link's directory | `link.getParent().resolve(rawTarget)` |
| Moving only the link and trusting raw relative target stays right | Parent changed | Recompute target after move |
| Thinking a link breaks permanently once broken | Target can reappear later | Check current state |
| Thinking hard links become dangling when the first name is deleted | Hard links are independent names to the file | Distinguish hard vs symlink |
| Thinking every loop throws `FileSystemLoopException` from every API | APIs/providers may differ | Specify the `walkFileTree` `FOLLOW_LINKS` case |
| Enabling `FOLLOW_LINKS` without considering ancestors | Loops and escaping root | Symlink policy, exception handling |
| Counting only `visitFileFailed` to find all broken symlinks | Walker may fall back to link attrs | Check entries/attrs separately |
| Swallowing all `IOException`s and calling it "link missing" | Could be permission or other I/O error | Classify causes |
| Resolving links via `Map` and using it as a sandbox | Ignores directory links/races | Context-appropriate filesystem APIs |
| Not bounding manual link-chain checks | Can waste resources | Hop limit + cycle detection in graphs |
| Seeing `HOP_LIMIT` and definitely reporting `CYCLE` | Chain may be long without a cycle | Two distinct states |
| Using `toRealPath(NOFOLLOW_LINKS)` to get the final target | Does not follow symbolic links | `toRealPath()` when following is desired |
| Trusting `Path.equals` for same file identity | Only compares `Path` representation | `Files.isSameFile` when needed |
| Reading/opening after `exists` without catching `IOException` | TOCTOU | Handle errors on the actual operation |
| Deleting "broken" links without verifying ownership | May delete another user's entry by mistake | Scope/authorization and race policy |
| Using `Path.of` in code targeting Java 7 | This API is from Java 11 | Java 7 uses `Paths.get` |
| Recording `SKIPPED` test as `PASS` for symlink branch | Real branch never executed | CI with capability, report accurately |
| Using symlinks as independent backups | Merely a path alias | Separate copy/snapshot/versioning |

## 29. Recommended Test Matrix

A symbolic-link diagnostic test suite should cover both **successful** and **indeterminate** outcomes:

1. Normal regular file: not a symlink.
2. Absent entry: `NoSuchFileException` from attribute read.
3. Valid symlink to a regular file in the same directory.
4. Symlink pointing to an uncreated target.
5. Target appearing after link creation: link starts working.
6. Target deleted: link becomes dangling.
7. Target renamed: link may become dangling.
8. Relative raw target with `..`: resolved from the link's parent.
9. Moving only the link to a different parent: raw target meaning changes.
10. Link A → B → C → regular file: long yet valid chain.
11. Link A → B → A: two-entry cycle.
12. Link self → self: single-entry cycle.
13. Directory symlink pointing to an ancestor when walker enables `FOLLOW_LINKS`: loop detected.
14. Traversing the same tree without following: sees link entry without looping.
15. Permission denied on target or ancestor: not misreported as target missing.
16. `Files.exists` and `Files.notExists` in an indeterminate state: handled as `UNKNOWN`.
17. Very long non-cyclic link chain: distinguishes `HOP_LIMIT` from `CYCLE`.
18. User permitted to swap link/target during checks: race testing in controlled environment.
19. Provider not supporting symlink creation: records `SKIPPED/UNSUPPORTED`, does not mark behavior `PASS`.
20. Hard link remaining after deleting one name: not a dangling symbolic link.
21. Cleanup: deletes only self-created test resources, never targets outside scope.
22. Access permissions/tenant: a link resolving successfully must still be denied if authorization fails.
23. Following links while directory entries change continuously: `IOException` handled.
24. Network filesystems or other providers: distinguish optional operations and errors.

### 29.1. Tests Must Separate Three Outcome Layers

- **Compile PASS:** Java source has valid syntax and APIs.
- **Run PASS:** program launches and exits cleanly.
- **Symlink behavior PASS:** real branch created a symlink and verified results.

A program outputting `symlink=SKIPPED` may achieve the first two layers yet **has not achieved the third layer**. Test reports must state that explicitly.

### 29.2. What Is the Value of Simulated Graph Tests?

`LinkGraphSimulationDemo` requires no symlink creation privileges, so it runs on any ordinary JDK 17 machine. It verifies cycle detection, missing handling, and hop-limit logic at the **data-model level**. However, it does not replace real-filesystem integration tests when production features depend on real symbolic links.

## 30. Practice Exercises and Guiding Solutions

**Q1.** When is a symbolic link called dangling?  
**Answer:** When the link entry remains, yet the target path cannot resolve to a target object under those circumstances; typically because the target was deleted, not yet created, or relocated. Must be distinguished from missing permissions or undetermined I/O errors.

**Q2.** Does `Files.readSymbolicLink(link)` require the target to currently exist?  
**Answer:** No. It reads the raw target path of the link itself.

**Q3.** Why is `Files.exists(link)==false` insufficient to confirm the link entry is absent?  
**Answer:** It follows the link by default; the target may be missing, permissions blocked, or status undetermined.

**Q4.** How do you check whether an entry exists without following links?  
**Answer:** `Files.exists(link, LinkOption.NOFOLLOW_LINKS)` or, better when error diagnosis is needed, `Files.readAttributes(link, BasicFileAttributes.class, NOFOLLOW_LINKS)`.

**Q5.** Are `Files.exists` and `Files.notExists` always opposite states?  
**Answer:** No. Both can be `false` when status cannot be determined.

**Q6.** Can a symlink be created pointing to a file that does not exist yet?  
**Answer:** Yes, if the provider and permissions allow it. The link can start working once the target appears.

**Q7.** After creating the target and then deleting it again, does the raw target path inside the symlink change automatically?  
**Answer:** No. The symlink can transition from valid to dangling and back to valid depending on filesystem state.

**Q8.** Does the cycle `a -> b -> a` make entries `a` and `b` disappear?  
**Answer:** No. The entries can still exist; it is following to a final file that fails.

**Q9.** Does `Path.normalize()` detect cycles?  
**Answer:** No. It does not access the filesystem and does not follow symlinks.

**Q10.** When is `FileSystemLoopException` explicitly documented?  
**Answer:** When `Files.walkFileTree` has `FOLLOW_LINKS` enabled and following a link leads to a directory ancestor on the current traversal branch.

**Q11.** In a walker with `FOLLOW_LINKS` enabled, do all broken links enter `visitFileFailed`?  
**Answer:** No. When target attributes cannot be read, the walker tries the link's attributes; if readable, it may call `visitFile` with the link's attributes.

**Q12.** Why have a hop limit if a `visited` `Set` is already used in graph simulation?  
**Answer:** A chain may be very long without repeating; a hop limit caps resources. Exceeding the limit does not by itself prove a cycle.

**Q13.** Where is a relative target computed from?  
**Answer:** From the directory containing the symlink, not the application's working directory at read time.

**Q14.** If only the symlink is moved to a new directory, can a relative target change meaning?  
**Answer:** Yes, because the parent serving as the base for the raw relative target has changed.

**Q15.** Does a hard link to a regular file become dangling when another hard-link name is deleted?  
**Answer:** Not in the symlink sense. The remaining hard-link name still references the same file object.

**Q16.** Does `toRealPath(NOFOLLOW_LINKS)` return the final target's path?  
**Answer:** No, since it is instructed not to follow symlinks; choose semantics fitting your goal.

**Q17.** If `toRealPath()` throws `IOException`, can you always report "target missing"?  
**Answer:** No. It could be a loop, permission, or provider error; classify by cause when possible.

**Q18.** Does checking the link and then opening the file completely prevent TOCTOU?  
**Answer:** No. Directory entries/targets can be swapped between the two moments.

**Q19.** Does a link resolving successfully mean the caller has permission to read the business data?  
**Answer:** No. Authorization by user, tenant, document, and filesystem permissions is still required.

**Q20.** Does a program printing `symlink=SKIPPED` prove the real link branch works?  
**Answer:** No. It only proves the program handles environments lacking permissions/capabilities; additional testing is needed.

### Exercise A — Reading the Raw Target

In an environment with symlink creation permissions, run `DanglingLinkDemo` and observe `storedTarget` before and after creating and deleting the target. Explain why the raw target stays unchanged even though `Files.exists(link)` changes.

### Exercise B — Two-Link Cycle

Run `TwoLinkCycleDemo` on a supporting filesystem. Add a link `c -> a` and try reading raw targets. Distinguish **metadata-only reads** from **following links**.

### Exercise C — Directory Loop and Visitor

Run `DirectoryCycleWalkDemo` on a supporting provider. Change the handler to rethrow `FileSystemLoopException`, comparing fail-fast traversal with a continue-and-report-partial-scan policy.

### Exercise D — Graph Without Symlink Privileges

Run `LinkGraphSimulationDemo`, add `x -> y -> z -> data.txt`, and check step counts. Add a long acyclic chain, test `hopLimit=2`, and explain the difference between `HOP_LIMIT` and `CYCLE`.

### Exercise E — Diagnosing Missing Entries

Run `LinkStateInspectorDemo`; print states before creating `ordinary.txt`, after creation, and after deletion. Operate only inside the program-owned temporary directory.

### Exercise F — Relative Targets

Run `LinkPathSemanticsDemo`. Change the raw target to `../../shared/report.txt` and compute results when the link resides in two different directories. Do not concatenate strings with `/` to build native `Path`s.

### Exercise G — Hard vs Symlink

Run `HardLinkNotDanglingDemo` and compare it with `DanglingLinkDemo`. Write a brief note on the difference between deleting one directory entry and breaking a target path.

### Exercise H — `UNKNOWN` State

Design an `enum` containing `ENTRY_MISSING`, `TARGET_MISSING`, `RESOLVED`, `UNKNOWN_IO`, and `LOOP`. Ensure permission/I/O errors are never conflated into `TARGET_MISSING`.

### Exercise I — Not Following Links on Cleanup

Build a temporary tree with a symlink pointing out to a separate temporary directory; write a visitor that lists entries **without** following links. Verify no files outside the tree are opened or touched. Do not use this example directly to delete user data.

### Exercise J — TOCTOU and Security

Tabulate two attacker models: (1) the caller only submits filenames and cannot modify the filesystem; (2) the caller can modify symlinks in the upload area. Explain why checking `toRealPath` before opening a file carries **different risks** in the two models and may require handle-relative operations.

## 31. Pre-Deployment Checklist for a Link Inspector

1. Who controls the root and `Path`?
2. Do you need to inspect the **link entry** or the **final target**?
3. Did you use `NOFOLLOW_LINKS` when reading link metadata if needed?
4. Did you handle the state where both `exists==false` and `notExists==false` simultaneously?
5. Do you distinguish entry missing from target missing?
6. Do you store raw targets returned by `readSymbolicLink`, and control path disclosure?
7. Are relative targets resolved from the link's parent?
8. Do you test `toRealPath()` when a real target is needed and handle specific `IOException`s?
9. Do you handle permissions and unreadable ancestors?
10. Do you verify the final target's file type before operating?
11. Is `FOLLOW_LINKS` enabled during tree traversal? Is there an explicit policy?
12. Is there a `FileSystemLoopException` handler in `visitFileFailed`?
13. Do you handle broken links passing through `visitFile` when the walker falls back to link attrs?
14. If traversing a graph manually, are `visited` and hop limit kept separate?
15. Are `normalize()`/`toAbsolutePath()` treated strictly as lexical operations?
16. Is there a permission/TOCTOU model for untrusted parts of the filesystem?
17. Do you ever delete/overwrite a link without verifying ownership/authorization?
18. Are hard links and symbolic links distinguished in business logic?
19. Are all test fixtures created inside private temporary directories?
20. Is `SKIPPED` reported instead of assuming the symlink branch ran when the OS lacks support?
21. Are there integration tests on target OSes/providers?
22. Is full path disclosure restricted in logs/responses?
23. Are modern NIO.2 link APIs preserved rather than legacy checks?
24. Are real files opened only after applying permission checks and handling exceptions on I/O?

## 32. Official Documentation

- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `createSymbolicLink`, `readSymbolicLink`, `isSymbolicLink`, `exists`, `notExists`, `readAttributes`, `walkFileTree`, `delete`, and `createLink`.
- [Java SE 17 — Path](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): `getParent`, `resolve`, `relativize`, `normalize`, `toRealPath`, and link-following semantics.
- [Java SE 17 — LinkOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/LinkOption.html): `NOFOLLOW_LINKS` on supporting APIs.
- [Java SE 17 — FileSystemLoopException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystemLoopException.html): checked exception when a filesystem cycle is detected.
- [Java SE 17 — FileSystemException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystemException.html): `file`/`otherFile`/`reason` info for diagnostics.
- [Java SE 17 — FileVisitor](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileVisitor.html): callbacks and handling traversal errors.
- [Java SE 17 — BasicFileAttributes](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html): `isSymbolicLink`, `isDirectory`, `isRegularFile`.
- [Java SE 17 — FileVisitOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileVisitOption.html): `FOLLOW_LINKS`.
- [Dev.java — Walking the File Tree](https://dev.java/learn/api/io/java-io/file-system/walking-tree/): modern documentation on traversal, directory cycles, and `visitFileFailed`.

**Conclusion:** A dangling symbolic link is **a link entry that remains while its target cannot be resolved**, and a circular reference is **a chain of links leading back to a previously encountered object or directory ancestor traversal path**. Use `NOFOLLOW_LINKS` to inspect the entry, `readSymbolicLink` to read the raw target, `toRealPath` to attempt resolving the final target, and `Files.walkFileTree` with `FOLLOW_LINKS`/`FileSystemLoopException` when purposefully walking a tree. `Files.exists` is neither a security guarantee nor absolute proof of missing status; always distinguish permission errors, I/O errors, races, and security models. NIO.2 APIs from Java 7 remain appropriate in modern Java.