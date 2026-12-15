# Distinguishing `Path.normalize()` and `Path.toRealPath()` in Java

## 1. Overview: Simplifying a Path Does Not Verify the File

In Java NIO.2, `java.nio.file.Path` describes **a path in a file system**. A path can contain `.` and `..` components, use relative or absolute names, or traverse symbolic links. When normalizing a path, two easily confused methods are:

~~~java
Path lexical = path.normalize();
Path real = path.toRealPath();
~~~

This is an illustrative snippet assuming a `Path path` variable already exists.

**`normalize()`** collapses **name elements** without querying the file system. **`toRealPath()`** verifies an existing path against the **file system**, returns an **absolute** result, and resolves symbolic links to the real target by default.

Both methods have existed since Java 7 and **are still used directly in modern Java**. The practical examples use Java 21, `Path.of(...)`, and `Files.writeString(...)`, requiring no legacy APIs.

**Learning objectives:** understand existence preconditions, returned path types, `.`/`..` and symbolic link handling, the `NOFOLLOW_LINKS` option, comparing two real files, security misconceptions when relying solely on `normalize()`, and selecting the right API for existing vs planned files.

## 2. Core Comparison Table

| Criterion | `normalize()` | `toRealPath()` |
| --- | --- | --- |
| Mechanism | **Path syntax** analysis (*lexical*) | Looks up and resolves the **real path** via the file system |
| Accesses file system? | **No** | **Yes**, may perform I/O |
| Must file exist? | **No** | **Yes**, per API contract |
| Does relative become absolute? | **No** | **Yes**, result is always absolute |
| Removes `.`, `..` | By name elements, unaware of links | By file system semantics, accounting for symlinks |
| Symbolic links | Does not probe or resolve links | Resolves links to final target by default |
| `NOFOLLOW_LINKS` | Takes no parameters | Accepts `LinkOption.NOFOLLOW_LINKS` |
| Checked exception | Does not declare `IOException` | Declares `throws IOException` |
| Use for uncreated paths? | Suitable for simplifying names before creation | Cannot retrieve real path of a nonexistent file |
| Guarantees same file as input path? | **No**, if a name before `..` is a symlink, the target may change | Designed to identify the same existing file per file system |
| What result represents | New path name with redundancies removed | Absolute name of the real file on the file system |

**Short summary:** `normalize()` answers *how can the name be simplified?*; `toRealPath()` answers *where does the existing file reside according to the file system?*

Do not call `normalize()` a way to find the canonical/real path, because it does not verify the path on disk.

## 3. `normalize()` Operates Entirely at the Lexical Level

### 3.1. `.` and `..` components

On a typical file system:

- `.` represents the current directory and is usually removed during normalization.
- A normal directory/file name immediately preceding `..` and `..` itself can cancel each other out.
- Collapsing name pairs repeats until no redundant names remain.
- Leading `..` in a relative path may have to remain because there is no preceding component to cancel them.
- If all components in a relative path cancel out, the result is an **empty Path**.

Example:

~~~java
Path before = Path.of("reports", ".", "draft", "..", "result.txt");
Path after = before.normalize();
// Lexical result corresponds to reports/result.txt.
// Does not require reports or draft to exist.
~~~

This is an illustrative snippet requiring `import java.nio.file.Path` and placement in a suitable method/class.

With `Path.of("alpha", "..").normalize()`, all components cancel out, returning an empty `Path`. An empty Path is a valid path object and **does not** delete files or directories automatically.

### 3.2. Relative stays relative

~~~java
Path relative = Path.of("a", "..", "file.txt");
Path compact = relative.normalize();
System.out.println(compact.getFileName()); // file.txt
System.out.println(compact.isAbsolute());  // false
~~~

This is an illustrative snippet; the complete program in section 5 prints similar results.

`normalize()` does not convert a path into an absolute one. If you need an absolute name against the working directory, you can call:

~~~java
Path absoluteLexical = relative.toAbsolutePath().normalize();
~~~

However, **`toAbsolutePath().normalize()` is not `toRealPath()`**. It is still an absolute path constructed from name representations, proving neither file existence nor symbolic link resolution.

### 3.3. Does not check existence

~~~java
Path unknown = Path.of("a-file-not-created-yet.txt");
Path shortName = unknown.normalize(); // Still runs even if file doesn't exist.
~~~

This is an illustrative snippet; Java does not touch the disk just to normalize. Hence `normalize()` fits building or displaying planned paths, yet cannot serve as file verification.

## 4. `toRealPath()` Queries the File System

Signature per the `Path` interface:

~~~java
Path toRealPath(LinkOption... options) throws IOException
~~~

This is an illustrative API signature, not code to define yourself.

With the default call:

~~~java
Path realFile = path.toRealPath();
~~~

Java finds the real path of an existing file. Characteristics:

1. If the input is relative, it first determines the absolute path against the file system.
2. Uses actual directories/files and provider naming rules to produce an **absolute** path and eliminate redundant elements.
3. **Follows symbolic links by default**, so the result may have a completely different structure from the original path string.
4. The file must exist; if it does not exist or I/O fails, the method throws `IOException`, typically `NoSuchFileException` when missing on the default provider.
5. Actual name normalization can depend on the file system. For example, on a case-insensitive file system, the returned casing may reflect the file's actual spelling on disk.

**Do not over-infer:** `toRealPath()` does not create files, keep files open for you, lock the file system, or grant access permissions to the caller. It reports the path at the **moment of lookup**, while the file system can still change immediately afterward.

### 4.1. `LinkOption.NOFOLLOW_LINKS`

~~~java
Path noFollow = path.toRealPath(LinkOption.NOFOLLOW_LINKS);
~~~

This is an illustrative snippet requiring `import java.nio.file.LinkOption`.

- Without options: `toRealPath()` resolves symbolic links to their target.
- With `NOFOLLOW_LINKS`: the method **does not resolve symbolic links**.
- Both remain real-path operations that can perform I/O and inspect objects on the file system.
- For `symlink/..`, Javadoc states that the segment is only collapsed if **it is guaranteed that collapsing still refers to the same file**. Do not treat `toRealPath(NOFOLLOW_LINKS)` as merely `toAbsolutePath().normalize()`.

If a normal path has no symlinks, both modes may return the same real path; that does not prove the two options are equivalent in every case.

## 5. Complete Java 21 Program, Independent of Fixed Drive Paths

The example creates a temporary directory and real file, then tests relative paths, paths with `..`, `NOFOLLOW_LINKS` mode, and nonexistent files. Finally, the program cleans up the exact resources it created in `finally`. Results are stable values rather than `C:` drive letters or OS-specific separators.

Create the file `src/main/java/demo/NormalizeVsRealPathExample.java`:

~~~java
package demo;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;

public final class NormalizeVsRealPathExample {
    private NormalizeVsRealPathExample() {}

    public static void main(String[] args) throws IOException {
        Path workspace = Files.createTempDirectory("paths-learning-");
        Path folder = workspace.resolve("folder");
        Path target = workspace.resolve("report.txt");

        try {
            Files.createDirectory(folder);
            Files.writeString(target, "ready", StandardCharsets.UTF_8);

            Path relative = Path.of("draft", "..", "report.txt");
            Path cleaned = relative.normalize();
            System.out.println("normalized-name=" + cleaned.getFileName());
            System.out.println("still-relative=" + !cleaned.isAbsolute());
            System.out.println("empty-normalized="
                    + Path.of("alpha", "..").normalize().toString().isEmpty());

            Path redundant = folder.resolve("..").resolve("report.txt");
            System.out.println("lexical-equals="
                    + redundant.normalize().equals(target));
            Path real = redundant.toRealPath();
            System.out.println("real-equals="
                    + real.equals(target.toRealPath()));
            System.out.println("real-is-absolute=" + real.isAbsolute());
            System.out.println("nofollow-regular="
                    + redundant.toRealPath(LinkOption.NOFOLLOW_LINKS)
                            .equals(target.toRealPath(LinkOption.NOFOLLOW_LINKS)));
            System.out.println("same-file=" + Files.isSameFile(redundant, target));

            Path missing = workspace.resolve("missing.txt");
            System.out.println("missing-normalize-works="
                    + missing.normalize().equals(missing));
            try {
                missing.toRealPath();
            } catch (NoSuchFileException ex) {
                System.out.println("missing-real=NoSuchFileException");
            }
        } finally {
            Files.deleteIfExists(target);
            Files.deleteIfExists(folder);
            Files.deleteIfExists(workspace);
        }
    }
}
~~~

Test commands on JDK 21:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/NormalizeVsRealPathExample.java
java -cp out demo.NormalizeVsRealPathExample
~~~

**Exact stdout** on the tested default file system:

~~~text
normalized-name=report.txt
still-relative=true
empty-normalized=true
lexical-equals=true
real-equals=true
real-is-absolute=true
nofollow-regular=true
same-file=true
missing-normalize-works=true
missing-real=NoSuchFileException
~~~

**Result analysis:**

- `normalized-name=report.txt`: the `draft/..` pair is removed via name transformation, without requiring a `draft` directory.
- `still-relative=true`: `normalize()` does not turn a relative `Path` into an absolute one.
- `empty-normalized=true`: `alpha/..` cancels out completely into an empty Path.
- `lexical-equals=true`: `folder/../report.txt` simplifies to `workspace/report.txt` purely by name structure.
- `real-equals=true`: because `folder` and `report.txt` exist, the real path of the `..` expression and the real path of the file identify the same target.
- `real-is-absolute=true`: output of `toRealPath` is an absolute path.
- `nofollow-regular=true`: no symlinks exist in the example, so the no-follow option does not change the result.
- `same-file=true`: `Files.isSameFile` checks real file identity, distinct from comparing two paths as strings.
- `missing-normalize-works=true`: a hypothetical nonexistent path can still be normalized.
- `missing-real=NoSuchFileException`: the nonexistent file causes `toRealPath` to be rejected on the default file system.

On other providers, the specific `IOException` subtype when a file is missing may differ; application-level handling should respect the general checked exception declaration.

## 6. Symbolic Links Expose the Difference Between Lexical Paths and Real Paths

Consider a Unix-style file system with this hypothetical layout:

~~~text
/sandbox/
  report.txt
  alias -> /data/project/deep
/data/project/
  report.txt
  deep/
~~~

When following the `alias` symlink to `/data/project/deep`:

~~~text
Original name: /sandbox/alias/../report.txt
normalize():   /sandbox/report.txt
toRealPath():  /data/project/report.txt
~~~

This is an **illustrative diagram dependent on the file system/provider**, not a claim that every system resolves links identically.

`normalize()` only sees `alias/..` and strips both segments. However, when resolving the real file **following symbolic links**, `alias` can lead traversal into the `deep` directory outside `sandbox`; `..` then climbs to `/data/project`. Thus, **the two returned paths can point to two different files**.

This is the central reason: **`normalize()` does not prove that the simplified path points to the same original file**. The `Path.normalize` Javadoc explicitly warns about a symlink preceding `..`.

With `NOFOLLOW_LINKS`, do not mechanically collapse `alias/..` in every case; the condition is that the result must still identify the exact file under the no-follow policy.

## 7. Comparison with `toAbsolutePath()` and `Files.isSameFile()`

These operations serve different purposes:

| Call | Question answered | Checks file existence? |
| --- | --- | --- |
| `path.normalize()` | How is the name simplified? | No |
| `path.toAbsolutePath()` | What is the absolute name against the current file system? | Not required |
| `path.toAbsolutePath().normalize()` | What is the absolute name after syntactic cleanup? | No |
| `path.toRealPath()` | What is the real name of an existing file? | Yes |
| `Files.isSameFile(a,b)` | Do two paths identify the same file? | Usually performs real lookup |

### 7.1. Why not rely solely on `Path.equals`?

`Path.equals` and `normalize().equals(...)` compare path objects according to their rules, without necessarily checking **real file identity**. Meanwhile, two different names can access the same file via symbolic links or **hard links**.

If the goal is determining whether two existing paths refer to the same file, prefer `Files.isSameFile(a, b)` and handle `IOException`. Do not equate real path names with a single globally unique identifier across all file system types.

### 7.2. `Path.startsWith` differs from `String.startsWith`

Do not protect a root directory with:

~~~java
// DELIBERATELY INSUFFICIENT: character prefix comparison
boolean inside = candidate.toString().startsWith(root.toString());
~~~

For example, `/data/app` and `/data/application` share a string prefix. `Path.startsWith(Path)` compares **name elements**, not character prefixes:

~~~java
boolean inside = candidate.startsWith(root);
~~~

This is an illustrative snippet in a context with two `Path`s. You still must ensure both paths follow the same semantics and account for symbolic links/TOCTOU if used for access control.

## 8. Security: `normalize()` Is Insufficient to Prevent Path Traversal

Suppose an application only allows reading files inside `root`, while `userRelative` comes from a user. An incomplete implementation:

~~~java
Path candidate = root.resolve(userRelative).normalize();
if (!candidate.startsWith(root)) {
    throw new SecurityException("outside root");
}
// At this point it is NOT proven that the real path lies within root.
~~~

This is an **illustrative risk snippet**, not a complete security recipe. A subdirectory may be a symbolic link pointing outside, even while `candidate` lexically starts with `root`.

### 8.1. Checking **existing** files with real path

An illustrative helper (placed in a class with `Path` and `IOException` imported):

~~~java
static Path resolveExistingWithin(Path rootDirectory, Path userRelative)
        throws IOException {
    if (userRelative.isAbsolute()) {
        throw new IllegalArgumentException("relative path required");
    }
    Path realRoot = rootDirectory.toRealPath();
    Path realCandidate = realRoot.resolve(userRelative).toRealPath();
    if (!realCandidate.startsWith(realRoot)) {
        throw new SecurityException("outside allowed directory");
    }
    return realCandidate;
}
~~~

This approach is better than lexical path checks alone because it compares a path **verified by the file system** against the real root. Still, it is **not an absolute sandbox**:

- Applies only when `candidate` **already exists**; `toRealPath` does not create files.
- If an attacker has permission to swap symbolic links or directories, *time-of-check to time-of-use* (**TOCTOU**) can occur between checking and opening.
- `toRealPath` does not hold a file handle or lock the path after returning.
- For strong race protection, consider directory-handle-based operations such as `SecureDirectoryStream` where supported by the provider, restrict directory-level permissions, and limit file operations at the OS environment level.

### 8.2. Files about to be created need their own workflow

For nonexistent paths, `candidate.toRealPath()` cannot directly verify "where the file will be created". You can verify the existing parent and apply naming policies initially, yet if defending against symlink races, checking the parent and then calling `Files.write` is still insufficient.

Do not use `normalize()` as the sole protection against untrusted paths, and do not equate `NOFOLLOW_LINKS` with securing every path component.

## 9. Edge Cases in Projects

### 9.1. Missing files, permission errors, or changing file systems

A path can normalize successfully even when nonexistent. `toRealPath` can throw `IOException` if a file is missing, the file system errors, or access is denied. Java `Path` is **immutable** in its name representation, whereas directories/links on disk are **mutable** state. Results of `toRealPath` at two points in time need not match.

### 9.2. Without symbolic links

If all components exist and there are no links, `normalize` and `toRealPath` may correspond to the same file; yet one result remains **relative**, while the other is always **absolute**. Do not treat a simple test as proof that both methods mean the same thing.

### 9.3. Empty Path and leading `..`

A relative path like `Path.of("a","..")` can normalize to an empty Path. That value carries semantics related to the **default directory** when accessed, not necessarily an error. If receiving paths from users, decide explicitly whether empty paths are permitted.

Paths starting with `..` are not automatically stripped; they can be syntactically valid. Directory boundary enforcement must rely on **permitted destinations**, not just searching for `".."` substrings.

### 9.4. Provider and operating system dependence

Java NIO.2 supports different file system providers. `normalize` and `toRealPath` can differ in details such as casing, path rules, and symbolic links. Avoid writing code assuming Linux slashes, Windows drive letters, or the ability to create symlinks on every machine.

### 9.5. Do not overuse `toRealPath` for every minor operation

If you only need to tidy up names before display and **do not need the file to exist**, `normalize` is enough. `toRealPath` incurs I/O cost and failure modes; call it only when business logic truly needs information about an existing file.

## 10. Method Selection Matrix

| Scenario | Recommended | Notes |
| --- | --- | --- |
| Cleaning `.`/`..` for display | `normalize()` | Lexical only |
| Building a path for a new file | `resolve(...)`, `normalize()` per contract | Still need untrusted-path protection |
| Wanting an absolute path per working directory | `toAbsolutePath()` | Does not check real file |
| Wanting a syntactically simplified absolute path | `toAbsolutePath().normalize()` | Does not resolve links like `toRealPath()` |
| Wanting an existing file and its real path | `toRealPath()` | Follows symbolic links by default |
| Wanting not to resolve symbolic links | `toRealPath(NOFOLLOW_LINKS)` | Not equivalent to `normalize` |
| Wanting to tell if two paths target the same file | `Files.isSameFile(a, b)` | Must handle I/O errors |
| Confining reads inside a root | Real path check plus safe open policy | Guard against symlinks and TOCTOU |
| Creating new files under a root with an attacker | Platform-appropriate safe file access design | Not just check-path-then-open |

## 11. Misconceptions and Corrections

**"`normalize()` always points to the same file as input."** False if removing `..` after a symlink alters how real directories are traversed. Never infer file identity from lexical operations.

**"`normalize()` requires the path to exist."** False; the method does not access the file system.

**"`toRealPath()` only removes `.` and `..`."** False; it returns an absolute real path, resolves symlinks by default, and requires looking up an existing file.

**"`toAbsolutePath().normalize()` is the same as `toRealPath()`."** False; the first two steps neither verify file existence nor follow symbolic links to resolve targets.

**"`NOFOLLOW_LINKS` is a non-I/O mode."** False; it only adjusts how `toRealPath` resolves symbolic links.

**"Different path names mean two different files."** Not necessarily, due to symlinks/hard links; use `Files.isSameFile` when needed.

**"`normalize().startsWith(root)` ensures the path stays inside root when an attacker controls symlinks."** False. You must account for real targets and TOCTOU.

**"`String.startsWith` is enough to check subdirectories."** False because character prefixes can match while name elements differ.

**"Calling `toRealPath()` then opening the file cannot race."** False; file system state can change between the two operations.

## 12. Self-Practice and Answers

**Question 1.** Does `Path.of("a","b","..","result.txt").normalize()` require directories `a` and `b` to exist? What is the resulting name?

**Answer:** No; `b/..` cancels out syntactically, leaving `a/result.txt` (relative).

**Question 2.** Why does `Path.of("missing").normalize()` succeed while `Path.of("missing").toRealPath()` can throw an error?

**Answer:** `normalize` does not check files; `toRealPath` must locate a real existing file.

**Question 3.** Does `toRealPath()` keep a relative result if the input is relative?

**Answer:** No. The result is always absolute; relative inputs are interpreted as absolute before resolving the real path.

**Question 4.** Why can `root/link/../target` point to a different file from `root/target` after following a symlink?

**Answer:** `link` may point to an external directory; during real access, `..` can refer to the parent of the link's target, whereas `normalize` only deletes the lexical `link/..` pair.

**Question 5.** Is `toRealPath(NOFOLLOW_LINKS)` identical to `normalize()`?

**Answer:** No. It still queries file system state, returns an absolute path, and applies a policy not to resolve symlinks.

**Question 6.** Why shouldn't you compare `candidate.toString().startsWith(root.toString())`?

**Answer:** Because character prefixes do not reflect directory boundaries. Use `Path.startsWith` with properly prepared paths, and if enforcing access control, handle symlinks/races as well.

**Question 7.** If two paths are hard links to the same file, what is the right way to check?

**Answer:** `Files.isSameFile(a, b)`, rather than relying solely on `Path.equals` or `toRealPath().equals`.

**Question 8.** Can `toRealPath` be used for a file to be created tomorrow?

**Answer:** Not while the file does not exist yet. Construct the name and handle creation policies and parent/ownership verification separately.

**Question 9.** Why does checking the real path before opening not prevent races completely?

**Answer:** Because symbolic links/directories can change after the check and before opening; this is TOCTOU. Use handle-based opening architectures and strict permissions when strong protection is required.

## 13. Checklist and Official Sources

- [ ] Determine whether the need is **lexical name simplification** or **locating a real existing file**.
- [ ] Use `normalize()` to collapse `.`/`..` and remember it **does not** access the file system.
- [ ] Use `toRealPath()` when real paths are needed; handle `IOException` and actual existence.
- [ ] Remember `toRealPath` yields an absolute result and follows symlinks by default.
- [ ] Pass `NOFOLLOW_LINKS` only when intentionally avoiding link resolution.
- [ ] Do not treat `toAbsolutePath().normalize()` as a canonical file check.
- [ ] When checking file identity, consider `Files.isSameFile`.
- [ ] For directory boundaries, avoid `String.startsWith`; consider real paths + TOCTOU mitigation.
- [ ] Nonexistent files need a separate creation workflow; do not call `toRealPath` on a new target expecting success.
- [ ] Test edge cases: missing path, empty path, symlinks, permissions, and actual providers.
- [ ] Compile and test examples with `javac --release 21 -Xlint:all`.
- [ ] Use only current APIs and guidance; do not recommend legacy APIs.

**Official Javadocs:**

- [Java SE 21 — Path.normalize](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Path.html#normalize()): lexical name reduction, no file system access, warning about different files with symlinks.
- [Java SE 21 — Path.toRealPath](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Path.html#toRealPath(java.nio.file.LinkOption...)): absolute path of existing file, symlinks, and `NOFOLLOW_LINKS`.
- [Java SE 21 — Path.toAbsolutePath](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Path.html#toAbsolutePath()): obtaining an absolute path.
- [Java SE 21 — Files.isSameFile](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html#isSameFile(java.nio.file.Path,java.nio.file.Path)): checking whether two paths identify the same file.
- [Java SE 21 — SecureDirectoryStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/SecureDirectoryStream.html): directory-handle mechanism for certain providers when reducing races is needed.

**Conclusion:** `normalize()` only simplifies **names**, whereas `toRealPath()` determines the **real file** through the file system. Never use lexical operations as a security verification. New files and existing files require different handling, and user-specified files require both a symlink policy and TOCTOU defenses if access control matters. These principles remain valid in modern Java.
