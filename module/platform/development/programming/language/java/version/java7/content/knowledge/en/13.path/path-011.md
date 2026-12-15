# Checking Whether a Path Stays Within an Allowed Directory Using `Path` (Java 7+)

> **Topic:** Checking whether a path falls inside an allowed directory when an application receives file/directory names from outside. Focus is on using `java.nio.file.Path` instead of string prefix comparisons; understanding the roles of `toAbsolutePath()`, `normalize()`, and `startsWith(Path)` for path structure; verifying symlinks via `toRealPath()` for existing objects; and recognizing the limits of "check then open" against concurrent filesystem modifications (*TOCTOU*). Core NIO.2 APIs date back to Java 7 and **remain appropriate in Java 17+**.

## 1. Problem: Allow Inside Zone A, Reject Paths Going Outside Zone A

Suppose an application only permits reading documents inside a system-managed directory:

```text
allowed/
  reports/
    jan.txt
    feb.txt
  images/
    icon.png

outside/
  secret.txt
```

This is a **directory structure diagram**, not file-creation commands. If a request asks for `reports/jan.txt`, the system can accept it. If a request asks for `../outside/secret.txt`, policy must **reject** it, even if the application still has filesystem permissions to read that file.

The control objective is called **path containment**: a path is accepted only if it lies within the permitted path/resource area according to a **defined policy**.

Yet "inside" has at least two meanings to distinguish:

1. **Syntactic (*lexical*) containment:** after building an absolute `Path` and collapsing `.`/`..` segments, the candidate's name elements begin with the base's name elements.
2. **Real filesystem object (*physical/real*) containment:** once symbolic links and filesystem entities are resolved, the actual target object lies beneath the allowed scope.

These two meanings are **not always equivalent**. A path looking like `allowed/link/secret.txt` can traverse a symbolic link `link` pointing to `outside`. It passes the lexical check yet **fails** a real-path check if existing paths are verified properly.

**Critical limitation:** even checking the real path first and then calling `Files.readString` or `Files.newOutputStream` **does not automatically eliminate race conditions** if someone else has permission to alter directories/symlinks between the two operations. Never present a single `startsWith` or `toRealPath` check as an absolute sandbox.

## 2. Distinguishing `Path` from Path Character Strings

`Path` represents a path according to **file-system provider rules**. It has a root component and **name elements**. Java can inspect structural relationships using standard methods:

```java
Path base = Path.of("safe").toAbsolutePath().normalize();
Path candidate = base.resolve("docs").resolve("report.txt").normalize();

boolean inside = candidate.startsWith(base);
```

This is a snippet with `import java.nio.file.Path`. On a typical default provider, `inside` is `true`. Regardless of whether the machine separator is `/` or `\`, `Path.startsWith(Path)` compares **path components**, not simply `String.startsWith`.

Since Java 7, `java.nio.file.Paths.get(...)` can be used to create Paths. `Path.of(...)` was added in Java 11 and is used in the Java 17+ programs in this lesson. Containment rules and reading Path structure remain current knowledge.

### 2.1. Why is `String.startsWith` error-prone?

String comparison:

```java
String base = ".../safe";
String candidate = ".../safe-backup/report.txt";
boolean allowed = candidate.startsWith(base); // Can be true even though outside.
```

This snippet illustrates a **design flaw**, not a security check. `safe-backup` merely shares a character prefix with `safe`; it is **not a child** of the `safe` directory.

Fix by comparing `Path` values after converting them into a matching context/path form:

```java
Path base = Path.of("safe").toAbsolutePath().normalize();
Path sibling = base.resolveSibling(base.getFileName() + "-backup")
                   .resolve("report.txt");

boolean allowed = sibling.startsWith(base); // false.
```

`sibling`'s name elements contain `safe-backup` at that position, not `safe`. `Path.startsWith` evaluates the relationship along **component boundaries**, preventing string-prefix confusion.

**Do not confuse:** `Path.startsWith(String other)` (if calling the String overload on Path) also converts the argument to a Path and compares using `Path` semantics. The main mistake is **`candidate.toString().startsWith(base.toString())`**.

### 2.2. Four operators do not share the same job

| API | Meaning | Accesses the filesystem? |
| --- | --- | --- |
| `base.resolve(relative)` | Appends paths per provider rules | No |
| `path.toAbsolutePath()` | Converts Path to absolute form | Does not require verifying file existence |
| `path.normalize()` | Collapses `.` and `..` segments syntactically | No |
| `path.startsWith(base)` | Compares prefixes by root/name elements | No |
| `path.toRealPath()` | Retrieves the real path of an existing object, per symlink resolution rules | Yes |

Pick the checking layer appropriate for the upcoming action. If verifying that a Path belongs to a directory **syntactically**, the first four methods play the primary role. If protecting an action on an **existing file** where symlinks may exist, `toRealPath` is a key additional layer.

## 3. Absolute Inputs, Relative Inputs, and `..`

An application usually requires callers to submit a **relative path** like `reports/jan.txt` rather than a full OS path.

Examples to distinguish:

| Caller-supplied value | Meaning and illustrative policy |
| --- | --- |
| `reports/jan.txt` | A relative path that can lie inside the allowed area |
| `reports/../ok.txt` | After lexical normalization, still inside base; acceptable if policy permits |
| `../secret.txt` | Attempts to climb to parent directory; must be rejected when normalized target is outside |
| `a/../../secret.txt` | Despite starting with an inner folder name `a`, normalization escapes outside |
| `.` | Points to `base` itself; may be rejected if API allows only a **file inside**, not the root directory itself |
| Absolute path | Can point outside the allowed area; illustrative policy **rejects immediately** |

**Important rule:** before evaluating containment, specify **what input forms are allowed**. If an API states it accepts only *relative paths*, reject absolute inputs upfront. Do not rely on `resolve` always "tucking" an absolute path under `base`, because `resolve` rules prioritize an absolute input path.

### 3.1. Normalizing after joining

A common sequence of operations:

```java
Path base = trustedRoot.toAbsolutePath().normalize();
Path requested = Path.of(userSuppliedText);
Path candidate = base.resolve(requested).normalize();
```

This is a snippet: `trustedRoot` is a trusted configured Path and `userSuppliedText` is the string to validate. Before `resolve`, confirm `requested` is **not absolute** per policy. After `resolve`, normalize so `..` segments are collapsed in the Path representation.

**Do not only normalize the input string and compare text:** this must consider both the **base Path** and **candidate Path** after joining via the provider. When root/base starts relative, both sides must be brought to a consistent context before comparing.

### 3.2. Should every `..` component be banned?

A conservative policy may **forbid all `..` components** from the start if the application has no business reason for them. Still, that is a **policy decision**, not a mandatory Java requirement.

For instance, `reports/../ok.txt` after normalization is still `ok.txt` inside `base`; if the API permits paths with parent references that collapse inward, lexical containment may allow it. If the input convention allows only simple names or "no upward segments", simply reject `..` during parsing/validation.

Do not confuse "rejected `..`" with "fully secured": symbolic links, absolute inputs, and race conditions still require separate policies.

## 4. Complete Program: Checking Lexical Containment

This is a **structural check**, useful when the root and directory contents are trusted or when first filtering requests that might escape via `..`. It **does not** verify resources exist on disk and **does not automatically stop symlink escapes**.

Save as `LexicalContainmentDemo.java`:

```java
import java.nio.file.Path;
import java.util.Objects;

public class LexicalContainmentDemo {
    static Path checked(Path base, Path supplied) {
        Objects.requireNonNull(base, "base required");
        Objects.requireNonNull(supplied, "supplied required");
        if (!base.isAbsolute()) {
            throw new IllegalArgumentException("base must be absolute");
        }
        if (supplied.isAbsolute()) {
            throw new IllegalArgumentException("absolute input forbidden");
        }
        Path target = base.resolve(supplied).normalize();
        if (!target.startsWith(base) || target.equals(base)) {
            throw new IllegalArgumentException("outside permitted directory");
        }
        return target;
    }

    static void attempt(String label, Path base, Path supplied) {
        try {
            Path target = checked(base, supplied);
            String relative = base.relativize(target).toString().replace('\\', '/');
            System.out.println(label + "=ACCEPT:" + relative);
        } catch (IllegalArgumentException error) {
            System.out.println(label + "=REJECT");
        }
    }

    public static void main(String[] args) {
        Path base = Path.of("sandbox").toAbsolutePath().normalize();

        attempt("nested", base, Path.of("reports", "2026.txt"));
        attempt("escape", base, Path.of("..", "secret.txt"));
        attempt("doubleEscape", base, Path.of("a", "..", "..", "secret.txt"));
        attempt("withinAfterNormalize", base, Path.of("a", "..", "ok.txt"));
        attempt("rootOnly", base, Path.of("."));
        attempt("absoluteInput", base, base.resolve("escape.txt"));
    }
}
```

Compile/run on JDK 17+:

```bash
javac -encoding UTF-8 --release 17 LexicalContainmentDemo.java
java LexicalContainmentDemo
```

Verified exact stdout (example normalizes separators **solely for display**):

```text
nested=ACCEPT:reports/2026.txt
escape=REJECT
doubleEscape=REJECT
withinAfterNormalize=ACCEPT:ok.txt
rootOnly=REJECT
absoluteInput=REJECT
```

### 4.1. Analyzing each scenario

- `nested` is `reports/2026.txt`: after `base.resolve(...)` and `normalize()`, candidate still starts with base and is not equal to base, so it is accepted.
- `escape` is `../secret.txt`: normalizing moves candidate above base, making `candidate.startsWith(base)` false; rejected.
- `doubleEscape` has `a/../../secret.txt`: despite an initial subdirectory name, the normalized path goes outside; rejected.
- `withinAfterNormalize` has `a/../ok.txt`: results in `ok.txt` inside base; permitted by demo policy.
- `rootOnly` has `.`: corresponds to `base` itself. `Path.startsWith(base)` would be true, yet the demo **forbids using `base` as the final target** via `target.equals(base)` because this API targets files **inside** the zone.
- `absoluteInput` passes an absolute Path; the application rejects it **before** resolving.

Paths are printed in relative form to avoid exposing or depending on the actual working directory. `replace('\\','/')` is strictly for **stdout display**, neither validating nor passing Paths to the filesystem.

### 4.2. Preconditions of the illustrative method

`checked` requires `base` to already be absolute. In real code, normalize `base` from trusted configuration and control its lifecycle. If `base` itself contains unnormalized `..` segments, lexical comparisons can become confusing.

Typically `base` is built once:

```java
Path base = configuredRoot.toAbsolutePath().normalize();
```

This is a snippet; `configuredRoot` must come from trusted configuration and be validated. **Never** take `configuredRoot` directly from the same untrusted input you are trying to confine. If a caller can choose the root too, every containment check becomes meaningless for access control.

If an API allows selecting the **`base` directory itself**, intentionally omit the `target.equals(base)` condition; do not assume root must always be allowed or forbidden for every problem.

## 5. Program Demonstrating the String Prefix Trap

Save as `PrefixBoundaryDemo.java`:

```java
import java.nio.file.Path;

public class PrefixBoundaryDemo {
    public static void main(String[] args) {
        Path base = Path.of("safe").toAbsolutePath().normalize();
        Path sibling = base.resolveSibling(base.getFileName() + "-backup")
                .resolve("report.txt");
        Path child = base.resolve("docs").resolve("report.txt");

        System.out.println("stringPrefix=" +
                sibling.toString().startsWith(base.toString()));
        System.out.println("segmentPrefix=" + sibling.startsWith(base));
        System.out.println("childPrefix=" + child.startsWith(base));
        System.out.println("rootIsInsideWhenAllowed=" + base.startsWith(base));
        System.out.println("lexicalParentContained=" +
                base.resolve("docs").resolve("..").resolve("ok.txt")
                        .normalize().startsWith(base));
    }
}
```

```bash
javac -encoding UTF-8 --release 17 PrefixBoundaryDemo.java
java PrefixBoundaryDemo
```

Verified stdout:

```text
stringPrefix=true
segmentPrefix=false
childPrefix=true
rootIsInsideWhenAllowed=true
lexicalParentContained=true
```

**Why is this an important test?**

- `base` ends with name element `safe`.
- `sibling` has name element `safe-backup`, a **different name**, even though the character string starts with `safe`.
- `String.startsWith` returns true → a **buggy** check would accept out-of-scope paths.
- `Path.startsWith(Path)` returns false → compares **by name boundaries**, without confusing the two directories.
- `base.startsWith(base)` returns true: **Path prefix matching includes `base` itself**, so if you only want strict children, add a distinct-from-root policy check.

Do not manually append `/` to the end of `base`'s name to "patch" `String.startsWith`. That still depends on separators/providers and creates edge cases. Use `Path` directly.

## 6. `Path.startsWith` Checks Name Elements, Not Access Permission

Properties of `startsWith(Path other)`:

- Inspects the root and each **name element** per file-system provider semantics.
- Does not resolve symlinks.
- Does not read files or check filesystem permissions.
- Does not automatically normalize all segments you previously supplied; call `normalize()` deliberately if that is the desired model.
- If two Paths are incompatible in filesystem/provider/root, the comparison may not yield "in scope" even if their display strings look similar.

### 6.1. Why must Paths be compared in the same context?

If one Path is relative and the other is absolute, asking "starts with" may not carry the containment meaning expected. Therefore, start from a trusted base and construct candidates **from that base**. For existing objects, you should usually compare two `toRealPath()` values to resolve symlinks and canonical names.

On operating systems with case-insensitive filesystems, how Path/provider handles letter casing can differ from case-sensitive environments. Do not manually normalize casing via `toLowerCase()` on path strings as a cross-platform fix; use provider-aware operations and test on real systems.

### 6.2. `normalize()` does not verify file existence

`Path.of("folder","..","secret.txt").normalize()` yields `secret.txt` even if `folder` does not exist. This is a **lexical transformation**, not a directory query.

If the goal is solely checking *allowed path names*, that is useful. If the goal is accessing an existing file targeting the real object, see the next steps.

### 6.3. Restricting names containing separators

If an API accepts a single filename (no nested subdirectories), validate per its own contract: the path must have **exactly one valid name element**, not be absolute/root-only, not be `"."` or `".."`, and contain no forbidden navigation syntax.

An application that only accepts `avatar.png` usually has no reason to widen its attack surface by permitting `folder/subfolder/avatar.png`. Only apply multi-level containment when subdirectories are genuinely needed. **Narrowing input capabilities** is usually easier to secure than accepting every path variation.

## 7. Existing Objects: Using `toRealPath()` to Detect Symlinks

`toRealPath()` returns the real path of an **existing** file/directory; by default, it **resolves symbolic links** to their final destination (per provider policy).

Example:

```java
Path realBase = allowedDirectory.toRealPath();
Path realTarget = requestedFile.toRealPath();

if (!realTarget.startsWith(realBase)) {
    throw new SecurityException("outside allowed directory");
}
```

This is a **snippet inside a method declaring or handling `IOException`**, with existing `allowedDirectory`/`requestedFile`. It is a **point-in-time execution check**, not proof that a file handle will always point to the same object if concurrent filesystem mutations occur.

### 7.1. Ensure the base itself is a trusted directory

Calling `toRealPath()` on both root and target compares two Paths in the same real representation. Still, `root` must come from trusted configuration and system policy; if `root` is a symlink mutable by untrusted parties, resolving `root` once does not make it an immutable anchor.

You should have:
- An allowed directory created and controlled by the application/administrator.
- Filesystem permissions preventing untrusted users from altering directory structure, links, or parents.
- The real root (`realBase`) determined prior to the access session and managed within reasonable scope.
- Specialized strategies when an object can still be swapped between check time and open time.

### 7.2. What does `toRealPath()` do if the file does not exist yet?

`requestedFile.toRealPath()` typically throws `IOException`/`NoSuchFileException` when the file does not exist. Therefore, do not use the **existing-file** check directly to gate **newly created files**. For create-new workflows, inspect the existing parent and perform file creation under a separate policy, illustrated in section 10.

## 8. Runnable Example: Checking Existing Files

Save as `ExistingFileContainmentDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

public class ExistingFileContainmentDemo {
    static Path checkExisting(Path allowedDirectory, Path requested)
            throws IOException {
        Path realBase = allowedDirectory.toRealPath();
        Path realRequested = requested.toRealPath();
        if (!realRequested.startsWith(realBase) || realRequested.equals(realBase)) {
            throw new SecurityException("outside allowed directory");
        }
        return realRequested;
    }

    public static void main(String[] args) throws IOException {
        Path base = Files.createTempDirectory("allowed-");
        Path sub = base.resolve("reports");
        Path file = sub.resolve("note.txt");
        Path outside = Files.createTempFile("outside-", ".txt");
        try {
            Files.createDirectory(sub);
            Files.writeString(file, "hello", StandardCharsets.UTF_8);

            Path checked = checkExisting(base, file);
            System.out.println("inside=" +
                    checked.startsWith(base.toRealPath()));
            System.out.println("filename=" + checked.getFileName());
            System.out.println("text=" + Files.readString(checked, StandardCharsets.UTF_8));

            try {
                checkExisting(base, outside);
                throw new AssertionError("Outside file was accepted");
            } catch (SecurityException expected) {
                System.out.println("outside=REJECT");
            }

            try {
                checkExisting(base, sub.resolve("missing.txt"));
                throw new AssertionError("Missing file was accepted");
            } catch (NoSuchFileException expected) {
                System.out.println("missing=REJECT");
            }
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(sub);
            Files.deleteIfExists(base);
            Files.deleteIfExists(outside);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 ExistingFileContainmentDemo.java
java ExistingFileContainmentDemo
```

Stdout in an environment permitting temp file creation:

```text
inside=true
filename=note.txt
text=hello
outside=REJECT
missing=REJECT
```

**Explaining each path:**

1. `Files.createTempDirectory` creates a real base; `Files.createDirectory` creates a real subdirectory.
2. `Files.writeString` (since Java 11) writes `"hello"`.
3. `checkExisting` resolves `realBase` and `realRequested`. The file under `reports` has a real path starting with base, so it is accepted.
4. A temp file **outside base** is rejected because `realRequested.startsWith(realBase) == false`. It does not rely on coincidentally similar prefix names.
5. A nonexistent file raises `NoSuchFileException`, meaning it cannot be confirmed as an existing file under the policy.
6. `finally` deletes only temp files/directories created by the program itself. Never reuse cleanup snippets to delete real user data.

**Important:** the example has a `checkExisting` step followed by a separate `Files.readString(checked)` step. In a threat model where an adversary can modify the filesystem between those two steps, this is **not yet a race-free guarantee**. `checkExisting` means checking at call time; it does not lock a subsequent open to the same inode/object.

### 8.1. When should you return the real-resolved `Path`?

Returning the real Path helps callers work with the verified object representation, reducing the risk of accidentally falling back to a lexical path through the original symlink. Still, filesystem entities can change after the method returns, so **returning a Path does not lock the object**. Where high security is needed, restrict directory modification permissions and use handle-based operation strategies.

### 8.2. Do not use `Files.exists` as a "safety certification" step

The pattern:

```java
if (Files.exists(candidate)) {
    Files.readString(candidate);
}
```

is a **snippet lacking risk and error handling**. `exists` does not prove `candidate` is under base, does not prevent symlink escape, and the file can be deleted/replaced between check and read. A better pattern is opening the file per defined policy and handling `IOException`/permissions per contract. Do not substitute `Files.exists` for `toRealPath`/`Path.startsWith`.

## 9. Symlink Trap: Path Looks Inside Yet Target Lies Outside

Example:

```text
base/
  shortcut -> /some/outside/directory
  shortcut/secret.txt

outside/
  secret.txt
```

This is a **symbolic link illustration diagram**, not syntax executable on every OS. If `shortcut` is a symlink to an external directory, then `base/shortcut/secret.txt`:

- **Lexical containment:** true, because the name elements start with `base`.
- **Real containment:** false, because the system resolves the link to the outside directory.

### 9.1. Program testing symlink capability conditionally

Save as `SymlinkEscapeDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class SymlinkEscapeDemo {
    public static void main(String[] args) throws IOException {
        Path base = Files.createTempDirectory("allowed-");
        Path outside = Files.createTempDirectory("outside-");
        Path secret = outside.resolve("secret.txt");
        Path link = base.resolve("shortcut");
        try {
            Files.writeString(secret, "secret", StandardCharsets.UTF_8);
            try {
                Files.createSymbolicLink(link, outside);
            } catch (UnsupportedOperationException | IOException | SecurityException noLink) {
                System.out.println("symlinkTest=SKIPPED");
                return;
            }

            Path candidate = link.resolve("secret.txt");
            boolean lexical = candidate.normalize().startsWith(base.normalize());
            boolean physical = candidate.toRealPath().startsWith(base.toRealPath());

            System.out.println("lexicalInside=" + lexical);
            System.out.println("realInside=" + physical);
            if (!lexical || physical) {
                throw new AssertionError("Unexpected symbolic-link containment");
            }
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(secret);
            Files.deleteIfExists(base);
            Files.deleteIfExists(outside);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 SymlinkEscapeDemo.java
java SymlinkEscapeDemo
```

**Output on a machine permitting symlink creation:**

```text
lexicalInside=true
realInside=false
```

**Output in an environment denying or not supporting symlink creation** (such as a Windows test environment without required privileges):

```text
symlinkTest=SKIPPED
```

Both branches are intentional; this test depends on **OS capability and permissions**. If the symlink is created, assertions strictly verify `lexical` is true while `physical` is false. If it cannot be created, the program explicitly logs `SKIPPED` instead of pretending it proved that property. Run tests in a CI environment supporting symlinks if this is an important security requirement.

### 9.2. Should you just pass `LinkOption.NOFOLLOW_LINKS`?

`LinkOption.NOFOLLOW_LINKS` controls following symbolic links in APIs that support this option. However, you cannot simply add the option in one place and conclude **the entire path including all parent directories** contains no symlinks. No-follow semantics differ across methods and providers. For safe traversal, design explicitly how **each component** is resolved, which directory permissions are trusted, and when file handles are opened.

**Technical note:** `toRealPath(LinkOption.NOFOLLOW_LINKS)` is not a drop-in replacement for `toRealPath()` when the goal is identifying the **real target across symlinks**. It deliberately alters link-following rules. Which choice is right depends on policy: *ban symlinks*, *allow symlinks only if the real target stays inside the zone*, or *follow provider semantics*.

## 10. Nonexistent Files: Checking the Real Parent and Creating Without Overwriting

An upload system needs to create a **new** file; the target does not exist yet, so calling `toRealPath()` on the new file itself does not work as in section 8.

A **risk-reduction strategy for application-controlled directories**:

1. Root comes from trusted configuration and already exists.
2. Accept only relative paths per policy; reject absolute inputs.
3. Construct candidate via `base.resolve(relative).normalize()`.
4. Require lexical candidate to lie inside `base`; forbid candidate equal to `base` when the target must be a file.
5. Determine `candidate.getParent()` and call `parent.toRealPath()` when parent already exists.
6. Accept only if **real parent** still resides inside real base.
7. Create the file with an operation requiring the **target name not to exist yet**, such as `StandardOpenOption.CREATE_NEW`.
8. Restrict directory modification permissions to the application; if an adversary can swap `parent` between step 6 and step 7, **TOCTOU still exists**.

**Step 8 is not a minor detail.** Two separate checks may succeed at their respective moments while an attacker with write access alters directory entries before file open. For systems facing adversarial inputs or multi-tenant environments, use directory-handle-based operations where supported by the provider and lock down filesystem permissions.

### 10.1. Complete program: create-new with location validation

Save as `NewFileContainmentDemo.java`:

```java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class NewFileContainmentDemo {
    static Path destination(Path root, Path relative) throws IOException {
        if (relative.isAbsolute()) {
            throw new IllegalArgumentException("absolute forbidden");
        }
        Path base = root.toRealPath();
        Path candidate = base.resolve(relative).normalize();
        if (!candidate.startsWith(base) || candidate.equals(base)) {
            throw new IllegalArgumentException("outside allowed directory");
        }
        Path parent = candidate.getParent();
        Path realParent = parent.toRealPath();
        if (!realParent.startsWith(base)) {
            throw new IllegalArgumentException("parent follows link outside");
        }
        return realParent.resolve(candidate.getFileName());
    }

    public static void main(String[] args) throws IOException {
        Path base = Files.createTempDirectory("uploads-");
        Path folder = base.resolve("incoming");
        Path file = folder.resolve("note.txt");
        try {
            Files.createDirectory(folder);
            Path checked = destination(base, Path.of("incoming", "note.txt"));
            try (OutputStream output = Files.newOutputStream(
                    checked, StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE)) {
                output.write("ok".getBytes(StandardCharsets.UTF_8));
            }
            System.out.println("created=" + Files.isRegularFile(file));
            System.out.println("content=" + Files.readString(file, StandardCharsets.UTF_8));

            try {
                destination(base, Path.of("..", "outside.txt"));
                throw new AssertionError("Escape was accepted");
            } catch (IllegalArgumentException expected) {
                System.out.println("escape=REJECT");
            }

            try (OutputStream ignored = Files.newOutputStream(
                    checked, StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE)) {
                throw new AssertionError("Existing file was overwritten");
            } catch (FileAlreadyExistsException expected) {
                System.out.println("overwrite=REJECT");
            }
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(folder);
            Files.deleteIfExists(base);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 NewFileContainmentDemo.java
java NewFileContainmentDemo
```

Verified stdout:

```text
created=true
content=ok
escape=REJECT
overwrite=REJECT
```

**What the program verifies:**

- `destination(...)` performs lexical checking, then calls `toRealPath()` on the existing parent.
- A filename inside an allowed subdirectory can be created.
- `Path.of("..","outside.txt")` is rejected before any file is created outside.
- `Files.newOutputStream(..., CREATE_NEW, WRITE)` refuses to overwrite an existing file, including if the target name was taken; on contract-compliant providers, `CREATE_NEW` atomically checks existence and creates the new entry.
- These operations execute inside a temp directory owned by the program and are cleaned up afterward.

**Do not overclaim:** `CREATE_NEW` prevents overwriting **at the final name** per open/create contract, yet **does not lock all parent directories** if someone else mutates them concurrently. The `root` parameter must also come from a verified scope and never from the same untrusted input.

### 10.2. Why not use default `Files.newOutputStream(path)`?

When no open options are passed, the API can create a new file **or truncate an existing file**. If a write is an upload that must **not overwrite**, that is an unnecessary risk.

`CREATE_NEW` states an explicit policy: create only if nonexistent. If the product **needs** overwriting, enforce explicit authorization, integrity checks, and a safe file replacement workflow; never implicitly assume every user-supplied filename has overwrite permission.

### 10.3. What if parent does not exist yet?

`parent.toRealPath()` fails when the parent directory does not exist. That is intentional in the example: it requires parent directories to already be created and controlled by the application. If the system permits creating nested subdirectories too, design a segment-by-segment creation workflow with permission checks and proper symlink/handle controls.

You cannot simply add `Files.createDirectories(untrustedPath)` before validation and call it safe: you might already have created directories outside root before detecting the error.

## 11. TOCTOU: Valid at Time A Does Not Guarantee Valid at Time B

**TOCTOU** stands for *time of check to time of use*. It can occur when:

```text
T1: Application checks /allowed/reports/file.txt => inside base
T2: Another actor replaces /allowed/reports with a symlink pointing outside
T3: Application re-opens the name /allowed/reports/file.txt
T4: The name at time T3 can lead to a different file than at T1
```

This is a risk diagram; feasibility depends on **directory/symlink modification permissions**, the filesystem, and how the program opens files.

### 11.1. What `toRealPath()` solves and does not solve

`toRealPath` resolves symbolic links and components to find a **real path at call time**. It is very effective at catching existing symlinks pointing out of scope. Yet when a subsequent operation opens the file **by name**, the filesystem can change in between.

Similarly, calling `Files.exists` then `Files.newInputStream` does not remove races. The root risk does not lie in one specific method, but in the **non-atomic check-then-use sequence**.

### 11.2. Mitigations based on threat model

- **Prefer application-managed directories:** ordinary users lack permission to alter directory entries and symlinks in root/parent folders.
- **Use atomic operations where available:** e.g., `CREATE_NEW` to prevent existing filename/overwrite races during creation.
- **Use directory-handle-relative operations** when security demands it: Java NIO.2 offers `SecureDirectoryStream` on supporting providers.
- **Do not re-open unchecked paths:** once you hold a suitable file handle, operate on the open handle rather than repeatedly checking names and reopening without control.
- **Restrict process privileges:** even if code has a bug, the application's OS account should lack read/write permissions to system areas outside its responsibility.
- **Test against a realistic attacker model:** an environment where users only send requests differs significantly from one where users can create symlinks inside upload directories.

**No single `normalize().startsWith(...)` statement can replace all of these layers.**

## 12. `SecureDirectoryStream`: For Race-Sensitive Access

`java.nio.file.SecureDirectoryStream` has existed since Java 7, implementing operations relative to an **open directory** rather than mutable Path names. Javadoc describes it for applications needing to traverse/operate on directories in a way that reduces race conditions.

Typical operations include opening streams of subdirectories, acquiring channels, reading attributes, and deleting/moving entries by name relative to a directory handle.

**Two limitations to know:**

1. `SecureDirectoryStream` is available only if **supported by the file-system provider/OS**. Calling `Files.newDirectoryStream(dir)` is **not guaranteed** to return an object implementing `SecureDirectoryStream`.
2. You must still design **step-by-step name traversal**, symlink/no-follow rules, and access permissions. Passing a multi-level path containing uncontrolled links without respecting semantics does not automatically yield a safe sandbox.

A snippet strictly for detecting capability support:

```java
try (java.nio.file.DirectoryStream<Path> opened =
         java.nio.file.Files.newDirectoryStream(base)) {
    if (opened instanceof java.nio.file.SecureDirectoryStream) {
        // Directory-handle-relative operations can be designed here.
    } else {
        // Capability missing: use an appropriate fallback or reject.
    }
}
```

This is a **snippet inside a method with `Path` imported, an existing `base`, and `IOException` handling**, not a complete security workflow. `SecureDirectoryStream` extends `AutoCloseable` via `DirectoryStream`, so it must be closed with `try-with-resources`.

When the provider lacks support, choose an action **aligned with your threat model**: tighten directory permissions, use an isolated staging area, or refuse functionality requiring race-free guarantees. Never claim "equivalent safety" simply because you added `Files.isSymbolicLink`.

## 13. `NOFOLLOW_LINKS`, Symlinks, and Hard Links

Some assume:

```java
boolean linked = Files.isSymbolicLink(path);
if (!linked) {
    // Definitely safe?
}
```

This is an **insufficient check pattern**. There are at least two issues:

- A symlink can exist in a **parent directory**, not the leaf `path`.
- Between check and use, an entry can be replaced if another actor has filesystem write permissions.

`LinkOption.NOFOLLOW_LINKS` is helpful when working with APIs that accept link-following options; however, do not generalize that it can "lock" an entire normalized path. Consult the specific method docs, OS/provider support, and directory permission state.

**Hard links** also remind us that "a path lies under base" does not always mean "this data originates from and is exclusively owned by base". On filesystems supporting hard links, the same content/inode can have multiple names in different locations per system permissions. Data permission policies must account for the real source of resources, not just name shapes.

**Filesystem permissions remain a critical final defense:** programs handling resources should run with least privilege. Never grant whole-disk access expecting a single Path check to substitute for OS permissions.

## 14. When Input Comes from URLs, HTTP Uploads, or ZIP Entries

`Path.of(raw)` parses a **filesystem path string**, without knowing URL/HTTP escaping conventions or archive formats.

If input comes from a URL:
- The HTTP layer has often performed some parsing/decoding per contract.
- `%2e%2e` is literally percent signs and characters if passed straight to `Path.of`; it **does not automatically turn into `..`** inside Path.
- Yet if another layer decodes again, the same data can change meaning. Identify the **exact final path string actually used** and validate at that boundary, avoiding checking one string and opening a file with another.

If input is a ZIP entry name or uploaded filename:
- Never trust client-supplied names to stay inside allowed boundaries.
- An entry name may contain separators, `..`, or an absolute path.
- If extracting into a root, inspect each entry by Path structure, respect archive format semantics, and control symlinks/parents.
- Do not assume a URL path and a filesystem Path follow the same separator rules on every platform.

The core rule is **validate after appropriate parsing/canonicalization and before performing the operation**, on the exact representation used by the operation.

## 15. Scope Limits: "Valid Path" Does Not Mean "Authorized to Read/Write"

Suppose a file sits under `allowed/users/alice/private.txt`. A request from Bob might pass containment checks because it remains under root. That **does not mean Bob is authorized to access Alice's document**.

Containment answers only a **path location** condition, whereas authorization may require:
- Permissions by user/tenant/session.
- Server-issued document IDs rather than relying directly on client-chosen filenames.
- Separate permissions for read, create, update, and delete.
- File ownership metadata, classification labels, storage status.
- Rules preventing access to internal content or system-only staging directories.

One risk-reduction approach is **never accepting raw filesystem paths from clients** when the application only needs a document ID. The server maps an authorized ID to a server-controlled path. If the application genuinely needs subpaths (e.g., a file manager), containment checks remain mandatory alongside full authorization.

## 16. Designing a Validation API with a Clear Contract

Before writing the function, answer these questions:

1. **What is the input?** Single filename, multi-level relative path, absolute path, or URI?
2. **Where does root come from?** Fixed trusted config, server-selected tenant-specific directory, or user-submitted?
3. **Does the resource already exist?** Reading/renaming an existing file differs from creating a new upload.
4. **Are symlinks permitted?** If yes, only links whose **real target** stays under base, or forbid all links?
5. **Should `base` itself be permitted?** A file API usually forbids it; a directory-listing API might allow it.
6. **Is `..` allowed if it normalizes inside base?** That is an input policy choice.
7. **Can other actors mutate the filesystem concurrently?** Decides whether lexical/real-path prechecks suffice or handle-relative ops are needed.
8. **What is the actual operation?** `READ`, `CREATE_NEW`, `WRITE`, `DELETE`, or `LIST` each have distinct constraints.
9. **How are errors handled?** Malformed path, outside root, not found, permission denied, and I/O errors should be distinguished appropriately.
10. **Is there sensitive data in paths?** Do not leak full server paths/stack traces in public error responses.

API method names should reflect **their level of guarantee**. For example, `checkLexicalRelativePath(...)` clarifies structural checks only; `findRealExistingPathUnder(...)` makes clear the object must exist; `createNewFileUnderManagedRoot(...)` should implement an explicit creation policy rather than merely returning a "checked" `Path`.

**Avoid misleading names like `isSafePath(...)` when the function only calls `normalize().startsWith(...)`**; it misleads API callers into thinking symlinks/TOCTOU/authorization are all solved.

## 17. Method Selection Table by Scenario

| Scenario | Foundational check | Additional defense layers |
| --- | --- | --- |
| UI wants to display a relative path under root | `resolve`, `normalize`, `startsWith(Path)` | Name validation and display formatting |
| App only reads files from a self-controlled directory nobody else can modify | Lexical containment then open per policy | File permissions, IOException handling |
| App reads existing files where symlinks may exist | `toRealPath` of base/target then `startsWith(Path)` | Disallow/control symlinks, TOCTOU mitigation |
| App creates a new uploaded file | Relative/lexical check + existing real parent | `CREATE_NEW`, managed root, no overwrite, guard parent against races |
| App needs traversal/operations sensitive to rename/symlink races | Directory-handle-relative API | `SecureDirectoryStream` if provider supports, fallback policy |
| App receives ZIP entry names | Resolve into root and check each entry | Verify archive semantics, link entries, and operation type |
| App serves multiple users/tenants | Containment per tenant root | Authorization per user/document, isolation/permissions |
| App receives absolute paths from users | Usually reject if API only needs relative | If genuinely allowed, define root policy and check real paths |
| App accepts only a single-level filename | Check non-absolute and single valid name element | Deny traversal/dots/empty, do not create nested subdirs |
| App needs to create a file when parent doesn't exist | Step-by-step creation workflow per policy | Never `createDirectories` on untrusted path before validation |

## 18. Common Mistakes and Fixes

| Mistake | Harm | Fix |
| --- | --- | --- |
| `candidate.toString().startsWith(base.toString())` | Mistakes `safe-backup` as child of `safe` | `Path.startsWith(Path)` |
| Searching only for `"../"` string in input | Misses alternative representations/path parsing | Use `Path`, normalize, clear policy |
| Concatenating `base + "/" + userInput` | OS/provider dependent and fails on absolute paths | `Path.resolve` + validate input |
| Not rejecting absolute input when only relative is allowed | Candidate can point elsewhere | Check `isAbsolute()` before resolve |
| Comparing relative Path with absolute base | Context mismatch | Use compatible absolute/real paths |
| Not normalizing before lexical comparison | `..` can alter logical position | `resolve(...).normalize()` |
| Treating lexical containment as enough against symlinks | External links bypass check | Use `toRealPath` when real files are involved |
| Using `toRealPath` for uncreated files | Typically fails as nonexistent | Verify existing parent, create per policy |
| Treating `toRealPath` precheck as race-free | Path can change after check | Restrict directory mutation permissions / handle-relative ops |
| Thinking `NOFOLLOW_LINKS` covers all ancestors | May still follow symlinks in parents | Control each component and check API semantics |
| `Files.exists` then open without error handling | TOCTOU and does not prove containment | Open per policy and catch IOException |
| Default `Files.newOutputStream(path)` for new uploads | Can truncate existing files | Use `CREATE_NEW` when overwrite is disallowed |
| Thinking `CREATE_NEW` protects all parent directories | Only atomic at final name during creation | Control parents/permissions |
| Trusting client filename as actual server filename | Clients can send traversal or colliding names | Use server-issued IDs and check permissions |
| Using `Path.of` while targeting Java 7 | `Path.of` appeared in Java 11 | In Java 7 use `Paths.get` |
| Logging full server path into responses | Leaks machine layout and sensitive paths | Return appropriate error codes, minimal internal logs |
| Putting check logic into a helper named "safe" and skipping authorization | Wrongly accesses other users' data | Enforce authorization at the business layer |

## 19. Recommended Test Cases

A path-containment test suite should cover both **allowed paths** and **paths that must be rejected**:

1. Single-name relative path, e.g., `report.txt`.
2. Multi-level relative path, e.g., `reports/2026.txt`.
3. Path with `.` or `a/../ok.txt` whose normalized target stays inside.
4. `../outside.txt` escaping one level.
5. `a/../../outside.txt` escaping multiple levels.
6. Absolute input path when policy permits only relative.
7. Candidate equal to `base` itself (`"."`) when operation permits only child files.
8. Sibling with a similar prefix like `safe-backup` to catch String prefix bugs.
9. Existing file inside root: `toRealPath` and read succeed.
10. Real existing file outside root: rejected.
11. Nonexistent file: clear error, never reported as "verified existing".
12. Symlink from inside base pointing outside: lexical and physical checks **differ**.
13. Creating a new file with real parent inside base.
14. Creating a new file with parent symlink pointing outside base: rejected if policy requires.
15. Target filename already exists: `CREATE_NEW` refuses to overwrite.
16. File-system provider lacking symlink or secure directory operations support: handle capability explicitly.
17. Path from URL/ZIP after decoding/parsing: validate the exact final string used to open.
18. Permission denied, file modified or deleted mid-operation: handle I/O errors.
19. Multi-user/tenant: a Path validly under root that the user lacks permission to access must still be rejected.
20. Concurrent modifications to untrusted directories: test in environments with appropriate permissions and race-testing tools.

### 19.1. Tests should not depend on random temporary directory names

Programs in this lesson print **booleans, simple filenames, and status flags**. They do not hardcode a full path from `Files.createTempDirectory`, because that path has a random suffix and depends on the OS. As a result, stdout for most examples stays stable.

### 19.2. Symlink tests are capability-dependent tests

If symlinks cannot be created in the current environment, never report the test "PASSED symlink protection". Clearly record `SKIPPED` and run the test in a supporting environment when this risk is part of security requirements. That is the difference between "the program ran without crashing" and "a specific property was proven".

### 19.3. Testing permissions and lifetime

Alongside pure Path tests, build integration tests inside test-owned directories. A test can verify granting/revoking permissions, though it should never quietly alter permissions of real directories on a user's machine. Even more important is confirming that **every rejection happens before reading/writing outside the zone**.

## 20. Practice Exercises with Answers

**Question 1.** Why is `String.startsWith` insufficient for directory containment checks?  
**Answer:** It compares characters, ignoring name-element boundaries. `safe-backup` starts with `safe` yet is a different directory. Use `Path.startsWith(Path)`.

**Question 2.** After `base.resolve(Path.of("..","secret.txt")).normalize()`, is candidate always inside base?  
**Answer:** No. Normalizing can move it up to a parent directory outside base; check `startsWith(base)` afterward.

**Question 3.** If an API allows only relative paths, what check is needed before `resolve`?  
**Answer:** Reject `supplied.isAbsolute()`, then join onto base and normalize per policy.

**Question 4.** True or false: `candidate.startsWith(base)` is true when `candidate.equals(base)`.  
**Answer:** True. If the API only allows files **inside**, explicitly reject `candidate.equals(base)`.

**Question 5.** Does `normalize()` open files or check symlinks?  
**Answer:** No. It is a lexical reduction without querying the filesystem.

**Question 6.** Why is `toRealPath()` needed when symlinks exist?  
**Answer:** To inspect the real path of an existing file/directory after resolving symbolic links per policy, detecting links pointing outside base.

**Question 7.** Can `toRealPath()` be used directly for a new file not yet created?  
**Answer:** Usually not; a nonexistent file throws an error. Verify the existing real parent and create the file via an appropriate operation.

**Question 8.** Why does checking real path then opening by name still carry risk?  
**Answer:** Paths/symlinks can be altered between check and open if another actor has write access; this is TOCTOU.

**Question 9.** What does `CREATE_NEW` guarantee?  
**Answer:** It refuses to create at the final name if that object already exists, with atomic existence checking and creation per contract. It **does not** lock all parent directories.

**Question 10.** Can you rely entirely on `Files.exists` to certify a file is safe?  
**Answer:** No. It checks neither containment/authorization nor eliminates races.

**Question 11.** If creating a symlink is denied during a test, should you log "symlink-safe PASS"?  
**Answer:** No. Log `SKIPPED` and test in a supporting environment when verification is needed.

**Question 12.** Is `SecureDirectoryStream` always available in every JDK/OS?  
**Answer:** No. It is a Java API, yet capability depends on the file-system provider/OS; check before relying on it.

**Question 13.** If a Path sits under base yet belongs to another user's data, should reading be allowed?  
**Answer:** Not on containment alone. Enforce authorization by user/tenant/document.

**Question 14.** Why not send the full real path back to the client upon rejection?  
**Answer:** It can leak machine layout or sensitive data locations. Return appropriate messages/error codes; log details internally under control.

**Question 15.** Did Java 7 already have `Path.of(...)`?  
**Answer:** No. Use `java.nio.file.Paths.get(...)`. `Path.of(...)` arrived in Java 11, while core path containment APIs still apply.

**Question 16.** Is rejecting strings containing `".."` enough?  
**Answer:** No. You must account for actual parsing/decoding, absolute paths, symlinks, filesystem permissions, and race conditions.

### Practice A — Lexical checking

Run `LexicalContainmentDemo`; add `Path.of("reports","..","images","icon.png")` and observe whether it is accepted under the demo policy. Try changing the condition to forbid **all** `..` components and explain the difference between policy and Java rules.

### Practice B — Prefix trap

Run `PrefixBoundaryDemo`; change `safe-backup` to `safe-logs` and verify why `String.startsWith` still fails while `Path.startsWith` returns false.

### Practice C — Real files

Run `ExistingFileContainmentDemo`, adding a file in a second subdirectory of root and a file in a sibling directory. Ensure the method accepts only files genuinely under root.

### Practice D — Symlink

Run `SymlinkEscapeDemo` in an environment supporting symbolic links, verifying `lexicalInside=true`/`realInside=false`. If the test is skipped, document the environment limitation instead of guessing.

### Practice E — Create new

Run `NewFileContainmentDemo`, confirming `CREATE_NEW` prevents overwriting. Then test with a nonexistent parent: it must fail when obtaining the parent's real path rather than creating an entire tree out of scope.

### Practice F — Allowing root policy

Modify `checked(...)` to permit `candidate` equal to `base` in a directory-listing API, while still forbidding it in a child-file-reading API. Write two tests showing the difference in **business contracts**.

### Practice G — Access permissions

Create two separate tenant directories; write a method accepting only a document ID and mapping it to a server-chosen relative filename. Attempt requesting another tenant's document and ensure **authorization** is checked even when the Path sits under a shared root.

### Practice H — Threat model

Write a short table listing "can the requester create symlinks?", "can they alter parent folders?", "can they create colliding filenames?", and "which OS privileges does the app run with?"; from that, decide when lexical checks are just input filtering and when directory-handle-relative operations are required.

## 21. Official Documentation

- [Java SE 17 — Path](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): `resolve`, `normalize`, `startsWith`, `toAbsolutePath`, and `toRealPath`.
- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `newInputStream`, `newOutputStream`, `newByteChannel`, inspecting/allocating filesystem resources.
- [Java SE 17 — StandardOpenOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/StandardOpenOption.html): `CREATE_NEW` and file open options.
- [Java SE 17 — SecureDirectoryStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SecureDirectoryStream.html): relative-to-directory handle operations for race-sensitive applications.
- [Java SE 17 — LinkOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/LinkOption.html): `NOFOLLOW_LINKS` option on compatible APIs.
- [Java SE 17 — FileSystem](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystem.html): provider-specific path rules.
- [Java SE 17 — Paths](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Paths.html): Java 7-style `Path` creation.
- [Java SE 17 — IOException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/IOException.html): error model when filesystem objects are missing or inaccessible.

**Core summary:** Checking whether a path stays inside an allowed directory must use **`Path` along name-element boundaries**, not `String` prefixes. For relative inputs, perform `resolve` + `normalize` + `startsWith(Path)` for **lexical containment**. For real files and symlinks, `toRealPath()` adds **real containment** checks. When opening/creating/deleting real files, account for **filesystem permissions, symlinks, TOCTOU, atomic options like `CREATE_NEW`, and per-user authorization**. A sound check at the path layer is necessary, yet becomes a secure system only when paired with the right threat model and I/O operations.
