# Java 7 — File Links: `NOFOLLOW_LINKS` in Existence Checks and Metadata Operations

## Lesson Objectives

In Java NIO.2, many `Path` operations **follow symbolic links (symlinks)** by default to act on the **target object**. This is usually right when you want to read the data a linked path points to, but it can be **wrong** when you want to inventory, inspect, or modify the attributes of the **link entry itself**. Java provides `LinkOption.NOFOLLOW_LINKS` to instruct methods supporting that option **not to automatically follow symbolic links at the target entry being processed**.

`LinkOption` and `NOFOLLOW_LINKS` have existed since **Java 7**; they remain current APIs on JDK 17+ and are used alongside `java.nio.file.Files`, `BasicFileAttributes`, and `FileAttributeView`.

After this lesson, you will be able to:

1. Distinguish *link path*, *link target*, and *link metadata* from *target metadata*.
2. Explain default **follow** behavior and the exact meaning of `LinkOption.NOFOLLOW_LINKS`.
3. Use `Files.exists`, `Files.notExists`, `Files.isRegularFile`, and `Files.isDirectory` properly for links, dangling links, and non-existent paths.
4. Understand why `exists(path) == false` **does not necessarily** mean the symlink entry itself does not exist.
5. Read the link's own metadata via `Files.readAttributes` (typed or named), `Files.getAttribute`, and `Files.getFileAttributeView` with `NOFOLLOW_LINKS`.
6. Know when metadata can be modified with `Files.setAttribute(..., NOFOLLOW_LINKS)` or a `NOFOLLOW_LINKS` view, and why setting timestamps **on the link** may not be supported.
7. Distinguish APIs **that accept a `LinkOption` parameter** from APIs **without such an overload**, avoiding invalid calls like `Files.size(path, NOFOLLOW_LINKS)`.
8. Understand why `NOFOLLOW_LINKS` does not mean "prevents all path traversal," "never follows any symlink anywhere in the path," or "locks the object to prevent races."
9. Handle symbolic links with relative targets, dangling links, permissions, I/O errors, and differing filesystem providers.
10. Self-verify with Java programs running on JDK 17+ and conditional tests for environments permitting symlink creation.

**Parent context:** File Links (`A175`); the focus of this lesson is **`NOFOLLOW_LINKS` when checking existence, classifying entries, and reading/writing metadata**, not a course on all NIO.2 I/O operations. The material selects currently valid APIs; where post-Java 7 utilities are used, the lesson explicitly notes the version.

## 1. Symbolic Links and Metadata: Two Potentially Different Objects

Imagine a directory like this:

```text
workspace/
  report.txt           # regular file, actual content
  latest.txt -> report.txt   # symbolic link
```

`latest.txt` is the **link entry**. `report.txt` is the **target**.

If code calls:

```java
BasicFileAttributes attrs = Files.readAttributes(
        latest, BasicFileAttributes.class);
```

then by default, when `latest` is a symlink pointing to a valid target, Java reads the **attributes of the target** `report.txt`.

If code calls:

```java
BasicFileAttributes attrs = Files.readAttributes(
        latest,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS);
```

then the goal is to read the **attributes of the symlink entry itself** (`latest.txt`), without chasing that link's target to fetch the target's type, size, or timestamps.

The two snippets above are **illustrative fragments**; `latest` must be defined as a `Path`, `Files`, `BasicFileAttributes`, and `LinkOption` must be imported, and `IOException` must be handled.

### 1.1. Default Follow Does Not Mean "Always Reads a Link"

**Follow** means that if the path ends at a symbolic link, the provider follows it according to the API's default behavior and operates on the linked item. For reading file types:

- Link to a **regular file** → when followed, `attrs.isRegularFile() == true` may be observed.
- Link to a **directory** → when followed, `attrs.isDirectory() == true` may be observed.
- Link to a **non-existent target** → target-following reads may throw `NoSuchFileException`/`IOException`.
- Link to a target with **access denied** → may throw an I/O/permission error.
- Provider does not support symbolic links → the `NOFOLLOW` option may make no difference.

### 1.2. `NOFOLLOW_LINKS` Does Not Mean "Reject Every Symlink"

This option specifies how to **handle the target when a path refers to a symbolic link**. To detect whether the final entry is a link, you must **inspect metadata**, such as `Files.isSymbolicLink(path)` or `Files.readAttributes(path, BasicFileAttributes.class, NOFOLLOW_LINKS).isSymbolicLink()`.

Reading a link's own attributes **does not delete, break, or disable the link**. Its purpose is to provide an explicit choice between **link metadata** and **target metadata**.

### 1.3. What Is a Dangling Link?

A **dangling/broken symbolic link** is a symlink entry that still exists, while the target it points to has been deleted, moved, or cannot currently be resolved.

```text
workspace/
  alias.txt -> missing.txt
  # missing.txt does not currently exist
```

This case is especially important for `exists` and `notExists`:

- `Files.exists(alias)` follows the target and can return **`false`** because the target is missing.
- `Files.exists(alias, NOFOLLOW_LINKS)` can return **`true`** because the link entry itself still exists.
- `Files.readAttributes(alias, BasicFileAttributes.class)` can report an error for the missing target.
- `Files.readAttributes(alias, BasicFileAttributes.class, NOFOLLOW_LINKS)` can read attributes of the link entry itself.

Exact results depend on access permissions and the provider; the table in the next section assumes **a filesystem supporting symlinks, no races, and sufficient inspection permissions**.

## 2. Semantics Table: Default vs `NOFOLLOW_LINKS`

| Input path | Default follow, `Files.exists` | `Files.exists(..., NOFOLLOW_LINKS)` | Metadata classification with NOFOLLOW |
| --- | --- | --- | --- |
| Existing regular file | `true` | `true` | `isRegularFile=true` |
| Existing directory | `true` | `true` | `isDirectory=true` |
| Link to valid regular file | `true` | `true` | `isSymbolicLink=true`; entry is not treated as a regular file |
| Link to valid directory | `true` | `true` | `isSymbolicLink=true`; entry is not treated as a directory |
| Dangling link | Usually `false` when missing target is confirmed | Usually `true` when link entry existence is confirmed | `isSymbolicLink=true` |
| Path with no entry at all | Usually `false` | Usually `false` | `readAttributes` may throw `NoSuchFileException` |
| Undetermined due to permissions/errors | `false` can occur | `false` can occur | Cannot conclude solely from booleans |

**Key takeaway:** `Files.exists(path)` returns `false` in **two** situations: the item does not exist **or its existence cannot be determined**. Nor is `Files.notExists(path)` the mathematical negation of `exists` in every state.

### 2.1. Do Not Collapse Three States into Two

When classification is needed:

```java
boolean exists = Files.exists(path, LinkOption.NOFOLLOW_LINKS);
boolean missing = Files.notExists(path, LinkOption.NOFOLLOW_LINKS);

if (exists) {
    // Confirmed entry exists at the time of check.
} else if (missing) {
    // Confirmed entry does not exist at the time of check.
} else {
    // Status could not be verified.
}
```

This is an **illustrative snippet** requiring imports for `Files`, `LinkOption`, and a `path` definition. Both `exists` and `notExists` can be `false` when status cannot be determined; do not automatically turn that into "definitely gone."

Any check result can become **stale immediately** if there is concurrent activity on the filesystem. Therefore, do not use `exists` as a lock preventing others from deleting/creating/replacing the entry.

## 3. Which APIs Actually Accept `LinkOption`?

Not every `Files` method has an overload accepting `LinkOption...`. A curated table of key methods for this topic:

| API | Has `LinkOption...`? | Purpose with NOFOLLOW |
| --- | --- | --- |
| `Files.exists(path, options)` | Yes | Checks **the link entry** instead of the target |
| `Files.notExists(path, options)` | Yes | Checks absence of the entry per option |
| `Files.isRegularFile(path, options)` | Yes | Determines if the entry itself is a regular file |
| `Files.isDirectory(path, options)` | Yes | Determines if the entry itself is a directory |
| `Files.readAttributes(path, BasicFileAttributes.class, options)` | Yes | Typed metadata of the link entry |
| `Files.readAttributes(path, "basic:...", options)` | Yes | Named metadata of the link entry |
| `Files.getAttribute(path, "basic:...", options)` | Yes | Reads a single named attribute of the entry |
| `Files.setAttribute(path, "basic:...", value, options)` | Yes | Requests writing an attribute on the link itself if supported |
| `Files.getFileAttributeView(path, View.class, options)` | Yes | Creates a typed view with NOFOLLOW policy |
| `Files.getLastModifiedTime(path, options)` | Yes | Reads the last-modified time of the link entry |
| `Files.getOwner(path, options)` | Yes | Reads the owner via a supporting view/provider |
| `Files.getPosixFilePermissions(path, options)` | Yes | Reads POSIX permissions of the link if supported |
| `Files.isSymbolicLink(path)` | **No option needed** | Checks whether the entry itself is a symlink |
| `Files.readSymbolicLink(path)` | **No `LinkOption`** | Reads the target `Path` *stored in the link* |
| `Files.size(path)` | **No** | Cannot pass `NOFOLLOW_LINKS`; use `readAttributes` for link metadata |
| `Files.setLastModifiedTime(path, time)` | **No** | To set the link's own time, use `setAttribute(..., NOFOLLOW_LINKS)` or a NOFOLLOW view if supported by the provider |
| `Files.isHidden(path)` | **No** | Do not write `isHidden(path, NOFOLLOW_LINKS)` |
| `Files.delete(path)` / `deleteIfExists(path)` | **No** | By contract, deletes the **link entry** if `path` is a symlink |
| `Files.isSameFile(pathA, pathB)` | **No** | Do not assume a NOFOLLOW overload exists |

**Read exact method signatures** instead of adding `LinkOption` to every call out of habit. `LinkOption.NOFOLLOW_LINKS` is an enum constant passable to APIs accepting compatible types; the fact that `LinkOption` implements `OpenOption` and `CopyOption` does not conjure nonexistent overloads.

### 3.1. Why Doesn't `Files.isSymbolicLink` Need a NOFOLLOW Flag?

The very purpose of `isSymbolicLink(path)` is to check whether the **entry at `path`** is a symbolic link. It does not ask "what type is the target." Thus `Files.isSymbolicLink(path, NOFOLLOW_LINKS)` is not part of the API signature.

### 3.2. When You Need Both Type and Other Metadata

`Files.isRegularFile(path, NOFOLLOW_LINKS)` is a quick boolean query, but if you need to distinguish **failure reasons** and retrieve size, timestamps, `isOther`, and symlink status together, use `Files.readAttributes(path, BasicFileAttributes.class, NOFOLLOW_LINKS)` and read multiple fields.

Boolean tests like `isRegularFile`/`isDirectory` return `false` both when the entry is the wrong type **and when the type cannot be determined**; for use cases needing error classification, prefer typed reads with `IOException` handling.

## 4. Program A — `RegularNoFollowDemo.java`

For a normal regular file **that is not a symbolic link**, allowing follow and disallowing follow can return identical results. This is a baseline test before moving to symlinks and dangling links.

Save file:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

public final class RegularNoFollowDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("nofollow-regular-");
        Path file = root.resolve("data.txt");
        try {
            Files.writeString(file, "abc", StandardCharsets.UTF_8);
            BasicFileAttributes followed = Files.readAttributes(
                    file, BasicFileAttributes.class);
            BasicFileAttributes nofollowed = Files.readAttributes(
                    file, BasicFileAttributes.class,
                    LinkOption.NOFOLLOW_LINKS);

            System.out.println("exists=" + Files.exists(file));
            System.out.println("existsNoFollow=" +
                    Files.exists(file, LinkOption.NOFOLLOW_LINKS));
            System.out.println("regular=" + Files.isRegularFile(file));
            System.out.println("regularNoFollow=" +
                    Files.isRegularFile(file, LinkOption.NOFOLLOW_LINKS));
            System.out.println("symbolicLink=" +
                    Files.isSymbolicLink(file));
            System.out.println("typeMatches=" +
                    (followed.isRegularFile() == nofollowed.isRegularFile()));
            System.out.println("sizeMatches=" +
                    (followed.size() == nofollowed.size()));
            System.out.println("directoryNoFollow=" +
                    Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS));
            System.out.println("readFileIs3Bytes=" +
                    (nofollowed.size() == 3L));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

Commands:

```bash
javac --release 17 -encoding UTF-8 RegularNoFollowDemo.java
java RegularNoFollowDemo
```

**Stdout run on JDK/Windows:**

```text
exists=true
existsNoFollow=true
regular=true
regularNoFollow=true
symbolicLink=false
typeMatches=true
sizeMatches=true
directoryNoFollow=true
readFileIs3Bytes=true
```

### 4.1. Explanation

- `Files.writeString` writes `"abc"` in UTF-8, creating a 3-byte regular file. `writeString` was added in **Java 11**; the lesson's focus is `NOFOLLOW`, which has existed since Java 7.
- Because `file` is not a symlink, typed attributes read with and without `NOFOLLOW` are consistent in this test.
- `Files.isSymbolicLink(file)` returns `false` — no option needs to be passed.
- `Files.isDirectory(root, NOFOLLOW_LINKS)` is `true` for the normal temporary directory.
- The absolute path of the temp directory is not printed because temp names can be random and vary across machines.
- `finally` deletes only the created file and directory, avoiding touching project data.

**Note:** `typeMatches` and `sizeMatches` are observed on the same stable regular file in the example; this **does not guarantee all attribute reads are atomic** if another process modifies the file concurrently.

## 5. Program B — `MissingNoFollowDemo.java`

Distinguish a **completely absent entry** from a **dangling link**. First we examine a path guaranteed not to be created in the temp directory.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

public final class MissingNoFollowDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("nofollow-missing-");
        Path missing = root.resolve("absent.txt");
        try {
            System.out.println("exists=" + Files.exists(missing));
            System.out.println("notExists=" + Files.notExists(missing));
            System.out.println("existsNoFollow=" +
                    Files.exists(missing, LinkOption.NOFOLLOW_LINKS));
            System.out.println("notExistsNoFollow=" +
                    Files.notExists(missing, LinkOption.NOFOLLOW_LINKS));
            System.out.println("regularNoFollow=" +
                    Files.isRegularFile(missing, LinkOption.NOFOLLOW_LINKS));

            try {
                Files.readAttributes(missing, BasicFileAttributes.class,
                        LinkOption.NOFOLLOW_LINKS);
                System.out.println("typedMissing=unexpected");
            } catch (NoSuchFileException e) {
                System.out.println("typedMissing=NoSuchFileException");
            }

            try {
                Files.getAttribute(missing, "basic:isSymbolicLink",
                        LinkOption.NOFOLLOW_LINKS);
                System.out.println("namedMissing=unexpected");
            } catch (NoSuchFileException e) {
                System.out.println("namedMissing=NoSuchFileException");
            }
        } finally {
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 MissingNoFollowDemo.java
java MissingNoFollowDemo
```

**Stdout verified on the default Windows filesystem:**

```text
exists=false
notExists=true
existsNoFollow=false
notExistsNoFollow=true
regularNoFollow=false
typedMissing=NoSuchFileException
namedMissing=NoSuchFileException
```

### 5.1. Why Don't We Get `isSymbolicLink=false` from an Attributes Object?

Because `missing` has no entry, `Files.readAttributes(missing, ..., NOFOLLOW_LINKS)` **does not construct an all-false attributes object**. It can throw `NoSuchFileException` — a subtype of `IOException`. By contrast, `Files.isRegularFile(missing, NOFOLLOW_LINKS)` returns a boolean and evaluates to `false` for missing/wrong type/unknown.

That is a useful distinction between a **boolean check** and an **attribute read with explicit errors**.

### 5.2. Exceptions Are Provider-Specific

In the example, the subtype is `NoSuchFileException`. Another provider may use a different `IOException` depending on the case; do not catch only one subtype and claim every metadata operation on every filesystem throws the exact same exception. In application code, catch specific exceptions if helpful while still maintaining a general `IOException` handling policy.

## 6. Symlinks with Relative Targets and `readSymbolicLink`

A symlink can contain a **relative** target path:

```text
root/
  target.txt
  alias.txt -> target.txt
```

When creating the link:

```java
Files.createSymbolicLink(alias, target.getFileName());
```

this snippet requests storing a relative target path `"target.txt"` inside `alias.txt`. When the filesystem resolves the link, a relative target path is normally interpreted relative to the **directory containing the link**.

To find out the target path **stored inside the link**, use:

```java
Path storedTarget = Files.readSymbolicLink(alias);
```

This is an illustrative snippet: `storedTarget` may be a relative `Path`, **does not guarantee the target currently exists**, and does not have to be an absolute path.

**Do not confuse three questions**:

1. "Is the final entry a symlink?" → `Files.isSymbolicLink(alias)` or NOFOLLOW metadata.
2. "What target path is stored in the link?" → `Files.readSymbolicLink(alias)`.
3. "What file/dir is the target currently, and does it exist?" → attribute read **following the link** with I/O error handling.

Each question has a different API and different risks.

### 6.1. Why Can't All Machines Be Expected to Create Symlinks Successfully?

Creating symlinks is a filesystem- and permission-dependent operation. On some Windows configurations, symlink creation privileges may be restricted; a provider lacking symbolic links may also report unsupported. Therefore, examples in this lesson that create links are structured as **conditional tests**.

**Never escalate privileges or delete files outside the temporary directory** just to make a symlink creation example run. If the environment does not support it, you can still test most NOFOLLOW APIs on regular files and verify symlink semantics against the official Java contract.

## 7. Program C — `SymbolicLinkNoFollowDemo.java`

This program compares follow/NOFOLLOW on a symlink pointing to a regular file and then intentionally turns the link into a dangling link. It operates only within a test-created temp directory.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.Map;

public final class SymbolicLinkNoFollowDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("nofollow-link-");
        Path target = root.resolve("target.txt");
        Path link = root.resolve("alias.txt");
        try {
            Files.writeString(target, "DATA", StandardCharsets.UTF_8);

            boolean created;
            try {
                Files.createSymbolicLink(link, target.getFileName());
                created = true;
            } catch (IOException |
                     UnsupportedOperationException |
                     SecurityException ex) {
                created = false;
            }

            System.out.println("linkCreated=" + created);
            if (created) {
                System.out.println("existsDefault=" + Files.exists(link));
                System.out.println("existsNoFollow=" +
                        Files.exists(link, LinkOption.NOFOLLOW_LINKS));
                System.out.println("regularDefault=" +
                        Files.isRegularFile(link));
                System.out.println("regularNoFollow=" +
                        Files.isRegularFile(link, LinkOption.NOFOLLOW_LINKS));
                System.out.println("isSymbolicLink=" +
                        Files.isSymbolicLink(link));

                BasicFileAttributes follow = Files.readAttributes(
                        link, BasicFileAttributes.class);
                BasicFileAttributes self = Files.readAttributes(
                        link, BasicFileAttributes.class,
                        LinkOption.NOFOLLOW_LINKS);

                System.out.println("followRegular=" +
                        follow.isRegularFile());
                System.out.println("selfIsLink=" +
                        self.isSymbolicLink());
                System.out.println("readLinkRawRelative=" +
                        Files.readSymbolicLink(link)
                                .equals(target.getFileName()));
                System.out.println("namedLink=" +
                        Files.getAttribute(link, "basic:isSymbolicLink",
                                LinkOption.NOFOLLOW_LINKS));

                Map<String, Object> named = Files.readAttributes(
                        link,
                        "basic:isSymbolicLink,isRegularFile",
                        LinkOption.NOFOLLOW_LINKS);
                System.out.println("namedSelfIsLink=" +
                        named.get("isSymbolicLink"));

                Files.delete(target);
                System.out.println("danglingFollowExists=" +
                        Files.exists(link));
                System.out.println("danglingFollowNotExists=" +
                        Files.notExists(link));
                System.out.println("danglingSelfExists=" +
                        Files.exists(link, LinkOption.NOFOLLOW_LINKS));
                System.out.println("danglingSelfNotExists=" +
                        Files.notExists(link, LinkOption.NOFOLLOW_LINKS));
                System.out.println("danglingSelfLink=" +
                        Files.readAttributes(
                                link, BasicFileAttributes.class,
                                LinkOption.NOFOLLOW_LINKS).isSymbolicLink());

                try {
                    Files.readAttributes(link, BasicFileAttributes.class);
                    System.out.println("danglingFollowRead=unexpected");
                } catch (NoSuchFileException ex) {
                    System.out.println(
                            "danglingFollowRead=NoSuchFileException");
                }
                System.out.println("linkDeleted=" +
                        Files.deleteIfExists(link));
            }
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(target);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 SymbolicLinkNoFollowDemo.java
java SymbolicLinkNoFollowDemo
```

**Stdout on the test environment's Windows/JDK (unable to create link):**

```text
linkCreated=false
```

**If the environment supports creating and reading symbolic links in the temp directory, expected success branch:**

```text
linkCreated=true
existsDefault=true
existsNoFollow=true
regularDefault=true
regularNoFollow=false
isSymbolicLink=true
followRegular=true
selfIsLink=true
readLinkRawRelative=true
namedLink=true
namedSelfIsLink=true
danglingFollowExists=false
danglingFollowNotExists=true
danglingSelfExists=true
danglingSelfNotExists=false
danglingSelfLink=true
danglingFollowRead=NoSuchFileException
linkDeleted=true
```

The line `danglingFollowRead=NoSuchFileException` describes a common provider when a missing target is confirmed; the specific subtype may differ on other filesystems. **The symlink branch lines are expected results from the API contract, not executed on Windows where symlink creation was disallowed.** Do not represent them as measured stdout from that test run.

### 7.1. Before the Target Is Deleted

`alias.txt` points to `target.txt`:

- `Files.exists(link)` and `Files.exists(link, NOFOLLOW_LINKS)` are both `true` if permissions suffice.
- `Files.isRegularFile(link)` is `true` when following to the regular file.
- `Files.isRegularFile(link, NOFOLLOW_LINKS)` is `false` because the **final entry** itself is a symbolic link, not a regular file.
- `Files.isSymbolicLink(link)` is `true`.
- Typed `readAttributes` gets target metadata by default; with NOFOLLOW it gets symlink metadata.
- Named `"basic:isSymbolicLink"` with NOFOLLOW returns `true`; you can also query `"basic:isRegularFile"` to confirm the link entry itself is not a regular file.
- `readSymbolicLink(link)` gives the stored target path: `target.txt`, not the content `"DATA"`.

### 7.2. After Deleting the Target

`Files.delete(target)` deletes the target regular file, yet the link remains a separate directory entry. At this point:

- Default `exists(link)` cannot find the target: may be `false`.
- `exists(link, NOFOLLOW_LINKS)` inspects the link entry itself: may be `true`.
- `notExists(link, NOFOLLOW_LINKS)` is `false` once the link is confirmed present.
- `readAttributes(link, NOFOLLOW_LINKS)` can still report `isSymbolicLink=true`.
- `readAttributes(link)` following the target can throw an error.
- `Files.deleteIfExists(link)` deletes **the symlink itself**, without creating or deleting the target.

This explains a common bug in cleanup tools: checking `Files.exists(link)` (which follows by default) first and then skipping deletion of a dangling link because the result is `false`. When operating on **the entry**, use a NOFOLLOW query or delete directly per contract, avoiding unnecessary check-then-act logic.

## 8. `NOFOLLOW_LINKS` Does Not Stop Resolution of All Parent Components

This is crucial when a path has a **symlink in the middle**:

```text
root/
  real/
    data.txt
  shortcut -> real/
```

Consider the path:

```text
root/shortcut/data.txt
```

When calling:

```java
Files.readAttributes(
        root.resolve("shortcut").resolve("data.txt"),
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS);
```

`NOFOLLOW_LINKS` aims **not to follow a link if the final target entry itself is a symlink**. It **does not mean every parent component of the path is forbidden from resolving through a symbolic link**. In the path above, `shortcut` is an intermediate component, and looking up `data.txt` can traverse through that link to `real/data.txt` on a supporting filesystem.

Therefore:

- `readAttributes(shortcut, NOFOLLOW)` can yield `isSymbolicLink=true`.
- `readAttributes(shortcut/data.txt, NOFOLLOW)` can yield `isRegularFile=true` because the **final component** `data.txt` is a regular file.
- Never use the presence of `NOFOLLOW_LINKS` on the final operation as proof that "no symlink anywhere in the path was followed."

### 8.1. Program D — `IntermediateSymlinkDemo.java`

A conditional test program creating a symlink pointing to a **directory**.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

public final class IntermediateSymlinkDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("nofollow-intermediate-");
        Path real = root.resolve("real");
        Path file = real.resolve("data.txt");
        Path alias = root.resolve("shortcut");

        try {
            Files.createDirectory(real);
            Files.createFile(file);
            boolean created;
            try {
                Files.createSymbolicLink(alias, real.getFileName());
                created = true;
            } catch (IOException |
                     UnsupportedOperationException |
                     SecurityException ex) {
                created = false;
            }
            System.out.println("directoryLinkCreated=" + created);

            if (created) {
                Path viaAlias = alias.resolve("data.txt");
                BasicFileAttributes a = Files.readAttributes(
                        viaAlias, BasicFileAttributes.class,
                        LinkOption.NOFOLLOW_LINKS);

                System.out.println("lastEntryIsRegular=" +
                        a.isRegularFile());
                System.out.println("lastEntryIsLink=" +
                        a.isSymbolicLink());
                System.out.println("aliasItselfIsLink=" +
                        Files.readAttributes(
                                alias, BasicFileAttributes.class,
                                LinkOption.NOFOLLOW_LINKS)
                                .isSymbolicLink());
                System.out.println("intermediateFollowingWorks=" +
                        Files.isRegularFile(
                                viaAlias, LinkOption.NOFOLLOW_LINKS));
            }
        } finally {
            Files.deleteIfExists(alias);
            Files.deleteIfExists(file);
            Files.deleteIfExists(real);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 IntermediateSymlinkDemo.java
java IntermediateSymlinkDemo
```

**Stdout on the test environment's Windows/JDK:**

```text
directoryLinkCreated=false
```

**When directory symlink creation is supported, expected success branch:**

```text
directoryLinkCreated=true
lastEntryIsRegular=true
lastEntryIsLink=false
aliasItselfIsLink=true
intermediateFollowingWorks=true
```

This result underscores: **`NOFOLLOW_LINKS` is an option for the operation on the final entry, not a confinement system for the entire path lookup.** If absolute prevention of attacker-controlled symlink traversal or path traversal is required, another filesystem-level security design is needed.

## 9. Typed Metadata: `Files.readAttributes` with `NOFOLLOW_LINKS`

A clear way to fetch metadata of the entry itself:

```java
BasicFileAttributes attrs = Files.readAttributes(
        path, BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS);
```

For a verified symlink entry:

- `attrs.isSymbolicLink()` is `true`.
- `attrs.isRegularFile()` is usually `false`.
- `attrs.isDirectory()` is usually `false`.
- `attrs.size()` can carry the meaning of the **link entry**, not the size of the target.
- `attrs.lastModifiedTime()` is the time metadata of the **link entry** if supported by the provider.
- `attrs.fileKey()` can be `null` or a provider-specific key.

### 9.1. A Symlink's Size Does Not Necessarily Equal the Target's Size

`Files.size(path)` does not accept `LinkOption`. Do not attempt:

```java
Files.size(link, LinkOption.NOFOLLOW_LINKS); // Does not compile.
```

This is an **anti-pattern**, not runnable code. To get the size with NOFOLLOW:

```java
long linkSize = Files.readAttributes(
        link, BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS).size();
```

This is a valid illustrative snippet when `link` is a `Path` whose metadata can be read. A symlink's size value is **provider-specific**: do not assume it always equals the length of the target string, the target's content size, or a constant.

### 9.2. Return Type and Exceptions

`readAttributes(..., BasicFileAttributes.class, ...)` returns a typed object; you call methods directly without casting `Object`.

If the file was deleted, permissions are missing, or the provider cannot obtain attributes, it can throw `IOException`, including subtypes like `NoSuchFileException` and `AccessDeniedException`. Unlike `Files.exists`, attribute-reading errors are not silently converted to `false`.

### 9.3. Bulk Read Is Not an Atomic Snapshot

NIO.2 allows reading a group of attributes in a single Java-level operation, yet whether **all values are captured atomically with respect to other filesystem operations** is implementation-specific. If another process modifies the target/link during the read, there is no guarantee all metadata reflects the same immutable version.

## 10. Named Metadata: `readAttributes` and `getAttribute` with NOFOLLOW

When selecting attributes by name:

```java
Map<String, Object> values = Files.readAttributes(
        link, "basic:isSymbolicLink,isRegularFile,size",
        LinkOption.NOFOLLOW_LINKS);
```

This is an **illustrative snippet** needing imports for `Map`, `Files`, and `LinkOption`. The prefix `basic:` is the attribute view, followed by a comma-separated list of names.

Or reading a single field:

```java
Object isLink = Files.getAttribute(
        link, "basic:isSymbolicLink",
        LinkOption.NOFOLLOW_LINKS);
```

This form returns `Object`, which for `basic:isSymbolicLink` holds a `Boolean`. Basic types:

| Attribute name | Value type in named Map/Object |
| --- | --- |
| `basic:isSymbolicLink` | `Boolean` |
| `basic:isRegularFile` | `Boolean` |
| `basic:isDirectory` | `Boolean` |
| `basic:size` | `Long` |
| `basic:lastModifiedTime` | `FileTime` |
| `basic:lastAccessTime` | `FileTime` |
| `basic:creationTime` | `FileTime` |
| `basic:fileKey` | `Object` or `null` depending on provider |

**Do not cast `"basic:lastModifiedTime"` to `String` or `"basic:size"` to `Integer`**. Named APIs are flexible at runtime but require handling data types according to contract.

### 10.1. Wildcards When Reading the Link's Own Metadata

```java
Map<String, Object> all = Files.readAttributes(
        link, "basic:*", LinkOption.NOFOLLOW_LINKS);
```

The `*` selects all attributes of the view. Which keys exist in the map beyond basic ones, the `Map` ordering, and extended types depend on the provider/view; do not serialize raw metadata maps as an immutable API contract without defining a schema.

### 10.2. Named Access Does Not Bypass Permissions

`NOFOLLOW_LINKS` only changes which metadata object is targeted under link semantics; **it grants no extra permissions**. If the path is unreadable or the view is unsupported, `IOException` or `UnsupportedOperationException` may still be thrown.

## 11. Typed Attribute View with NOFOLLOW

NIO.2 provides `BasicFileAttributeView` to read/write metadata via typed methods:

```java
BasicFileAttributeView view = Files.getFileAttributeView(
        link,
        BasicFileAttributeView.class,
        LinkOption.NOFOLLOW_LINKS);

BasicFileAttributes attrs = view.readAttributes();
```

This is an **illustrative snippet**; import `Files`, `LinkOption`, `BasicFileAttributeView`, and `BasicFileAttributes`, and handle `IOException`.

If `link` is a symlink and the provider supports the corresponding operation, the view operates on **the link's own attributes**. For the basic view on NIO.2-compliant filesystems, basic attributes are supported; for optional views (POSIX, DOS, owner, ACL...), check whether the view exists (`!= null`).

### 11.1. A View Object Is Not a Read Snapshot

`getFileAttributeView` creates an object representing how to operate on a path; it does not prove the entry still exists. When you call `view.readAttributes()`, metadata is read at that moment and may fail if the entry disappeared.

### 11.2. A View Does Not Lock the File

After obtaining a view, another process can still modify, move, or replace the directory entry. `view.readAttributes()` and `view.setTimes(...)` are operations that can occur at different times. Do not treat a `BasicFileAttributeView` object as a transaction, mutex, or pinned file-identity lock.

## 12. Writing Metadata with `NOFOLLOW_LINKS`: Know Clearly What You Are Changing

`NOFOLLOW_LINKS` also appears in metadata-writing APIs:

```java
FileTime time = FileTime.fromMillis(1704067200000L);

Files.setAttribute(
        link, "basic:lastModifiedTime", time,
        LinkOption.NOFOLLOW_LINKS);
```

Or using a typed view:

```java
BasicFileAttributeView view = Files.getFileAttributeView(
        link, BasicFileAttributeView.class,
        LinkOption.NOFOLLOW_LINKS);

view.setTimes(time, null, null);
```

Both snippets are **illustrative fragments**. They request setting the timestamp of the **link entry**, not the target's timestamp. **However, that does not mean every filesystem allows setting timestamps on a symlink.** The provider may not support it or may reject the operation with `IOException`/an appropriate error.

### 12.1. What `setTimes` Actually Updates

Parameter order:

```java
view.setTimes(lastModifiedTime, lastAccessTime, createTime);
```

A `null` value for a parameter means **do not request changing** that timestamp.

Timestamps have filesystem-dependent precision and range. Some providers may need to re-read other fields when updating only one time; updates may **not be atomic with other activities**. Therefore, testing on a real filesystem must account for precision, permissions, and concurrency.

### 12.2. `setLastModifiedTime` Has No `NOFOLLOW_LINKS` Overload

`Files.getLastModifiedTime(path, LinkOption.NOFOLLOW_LINKS)` is a valid call to **read** the link's time.

However:

```java
Files.setLastModifiedTime(
        link, time, LinkOption.NOFOLLOW_LINKS); // Does not compile.
```

is an anti-pattern. The `Files.setLastModifiedTime(Path, FileTime)` API has no `LinkOption` parameter. If you need to request **writing the mtime of a symlink entry**, use `Files.setAttribute(..., LinkOption.NOFOLLOW_LINKS)` or a typed view obtained with NOFOLLOW as above, and handle the possibility that the provider does not support it.

### 12.3. Do Not Modify Link Metadata on Unsupported Environments Just to Test

The runnable examples **modify metadata on a temporary regular file** with NOFOLLOW to verify API signatures and data types. This lesson avoids forcing Windows to create symlinks or edit link timestamps if the environment restricts permissions.

When running in an environment supporting symlink attributes, test on a separate temp link and **catch I/O errors the provider might throw** rather than claiming every filesystem supports writing link mtime.

## 13. Program E — `MetadataNoFollowDemo.java`

This program combines **typed view, named Map, `getAttribute`, `getLastModifiedTime`, and `setAttribute`** with `NOFOLLOW_LINKS`. It uses a temporary regular file so results are verifiable even without symlink creation permissions.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributeView;
import java.nio.file.attribute.BasicFileAttributes;
import java.nio.file.attribute.FileTime;
import java.util.Map;

public final class MetadataNoFollowDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("nofollow-metadata-");
        Path file = root.resolve("sample.txt");
        try {
            Files.createFile(file);
            BasicFileAttributeView view = Files.getFileAttributeView(
                    file,
                    BasicFileAttributeView.class,
                    LinkOption.NOFOLLOW_LINKS);

            System.out.println("viewPresent=" + (view != null));
            System.out.println("viewName=" + view.name());
            System.out.println("viewRegular=" +
                    view.readAttributes().isRegularFile());

            Map<String, Object> named = Files.readAttributes(
                    file,
                    "basic:size,isSymbolicLink,lastModifiedTime",
                    LinkOption.NOFOLLOW_LINKS);
            System.out.println("namedCount=" + named.size());
            System.out.println("namedSize=" + named.get("size"));
            System.out.println("namedLink=" + named.get("isSymbolicLink"));
            System.out.println("namedTimeType=" +
                    (named.get("lastModifiedTime") instanceof FileTime));
            System.out.println("singleLink=" +
                    Files.getAttribute(
                            file, "basic:isSymbolicLink",
                            LinkOption.NOFOLLOW_LINKS));

            FileTime first = FileTime.fromMillis(1704067200000L);
            view.setTimes(first, null, null);
            System.out.println("typedSetTime=" +
                    Files.getLastModifiedTime(
                            file, LinkOption.NOFOLLOW_LINKS).toMillis());

            FileTime second = FileTime.fromMillis(1704153600000L);
            Files.setAttribute(
                    file, "basic:lastModifiedTime",
                    second, LinkOption.NOFOLLOW_LINKS);
            System.out.println("namedSetTime=" +
                    view.readAttributes()
                            .lastModifiedTime().toMillis());
            System.out.println("sizeStillZero=" +
                    (Files.readAttributes(
                            file, BasicFileAttributes.class).size() == 0));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

Commands:

```bash
javac --release 17 -encoding UTF-8 MetadataNoFollowDemo.java
java MetadataNoFollowDemo
```

**Stdout verified on Windows/JDK:**

```text
viewPresent=true
viewName=basic
viewRegular=true
namedCount=3
namedSize=0
namedLink=false
namedTimeType=true
singleLink=false
typedSetTime=1704067200000
namedSetTime=1704153600000
sizeStillZero=true
```

### 13.1. Specific API Analysis

- `getFileAttributeView(..., BasicFileAttributeView.class, NOFOLLOW_LINKS)` returns a typed view.
- `view.name()` is `"basic"`.
- `Files.readAttributes(path, "basic:...", NOFOLLOW_LINKS)` returns a 3-key `Map`.
- `basic:size` has type `Long`, `basic:isSymbolicLink` has type `Boolean`, and `basic:lastModifiedTime` is `FileTime`.
- `Files.getAttribute` reads a single field by name under the NOFOLLOW policy.
- `view.setTimes(first, null, null)` updates mtime through the typed view.
- `Files.getLastModifiedTime(file, NOFOLLOW_LINKS)` reads the new mtime.
- `Files.setAttribute(..., "basic:lastModifiedTime", second, NOFOLLOW_LINKS)` updates metadata by name.
- `view.readAttributes()` reads back the mtime and observes `second` on the test filesystem.
- `sizeStillZero=true`: updating mtime **does not write data** into the file.

**Stdout limitation:** The epoch millisecond values were stored accurately by the tested filesystem. On providers with coarser granularity, check precision rather than hardcoding nanosecond accuracy across all systems.

## 14. Program F — `CheckNoFollowVsReadDemo.java`

This example highlights the three stages **before creation → created → deleted** on the same path and the difference between boolean queries and typed reads.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

public final class CheckNoFollowVsReadDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("nofollow-check-");
        Path file = root.resolve("new.txt");
        try {
            System.out.println("existsBefore=" +
                    Files.exists(file, LinkOption.NOFOLLOW_LINKS));
            System.out.println("notExistsBefore=" +
                    Files.notExists(file, LinkOption.NOFOLLOW_LINKS));

            Files.createFile(file);
            System.out.println("existsAfter=" +
                    Files.exists(file, LinkOption.NOFOLLOW_LINKS));
            System.out.println("notExistsAfter=" +
                    Files.notExists(file, LinkOption.NOFOLLOW_LINKS));

            BasicFileAttributes a = Files.readAttributes(
                    file, BasicFileAttributes.class,
                    LinkOption.NOFOLLOW_LINKS);
            System.out.println("typedRegular=" + a.isRegularFile());

            Files.delete(file);
            System.out.println("existsDeleted=" +
                    Files.exists(file, LinkOption.NOFOLLOW_LINKS));
            System.out.println("notExistsDeleted=" +
                    Files.notExists(file, LinkOption.NOFOLLOW_LINKS));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 CheckNoFollowVsReadDemo.java
java CheckNoFollowVsReadDemo
```

**Verified stdout:**

```text
existsBefore=false
notExistsBefore=true
existsAfter=true
notExistsAfter=false
typedRegular=true
existsDeleted=false
notExistsDeleted=true
```

### 14.1. What Should and Should Not Be Inferred

- In a test environment with full permissions, `exists`/`notExists` reflect file state at each point in time.
- `Files.createFile` actually creates the new file; `Files.delete` actually deletes the entry.
- A typed read after successful creation reveals the entry type while it still exists.
- **Do not infer** that if another thread is modifying the file, every query and operation will see a fixed state.

These queries are used for learning and observation; for business logic like "create only if absent," use `Files.createFile` or `CREATE_NEW` relying on the creation operation's atomic contract, not `exists` as a synchronization condition.

## 15. Wrong API Signatures: Two *Intentionally Non-Compiling* Examples

Some methods have no overload accepting `LinkOption` even though their names look similar to methods that do.

### 15.1. `Files.size` Does Not Accept NOFOLLOW

```java
Files.size(path, LinkOption.NOFOLLOW_LINKS);
```

This is an **intentionally invalid snippet**, not runnable sample code. Replace it with:

```java
long size = Files.readAttributes(
        path, BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS).size();
```

If you want the **target's** size, use `Files.size(path)`; if you want the metadata size of the **symlink entry**, use a typed/named read with NOFOLLOW.

### 15.2. `Files.setLastModifiedTime` Does Not Accept NOFOLLOW

```java
Files.setLastModifiedTime(path, time, LinkOption.NOFOLLOW_LINKS);
```

Also **intentionally invalid**. Replace it with:

```java
Files.setAttribute(
        path, "basic:lastModifiedTime",
        time, LinkOption.NOFOLLOW_LINKS);
```

Both compile checks are rejected by `javac --release 17`, confirming no corresponding overload exists. This is a **compile-time** error, distinct from code that compiles yet throws an exception at runtime because the provider does not support updating link metadata.

### 15.3. Note on `LinkOption` and `CopyOption`

`LinkOption` also implements `CopyOption`, so `Files.copy(source, destination, LinkOption.NOFOLLOW_LINKS)` is a meaningful option when **copying a symlink** (instead of copying the target by default) on a supporting provider. However, that is **copy operation semantics**; it does not turn `Files.size` or `Files.setLastModifiedTime` into APIs that accept `LinkOption`.

## 16. Other Attribute Views and `NOFOLLOW_LINKS`

Beyond basic attributes, NIO.2 has optional views:

| View | Example usage | Points to watch with NOFOLLOW |
| --- | --- | --- |
| `PosixFileAttributeView` | `permissions`, owner, group | On providers not supporting POSIX, the view can be `null`; symlink permissions/ownership have distinct semantics |
| `DosFileAttributeView` | hidden, read-only, archive, system flags | Not present on all filesystems; updating symlink flags may be unsupported |
| `FileOwnerAttributeView` | Owner principal | Querying/changing owner depends on OS/ACL permissions |
| `AclFileAttributeView` | ACL entries | Changing ACLs is permission-sensitive; do not grant access merely because the view exists |
| `UserDefinedFileAttributeView` | Application-defined metadata | Support and semantics on links may vary |

### 16.1. POSIX Attributes When Supported by the Provider

```java
PosixFileAttributeView view = Files.getFileAttributeView(
        link,
        PosixFileAttributeView.class,
        LinkOption.NOFOLLOW_LINKS);

if (view != null) {
    PosixFileAttributes attrs = view.readAttributes();
    // Process entry owner/group/permissions according to provider.
}
```

This is an **illustrative snippet** requiring imports from `java.nio.file.attribute`, `Files`, `LinkOption`, and `IOException` handling.

**Do not assign default permissions to a symlink based on traditional Unix assumptions and assume every Java provider behaves identically.** Check support and actual access requirements. `PosixFileAttributeView` and `DosFileAttributeView` remain current APIs, just **optional** rather than legacy APIs to discard.

### 16.2. `Files.getOwner` and `Files.getPosixFilePermissions` Accept `LinkOption`

Both read methods have `LinkOption...` varargs overloads:

```java
UserPrincipal owner = Files.getOwner(
        link, LinkOption.NOFOLLOW_LINKS);

Set<PosixFilePermission> perms =
        Files.getPosixFilePermissions(
                link, LinkOption.NOFOLLOW_LINKS);
```

This is a **conditional illustrative snippet**: import `UserPrincipal`, `PosixFilePermission`, `Set`; `getPosixFilePermissions` should only be used when the filesystem supports POSIX. If unsupported by the provider, `UnsupportedOperationException` may be thrown. Neither call grants permissions nor guarantees a link has independent permissions from its target on every file store.

### 16.3. Do Not Let Clients Modify Arbitrary Metadata

An API taking `path` + `attributeName` + `value` directly from a user could allow modifying owner, ACLs, permissions, or timestamps out of scope. Even with NOFOLLOW, require **authorization**, an allowlist of attribute names and types, root/base restrictions, and filesystem-level safeguards if an attacker can swap path entries.

## 17. How Does `NOFOLLOW_LINKS` Relate to `Files.walkFileTree` and `Files.delete`?

This lesson focuses on checks and metadata, yet two nearby API groups easily cause confusion:

### 17.1. `Files.walkFileTree` Uses `FileVisitOption`, Not `LinkOption`

`Files.walkFileTree(root, visitor)` **does not follow symlinks by default** when traversing a tree. If you want to follow links, the walker overload uses `FileVisitOption.FOLLOW_LINKS`, **not** `LinkOption.NOFOLLOW_LINKS`.

Do not write:

```java
// Not a valid walkFileTree signature:
Files.walkFileTree(root, LinkOption.NOFOLLOW_LINKS, visitor);
```

This is an **intentionally invalid** snippet. To keep the default no-follow behavior:

```java
Files.walkFileTree(root, visitor);
```

To explicitly specify options and depth:

```java
Files.walkFileTree(
        root,
        EnumSet.noneOf(FileVisitOption.class),
        Integer.MAX_VALUE,
        visitor);
```

This is an **illustrative snippet**; it needs `root`, `visitor`, imports for `EnumSet`, `FileVisitOption`, `Files`, and `IOException` handling.

### 17.2. `Files.delete`/`deleteIfExists` Delete the Link Itself, Not the Target

If `path` is a symlink, `Files.delete(path)` or `Files.deleteIfExists(path)` deletes the **link entry**, not the target by default. They do not take a `LinkOption` parameter to choose between "delete target" and "delete link."

In particular, for a dangling link, default `Files.exists(link)` can return `false`; that **does not** mean `Files.deleteIfExists(link)` will always return `false`. If the link entry genuinely exists and deletion is permitted, the API can delete it.

**Avoid the anti-pattern:** checking `Files.exists(link)` before `Files.deleteIfExists(link)` and skipping dangling links. `deleteIfExists` already handles absent entries per contract, though it can still throw other I/O errors.

### 17.3. `NOFOLLOW_LINKS` Does Not Turn Copy, Move, or Delete into a Transaction

Regardless of link-handling options, the filesystem can still change; copy/move vary by provider, and many operations are not guaranteed atomic with concurrent activities. If code operates on untrusted paths, a single NOFOLLOW flag does not replace a filesystem security policy.

## 18. Security Fallacy: Thinking NOFOLLOW Automatically Prevents Path Traversal

Suppose a service only allows viewing metadata inside `/srv/storage`. An external party could supply paths such as:

```text
../private/key.pem
/srv/storage/shortcut-to-outside/file.txt
```

A lexical check:

```java
Path base = Paths.get("/srv/storage")
        .toAbsolutePath().normalize();
Path request = Paths.get("reports", "summary.txt");

if (request.isAbsolute()) {
    throw new IllegalArgumentException("Absolute input forbidden");
}
Path candidate = base.resolve(request).normalize();
if (!candidate.startsWith(base)) {
    throw new IllegalArgumentException("Path escapes base");
}
BasicFileAttributes attrs = Files.readAttributes(
        candidate, BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS);
```

is an **illustrative snippet**, not a portable Windows program because `"/srv/storage"` merely illustrates a Unix-like path. It helps reject some invalid absolute/`..` paths, yet **is insufficient as a security boundary** when an attacker can modify directory entries:

- `NOFOLLOW_LINKS` does not forbid symlinks in **intermediate components**.
- `normalize()` only collapses `.`/`..` lexically without verifying filesystem objects.
- `Path.startsWith` compares path elements, not whether the resolved real item lies inside `base`.
- If you check `isSymbolicLink(path)` then call `readAttributes(path)`, an attacker can swap the entry between calls (**TOCTOU**).
- Links, junctions, mounts, and file-store-specific behaviors must be evaluated separately.
- Even calling `toRealPath` before an operation does not eliminate all races if entries can change after the check.

### 18.1. What Layers Does a Secure Solution Need?

Depending on the threat model, you may need:

1. **Choose a trusted base directory** and prevent attackers from modifying ancestor directories.
2. **Validate resource IDs**, avoiding raw client paths when unnecessary.
3. **Restrict OS privileges** of the process, including metadata read/write permissions.
4. **Validate inputs**: absolutes, `..`, invalid names, paths outside the allowed tree.
5. **Use directory-handle-relative filesystem APIs** where supported, such as `SecureDirectoryStream` operations that reduce certain races.
6. **Choose an explicit link policy**: read link entries, read targets, or reject symlinks entirely.
7. **Record errors and unverified states** instead of treating `false` as non-existent.
8. **Perform adversarial testing**: symlinks at the leaf/middle, dangling links, swapped targets, permissions, and races.

No single rule like "just add NOFOLLOW to be safe" can replace that entire design.

### 18.2. Metadata Can Also Be Sensitive

Fields such as owner, ACLs, permissions, timestamps, file keys, or a symlink's target path can leak system structure. If providing an API that returns metadata to users, return only the fields necessary and authorized for viewing; do not expose raw `BasicFileAttributes` or `"posix:*"` maps directly without a dedicated policy.

## 19. Common Mistakes and Fixes

### 19.1. `Files.exists(link) == false` So Concluding There Is No Link

Wrong if the link's target is missing. To query the link entry itself, use `Files.exists(link, NOFOLLOW_LINKS)` or typed metadata with NOFOLLOW.

### 19.2. Thinking `Files.notExists` Is Always `!Files.exists`

No: if status cannot be determined due to permissions/I/O errors, both can be `false`. Include an unknown branch when business logic needs certainty.

### 19.3. Using `isRegularFile(link)` to Ask If the Link Entry Itself Is Regular

Follows the target by default. To know if the **final entry** is regular, add `NOFOLLOW_LINKS`; to know if it is a symlink, use `isSymbolicLink`.

### 19.4. Using `Files.size(link)` Thinking You Are Inspecting the Link's Size

`Files.size` does not take a NOFOLLOW option. For link metadata, read `BasicFileAttributes` with NOFOLLOW and call `size()`.

### 19.5. Passing NOFOLLOW to `setLastModifiedTime`

No such overload exists. Use `setAttribute(...,"basic:lastModifiedTime", time, NOFOLLOW_LINKS)` or a NOFOLLOW typed view, if the filesystem permits it.

### 19.6. Reading Link Attributes Successfully, So Assuming Link mtime Can Be Edited

No. A metadata view may be readable, yet changing a symlink's timestamps, permissions, or ACLs may be unsupported or lack permissions.

### 19.7. Thinking NOFOLLOW Blocks Symlinks in Parent Directories

No. This option governs handling of the operated entry; intermediate symlinks can still be resolved during path lookup.

### 19.8. Forgetting `NOFOLLOW_LINKS` on a Typed View

If you obtain `BasicFileAttributeView` without options, the view follows symlinks by default; subsequent `view.readAttributes()`/`setTimes` calls can affect the target instead of the link.

### 19.9. Confusing `BasicFileAttributes` and `BasicFileAttributeView`

One is a **read result object**; the other is an **operational interface** with `readAttributes` and `setTimes`. `NOFOLLOW` can be passed when **obtaining the view**, rather than calling `attrs.isSymbolicLink(NOFOLLOW)`.

### 19.10. Casting Named Attributes to the Wrong Type

`"basic:isSymbolicLink"` returns `Boolean`, `"basic:size"` returns `Long`, and `"basic:lastModifiedTime"` returns `FileTime`. Do not cast arbitrarily to `String` or `Integer`.

### 19.11. Hardcoding Windows/Linux Symlink Behavior

Link creation capability, exception subtypes, POSIX permissions, and operations on link timestamps depend on the provider. Run conditional tests rather than assuming uniform behavior across all systems.

### 19.12. Using `getAttribute` in an `if` While Ignoring `IOException`

When explicit metadata reading is needed, permission/I/O errors must be handled per contract. Avoid turning missing/denied into a default boolean "not a link" if that compromises a security decision.

### 19.13. Treating NOFOLLOW as a Transaction Snapshot

An attribute read does not lock the file. Another process can replace the entry right after you read it. For workflows requiring stable identity, use appropriate filesystem/locking mechanisms.

### 19.14. Setting Timestamps and Assuming Every Filesystem Stores Exact Nanoseconds

Precision/range depends on the filesystem. Compare expected values within supported granularity instead of enforcing strict nanosecond equality.

### 19.15. Deleting Dangling Links with Default-Follow Check-Then-Delete

This can miss links because targets do not exist. If authorized to clean up link entries, call `Files.deleteIfExists(link)` per contract and handle remaining errors.

### 19.16. Thinking `readSymbolicLink` Opens the Target File

No. It reads the target `Path` stored in the link; the target may not exist yet and may be a relative path.

## 20. Recommended Test Matrix

| Scenario | Test | Result/things to verify |
| --- | --- | --- |
| Real regular file | `exists`, `isRegularFile`, typed read with/without NOFOLLOW | Results match regular file type |
| Real directory | `isDirectory(..., NOFOLLOW)` | `true` when directory is confirmed |
| Non-existent path | `exists`/`notExists` with NOFOLLOW | `false`/`true` when verifiable |
| Missing path with typed read | `readAttributes(..., NOFOLLOW)` | `IOException`, typically `NoSuchFileException` |
| Valid symlink to file | `isRegularFile(link)` vs `isRegularFile(link, NOFOLLOW)` | Target-following vs link classification |
| Valid symlink to directory | `isDirectory(link)` vs `isDirectory(link, NOFOLLOW)` | Target-following vs entry classification |
| Dangling link | `exists(link)` vs `exists(link, NOFOLLOW)` | Target absent yet link entry may still exist |
| Dangling link, read attrs | Default typed read vs NOFOLLOW | Follow may error; NOFOLLOW reads link |
| `readSymbolicLink` | Read stored target `Path` | Can be relative; does not verify target |
| Intermediate link | `alias/file.txt` with NOFOLLOW | Can traverse `alias` to reach final entry |
| Typed attribute view | `getFileAttributeView(...,NOFOLLOW)` | Link view when provider supports it |
| Named attribute read | `getAttribute(...,NOFOLLOW)` | Link metadata value |
| Named bulk read | `readAttributes(...,"basic:*",NOFOLLOW)` | Metadata map of entry itself |
| Get mtime | `getLastModifiedTime(...,NOFOLLOW)` | Link time if metadata supports it |
| Set mtime | `setAttribute(...,NOFOLLOW)` | May error if link update is unsupported |
| Invalid overload | `Files.size(path,NOFOLLOW)` | Does not compile |
| Invalid overload | `setLastModifiedTime(path,time,NOFOLLOW)` | Does not compile |
| Permission denied | `exists` vs `readAttributes` | Boolean may be unknown; typed read throws I/O |
| File swapped between calls | Read then another action | No identity/TOCTOU guarantee |
| Provider lacks symlink support | Conditional symlink test | Do not force link creation for QA |
| Symlink loop | Follow target/real path per API | May hit I/O/loop errors; requires policy |

### 20.1. Tests Should Be Environment-Independent

- Create the root with `Files.createTempDirectory`; do not use personal paths.
- For tests not needing symlinks, use regular files/directories for deterministic stdout.
- For symlinks, catch **link creation** errors and conditionally skip link-specific branches without claiming the API does not exist.
- Do not hardcode link entry sizes, `fileKey`, ACLs, POSIX flags, or nanosecond timestamp precision.
- Do not enforce identical exception subtypes across all providers.
- Clean up files, links, and root in order, **deleting only objects created by the test**.
- Do not swap symlinks in shared directories for security testing; use a temp sandbox.

### 20.2. Security Tests Need More Than One Flag

Under a threat model where an attacker can modify directory entries, add tests for parent symlinks, leaf symlinks, dangling links, link swaps after checks, `..` paths, absolute paths, different providers, and access permissions. If you only test `isSymbolicLink(path)` followed by `readAttributes(path, NOFOLLOW)`, do not claim all races are covered.

## 21. Practical Workflow for a Symlink Inventory Tool

Suppose an application wants to list **link entries** inside a service-controlled directory without opening targets:

1. **Select a verified root** with appropriate access permissions.
2. Enumerate entries via a suitable directory-traversal API, avoiding following link targets unnecessarily.
3. For each entry, call `Files.readAttributes(path, BasicFileAttributes.class, NOFOLLOW_LINKS)`.
4. Check `attrs.isSymbolicLink()`; if `false`, do not treat the entry as a link.
5. When the stored target path is needed, call `Files.readSymbolicLink(path)` and handle errors.
6. If you need to verify target existence, that is **a separate operation** (follow) requiring its own policy and permissions.
7. If distinguishing dangling links, compare `exists(link)` and `exists(link, NOFOLLOW)`, without treating the result as immutable.
8. Never automatically access or delete the target merely because a link points to it.
9. If dangling links must be cleaned up, delete only **the link entry itself** that the service is authorized to manage.
10. Record `IOException`/permission errors clearly; the inventory result may be incomplete.
11. Do not expose target paths or sensitive metadata to unauthorized callers.
12. If protection against symlink races is needed, push operations down to appropriate filesystem access/directory-handle primitives instead of trusting a precheck.

### 21.1. When You Only Need to Know Which Entries Are Symlinks

`Files.isSymbolicLink(path)` is a concise API; you do not need to call `readAttributes(...NOFOLLOW)` just to check the type. However, if you need **failure reasons** or multiple related metadata fields, a typed read with exceptions is the better tool.

### 21.2. When You Need to Work with the Link Target

If the business requirement actually wants to traverse to the target to read data, intentionally **following** may be right; `NOFOLLOW_LINKS` is not "always better." State the policy explicitly — "read the target object" vs "read the link entry" — and pick the matching API.

## 22. Exercises and Self-Check Questions

**Exercise 1 — Follow or NOFOLLOW?** A symlink `alias.txt` points to regular file `real.txt`. How can `Files.isRegularFile(alias)` and `Files.isRegularFile(alias, NOFOLLOW_LINKS)` return different values?

**Exercise 2 — Dangling link.** After deleting `real.txt`, `alias.txt` still exists. Why can `Files.exists(alias)` be `false` while `Files.exists(alias, NOFOLLOW_LINKS)` is `true`?

**Exercise 3 — Three existence states.** Why does `Files.notExists(path)` not always equal `!Files.exists(path)`? Give a permission/I/O scenario where both are `false`.

**Exercise 4 — Entry type.** Compare `Files.isSymbolicLink(path)` with `Files.readAttributes(path, BasicFileAttributes.class, NOFOLLOW_LINKS).isSymbolicLink()`. Which gives clearer errors when permissions are lacking?

**Exercise 5 — Typed metadata.** Read `size`, `isRegularFile`, `isSymbolicLink`, and `lastModifiedTime` of the link itself using `BasicFileAttributes`. Why is `size` not always the target's size?

**Exercise 6 — Named metadata.** Use `Files.getAttribute(alias,"basic:isSymbolicLink", NOFOLLOW_LINKS)`. What is the runtime type of the value? Why is casting needed with named access?

**Exercise 7 — Wildcard.** Call `Files.readAttributes(alias,"basic:*",NOFOLLOW_LINKS)`. Why shouldn't you hardcode the `Map` key order?

**Exercise 8 — View.** Obtain `BasicFileAttributeView` with NOFOLLOW and call `readAttributes()`. Distinguish creating the view from reading metadata.

**Exercise 9 — Update mtime.** Write `Files.setAttribute(alias,"basic:lastModifiedTime",FileTime,NOFOLLOW_LINKS)`. Why might syntactically valid code still fail on a provider?

**Exercise 10 — Invalid overload.** Why does `Files.size(path,NOFOLLOW_LINKS)` fail to compile? What is the alternative to get the symlink entry's size?

**Exercise 11 — Invalid mtime setter.** Why does `Files.setLastModifiedTime(path,time,NOFOLLOW_LINKS)` fail to compile? What are the two alternative APIs?

**Exercise 12 — Intermediate path.** Suppose `shortcut` is a symlink to directory `real`, and `shortcut/data.txt` has a regular file as its final entry. Does NOFOLLOW prevent resolving through `shortcut`? Why?

**Exercise 13 — Relative target.** `Files.readSymbolicLink(alias)` returns the relative `Path` `"target.txt"`. Which directory is it interpreted against? Does it verify target existence?

**Exercise 14 — Cleaning up dangling links.** Why can `if (Files.exists(link)) Files.deleteIfExists(link)` leave dangling links behind? Write an appropriate policy for deleting the link entry itself.

**Exercise 15 — Provider support.** Write a test creating a symlink in a temp dir; when denied, transparently skip the symlink-specific branch. Why shouldn't you assume Windows always allows or always forbids symlinks?

**Exercise 16 — POSIX.** When can `Files.getPosixFilePermissions(path,NOFOLLOW_LINKS)` throw `UnsupportedOperationException`? What is a view-support issue versus a permission issue?

**Exercise 17 — Security.** An API uses `base.resolve(userInput).normalize().startsWith(base)` followed by `readAttributes(..., NOFOLLOW_LINKS)`. Why can it still be tricked by a symlink in a parent directory or a race?

**Exercise 18 — Snapshot.** One process reads `isSymbolicLink` and then `getAttribute`. Another process swaps the entry between the two calls. Does Java guarantee both results describe the same filesystem object?

**Exercise 19 — Copy and walk.** Distinguish `LinkOption.NOFOLLOW_LINKS` from `FileVisitOption.FOLLOW_LINKS`; when do you use each?

**Exercise 20 — Design choice.** A backup app wants to read **target content**; an inventory tool wants to read **link metadata**. Which should follow, and which should nofollow? List limitations and things to verify.

### Guiding Answers

- **Exercise 1:** Follow inspects the regular-file target; NOFOLLOW inspects the link itself and does not treat the entry as a regular file.
- **Exercise 2:** The target is gone, yet the link entry still exists.
- **Exercise 3:** An undetermined status can cause both queries to return `false`.
- **Exercise 4:** `isSymbolicLink` returns a boolean; typed `readAttributes` can throw `IOException` and provides more metadata.
- **Exercise 5:** With NOFOLLOW, metadata belongs to the link entry; size has provider-specific semantics.
- **Exercise 6:** `Boolean` returned as `Object`.
- **Exercise 7:** `Map` has no contract to display keys in requested order; sort manually if needed.
- **Exercise 8:** The view is an operational interface; `readAttributes()` is what reads metadata.
- **Exercise 9:** Setting symlink metadata may be rejected or unsupported by the filesystem.
- **Exercise 10:** No such overload; use `readAttributes(...,NOFOLLOW).size()`.
- **Exercise 11:** Use `Files.setAttribute` with NOFOLLOW or a typed view obtained with NOFOLLOW followed by `setTimes`.
- **Exercise 12:** No; NOFOLLOW does not forbid resolving intermediate symlinks.
- **Exercise 13:** A relative target is anchored at the directory containing the link when resolved; `readSymbolicLink` only reads the stored path.
- **Exercise 14:** Default `exists` may check the absent target and return `false`; clean up link entries with the deletion API per contract without an unnecessary precheck.
- **Exercise 15:** Symlink capability depends on permissions/provider/configuration.
- **Exercise 16:** POSIX is an optional view; lack of support differs from lack of permission.
- **Exercise 17:** Lexical path checks and NOFOLLOW do not eliminate intermediate symlinks or TOCTOU.
- **Exercise 18:** There is no default snapshot or lock across separate calls.
- **Exercise 19:** `LinkOption` applies to file/metadata/copy methods accepting options; `FileVisitOption` applies when traversing trees with `walkFileTree`.
- **Exercise 20:** Target backup may need follow; entry inventory needs NOFOLLOW, and both must enforce authorization/symlink policies.

## 23. Code Review Checklist

- [ ] Clearly identified whether metadata is needed for the **link entry** or the **target**.
- [ ] Verified that the API actually accepts `LinkOption...`.
- [ ] Handled the undetermined state for `Files.exists`/`notExists`.
- [ ] Avoided treating `exists(link) == false` as proof the link itself is gone.
- [ ] Used `Files.isSymbolicLink` when only entry link classification is needed.
- [ ] Used `Files.readAttributes(...,NOFOLLOW_LINKS)` when typed metadata and clear errors are needed.
- [ ] For named access, understood `view:name` and types `Boolean`, `Long`, `FileTime`.
- [ ] Did not mistakenly assume `Files.size` has a NOFOLLOW overload.
- [ ] Did not mistakenly assume `Files.setLastModifiedTime` has a NOFOLLOW overload.
- [ ] When updating link mtime, used `setAttribute` or `FileAttributeView` with NOFOLLOW and handled unsupported/errors.
- [ ] Did not treat an attribute view as a lock or atomic snapshot.
- [ ] Did not assume `NOFOLLOW` blocks symlinks in intermediate path components.
- [ ] Used `Files.readSymbolicLink` to read the stored target `Path`, without treating it as proof the target exists.
- [ ] Did not confuse `FileVisitOption.FOLLOW_LINKS` with `LinkOption.NOFOLLOW_LINKS`.
- [ ] Avoided deleting the target when the intent is only to clean up the link entry.
- [ ] Included tests for regular/missing/symlink/dangling and unsupported symlink cases.
- [ ] Used temporary directories without touching sensitive or personal files.
- [ ] Enforced permissions, base path, symlink races, and metadata privacy per threat model.
- [ ] Recognized that the NIO.2 APIs above remain current on Java 17+.

## 24. Current Official Documentation

- [Java SE 17 — `LinkOption`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/LinkOption.html): enum `NOFOLLOW_LINKS` and `OpenOption`, `CopyOption` interfaces.
- [Java SE 17 — `Files`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `exists`, `notExists`, `isRegularFile`, `isDirectory`, `isSymbolicLink`, `readAttributes`, `getAttribute`, `setAttribute`, `getFileAttributeView`, `getLastModifiedTime`, `readSymbolicLink`, `deleteIfExists`.
- [Java SE 17 — `BasicFileAttributes`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html): typed metadata with `isSymbolicLink`, `isRegularFile`, `size`, timestamps, `fileKey`.
- [Java SE 17 — `BasicFileAttributeView`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/BasicFileAttributeView.html): typed view, name `basic`, and `setTimes`.
- [Java SE 17 — `FileTime`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/FileTime.html): timestamp type for metadata.
- [Java SE 17 — `PosixFileAttributeView`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/PosixFileAttributeView.html): POSIX permissions view depending on provider.
- [Java SE 17 — `FileVisitOption`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileVisitOption.html): `FOLLOW_LINKS` for tree traversal.
- [Java SE 17 — `SecureDirectoryStream`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SecureDirectoryStream.html): directory-relative API helping mitigate some races on supporting providers.
- [Java SE 17 — `Path`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): `resolve`, `normalize`, `startsWith`, and path semantics.

**Conclusion:** `LinkOption.NOFOLLOW_LINKS` lets you **choose to read/write metadata of the symbolic link entry itself** instead of following the target by default, on APIs supporting that option. Use it when checking dangling links, classifying entries, reading `BasicFileAttributes`, or accessing a `FileAttributeView` as needed. However, **not every API has a NOFOLLOW overload; not every filesystem allows editing link attributes; not every path component is shielded from symlink traversal; and a single flag gives no snapshot/race-free guarantee**. Choose follow or nofollow policy to fit your requirements, handle errors explicitly, and apply proper filesystem security controls when working with untrusted paths.