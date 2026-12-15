# Java 7 — File Links: Policies for Copying, Moving, or Deleting Links

## 1. Lesson Objectives

In Java NIO.2, a `Path` can point to a **regular file**, a **directory**, a **symbolic link**, or a filename with multiple **hard links** referencing the same storage object. When copying, moving, or deleting, the behavior toward the *link name* versus the *target object* differs significantly. Confusion can lead to:

- Copying the **target file's content** when intending to copy the **symbolic link**.
- Moving a symbolic link to another directory, causing **the relative path stored in the link to break**.
- Accidentally deleting the real file by resolving the link first and deleting the resolved path.
- Calling `Files.exists(path)` and assuming a **dangling symlink** does not exist and needs no cleanup.
- Traversing an entire tree with `Files.walkFileTree` while forgetting to define a link-following policy.
- Believing `copy/move/delete` operations are automatically atomic, portable, and will never touch data outside the allowed directory.

The goal is to properly understand **policies for copying, moving, and deleting links** using APIs still applicable today on **Java 17+**:

- `Files.copy` and `LinkOption.NOFOLLOW_LINKS`.
- `StandardCopyOption.REPLACE_EXISTING` and `COPY_ATTRIBUTES`.
- `Files.move` and `StandardCopyOption.ATOMIC_MOVE`.
- `Files.delete` / `Files.deleteIfExists`.
- `Files.createSymbolicLink`, `Files.readSymbolicLink`, `Files.isSymbolicLink`.
- `Files.createLink` (hard link) and `Files.isSameFile`.
- `Files.exists(path, NOFOLLOW_LINKS)`, `Files.walkFileTree`, and security boundaries.

These APIs belong to **Java 7 NIO.2** and continue to be supported on modern JDKs. The main example additionally uses `Path.of` and `Files.writeString/readString` (from Java 11), thus requiring **Java 17+**; there is no need to fall back to JDK 7 or rely on obsolete techniques.

## 2. Two Types of Links to Distinguish Before Operating

### 2.1. Symbolic Link — An Entry Containing a Path to a Target

A symbolic link (symlink) is a filesystem entry storing a **target path**. That path can be absolute or relative, and does not have to point to a currently existing object.

```text
work/
├── target.txt       (real file, content "original")
└── shortcut.txt     (symbolic link, target-path = "target.txt")
                           │
                           └── resolved relatively from work/
                                → work/target.txt
```

If an application opens `work/shortcut.txt` to read **following the link**, the filesystem can access the content of `work/target.txt`. Yet **the `shortcut.txt` entry itself remains a separate object** with the target path stored inside it.

A symbolic link can become a **dangling/broken symlink** when the target does not exist. For instance, `shortcut.txt` holds target-path `"missing.txt"` while `missing.txt` has not been created yet.

### 2.2. Hard Link — Another Name for the Same File Object

A hard link is **another directory entry** referencing the same file object:

```text
work/
├── target.txt  ──────┐
└── hard.txt    ──────┴──► same file data object
```

On a filesystem supporting hard links, two names can point to **the exact same physical/logical file identity**. Both are equal access names; there is no intermediate target-path payload like a symbolic link.

Consequences:

- `Files.isSymbolicLink(hardPath)` normally returns `false`.
- `Files.isSameFile(hardPath, targetPath)` usually returns `true` if both names point to the same file.
- Writing content through one name also changes the content observed through the other name.
- Deleting one hard-link name removes only **that directory entry**; as long as another name exists, data remains accessible via the remaining name.
- Hard-link limits, directory creation rules, cross-volume restrictions, and required permissions are **filesystem-specific**.

**Do not equate a hard link with a symbolic link using `NOFOLLOW_LINKS`.** To general APIs, a hard link is accessed like an ordinary file; it carries no target-path string for `readSymbolicLink` to return.

### 2.3. A `Path` Does Not Reveal Entry Type by Itself

`Path.of("work", "shortcut.txt")` only creates a `Path` object. It **does not access the filesystem**, does not tell whether the entry is a symlink or a regular file, and does not guarantee existence. When operating, call `Files` APIs and choose the symbolic-link policy fitting your goal.

## 3. Policy Matrix — The Most Important Reference

Assume `link` is a valid symbolic link to `target`; `destination` does not yet exist, unless noted otherwise.

| Command | Action on source symbolic link | What happens to the link's target file? |
| --- | --- | --- |
| `Files.copy(link, destination)` | Follows the link, copies the **final pointed-to object**, e.g. regular file content | Original file is neither moved nor deleted; destination is normally a new independent file |
| `Files.copy(link, destination, NOFOLLOW_LINKS)` | Copies **the symbolic link itself** if provider supports it | Does not copy target content; new link may still point to the old target-path |
| `Files.move(link, destination)` | Moves/renames **the link entry itself** | Target file is not moved |
| `Files.delete(link)` | Deletes **the link entry itself** | Target file is not deleted |
| `Files.deleteIfExists(link)` | Deletes the link entry if it exists | Target is not deleted |
| `Files.copy(source, link, REPLACE_EXISTING)` | When `link` is an **existing destination path**, replaces **the destination link entry** | The file the destination link used to point to is not overwritten merely because of this option |
| `Files.exists(link)` | Follows **the link by default** to check | Broken link usually returns `false` |
| `Files.exists(link, NOFOLLOW_LINKS)` | Checks **the link entry** | Broken link can still return `true` |

**Distinguish direction:** In `Files.copy(source, target, options)`, `source` and `target` play different roles. `NOFOLLOW_LINKS` dictates **how a source symlink is handled** during copying. `REPLACE_EXISTING` decides what happens if **the target path already exists**, and if the target is a symlink, it replaces **the target link itself**, not overwriting the file it points to.

This is the contract of the Java SE 17 NIO API. When a provider does not support symbolic links or an option, `UnsupportedOperationException`/`IOException` may be thrown instead of succeeding.

## 4. Creating Symbolic Links and Understanding Target Paths

### 4.1. `createSymbolicLink` Can Store Relative Paths

```java
Path directory = Path.of("work");
Path target = directory.resolve("target.txt");
Path link = directory.resolve("shortcut.txt");

Files.createSymbolicLink(link, Path.of("target.txt"));
```

This is a **snippet inside a method** with imports `java.nio.file.Path`, `java.nio.file.Files` and handling for `IOException`/unsupported errors. `Files.createSymbolicLink` is an **optional** operation and may be disallowed by the filesystem/provider or current permissions.

The first argument is **the link entry name to create**; the second argument is **the path stored as the target**. If the target-path is relative, it is interpreted relative to **the directory containing the link**, not by default relative to the process's working directory when opening the link later.

That means:

```text
Link:   work/shortcut.txt
Target stored in link: target.txt
Interpreted target:    work/target.txt
```

If `work/target.txt` does not exist yet, the provider may still allow creating the symlink; the link is then dangling.

### 4.2. `readSymbolicLink` Is Not `toRealPath`

```java
Path storedTarget = Files.readSymbolicLink(link);
System.out.println(storedTarget);
```

This is a snippet inside a method; `link` must be a symbolic link, with `IOException` handled. In the example above, `storedTarget` can be relative `Path` `target.txt`. The API reads **the path stored in the link**, without chasing and verifying the final file. Conversely, `toRealPath()` (without `NOFOLLOW_LINKS`) requires the path to exist and resolves links per provider contract, potentially throwing `IOException`.

To describe a **lexically resolved target candidate** of a relative link, you can use:

```java
Path storedTarget = Files.readSymbolicLink(link);
Path lexicalTarget = storedTarget.isAbsolute()
        ? storedTarget
        : link.getParent().resolve(storedTarget).normalize();
```

This is a snippet inside a method, assuming `link.getParent() != null`. **Do not** treat `lexicalTarget` as the real path or a security check: symlinks can be nested multiple levels, modified concurrently, and `normalize()` only operates syntactically. For a link without a parent, choose a proper base path before resolving.

### 4.3. Support Cannot Be Inferred Solely from OS Name

On Windows, symlink creation permissions can depend on system configuration, process privileges, and target type; on Linux, parent directory permissions/providers can still block it; ZIP filesystems may not support it. Handle `FileSystemException`, `UnsupportedOperationException`, and actual exceptions rather than relying solely on `System.getProperty("os.name")`.

When creating hard links via `Files.createLink(link, existing)`, requirements for same filesystem/file store, permissions, and object type are also **optional/implementation-specific**.

## 5. `Files.copy`: Follows Source Symbolic Links by Default

Command:

```java
Files.copy(sourceLink, copyPath);
```

if `sourceLink` is a symbolic link pointing to an **existing regular file**, it copies **the content of the final target file** into a new file at `copyPath` by default. After copying:

- `Files.isSymbolicLink(copyPath)` is usually `false`.
- `Files.readString(copyPath)` returns the original file's content at the moment the copy succeeded.
- Changing `copyPath`'s content does not modify a hard link to the original file; do not confuse copying data with adding an alias.
- `sourceLink` and the original file remain in place.

Example:

```text
Before:
target.txt    ("original")
shortcut.txt  -> target.txt

Files.copy(shortcut.txt, copy-content.txt)

After:
target.txt       ("original")
shortcut.txt     -> target.txt
copy-content.txt ("original")     // regular file, not a symlink
```

**Case where the symlink's target is a directory:** `Files.copy` copies the pointed-to object by default, yet when the source is a **directory**, a single `copy` call creates only an **empty** target directory without copying the subtree. To copy an entire tree, use a traversal mechanism and a specific link policy.

**Case where the symlink is dangling:** by default, `copy` attempts to follow the link to a non-existent target, so it may throw `NoSuchFileException`/`IOException`. That differs from copying the **link entry** with `NOFOLLOW_LINKS`.

### 5.1. Copy Is Not a Transaction

Even with an ordinary source file, `Files.copy` is not guaranteed to be an atomic operation. When an `IOException` occurs, the destination file may already have been created with incomplete content or metadata. Do not treat "copy failed" as "destination definitely untouched."

If software needs reliable copies, design checksum/integrity checks, temporary files, cleanup/retry, and a suitable publish policy. `COPY_ATTRIBUTES` does not make copying atomic either.

## 6. `Files.copy` with `NOFOLLOW_LINKS`: Copying the Link Itself

When you want the copy to be a symbolic link rather than a file holding the target's content:

```java
Files.copy(sourceLink, destinationLink, LinkOption.NOFOLLOW_LINKS);
```

`LinkOption.NOFOLLOW_LINKS` implements `CopyOption`, so it can be passed to `Files.copy(Path, Path, CopyOption...)`. Per the Javadoc, if `source` is a symlink and the provider supports it, the call copies **the symlink itself**; it does not follow the target to copy content.

Example:

```text
Before:
work/
  target.txt
  shortcut.txt -> target.txt

Files.copy(shortcut.txt, copy-shortcut.txt, NOFOLLOW_LINKS)

After:
work/
  target.txt
  shortcut.txt      -> target.txt
  copy-shortcut.txt -> target.txt
```

Copying the link **does not duplicate the target file's content**. Two symlinks can point to the same existing target. If the target disappears, both links can become dangling.

### 6.1. Moving a Link to Another Directory Can Break Relative Targets

This is an error-prone scenario:

```text
Before:
data/
  target.txt
  links/
    a.txt -> ../target.txt

Copy a.txt to:
backup/a.txt -> ../target.txt
```

The path `../target.txt` in the new link is interpreted from **`backup/`**. If `backup/../target.txt` does not exist, the copied link will **be broken**, even though the original link works. Do not assume `Files.copy(..., NOFOLLOW_LINKS)` rewrites relative paths to "preserve logical meaning" in the new directory layout.

**Design choice:** if you want to preserve pointing to a real target after moving/copying to a new root, you need a link **rebasing** strategy: identify the target under a safe policy, construct a meaningful new path at the destination directory, verify provider/permissions, and avoid opening paths from untrusted input. Do not indiscriminately convert every link to an absolute path, as that can break portability when deploying to another machine.

### 6.2. `COPY_ATTRIBUTES` Is Not Guaranteed to Apply to Symlinks

```java
Files.copy(sourceLink, destinationLink,
        LinkOption.NOFOLLOW_LINKS,
        StandardCopyOption.COPY_ATTRIBUTES);
```

`COPY_ATTRIBUTES` attempts to copy file attributes as supported by the provider; when copying **the symlink itself**, the documentation notes that copying link attributes is implementation-specific and this option may be ignored. Never promise that timestamps, ACLs, user xattrs, or permissions will be preserved across all filesystems.

## 7. `REPLACE_EXISTING`: Distinguish Symlinks at the Destination

Suppose:

```text
target.txt ("original")
replace-me.txt -> target.txt
new-source.txt ("new")
```

Call:

```java
Files.copy(newSource, replaceMe, StandardCopyOption.REPLACE_EXISTING);
```

Per the `Files.copy` contract, if the **destination path** `replaceMe` is a symlink, **the link entry itself is replaced**, not the file `target.txt` that the link pointed to.

After success:

```text
target.txt      ("original")   // not modified by REPLACE_EXISTING
replace-me.txt  ("new")        // a regular file replacing the old symlink
new-source.txt  ("new")
```

This is a crucial point when distinguishing a **source symlink** from a **target symlink**. By default, a symlink at **source** is copied by following to its final content; yet when **overwriting a target path that is a symlink**, `REPLACE_EXISTING` replaces **the link entry at the target path**.

### 7.1. Without `REPLACE_EXISTING`?

When the destination path already exists, `Files.copy` fails by default (except in certain cases where source and target are the same file per contract). A `FileAlreadyExistsException` may be thrown. Do not call `Files.exists(target)` and then decide to copy unprotected, as state can change between the check and the copy.

### 7.2. Do Not Use `REPLACE_EXISTING` as a Security Sandbox

Although `REPLACE_EXISTING` has a clear rule for a target symlink **at the final entry**, the path can still contain **parent directories that are symlinks** or be altered during the operation. Permissions, root, filesystem provider, and TOCTOU races require system-level control. Never treat `REPLACE_EXISTING` as path-traversal protection.

### 7.3. Do Not Replace Directory-Pointing Symlinks with Directory-Deletion Logic

If the target path is a **non-empty directory**, `REPLACE_EXISTING` does not have authority to "wipe the tree" to replace it. Distinguish real directories from **symbolic links to directories**: a link entry can be replaced while the original directory remains intact. Recursive tree deletion is a separate operation requiring strict safety policies.

## 8. `Files.move`: Moves the Link Entry, Not the Target File

With a symlink source, calling:

```java
Files.move(oldLink, newLink);
```

**moves/renames the symlink itself**, not the file it points to. This is the default behavior; there is **no need** to pass `NOFOLLOW_LINKS` to `move`.

Example:

```text
Before:
target.txt
shortcut.txt -> target.txt

Files.move(shortcut.txt, moved-shortcut.txt)

After:
target.txt
moved-shortcut.txt -> target.txt
shortcut.txt no longer exists
```

If moving the link within **the same directory**, a relative target can remain valid. If moving **to a different directory**, the relative target will be interpreted from the new directory; the link can become dangling. **Moving a symlink does not automatically rebase its target path.**

### 8.1. `REPLACE_EXISTING` Option During `move`

```java
Files.move(oldLink, newLink, StandardCopyOption.REPLACE_EXISTING);
```

Allows replacing the destination entry if appropriate and supported by the provider; if the destination is a symbolic link, the documentation states it replaces **the destination symlink itself**, not the file it points to. If the destination is a non-empty directory, replacement must not be assumed to succeed.

**Do not assume a move succeeds if source/target reside on two different filesystems.** For cross-provider or cross-file-store moves, the operation may require copy/delete, with limitations on atomicity and rollback.

### 8.2. `ATOMIC_MOVE`: A Dedicated Goal with Specific Limitations

```java
Files.move(oldLink, newLink, StandardCopyOption.ATOMIC_MOVE);
```

`ATOMIC_MOVE` requests the filesystem to perform an **atomic file-system operation**. If unsupported in the specific case, it may throw `AtomicMoveNotSupportedException`. When this option is present, other options **are ignored per contract**, and behavior with an existing target can be **implementation-specific**.

Do not claim:

- Every filesystem supports atomic move.
- Moves across volumes/network providers are always atomic.
- Atomic move automatically syncs data and directories against all crash scenarios.
- Atomic move of a symbolic link automatically updates stored relative paths.
- A successful move means every file-reading application is immediately synchronized.

For critical data, design publishing atomicity, durability, and recovery policies suited to the **actual file store**.

### 8.3. If `move` Fails

Per the Javadoc, when a non-atomic move encounters an `IOException`, the state of source/target may be partially indeterminate: the file may have moved partially or attributes may not have finished transferring. For links, re-inspect **the specific entry** after an error rather than unconditionally retrying and overwriting other names.

## 9. `Files.delete` and `deleteIfExists`: Delete the Link, Not the Target

Command:

```java
Files.delete(link);
```

if `link` is a symbolic link, it deletes **the link entry itself**, **not** the final target file of the link. `Files.deleteIfExists(link)` follows the same rule while returning a boolean indicating whether the link entry existed.

```text
Before:
target.txt ("original")
shortcut.txt -> target.txt

Files.delete(shortcut.txt)

After:
target.txt ("original")
shortcut.txt does not exist
```

**Warning:** If an application calls `link.toRealPath()` and then `Files.delete(realTarget)`, it is requesting **deletion of the target**, no longer deletion of the symbolic link. This is a bug that can lead to severe data loss.

### 9.1. `deleteIfExists` with a Dangling Symlink

A broken link is still an **existing entry on the filesystem**, even though its target does not exist:

```java
Path dangling = root.resolve("dangling.txt");

System.out.println(Files.exists(dangling)); // May be false if target is absent
System.out.println(Files.exists(dangling,
        LinkOption.NOFOLLOW_LINKS));           // true if link entry exists
System.out.println(Files.deleteIfExists(dangling)); // true when link is deleted
```

This is a snippet inside a method with `Path root` declared and `dangling` genuinely a broken symlink, handling `IOException`. `Files.exists(path)` **follows links by default**; it returns `false` if the target cannot be confirmed. `Files.exists(path, NOFOLLOW_LINKS)` inspects the **final entry**, so it can return `true` for a broken symlink.

**You do not need to follow the target to delete a symbolic link.** If you want to clean up broken symlinks, identify entries using `Files.isSymbolicLink` or read attributes with `NOFOLLOW_LINKS`, then delete the entry's `Path` directly.

### 9.2. Deleting a Symlink to a Directory

If a symbolic link points to a **directory containing many files**, `Files.delete(link)` deletes the **link**, without recursively deleting the directory it points to. Conversely, `Files.delete(actualDirectory)` only succeeds when the directory is empty per filesystem rules; do not expect the delete API to be recursive.

### 9.3. Deletion Can Fail

Some OSes/providers disallow deleting open files, lack permissions, or hit races. `Files.delete` throws `IOException`; `deleteIfExists` does not turn every I/O error into `false`. Neither is guaranteed atomic across all filesystem activities. Always handle errors and avoid swallowing exceptions in critical data workflows.

## 10. Hard Links: Moving/Deleting One Name Is Not Deleting All Names

Creating a hard link when supported by the filesystem:

```java
Path original = Path.of("work", "target.txt");
Path alias = Path.of("work", "hard.txt");

Files.createLink(alias, original);
```

This is a snippet inside a method, assuming `original` exists; import `Files`/`Path` and handle `IOException`/unsupported errors. `Files.createLink` is an **optional operation**; most filesystems require links to a file to reside on the **same file store**. Some OSes restrict hard links to directories and require specific permissions.

When created successfully:

```java
System.out.println(Files.isSameFile(original, alias)); // usually true
```

`Files.isSameFile` is a real file-identity check, **different** from `Path.equals`. It may require I/O and throw `IOException`. Do not apply this assumption when source/target no longer exist or the provider does not supply hard-link semantics.

### 10.1. Deleting One Hard-Link Name

```java
Files.delete(original);
String stillThere = Files.readString(alias);
```

If `alias` remains a hard link to the same data, deleting `original` removes only **that directory entry name**; `alias` still allows reading the content. There is no "target-path stored in the link" concept like symbolic links.

Some systems only reclaim actual data once **no referencing names and no open handles remain**, per OS semantics. Do not deduce from `Files.exists(original) == false` that the data content is completely unavailable if other hard links remain.

### 10.2. Moving a Hard Link

`Files.move(alias, renamedAlias)` moves/renames **that directory entry**. Other hard-link names (if any) are not renamed automatically. If you want to check whether two paths refer to the same file after a sequence of operations, use `Files.isSameFile` as appropriate and handle races.

### 10.3. Copying a Hard Link

For `Files.copy(alias, another)`, the source is an **ordinary file via the `alias` name**, not a symlink. Normal data copying creates a separate destination file, **not preserving hard-link topology by default**. `NOFOLLOW_LINKS` does not turn a hard link into link metadata to copy like a symlink.

If a backup must **preserve hard-link relationships** to avoid duplicating data/preserve identity, you need a backup tool/format that understands hard links, checking file identity and destination filesystem capabilities; do not expect a simple `Files.copy` loop to preserve topology automatically.

### 10.4. Hard Link to a Symbolic Link Has Provider-Dependent Semantics

The `Files.createLink(link, existing)` Javadoc notes that if `existing` is a **symbolic link**, whether the hard link attaches to the symlink itself or to the target can be **platform-dependent**. Avoid relying on this behavior in portable code. The main example only creates hard links directly to **regular files**.

## 11. Complete Java 17+ Example Tested on Two Environments

The following program creates a private temporary directory, creates `target.txt`, and then:

1. **Attempts** to create a relative symbolic link. If permissions/provider disallow it, prints that the symbolic branch is skipped.
2. If allowed, tests default copy, copy with NOFOLLOW, move, delete, dangling link, and `REPLACE_EXISTING` when destination is a symlink.
3. Attempts to create a hard link. If available, tests same-file, deletes the original name, and renames the hard link.
4. Cleans up entries created inside **that temporary directory itself**; never touches project or user files.

Create **`LinkPolicyDemo.java`**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileSystemException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.DirectoryStream;

public class LinkPolicyDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("link-policy-demo-");
        Path target = root.resolve("target.txt");
        Files.writeString(target, "original", StandardCharsets.UTF_8);

        try {
            Path link = root.resolve("shortcut.txt");
            boolean symbolicSupported;
            try {
                Files.createSymbolicLink(link, Path.of("target.txt"));
                symbolicSupported = true;
            } catch (UnsupportedOperationException | FileSystemException
                     | SecurityException unsupported) {
                symbolicSupported = false;
            }

            System.out.println("symbolic links available = " + symbolicSupported);
            if (symbolicSupported) {
                Path copiedFile = root.resolve("copy-content.txt");
                Files.copy(link, copiedFile);
                System.out.println("default copy is symbolic = " +
                        Files.isSymbolicLink(copiedFile));
                System.out.println("default copy content = " +
                        Files.readString(copiedFile, StandardCharsets.UTF_8));

                Path copiedLink = root.resolve("copy-shortcut.txt");
                Files.copy(link, copiedLink, LinkOption.NOFOLLOW_LINKS);
                System.out.println("nofollow copy is symbolic = " +
                        Files.isSymbolicLink(copiedLink));
                System.out.println("nofollow target = " +
                        Files.readSymbolicLink(copiedLink));

                Path moved = root.resolve("moved-shortcut.txt");
                Files.move(link, moved);
                System.out.println("moved entry is symbolic = " +
                        Files.isSymbolicLink(moved));
                System.out.println("old entry removed = " +
                        !Files.exists(link, LinkOption.NOFOLLOW_LINKS));
                Files.delete(moved);
                System.out.println("delete link keeps target = " +
                        Files.readString(target, StandardCharsets.UTF_8).equals("original"));

                Path dangling = root.resolve("dangling.txt");
                Files.createSymbolicLink(dangling, Path.of("missing.txt"));
                System.out.println("dangling followed exists = " +
                        Files.exists(dangling));
                System.out.println("dangling nofollow exists = " +
                        Files.exists(dangling, LinkOption.NOFOLLOW_LINKS));
                System.out.println("dangling delete = " +
                        Files.deleteIfExists(dangling));

                Path replacement = root.resolve("replacement.txt");
                Files.createSymbolicLink(replacement, Path.of("target.txt"));
                Path source = root.resolve("source.txt");
                Files.writeString(source, "new", StandardCharsets.UTF_8);
                Files.copy(source, replacement, StandardCopyOption.REPLACE_EXISTING);
                System.out.println("replaced link now regular = " +
                        Files.isRegularFile(replacement, LinkOption.NOFOLLOW_LINKS));
                System.out.println("replacement kept original target = " +
                        Files.readString(target, StandardCharsets.UTF_8).equals("original"));
            } else {
                System.out.println("symbolic operations = skipped");
            }

            Path hard = root.resolve("hard.txt");
            boolean hardSupported;
            try {
                Files.createLink(hard, target);
                hardSupported = true;
            } catch (UnsupportedOperationException | FileSystemException
                     | SecurityException unsupported) {
                hardSupported = false;
            }
            System.out.println("hard links available = " + hardSupported);
            if (hardSupported) {
                System.out.println("hard link same file = " +
                        Files.isSameFile(hard, target));
                Files.delete(target);
                System.out.println("hard survives source deletion = " +
                        Files.readString(hard, StandardCharsets.UTF_8).equals("original"));
                Path renamed = root.resolve("renamed-hard.txt");
                Files.move(hard, renamed);
                System.out.println("moved hard retains data = " +
                        Files.readString(renamed, StandardCharsets.UTF_8).equals("original"));
            } else {
                System.out.println("hard link operations = skipped");
            }
        } finally {
            try (DirectoryStream<Path> entries = Files.newDirectoryStream(root)) {
                for (Path entry : entries) {
                    Files.deleteIfExists(entry);
                }
            }
            Files.deleteIfExists(root);
        }
    }
}
```

Compile and run on JDK 17+:

```bash
javac --release 17 LinkPolicyDemo.java
java LinkPolicyDemo
```

**Stdout verified on Linux with OpenJDK 21 compiled with `--release 17` and a filesystem supporting both link types:**

```text
symbolic links available = true
default copy is symbolic = false
default copy content = original
nofollow copy is symbolic = true
nofollow target = target.txt
moved entry is symbolic = true
old entry removed = true
delete link keeps target = true
dangling followed exists = false
dangling nofollow exists = true
dangling delete = true
replaced link now regular = true
replacement kept original target = true
hard links available = true
hard link same file = true
hard survives source deletion = true
moved hard retains data = true
```

**Stdout verified on a Windows environment with JDK 24, where the symlink creation attempt was disallowed while hard links worked:**

```text
symbolic links available = false
symbolic operations = skipped
hard links available = true
hard link same file = true
hard survives source deletion = true
moved hard retains data = true
```

In an environment **not supporting hard links or lacking hard link creation permissions**, the final branch can be:

```text
hard links available = false
hard link operations = skipped
```

Both symbolic and hard branches are **detected by attempting creation in a temporary file**, not hardcoded from OS name. In the demo, a `FileSystemException` during link creation is interpreted as "unable to create link in the test environment," **not proof that the provider permanently lacks the feature** — it could be permissions, policy, or storage errors. Other `IOException`s from copy/move/delete are still propagated; the code does not silently swallow data-loss errors. This is an educational program and not a race-hardened production link-management module.

### 11.1. Why Use `DirectoryStream` in `finally`?

The program knows it just created a **randomly named temporary directory** and created files/symlinks/hard links directly inside it. It iterates one level via `DirectoryStream` and deletes each **entry**, without recursively following symlinks to external directories. This suffices for cleanup in an **example with controlled directory contents**.

Do not copy this cleanup pattern to delete a user-supplied directory: an untrusted directory can be modified concurrently, contain symlinks, junctions/reparse points, or special names, and requires a dedicated design against races, path traversal, and accidental deletion.

### 11.2. Why Check Existence with `NOFOLLOW_LINKS` After Move?

After `Files.move(link, moved)`, the source symlink is gone. `Files.exists(link, NOFOLLOW_LINKS)` queries **the entry**, not the target file, fitting the goal of verifying the link name was moved. For broken symbolic links, not following the link is particularly important.

### 11.3. Why Does the Hard-Link Section Delete `target` Last?

All preceding symbolic tests needed `target.txt`. Only in the hard-link section does the program delete one original name and verify `hard.txt` remains readable. That order clearly isolates the effects of both link types without interfering with earlier results.

## 12. An Easily Forgotten Case: Destination Symlink vs Source Symlink Differ

On every copy/move, write down two questions:

1. **What is the source?** Regular file, symbolic link, hard link, or directory?
2. **What is the target `Path` currently?** Non-existent, regular file, symbolic link, or directory with contents?

If the source is a symlink:

```java
Files.copy(sourceLink, dest); // Follows link at source by default.
```

If the target `Path` is currently a symlink and you want to replace the entry:

```java
Files.copy(sourceFile, targetLink,
        StandardCopyOption.REPLACE_EXISTING); // Replaces entry at target.
```

Do not mix these two rules. On the security side, also check whether **the parents of source and target** contain symlinks; handling the final entry properly is insufficient to confirm all upper path components are trustworthy.

## 13. Walking the File Tree: Link Policy When Copying an Entire Directory

A single `Files.copy(dir, targetDir)` call **does not** copy child files. To copy a tree, traversal is needed, e.g. via `Files.walkFileTree` or a storage utility with an explicit policy.

### 13.1. `walkFileTree` Does Not Follow Symlinks by Default When Descending

```java
Files.walkFileTree(root, visitor);
```

This is an illustrative snippet with `Path root` and `FileVisitor<Path> visitor`. By default, `walkFileTree` **does not follow symbolic links**. When encountering a symlink pointing to a directory, the visitor does not automatically descend into the target tree through that symlink.

To follow symlinks during traversal, the API permits `FileVisitOption.FOLLOW_LINKS`, yet you must understand:

- **Link cycles** may be encountered.
- A `FileSystemLoopException` can be reported through the error callback.
- Traversal can exit the tree/root the user thought they were copying.
- Traversal does not become atomic or a snapshot in concurrent environments.
- On untrusted data, `FOLLOW_LINKS` can create permission and scope risks.

### 13.2. Trap: `walkFileTree` Does Not Follow, Yet `Files.copy` Follows by Default

Suppose the visitor does not enter symbolic links, yet inside `visitFile(Path file, ...)` it calls:

```java
Files.copy(file, destination);
```

If `file` is a symbolic link, **`Files.copy` follows the source link by default** to copy the target. Therefore, traversal policy and copy policy **must be coordinated**.

If the goal is "backup preserving symlinks in the tree," the link-handling branch needs:

```java
Files.copy(file, destination, LinkOption.NOFOLLOW_LINKS);
```

This is an illustrative snippet, usable only when `source` `Path` is known to belong to the copied tree and the destination provider supports symlinks. You must also recompute **relative targets** when source and destination directory roots differ, and handle existing-file conflicts, metadata, and cleanup.

If the goal is "backup real data by following links," follow links only **under controlled checks** within permitted boundaries, with cycle and depth-limit policies.

### 13.3. Deleting an Entire Tree Does Not Automatically Follow Links

With `walkFileTree` not following symbolic links by default, a visitor can call `Files.delete(file)` on a symlink entry and delete only the link. However, if you enable `FOLLOW_LINKS` or manually resolve targets via `toRealPath` before deleting, the consequences can differ. Traversing/deleting trees from untrusted paths requires a **dedicated security review**; adding `NOFOLLOW_LINKS` in one spot is not enough.

## 14. Link Attributes and the `COPY_ATTRIBUTES` Policy

`StandardCopyOption.COPY_ATTRIBUTES` is a request to attempt copying metadata:

```java
Files.copy(source, destination,
        StandardCopyOption.COPY_ATTRIBUTES);
```

For regular files, the Javadoc notes that copying attributes beyond minimal information is **platform- and filesystem-dependent**. When the source is a symbolic link copied with `NOFOLLOW_LINKS`, the provider may **ignore `COPY_ATTRIBUTES`** for the symlink itself.

Do not assume the following data is always preserved:

- Owner, group, POSIX mode, ACLs.
- Timestamps with exact source nanosecond precision.
- User-defined extended attributes.
- File identity or hard-link topology.
- DOS flags, alternate data streams, or remote filesystem metadata.

If business requirements **mandate** preserving certain metadata, check view support, **read back** after copying, and reject publishing the copy as valid when required metadata was not preserved.

### 14.1. Checking Entry Type with `LinkOption`

```java
boolean isLink = Files.isSymbolicLink(path);

boolean followedRegular = Files.isRegularFile(path);
boolean entryRegular = Files.isRegularFile(path,
        LinkOption.NOFOLLOW_LINKS);
```

This is a snippet inside a method with `Path path`. `Files.isRegularFile(path)` follows symbolic links by default when possible, so a symlink to a regular file can be reported as a regular file. Use `NOFOLLOW_LINKS` to query the entry itself. Both `exists` and type-checking methods can return `false` when status cannot be determined; if you need the error reason, use `Files.readAttributes` with `IOException` handling.

## 15. Security: Symlink Traversal, TOCTOU, and Out-of-Root Operations

A symlink can point outside the allowed directory:

```text
allowed/
├── safe.txt
└── shortcut.txt -> ../../outside/secret.txt
```

If an application receives `allowed/shortcut.txt` and calls `Files.copy(link, dest)` with default settings, it can **read data outside `allowed/`** if the process has permission, even though the symlink's name sits inside `allowed/`.

Likewise, `normalize()` only resolves `.` and `..` names by **lexical path**; it does not resolve symbolic links to prove the real file resides under root.

### 15.1. Explicitly Define Policies for Untrusted Input

A policy for an upload/backup application might be:

- **Disallow symbolic links** in the source area: detect with `Files.isSymbolicLink` or NOFOLLOW attributes before opening, and continue guarding against races.
- **Preserve symbolic links without following targets:** copy entries with NOFOLLOW and evaluate target-paths if destination directories change.
- **Follow only links pointing inside an allowed root:** verify the real target and use operations safe against concurrent changes; do not rely on a single string-prefix check.
- **Forbid hard links to data outside ownership scope** if required by the threat model: hard links can reach the same data through a name inside root.
- **Do not delete files via canonical target paths** when business logic only intends to delete a link entry.

Policies must tie into **process privileges, ACLs, filesystem provider, and folder ownership**. If the system lets users modify directories during processing, there is a *time-of-check/time-of-use (TOCTOU)* risk: after calling `Files.isSymbolicLink(path)`, the entry can be swapped with another entry before `Files.copy` or `Files.delete`.

### 15.2. `SecureDirectoryStream` and Handle-Based Operations

`SecureDirectoryStream<Path>` provides operations relative to an open directory handle, helping mitigate certain races when supported by the provider. This is a current NIO.2 option, yet **is not guaranteed on all filesystems**; high-security applications must design around actual capabilities and handle fallbacks safely.

```java
try (DirectoryStream<Path> stream = Files.newDirectoryStream(dir)) {
    if (stream instanceof SecureDirectoryStream<?>) {
        System.out.println("Secure directory operations are available");
    }
}
```

This is a snippet inside a method with imports `DirectoryStream`, `SecureDirectoryStream`, `Files`, `Path`; the result **depends on the provider**. Receiving this stream type does not automatically protect external operations that still use arbitrary `Path`/resolve calls.

### 15.3. Do Not Turn Link Deletion into Content Deletion

If a user asks to "delete shortcut," operate on the **shortcut `Path`**, not on the target after `toRealPath()`. With hard links, deleting a hard-link name is not the same as deleting a "file copy"; the data may remain accessible via another name. Therefore, UIs and APIs should use unambiguous terminology: **delete link**, **delete filename entry**, and **delete data copy** are distinct intents.

## 16. Differences Across Windows, Linux, macOS, and `FileSystem` Providers

| Factor | Consequence when handling links |
| --- | --- |
| Symlink creation permissions | Windows may require privilege/configuration conditions; Linux/macOS also need filesystem permissions and provider support |
| Hard links | Usually confined to the same filesystem/store; some providers lack support; directory hard links may be restricted |
| Relative symlinks | Target path is relative to the link's parent directory; moving the link elsewhere can break it |
| Directory symlinks / junctions | Windows has various reparse points; do not equate all link types with portable symbolic-link APIs |
| Case sensitivity | Depends on volume/provider; affects how target names resolve |
| Cross-filesystem copy | Copying a symlink can fail if destination lacks support; file attributes may be lost |
| Cross-filesystem move | Not atomic by default; may fail or require copy/delete depending on provider |
| Open file deletion | Some OSes disallow deleting files held open by a process |
| Permissions/ACLs | Creating/copying/moving/deleting links vs targets can require different permissions |

Use `Path` and `Files` rather than manually concatenating `/` or `\` paths. However, **a shared API does not mean every file store shares identical semantics**. Unit tests should run on the deployment environment's actual filesystem, not solely rely on a single development machine's results.

If a source `Path` belongs to a ZIP/remote `FileSystem` and the destination belongs to a different provider, do not convert `source.toString()` into `Path.of(...)` assuming filesystem identity is preserved. Every `Path` belongs to a provider; `Files.copy` supports cross-provider copying under certain contracts, yet does not guarantee preserving link topology/metadata.

## 17. Errors and Exceptions to Handle

| Case | Common exception/behavior | What to do |
| --- | --- | --- |
| Symlink creation forbidden/unsupported | `UnsupportedOperationException`, `FileSystemException`, or permission error | Report inability to create; do not silently substitute a copy if policy requires a symlink |
| Hard link creation unsupported or cross-file-store | `UnsupportedOperationException`/`IOException` | Change strategy or report error; do not assume link succeeded |
| Reading target of non-symlink `Path` | `NotLinkException` (optional specific exception)/`IOException` | Verify entry type when needed; handle races |
| Default copy of symlink when target is missing | `NoSuchFileException`/`IOException` | Consider NOFOLLOW if intending to copy the link entry |
| Copying to existing target without REPLACE | `FileAlreadyExistsException` (optional specific exception) | Decide explicit overwrite policy |
| Using NOFOLLOW when destination provider lacks link support | `IOException` or unsupported | Do not pretend creation succeeded |
| Move requiring atomic when unsupported | `AtomicMoveNotSupportedException` | Fail or fall back with an explicit consistency policy |
| Deleting disallowed file/directory | `AccessDeniedException`/`IOException` | Report error/reject per policy; never delete another item instead |
| Link/target disappears between check and I/O | `NoSuchFileException`/`IOException` | Handle races; avoid blind overwrite retries |
| Link target forms a cycle | `FileSystemLoopException` during appropriate traversal/real-path calls | Enforce depth limits and cycle-handling policy |
| Non-empty destination directory | `DirectoryNotEmptyException`/`IOException` | Do not treat `REPLACE_EXISTING` as recursive deletion |

Several exceptions are documented by Javadoc as **optional specific exceptions**: do not claim every provider throws the exact same subclass. `IOException` is the error class that must be propagated/logged with sufficient context. If an operation fails after partially modifying the filesystem, inspect actual state before retrying.

## 18. Decision Policies to Adopt in Applications

### 18.1. Want to Create a **Real Data Copy** from a Symlink

Use `Files.copy(link, destination)` knowing that **it follows the source link by default**. Perform this only when the target file is within allowed scope, size/permissions are valid, and partial-copy errors are handled.

### 18.2. Want to Back Up **the Symlink Structure Itself**

Use `Files.copy(link, destination, NOFOLLOW_LINKS)` if the destination provider supports it, then evaluate whether the **relative target** remains valid after changing location. For tree backups, keep traversal and copy policies consistent.

### 18.3. Want to **Rename a Shortcut**

Use `Files.move(link, renamedLink)` on the **link `Path`**, without resolving the target. If the containing directory changes, re-verify the relative target path.

### 18.4. Want to **Delete a Shortcut** While Keeping the Original File

Use `Files.delete(link)` or `Files.deleteIfExists(link)`. When handling dangling links, query the entry with `NOFOLLOW_LINKS` or `Files.isSymbolicLink`.

### 18.5. Want to Replace an **Existing Destination That Is a Symlink**

Use `REPLACE_EXISTING` intentionally; the Javadoc specifies replacing the destination link entry, **not the file the link points to**. Guard against parent symlinks and races.

### 18.6. Want to Preserve **Hard-Link** Relationships During Backup

A single file-copy command cannot preserve multiple names pointing to the same object. You need a backup mechanism that detects file identity/hard-link topology and restores with verification, or accept that copied files are independent data copies.

## 19. Common Misconceptions

**1. "Default symlink copy creates another symlink."** False. By default it copies the **final target file**; `NOFOLLOW` copies the link entry.

**2. "`NOFOLLOW_LINKS` applies to `Files.move` just like `Files.copy`."** No need to rely on that option: moving a symbolic link **always moves the link itself** by contract.

**3. "Deleting a symlink loses the real file."** False for `Files.delete(link)`, yet **can** lose the real file if the application resolves the target itself and deletes the wrong `Path`.

**4. "`Files.exists(link)` `false` means the link name does not exist."** False for broken symlinks; use `NOFOLLOW_LINKS`.

**5. "If the copied symlink exists, it will point to the original file."** Not certain; a relative target can break after copying to another directory.

**6. "`REPLACE_EXISTING` overwrites the final target of a destination symlink."** False. When the **target path is a symlink**, it replaces the link entry.

**7. "`Files.copy` on a directory copies all child files too."** False. By default it only creates an empty target directory.

**8. "`COPY_ATTRIBUTES` preserves all metadata of a symlink."** No; copying link attributes depends on the provider.

**9. "`Files.move` with `ATOMIC_MOVE` succeeds on every volume."** No. It may throw `AtomicMoveNotSupportedException`.

**10. "Atomic move automatically fixes relative symlink paths."** No; verify the target-path after changing the parent.

**11. "A hard link is just a symlink that does not follow its target."** False. A hard link is another name for the same data object.

**12. "Deleting the original name deletes data even if hard links remain."** Usually false; data remains accessible through the remaining name.

**13. "`Files.copy` on a hard link preserves the hard-link relationship."** Not guaranteed; copying normally creates an independent destination file.

**14. "Hard links across multiple volumes are always supported."** No; usually requires the same `FileStore`.

**15. "`Files.createLink(existing symlink)` always hard-links the target."** No; behavior when `existing` is a symlink is platform-dependent.

**16. "`walkFileTree` does not follow links, so `Files.copy` inside the visitor will not follow either."** False: the two APIs have **independent policies**.

**17. "`FOLLOW_LINKS` during traversal is always safe."** No: it can follow links outside root or hit cycles.

**18. "`normalize + startsWith(root)` proves all file I/O stays inside root."** No: symlinks and TOCTOU races are not addressed.

**19. "Being able to create a symlink means every process can read it."** No; permissions, target availability, and provider affect access.

**20. "Seeing an `IOException` means copy/move touched nothing on the filesystem."** No; the operation may have partially created/written data.

## 20. Code Review Checklist

- [ ] Is the source a regular file, symlink, directory, or hard link? Is the entry type checked properly?
- [ ] If the source is a symlink, do you want to copy **target content** or the **link entry**?
- [ ] Was `NOFOLLOW_LINKS` chosen appropriately for `Files.copy` if preserving the symlink is required?
- [ ] When copying/moving a link to another directory, is its **relative** target-path still valid?
- [ ] If the destination path exists, is `REPLACE_EXISTING` intentional and is it clear **which entry** it replaces?
- [ ] Are source links and target links distinguished on the two sides of `Files.copy`?
- [ ] If move needs to be atomic, are unsupported `ATOMIC_MOVE` and existing targets handled?
- [ ] If copy fails midway, are cleanup, state inspection, and safe retry handled?
- [ ] When deleting a link, is the entry `Path` itself used rather than mistakenly deleting the target via `toRealPath()`?
- [ ] Is `exists(..., NOFOLLOW_LINKS)` used when detecting dangling entries?
- [ ] If hard links remain, is it understood that deleting one name does not necessarily delete the data?
- [ ] If backup needs hard-link topology, is there a dedicated identity detection/restoration mechanism?
- [ ] When copying a tree, do `walkFileTree` and `Files.copy` share consistent follow/nofollow policies?
- [ ] Are link follows bounded to avoid cycles and escaping root?
- [ ] Are parent directory symlinks/junctions and TOCTOU races evaluated in the threat model?
- [ ] Are `FileAlreadyExistsException`, `NoSuchFileException`, and `IOException` distinguished when needed?
- [ ] Are tests run on real target filesystems/volumes/permissions (Windows, Linux, remote, ZIP if used)?
- [ ] Is missing metadata/ACLs/user attributes handled when `COPY_ATTRIBUTES` cannot preserve them?
- [ ] Are link tests run inside temporary directories with cleanup scoped strictly to the application's test items?
- [ ] Are "delete link," "delete data," "copy target," and "preserve link" clearly documented in the API/UI?

## 21. Self-Check Questions

**1.** What does `Files.copy(symbolicLink, dest)` copy by default? — **The content of the final object the link points to**, not the link entry.

**2.** How do you copy the symbolic link itself? — Use `Files.copy(link, dest, LinkOption.NOFOLLOW_LINKS)` when supported by the provider.

**3.** Does `Files.move(link, newPath)` move the target file? — **No**, it moves the link entry.

**4.** Does `Files.delete(link)` delete the target file's content? — **No**, it deletes the link entry.

**5.** If a link is dangling, what can `Files.exists(link)` return? — **`false`**, because it follows the link by default.

**6.** How do you check whether a dangling link's name still exists? — `Files.exists(link, NOFOLLOW_LINKS)` or inspect with `Files.isSymbolicLink`.

**7.** Can a dangling symlink be deleted? — **Yes**, via `Files.delete/IfExists` on the link entry if provider/permissions allow.

**8.** What does `REPLACE_EXISTING` do when the destination is already a symlink? — Replaces **the symlink entry itself**, without overwriting the symlink's target.

**9.** Where is a relative target interpreted from? — From **the directory containing the symlink**.

**10.** Is a symlink copied/moved to another directory guaranteed to still point properly? — **No**, a relative target may become dangling.

**11.** Does `readSymbolicLink(link)` always return the real canonical target? — **No**, it returns the path stored inside the link, which may be relative and non-existent.

**12.** What object does `Files.createLink(hard, file)` create? — A **hard link**: another name to the same file when supported by the filesystem.

**13.** Does deleting `file` after creating a hard link cause `hard` to lose data? — Normally **no**; it remains accessible via `hard`.

**14.** Does a hard link have a `storedTargetPath` like a symlink? — **No**.

**15.** Does `Files.copy(hard, dest)` preserve hard-link topology by default? — **No**.

**16.** Does `COPY_ATTRIBUTES` guarantee a symlink's ACLs/user xattrs are copied? — **No**, it depends on the provider.

**17.** Does `Files.copy(directory, dest)` copy recursively? — **No**, it only creates an empty destination directory.

**18.** Does `walkFileTree(root)` follow directory symlinks by default? — **No**.

**19.** If a `walkFileTree` visitor calls `Files.copy(link, dst)` with no options, does it follow the source link? — **Yes**, because `Files.copy`'s default policy follows links.

**20.** Does `ATOMIC_MOVE` always work when source and target are on different volumes? — **No**, it may not be supported.

**21.** Is `normalize()` enough to prevent symlink traversal/races? — **No**.

**22.** In a "delete shortcut while keeping the file" workflow, should you call `delete(link.toRealPath())`? — **No**, that would target the real file.

## Current Official Documentation

- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `copy`, `move`, `delete`, `deleteIfExists`, `createSymbolicLink`, `readSymbolicLink`, `createLink`, `exists`, `isSymbolicLink`, `isSameFile`, `walkFileTree`.
- [Java SE 17 — LinkOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/LinkOption.html): `NOFOLLOW_LINKS` and its role in `CopyOption`/`OpenOption`.
- [Java SE 17 — StandardCopyOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/StandardCopyOption.html): `REPLACE_EXISTING`, `COPY_ATTRIBUTES`, `ATOMIC_MOVE`.
- [Java SE 17 — Path](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): `resolve`, `getParent`, `normalize`, `toRealPath`, and path semantics.
- [Java SE 17 — FileVisitOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileVisitOption.html): `FOLLOW_LINKS` in file tree traversal.
- [Java SE 17 — SecureDirectoryStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SecureDirectoryStream.html): directory-handle operations on supporting providers to reduce certain races.

**Takeaway:** **`Files.copy` follows source symlinks by default**, **`Files.copy(..., NOFOLLOW_LINKS)` copies the link itself**, while **`Files.move` and `Files.delete` act on the link entry itself** without operating on the target automatically. **`REPLACE_EXISTING` on a destination path that is a symlink replaces the destination link itself**. For hard links, multiple names can point to the same data so deleting one name does not necessarily delete the data. Always verify scope, provider/permissions, relative targets, non-atomicity, and symlink traversal/race risks before copying, moving, or deleting.