# Distinguishing Path Name Comparison from Checking the Same File

Two paths can be written differently yet lead to the same file. Conversely, two paths that look similar can still be treated as two distinct entries by the file system. When working with Java NIO, you must distinguish **comparing path values** from **checking file identity on the file system**.

`Path.equals()` and `Path.compareTo()` compare path representations according to the provider's rules. They do not read file contents and do not verify whether two paths share the same storage object. `Files.isSameFile()` performs a file-system-level check to determine whether two paths point to the same file, including symbolic links or hard links when supported by the provider.

This distinction matters when an application checks for duplicates, avoids processing the same file multiple times, validates safe paths, manages backups, or updates persistent data. Using string comparison instead of checking at the right layer can cause the application to miss aliases, double-process an object, or make incorrect security decisions.

## Two Different Concepts: Path vs. File

`Path` describes how to locate an entry within a `FileSystem`. It consists of a root (if present) and name components. For example:

```java
Path first = Path.of("data", "orders.json");
Path second = Path.of("data", ".", "orders.json");
```

These two objects represent two component sequences with different spellings. They can be collapsed to the same syntactic form using `normalize()`, yet that says nothing about the actual object on disk.

A directory entry name can lead to data in several ways:

- An ordinary name pointing to a regular file.
- A symbolic link storing a path to another entry; when followed, the application accesses the target.
- Multiple hard links, which are different names pointing directly to the same file object.
- File system aliases, casing differences, or Unicode normalization rules that can make differently spelled paths locate the same entry, depending on the platform.

Therefore, clarify which question you are trying to answer:

- Do two `Path` objects have the same representation according to the provider?
- Do two paths have the same syntactic form after collapsing redundant elements?
- Do two paths have the same absolute path or real path?
- Do two paths currently identify the same file object on the file system?

Each question requires a different API.

## Value Comparison with `Path.equals()`

`Path.equals()` tests whether two path objects are equal according to the provider's rules. This comparison operates on path structure without reading files or checking whether files exist.

```java
Path a = Path.of("data", "orders.json");
Path b = Path.of("data", "orders.json");
Path c = Path.of("data", ".", "orders.json");

System.out.println(a.equals(b)); // true
System.out.println(a.equals(c)); // typically false before normalize
System.out.println(a.normalize().equals(c.normalize())); // true
```

This example illustrates path representation under the default provider. Exact rules regarding letter case, separators, or name components may differ across providers and file systems.

What `equals()` does not do:

- Does not check whether the file exists.
- Does not follow symbolic links.
- Does not detect hard links.
- Does not verify that two paths refer to the same storage object.
- Does not compare the contents of two files.

If two paths differ syntactically yet point to the same file, `equals()` can return `false`. For example, one path may traverse a symbolic link, or two names may be hard links to one another.

## Lexicographical Ordering with `Path.compareTo()`

`Path.compareTo()` compares paths according to the natural ordering defined by the provider. It is useful for sorting lists of paths or using ordered data structures. Negative, zero, or positive results indicate the relative order between two path values.

```java
List<Path> paths = new ArrayList<>(List.of(
    Path.of("data", "b.json"),
    Path.of("data", "a.json"),
    Path.of("data", "c.json")
));

Collections.sort(paths);
```

`compareTo()` is not a file-identity check. A comparison result of zero is only meaningful under `Path`'s comparison rules; do not use it to detect whether two different names share the same inode or file object.

Only compare paths compatible with the same provider. Per the `Path.compareTo()` contract, comparing two paths of different types/providers can throw `ClassCastException`. Ordering is also not necessarily the desired business ordering: `file-10` may precede `file-2` in string order.

## Syntactic Normalization Before Comparison

`normalize()` removes `.` components and collapses some component pairs with `..` according to path syntax. It does not access the file system and does not resolve symbolic links.

```java
Path a = Path.of("data", "customers", "..", "orders.json");
Path b = Path.of("data", "orders.json");

boolean sameSyntaxAfterNormalization =
    a.normalize().equals(b.normalize());
```

This is a useful check if the application wants to eliminate syntactic differences before comparing. However, it only proves that both paths collapse to the same provider representation. It does not prove the file exists or that both paths point to the same object.

### Why Does `normalize()` Not Detect Aliases?

Suppose `data/current` is a symbolic link to `data/releases/v5`. The following two paths can access the same file:

```text
data/current/settings.json
data/releases/v5/settings.json
```

`normalize()` does not know `current` is a symbolic link, so the two normalized results can still differ. Similarly, two hard links with different names cannot be recognized by collapsing `.` and `..` components.

Do not use `normalize().equals()` as a substitute for `Files.isSameFile()` when the question is whether two paths share the same file object.

## Converting to Absolute Paths or Real Paths

`toAbsolutePath()` converts a relative path to an absolute path using the current working directory and provider rules. It does not require the final entry to exist and does not resolve symbolic links by default.

`toRealPath()` accesses the file system to resolve the real path. By default, the method follows symbolic links and requires the path to be resolvable. Two paths traversing a symbolic link can yield the same `toRealPath()` result.

```java
Path requested = Path.of("data", "current", "settings.json");
Path absolute = requested.toAbsolutePath();
Path real = requested.toRealPath();
```

Do not treat `toRealPath()` as the sole way to recognize the same file. Two hard links can yield two distinct real paths because they are two separate names for the same object. In that case, `Files.isSameFile()` can return `true` even though `toRealPath()` returns two different values.

| Comparison | What it determines | Detects hard links? | Follows symbolic links? |
|---|---|---:|---:|
| `Path.equals()` | Path value per provider | No | No |
| `Path.compareTo()` | Path ordering per provider | No | No |
| `normalize().equals()` | Same representation after syntactic collapse | No | No |
| `toAbsolutePath().equals()` | Same absolute representation | No | Not by default |
| `toRealPath().equals()` | Same resolved real path | Not guaranteed | Yes, by default |
| `Files.isSameFile()` | Same current file object | Yes, if supported by provider | Yes, per provider resolution |

## Checking the Same File with `Files.isSameFile()`

When you need to know whether two paths identify the same file, use `Files.isSameFile(path1, path2)`:

```java
Path first = Path.of("data", "orders.json");
Path alias = Path.of("data", "orders-copy.json");

if (Files.isSameFile(first, alias)) {
    System.out.println("Both paths point to the same file");
} else {
    System.out.println("The two paths identify different files");
}
```

The method checks at the file system level. It can recognize two hard links as the same file, as well as a symbolic link and its target as the same file when the link resolves. Exact capability and cost depend on the provider and file system.

Important points to note:

- If two `Path` objects are equal according to `equals()`, the API may return `true` without verifying that the entry exists.
- For different paths, the provider may need to access the file system to determine identity.
- For two different paths, if one or both entries do not exist, the result can be `false`; access errors or I/O errors can cause the method to throw `IOException`.
- If the two paths belong to different providers, the API returns `false` per the `Files.isSameFile()` contract.
- The method does not compare contents. Two independent objects with identical bytes will still yield `false`.
- The result reflects state at the time of inspection. Names or objects may be replaced afterward.

### Distinguishing Same File from Same Content

These are two completely different questions:

**Same file:** two paths locate the same storage object. Hard links are a classic example.

**Same content:** two distinct objects contain the same byte sequence at read time. You can compare size and checksum, or read byte-by-byte to verify. Checksums carry collision probability, so if absolute certainty is required, perform a full content comparison after using checksums as a fast filter.

```java
boolean sameFile = Files.isSameFile(pathA, pathB);
boolean sameSize = Files.size(pathA) == Files.size(pathB);
```

These two variables answer two different questions. Having the same size does not prove identical contents; having the same checksum does not prove the same file object; having the same file object means contents are shared at access time, though they can change when written through another name.

## Example: Identifying Symbolic Links and Hard Links

Suppose there are three names:

```text
data/
  report.bin          (original name)
  report-hard.bin     (hard link to report.bin)
  report-link.bin     (symbolic link to report.bin)
```

You can check:

```java
Path original = Path.of("data/report.bin");
Path hard = Path.of("data/report-hard.bin");
Path symbolic = Path.of("data/report-link.bin");

System.out.println(Files.isSameFile(original, hard));
System.out.println(Files.isSameFile(original, symbolic));
System.out.println(Files.isSymbolicLink(symbolic));
```

If the file system and permissions support these links, both `isSameFile` calls can return `true`, while `isSymbolicLink(symbolic)` returns `true` only for the link entry. `isSameFile` answers about the target object; `isSymbolicLink` answers about the name entry's type.

To read attributes of the link itself rather than its target, use `NOFOLLOW_LINKS`:

```java
BasicFileAttributes linkAttributes = Files.readAttributes(
    symbolic,
    BasicFileAttributes.class,
    LinkOption.NOFOLLOW_LINKS
);

System.out.println(linkAttributes.isSymbolicLink());
```

When using default `Files.readAttributes`, symbolic links are usually followed to their targets. For a dangling link, reading attributes by default may fail because the target does not exist; reading with `NOFOLLOW_LINKS` checks whether the link entry itself exists as supported by the provider.

## `fileKey()` and Limits of File Identifiers

`BasicFileAttributes.fileKey()` can return an object used to identify a file on the file system. On some platforms, this key may be based on device and inode information; on other platforms, representations differ.

```java
BasicFileAttributes attributes = Files.readAttributes(
    path,
    BasicFileAttributes.class
);

Object fileKey = attributes.fileKey();
```

Do not treat `fileKey()` as a global ID or permanent identifier:

- The provider might not support it and return `null`.
- The value is opaque; do not parse its internal structure or depend on its string format.
- The key may only be meaningful within a single file system or for a limited time.
- After a file is deleted, the system can reuse internal identifiers for another file.
- Moving, copying, restoring, or replacing a file can yield a different key.

If a stable business ID is needed, store an application-generated ID in metadata or record contents. Use `fileKey()` as a temporary technical signal when supported by the provider, not as a replacement for a business ID.

## Platform Characteristics Affecting Comparison

Two textually identical or distinct paths may be treated differently depending on the file system:

- **Case sensitivity:** one file system may treat `Report.txt` and `report.txt` as two distinct names; another may treat them as the same name.
- **Unicode:** the same displayed character may have a precomposed Unicode representation or a base character plus combining mark. Providers or file systems may normalize or compare them using their own rules.
- **Aliases and short names:** some platforms provide multiple name representations for the same entry, such as legacy short names.
- **Mount points and volumes:** a directory can be the mount point of another file system. Two paths that appear close in the directory tree do not necessarily belong to the same volume.
- **Different Java providers:** a `Path` from the default file system and a `Path` from a custom, ZIP, or in-memory provider are not necessarily directly comparable.

Therefore, do not blindly lowercase all names, strip diacritics, or normalize strings using the default locale and treat the result as a file identifier. Those transformations can collapse two distinct valid names into the same string or prevent the application from finding entries on a case-sensitive file system.

## Choosing the Right API for the Question

| Question | Appropriate API | Notes |
|---|---|---|
| Do two Path objects have the same representation? | `Path.equals()` | Does not check existence |
| Need to sort paths? | `Path.compareTo()` or `Comparator` | Provider ordering, not default business ordering |
| Differences only due to `.` or `..`? | `normalize()` then `equals()` | Syntactic comparison only |
| Need an absolute path? | `toAbsolutePath()` | Based on working directory, does not resolve links |
| Need the resolved path on disk? | `toRealPath()` | Follows symbolic links by default; requires resolvable entry |
| Do two paths share the same current file? | `Files.isSameFile()` | Accesses file system; can detect hard links |
| Is the entry a symbolic link? | `Files.isSymbolicLink()` or attributes with `NOFOLLOW_LINKS` | Inspects the link entry, not just the target |
| Need a provider-supplied identifier key? | `BasicFileAttributes.fileKey()` | May be null, opaque, and non-persistent |
| Do two files have identical contents? | Byte comparison or checksum with verification | Not a file identity check |

## Common Mistakes

1. **Using `Path.equals()` to detect hard links.** Two different hard-link names generally are not equal as path values. Use `Files.isSameFile()`.
2. **Using `toRealPath().equals()` instead of `isSameFile()`.** This can recognize aliases via symbolic links, yet misses two hard links with distinct real paths.
3. **Using string comparison to compare paths.** Strings ignore provider rules, roots, path components, and platform differences.
4. **Assuming equal size or checksum means the same file.** Those checks describe contents, not object identity.
5. **Persisting `fileKey()` as a long-term identifier.** The key may be unsupported or change after replacement, moves, or restores.
6. **Using `isSameFile()` results as a guarantee for subsequent operations.** Another process can rename or replace the entry after the check.

## Impact on Persistent Data Storage

When storing data in files, the same object can be accessed via multiple names. If an application indexes by path, it may accidentally index the same data multiple times. If it uses `Path.equals()` to deduplicate, aliases via symbolic links or hard links can still slip through.

Practical scenarios:

- **Avoiding duplicate processing:** directory scanners may need to recognize distinct paths pointing to the same file to avoid reading or hashing the same data repeatedly.
- **Backup:** you must decide whether to preserve link structures, copy target contents, or create independent copies. `isSameFile()` helps detect aliases at check time but does not replace a backup policy.
- **Atomic replacement:** when replacing one hard-link name with a temporary file, that name can detach from the remaining hard links. Remaining names still point to the old data.
- **Locking:** locking keyed by path string can fail to coordinate if two processes use two different aliases of the same file. A stable locking convention or proper coordination mechanism is needed.
- **Access control:** path comparison does not prove an object lies within a permitted directory. Symbolic links, directory permissions, and TOCTOU risks must be considered.

In particular, `Files.isSameFile()` is a point-in-time state check, not an object lock or transaction. If consistent reads or writes are required, open the file via an appropriate channel/stream, coordinate locking, and design file-name lifecycles to avoid uncontrolled replacement while operations are in progress.

## Example Safe Check Helper with Error Handling

A utility method can return the result alongside error propagation instead of assuming all paths are accessible:

```java
static boolean sameFile(Path first, Path second) throws IOException {
    Objects.requireNonNull(first, "first");
    Objects.requireNonNull(second, "second");
    return Files.isSameFile(first, second);
}
```

The snippet preserves I/O errors so callers can handle them according to business rules. Per the API contract, two paths from different providers return `false`. Do not catch all exceptions and return `false`, as doing so would misrepresent permission or device errors as two distinct files.

## Decision Workflow

Before comparing two paths, clarify the objective:

1. **Comparing spelling?** Use `Path.equals()`; if ignoring redundant syntactic components, normalize both first.
2. **Sorting a list of paths?** Use `compareTo()` or a comparator on business names/metadata; do not interpret that order as identity.
3. **Comparing locations after resolving symbolic links?** Use `toRealPath()` and compare, remembering that hard links can still have two distinct real paths.
4. **Determining whether two names share the same file object?** Use `Files.isSameFile()` and handle nonexistent entries, I/O errors, or unsupported providers.
5. **Comparing data?** Read contents or use checksums with appropriate verification; do not use `isSameFile()`.
6. **Using the result for security or update decisions?** Account for symbolic links, directory permissions, and concurrent changes; a single check does not eliminate TOCTOU.

## Conclusion

`Path.equals()` and `compareTo()` compare path representations per provider; `normalize()` only collapses syntax; `toRealPath()` resolves paths on the file system yet does not merge hard links into a single name. When you need to know whether two paths currently refer to the same file object, use `Files.isSameFile()`. When you need to know whether contents match, compare bytes or checksums. Choosing the right check helps applications avoid duplicate processing, manage aliases, and protect file data more reliably.
