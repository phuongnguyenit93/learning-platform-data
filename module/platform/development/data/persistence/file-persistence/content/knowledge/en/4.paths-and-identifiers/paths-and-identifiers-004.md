# Distinguishing Path Normalization and Real Path Resolution

In Java, a `Path` describes the name and structure of a path. The `Path` object itself does not prove that a file exists, does not identify where the data actually resides, and does not guarantee the path lies inside a directory permitted by the application. Three operations that are frequently confused are **path normalization** (`normalize()`), **conversion to an absolute path** (`toAbsolutePath()`), and **real path resolution** (`toRealPath()`).

They solve three different problems. `normalize()` collapses redundant components syntactically. `toAbsolutePath()` prepends the current working directory when a path is still relative. `toRealPath()` accesses the file system to resolve the path to the actual entry, following symbolic links by default and requiring the path to be resolvable.

Distinguishing these operations properly helps applications construct stable paths, verify storage boundaries, avoid errors in the presence of symbolic links, and reduce path traversal risks when handling user-supplied file names.

## Paths Are Structures, Not Just Strings

Do not treat paths as arbitrary character strings. Java represents paths using `Path`, while `FileSystem` and `FileSystemProvider` determine syntax, separators, and how file system operations work.

```java
Path path = Path.of("data", "customers", "customer-42.json");
System.out.println(path.getFileName());
System.out.println(path.getParent());
System.out.println(path.getRoot());
```

On Unix systems, the separator is typically `/`. On Windows, paths may have a drive letter such as `C:\` or a UNC form such as `\\server\share`. Do not manually combine paths by concatenating strings with `/` or `\\`; use `Path.resolve`, `getParent`, and the corresponding APIs.

Relative paths are interpreted against a contextual root directory. For typical Java applications, `toAbsolutePath()` usually uses the process's current working directory. This directory can differ from the directory containing the JAR file or source code. Therefore, do not assume relative paths always start from the application's installation location.

## Path Normalization with `normalize()`

`Path.normalize()` performs a syntactic transformation on a path's components. It removes `.` components and collapses ordinary name pairs with `..` when possible. The method does not need to read directories or inspect files on disk.

```java
Path input = Path.of("data", "customers", "..", "./orders", "order-7.json");
Path normalized = input.normalize();

System.out.println(input);
System.out.println(normalized);
```

The result is collapsed into a syntactically equivalent form, such as `data/orders/order-7.json`. However, `normalize()` does not confirm whether `data`, `orders`, or `order-7.json` exist.

Key points to remember:

- Performs no metadata reads or existence checks on the file system.
- Does not resolve symbolic links.
- Does not convert a relative path into an absolute path.
- Does not guarantee the result lies within a given root directory.
- Does not verify read/write permissions or entry type (file vs. directory).

`normalize()` is useful for stripping redundant path components before comparison or building child paths. Yet it only processes name structure according to the provider's syntax.

### Why Do Symbolic Links Make Normalization Sensitive?

Suppose the current directory contains a symbolic link `shortcut` pointing to `/srv/app/data/archive`. The path `shortcut/../settings.json` may be resolved by the operating system by first following `shortcut`, then moving up to the parent directory of the link's target. Meanwhile, `normalize()` collapses the sequence to `settings.json` based solely on name components without knowing `shortcut` is a symbolic link.

Consequently, syntactic normalization can produce a path different from the object the operating system will access when resolving the original path. When a path might contain symbolic links, do not use `normalize()` as a substitute for file system checks.

## Converting to an Absolute Path with `toAbsolutePath()`

`Path.toAbsolutePath()` converts a relative path into an absolute path by combining it with the current working directory according to the provider's rules. If the path is already absolute, the method typically returns that absolute path.

```java
Path relative = Path.of("data", "settings.json");
Path absolute = relative.toAbsolutePath();

System.out.println(absolute);
```

An absolute path has a root or volume root appropriate for the operating system. For example, on Windows the result might start with `C:\...`; on Unix it typically starts with `/...`.

Crucially, `toAbsolutePath()` is not equivalent to `toRealPath()`:

- It does not require the final target to exist.
- It does not verify that all directory components exist.
- It does not resolve symbolic links by default.
- It does not remove `.` or `..` components; if syntactic collapsing is needed, you can chain `normalize()`.

The two operations can be combined when you need a syntactically collapsed absolute path:

```java
Path absoluteNormalized = Path.of("data", "..", "config", "app.json")
    .toAbsolutePath()
    .normalize();
```

The result is still only a syntactically normalized absolute path. It is not proof that the real path exists or lies inside a safe storage area.

## Resolving the Real Path with `toRealPath()`

`Path.toRealPath()` accesses the file system and returns the real path of a resolvable entry. By default, the method follows symbolic links, eliminates redundant components, and produces an absolute path. If the path does not exist or cannot be resolved due to permissions or file system errors, the method throws `IOException` or an appropriate subclass.

```java
Path requested = Path.of("data", "current", "settings.json");
Path real = requested.toRealPath();

System.out.println("Requested path: " + requested);
System.out.println("Real path: " + real);
```

If `data/current` is a symbolic link pointing to another directory, `real` reflects the path after resolving the link. Thus, `toRealPath()` is useful when you need to know where a path currently leads on the file system.

### Not Following Symbolic Links with `NOFOLLOW_LINKS`

`toRealPath()` accepts `LinkOption` arguments. Passing `LinkOption.NOFOLLOW_LINKS` requests resolution without following symbolic links according to the provider's policy. This is useful when you want to inspect the link entry itself rather than the target it points to.

```java
Path linkEntry = Path.of("data", "current");

Path pathFollowingLinks = linkEntry.toRealPath();
Path pathWithoutFollowingLinks = linkEntry.toRealPath(
    LinkOption.NOFOLLOW_LINKS
);
```

The two results can differ when `linkEntry` is a symbolic link. If the path entry does not exist or has a dangling link, behavior and errors must be handled according to the API and provider. Do not assume that `NOFOLLOW_LINKS` causes every path component to be treated as an independent entry in all platform scenarios.

### Comparing the Three Operations

| Criterion | `normalize()` | `toAbsolutePath()` | `toRealPath()` |
|---|---|---|---|
| Goal | Collapse path syntax | Create an absolute path | Resolve the real entry on the file system |
| Reads file system | No | Does not need to inspect target | Yes |
| Requires target to exist | No | No | Usually yes |
| Symbolic link handling | Does not resolve | Does not resolve by default | Follows links by default |
| Absolute result | Not guaranteed | Yes | Yes |
| Checks access permissions | No | No | May fail if permissions are insufficient |
| Suitable for checking real storage boundary | Insufficient | Insufficient | Useful, but still must handle race conditions |

## Common Sequence of Operations

An application can combine operations depending on its goal:

```java
Path configured = Path.of("data", "customers", "..", "orders");

// Step 1: collapse syntactic components.
Path normalized = configured.normalize();

// Step 2: create an absolute path against the working directory.
Path absolute = normalized.toAbsolutePath();

// Step 3: only when needing to confirm the real entry exists, resolve on disk.
Path real = absolute.toRealPath();
```

Not every application needs all three steps. If the target does not yet exist because the application is about to create a new file, `toRealPath()` on that path itself will fail. In that case, verify that the parent directory exists and is resolvable, then create the child entry using a controlled procedure.

## A Normalized Path Does Not Mean the Same File

Two paths can differ as strings yet still point to the same object. For example:

- `data/./orders.json` and `data/orders.json` can collapse to the same syntactic path.
- `data/current.json` may be a symbolic link to `data/versions/v2.json`.
- `data/orders-copy.json` may be a hard link to `data/orders.json`.
- On some file systems, uppercase and lowercase in names may be handled case-insensitively; on others, they are distinct names.

Do not use string comparison to determine whether two paths refer to the same object. When both entries are accessible, use `Files.isSameFile`:

```java
Path first = Path.of("data", "orders.json");
Path second = Path.of("data", "orders-copy.json");

if (Files.isSameFile(first, second)) {
    System.out.println("Both paths identify the same file");
}
```

`Files.isSameFile` can inspect symbolic links and hard links according to the file system's capabilities. The method can throw `IOException` if it cannot determine sameness. It requires accessing the file system, so it cannot be used as a pure comparison for two nonexistent paths.

`BasicFileAttributes.fileKey()` can also provide an entry identifier key if the provider supports it. This value is opaque, may be `null`, and should not be treated as a persistent ID across restarts, across file systems, or after a file is replaced.

## Using Paths in Java Applications

### Constructing Child Paths with `resolve()`

`resolve()` appends a component or another path onto a base path. If the argument is an absolute path, the result may be that absolute argument itself rather than sitting under the base directory. Therefore, when accepting paths from users, never assume `root.resolve(input)` always keeps the result inside `root`.

```java
Path root = Path.of("data");
Path child = root.resolve("customers/customer-42.json");
```

For a simple ID, validate the ID format before using it as a file name:

```java
String id = "customer-42";
if (!id.matches("[A-Za-z0-9_-]{1,64}")) {
    throw new IllegalArgumentException("Invalid ID");
}

Path file = root.resolve(id + ".json");
```

This is an illustrative allowlist for a specific ID rule. The actual rule must match business ID formats and should still be paired with path checks after resolving.

### Comparing a Child Path Against a Root Directory

`Path.startsWith(Path)` compares by path components, unlike `String.startsWith`. For example, the string `C:\data-backup\x` starts with `C:\data`, yet it is not a child path of the `C:\data` directory in terms of component structure.

```java
Path root = Path.of("C:/app/data").toAbsolutePath().normalize();
Path candidate = root.resolve(userSuppliedName).normalize();

if (!candidate.startsWith(root)) {
    throw new SecurityException("Path lies outside the data directory");
}
```

This check blocks many directory-escape attempts using `..` and absolute paths. However, it is only a syntactic check. If a component inside `root` is a symbolic link pointing outside, the path can still escape the storage area when the OS resolves the link.

In addition, `Path.startsWith` is only meaningful between paths compatible with the same provider and path rules. Avoid comparing a `Path` from one provider with a path created from another provider.

## Verifying the Real Path Before Access

If the target already exists, the application can resolve both the root and the candidate and compare them:

```java
Path rootReal = configuredRoot.toRealPath();
Path candidateReal = rootReal.resolve(userSuppliedName).toRealPath();

if (!candidateReal.startsWith(rootReal)) {
    throw new SecurityException("Real target lies outside the data directory");
}
```

This example illustrates the principle, though `userSuppliedName` must be validated as a relative path according to application policy. If it is an absolute path, `resolve()` can ignore `rootReal`; the subsequent `startsWith` check must then reject paths outside the root.

For a new file that does not yet exist, `toRealPath()` cannot be called on the file itself. You can resolve the parent directory and then construct the final name:

```java
Path rootReal = configuredRoot.toRealPath();
Path candidate = rootReal.resolve(userSuppliedName).normalize();
Path parent = candidate.getParent();

if (parent == null) {
    throw new SecurityException("Missing parent directory");
}

Path parentReal = parent.toRealPath();
if (!parentReal.startsWith(rootReal)) {
    throw new SecurityException("Parent directory lies outside the data area");
}

Path target = parentReal.resolve(candidate.getFileName());
```

This snippet needs additional checks ensuring the input is a relative path, non-empty, has a valid final name, and does not alter directory structure unexpectedly. It also assumes the parent directory already exists. If parent directories must be created, create them step by step within the controlled region and then re-resolve and verify.

## Path Traversal and Symbolic Links

Path traversal occurs when input causes an application to access a location outside the permitted directory. An input like `../../secrets.txt` can escape the data directory after path joining. Symbolic links introduce another scenario: the path appears to be inside the root, but one of its components points to an external location.

For example, suppose an application accepts uploaded files into `uploads/`. If someone can make `uploads/avatar.png` a symbolic link pointing to `C:\private\credentials.txt` or `/etc/some-file`, a write along that path can overwrite the link's target.

Prevention principles:

- Accept IDs or file names using an explicit allowlist; avoid accepting arbitrary paths when business logic only needs a file name.
- Use `Path.resolve()` and `Path.startsWith()` to check component structure after syntactic normalization; do not use string checks.
- For existing entries, use `toRealPath()` to verify the location after resolving symbolic links.
- Decide explicitly whether the application permits symbolic links inside the data directory. When disallowed, check link entries with `NOFOLLOW_LINKS` and enforce the policy consistently across open, write, delete, and traversal operations.
- Restrict write permissions on directories so untrusted users cannot replace name entries or parent directories.
- Do not assume a single path check protects all subsequent operations.

## TOCTOU Risk: Paths Can Change After Checking

TOCTOU (time of check to time of use) is a bug that occurs when the state at check time differs from the state at use time. For instance, an application calls `toRealPath()` to verify a path lies inside a safe directory. Immediately afterward, another process with write permission on the directory swaps a symbolic link or renames a directory into a link. When the application opens the path, it may access a different entry than the one it just checked.

Therefore, the sequence `normalize()`, `toRealPath()`, checking `startsWith()`, and then `Files.newOutputStream()` does not automatically form an atomic transaction. Each step can observe a different file system state.

For directories that other processes may modify concurrently, consider:

- Configuring directory permissions so only trusted processes can create, delete, or replace name entries.
- Using creation operations with the `CREATE_NEW` option when needing to guarantee an existing entry is not overwritten.
- Using `LinkOption.NOFOLLOW_LINKS` in supporting APIs when policy requires not following symbolic links; note that the option applies per each API's contract.
- Considering `SecureDirectoryStream` if the provider supports it. This API allows operations relative to an already-open directory and can reduce risks from certain path changes between checking and using.
- If the provider does not support safe relative operations, restrict directory modification permissions and design the storage area so untrusted actors cannot race on write permissions.

`SecureDirectoryStream` is not supported by every provider. You can check by testing whether the `DirectoryStream` object implements this interface; do not assume every default file system provides it.

## Example: Creating a New File with Name Controls

The following example accepts only a simple ID, verifies the root directory, and creates a new file if the name does not yet exist:

```java
Path rootReal = configuredRoot.toRealPath();

if (!id.matches("[A-Za-z0-9_-]{1,64}")) {
    throw new IllegalArgumentException("Invalid ID");
}

Path target = rootReal.resolve(id + ".json").normalize();
if (!target.startsWith(rootReal)) {
    throw new SecurityException("Path lies outside root");
}

try (SeekableByteChannel channel = Files.newByteChannel(
        target,
        Set.of(StandardOpenOption.CREATE_NEW,
               StandardOpenOption.WRITE,
               LinkOption.NOFOLLOW_LINKS))) {
    ByteBuffer buffer = ByteBuffer.wrap(jsonBytes);
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
}
```

The example assumes the root directory and access permissions are safely configured, `id` has been validated against business rules, and the provider supports the options used. `CREATE_NEW` requires creating a new entry and fails if the name already exists; `NOFOLLOW_LINKS` requests not following symbolic links per the provider's contract. This demonstrates new file creation, not a complete atomic write workflow for critical data. For high-durability data, temporary files, content verification, `force`, safe replacement, and appropriate locking/recovery mechanisms are still needed.

## Common Mistakes

| Error-prone approach | Why it is insufficient | Better approach |
|---|---|---|
| Using `normalize()` to conclude a file is inside root | Does not resolve symbolic links | Check real path when entry exists and control directory permissions |
| Using `String.startsWith()` | Can mistake `data-old` for a subdirectory of `data` | Use `Path.startsWith(Path)` after normalization |
| Assuming `toAbsolutePath()` confirms file existence | It only creates an absolute path | Use `toRealPath()` when verifying existing entries |
| Calling `toRealPath()` on a file about to be created | The file does not exist yet so resolution fails | Resolve the parent directory, then create the child in a controlled way |
| Comparing strings to determine the same file | Ignores symbolic links, hard links, and file system rules | Use `Files.isSameFile()` when both entries are accessible |
| Checking a path and opening it later | The entry can be replaced between the two operations | Limit directory modification permissions; use safe relative operations when supported |

## API Selection Workflow

Start from the question the application needs to answer:

1. **Only need to collapse syntax?** Use `normalize()`; do not assume it checks the file system.
2. **Need an absolute path based on the current working directory?** Use `toAbsolutePath()`; if further collapsing is desired, combine with `normalize()`.
3. **Need to know where an existing entry resolves?** Use `toRealPath()` and handle missing, permission, or symbolic link errors.
4. **Need to inspect the link entry itself?** Use `Files.isSymbolicLink`, `readAttributes(..., NOFOLLOW_LINKS)`, or `toRealPath(NOFOLLOW_LINKS)` depending on the goal.
5. **Need to know whether two paths refer to the same object?** Use `Files.isSameFile()` rather than string comparison.
6. **Need to confine access within a directory?** Validate input, resolve against the root, check components with `Path.startsWith`, resolve links for existing entries, and address TOCTOU risks.

## Conclusion

`normalize()` only normalizes syntactic structure; `toAbsolutePath()` builds an absolute path using process context; `toRealPath()` accesses the file system to resolve the real path and follows symbolic links by default. None of these operations creates a complete security boundary on its own. For persistent data storage, choose the right API for the job, validate user-supplied names, inspect both symbolic links and directory permissions, and design to withstand path modifications between check time and use time.
