# Java 7 — Path: Absolute, Relative Paths, and the Working Directory

## Lesson Objectives

When a Java application needs to open a file, create a directory, write logs, or read configuration, a string such as `"config/app.properties"` **does not by itself specify where the file resides**. Its meaning depends on three concepts:

1. **Relative path:** describes a location relative to a base path, typically the **current working directory** of the running process.
2. **Absolute path:** specifies a path from a root according to the rules of the current file system/provider; it does not depend on prepending a working directory to become absolute.
3. **Working directory:** the context used to interpret many relative paths when a program runs. It is **not necessarily the directory containing source code, `.class` files, JAR files, or the project directory**.

Java 7 introduced NIO.2, including `java.nio.file.Path`, `Paths`, and `Files`, and these APIs are still used on JDK 17+ and modern Java releases. `Path` represents a path on a file system; `Files` performs the actual I/O operations. Using `Path` properly makes code clearer than manually concatenating strings with `"/"` or `"\\"`.

After this lesson, you will be able to:

- Predict the results of `isAbsolute()`, `getRoot()`, `getParent()`, `getFileName()`, and `getNameCount()`.
- Understand how relative paths are interpreted against the working directory.
- Use `resolve`, `resolveSibling`, `normalize`, `relativize`, and `toAbsolutePath` with the right semantics.
- Distinguish **lexical** transformations from `toRealPath()`, which accesses the file system.
- Diagnose "works in the IDE but fails when deployed" bugs caused by working directory confusion.
- Design paths relative to a project or an explicitly passed base directory rather than relying on where code was compiled.
- Work with real files, `file:` URIs, and differences across Windows/Linux/macOS.
- Recognize security limits when handling user-supplied paths, especially `..`, absolute inputs, symlinks, and race conditions.
- Write stable tests without hardcoding developer machine paths.

The complete Java programs below are **compiled with `javac --release 17` and run on Windows/modern JDK**. The examples use APIs that remain current; where a method introduced after Java 7 is mentioned, it is explicitly noted.

## 1. `Path` Is Not the File or Directory Itself

A `Path` is **an object representing a path**, which neither creates a file nor proves that the file exists. Example:

```java
Path path = Paths.get("reports", "2026", "summary.txt");
```

This is an **illustrative snippet** placed inside a method, requiring imports for `java.nio.file.Path` and `java.nio.file.Paths`. Creating `path` alone does not open or create `summary.txt` on disk.

Two API groups to distinguish:

| Task | Commonly used API | Touches the file system? |
| --- | --- | --- |
| Represent a path | `Paths.get(...)` / `Path.of(...)` | Does not require the file to exist |
| Ask whether a path is absolute | `path.isAbsolute()` | Does not require the file to exist |
| Join paths | `base.resolve(child)` | Mostly a lexical operation |
| Remove `.` and `..` lexically | `path.normalize()` | Does not require the file to exist |
| Convert to absolute | `path.toAbsolutePath()` | Does not check file existence by default |
| Get the real path | `path.toRealPath()` | Accesses the file system; may throw `IOException` |
| Check/read/write/create files | `Files.exists`, `Files.readAllBytes`, `Files.write`... | Accesses the file system |
| Create directories | `Files.createDirectories(path)` | Modifies the file system |

Since Java 7, creating a `Path` via `Paths.get(...)` has been the NIO.2-compatible way. `Path.of(...)` is a convenience factory added in **Java 11**; it is also completely appropriate when a codebase runs on modern Java. Do not refer to `Path.of` as syntax available in Java 7 if a project must compile with `--release 7`.

### 1.1. Paths carry file-system provider semantics

A `Path` can belong to the default file system or another provider. Root rules, separator characters, path comparison, URI parsing, and specific limits depend on the provider.

In particular:

- Windows typically uses `\` in displayed paths; many notations using `/` are also understood by the Windows provider in certain contexts.
- Linux/macOS on the default file system typically use `/`.
- Windows has drive letters and UNC network paths; Unix-like systems typically have root `/`.
- **Case sensitivity** is a property of the actual file system/provider and configuration; never assume every system compares names the same way.
- Valid filenames, forbidden characters, length limits, and permissions can also differ.

**Recommendation:** When joining path components, use `Paths.get("reports", "2026", "summary.txt")` rather than `"reports\\2026\\summary.txt"`. Do not use "the code runs on Windows" as an excuse to put hardcoded `\` characters into cross-platform code.

## 2. Relative and Absolute: Concepts, Not Guessing Based on Slashes

### 2.1. Relative paths

Examples:

```text
config/app.properties
reports/2026/summary.txt
../shared/data.csv
./logs/current.log
```

These are **illustrative representations on a `/`-separated system**, not absolute locations with the same meaning on every machine.

A relative path has full meaning only relative to a **base**. If the working directory is `/srv/myapp` on Linux, `config/app.properties` is typically interpreted as:

```text
/srv/myapp/config/app.properties
```

If the process runs with working directory `/tmp`, the same relative path can point to:

```text
/tmp/config/app.properties
```

Nothing changed in the filename in source code; what changed is the **execution context**.

### 2.2. Absolute paths

Environment-specific examples:

```text
Linux/macOS: /var/app/config/app.properties
Windows:     C:\apps\myapp\config\app.properties
Windows UNC: \\server\share\reports\summary.txt
```

These examples only illustrate the syntax of each file system type. They are not paths you can use directly on every machine.

An absolute path can be queried with `isAbsolute()`. Even when absolute, it **does not guarantee** that the file exists, is accessible, or is not redirected by a symlink.

### 2.3. Be careful with "root" on Windows

On Windows, there are multiple non-equivalent representations: `C:\folder\file.txt`, `C:folder\file.txt`, and `\folder\file.txt`. Paths missing drive or root details can have semantics dependent on the drive/current directory and are not necessarily considered fully absolute.

**Do not implement `isAbsolute` by checking whether the first character is `/` or whether `:` appears.** Let `Path.isAbsolute()` and the file-system provider analyze it.

## 3. Program A — Inspecting the Components of a Path

This program deliberately **does not print the real working directory** so stdout stays stable across different machines. It uses a helper to format strings with `/` solely for presenting output; it **does not** modify the original `Path`.

### File `PathFormsDemo.java`

```java
import java.nio.file.Path;
import java.nio.file.Paths;

public final class PathFormsDemo {
    private static String portable(Path path) {
        return path.toString().replace('\\', '/');
    }

    public static void main(String[] args) {
        Path relative = Paths.get("reports", "2026", "summary.txt");
        Path cwd = Paths.get("").toAbsolutePath().normalize();
        Path absolute = relative.toAbsolutePath().normalize();

        System.out.println("relative=" + portable(relative));
        System.out.println("relativeAbsolute=" + relative.isAbsolute());
        System.out.println("relativeRootNull=" + (relative.getRoot() == null));
        System.out.println("nameCount=" + relative.getNameCount());
        System.out.println("parent=" + portable(relative.getParent()));
        System.out.println("fileName=" + relative.getFileName());
        System.out.println("absoluteIsAbsolute=" + absolute.isAbsolute());
        System.out.println("absoluteEqualsResolvedCwd=" + absolute.equals(
                cwd.resolve(relative).normalize()));
        System.out.println("backToRelative=" + portable(cwd.relativize(absolute)));
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 PathFormsDemo.java
java PathFormsDemo
```

**Verified stdout on the Windows default file system:**

```text
relative=reports/2026/summary.txt
relativeAbsolute=false
relativeRootNull=true
nameCount=3
parent=reports/2026
fileName=summary.txt
absoluteIsAbsolute=true
absoluteEqualsResolvedCwd=true
backToRelative=reports/2026/summary.txt
```

### 3.1. Analyzing each result

- `Paths.get("reports", "2026", "summary.txt")` creates a **relative path** with three name elements.
- `isAbsolute() == false` because it does not yet have a full root of the default file system.
- `relative.getRoot() == null`; the relative path in the example has no root.
- `getNameCount() == 3` indicates three elements: `reports`, `2026`, and `summary.txt`.
- `getParent()` is `reports/2026`, still relative.
- `getFileName()` returns the last element `summary.txt`.
- `relative.toAbsolutePath().normalize()` creates an absolute path in the default context, then removes `.` and `..` elements lexically.
- `cwd.resolve(relative).normalize()` matches the absolute path obtained in the test environment.
- `cwd.relativize(absolute)` computes the route from `cwd` to `absolute`; because `absolute` was built from `cwd` and `relative`, the result returns `reports/2026/summary.txt`.

**Point to remember:** `relative.toAbsolutePath()` does not "go find summary.txt". It converts the path to absolute form. The file may still not have been created.

### 3.2. `getParent()` does not always return a path

For instance, a single-name `Path` like `Paths.get("file.txt")` can have `getParent() == null`. For root `/`, `getFileName()` can be `null`. If code accepts arbitrary paths from users, do not call `getParent().resolve(...)` or `getFileName().toString()` while ignoring boundary cases.

Additionally, calling `getFileName()` does not verify that the final element is a "file"; it could be a directory name, a nonexistent entry, or the end of another path.

## 4. Working Directory: The Foundation for Understanding Relative Paths

**Working directory** is the context in which a program is launched. In common Java applications, it can be observed via:

```java
String userDir = System.getProperty("user.dir");
Path cwd = Paths.get("").toAbsolutePath().normalize();
```

This is an illustrative code snippet requiring imports for `Path` and `Paths`. `user.dir` is a system property that usually describes the JVM's working directory; its value is set at startup by the runtime/environment.

**Do not treat modifying `System.setProperty("user.dir", "...")` at runtime as a portable way to change the actual working directory** for all APIs. The file-system provider and native process working directory can behave differently; a more reliable solution is passing an **explicit base path** or configuring the working directory at launch.

### 4.1. Working directory is not the same as source code location

A project might have this structure:

```text
my-project/
  src/
    main/
      java/
      resources/
  config/
    app.properties
  build/
    classes/
```

If run from `my-project`, the relative path `config/app.properties` might work. If run from `my-project/build` or run as a JAR inside a service, the same path may point elsewhere.

Do not deduce the working directory from:

- The directory of the `.java` file.
- The directory containing `.class` files.
- The directory containing the JAR.
- The directory currently displayed in the IDE UI.
- The Git repository root directory.
- The location of `src/main/resources` in the source tree.

They might coincide by accident in one run, but **they are not a general contract**.

### 4.2. IDE, test runner, and containers

In different environments, launch mechanisms may select different working directories:

| Context | What to check |
| --- | --- |
| Terminal | Which directory are you standing in before invoking `java`? |
| IDE | What does the run configuration set as the working directory? |
| Maven/Gradle test | Which working directory does the test task run in? Is it configured explicitly? |
| Docker/container | What are `WORKDIR` and the entrypoint invocation? |
| System service | How does the service manager configure the working directory? |
| Scheduled task | In which directory does the scheduler launch the process? |
| CI pipeline | Which directory is the execution step in, and does `cwd` change between steps? |

No need to guess where execution starts. **Print/log the working directory for diagnostics** (avoiding exposing sensitive paths in public output) and configure an explicit base path when software depends on file locations.

## 5. Program B — Observing the Working Directory Without Machine Dependence

### File `WorkingDirectoryDemo.java`

```java
import java.nio.file.Path;
import java.nio.file.Paths;

public final class WorkingDirectoryDemo {
    private static String portable(Path path) {
        return path.toString().replace('\\', '/');
    }

    public static void main(String[] args) {
        Path empty = Paths.get("").toAbsolutePath().normalize();
        Path dot = Paths.get(".").toAbsolutePath().normalize();
        Path config = Paths.get("config", "application.properties");
        Path expected = empty.resolve(config).normalize();

        System.out.println("dotMatchesEmpty=" + dot.equals(empty));
        System.out.println("userDirDefined=" +
                (System.getProperty("user.dir") != null));
        System.out.println("relative=" + portable(config));
        System.out.println("resolvedAgainstCwd=" +
                expected.equals(config.toAbsolutePath().normalize()));
        System.out.println("baseIsAbsolute=" + empty.isAbsolute());
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 WorkingDirectoryDemo.java
java WorkingDirectoryDemo
```

**Stdout in the verified environment:**

```text
dotMatchesEmpty=true
userDirDefined=true
relative=config/application.properties
resolvedAgainstCwd=true
baseIsAbsolute=true
```

### 5.1. Reading the checks

- `Paths.get("")` and `Paths.get(".")` both express "here" as relative paths; converting them to absolute and normalizing yields the same working directory in the tested environment.
- `user.dir` has a value; that does not mean the path stored in the property needs to be printed in the lesson.
- `config/application.properties` remains a relative path.
- `empty.resolve(config)` and `config.toAbsolutePath()` point to the same absolute path according to the default working directory in the tested environment.
- `empty.isAbsolute()` is true because `toAbsolutePath()` was called.

### 5.2. Results can differ in special environments

On a different file-system provider, when run with a different launch configuration, or when dealing with unusual roots, the specific path string may differ. What matters in this lesson is the **relationship between a relative path and a base path**, not hardcoding a full path in a test's expected output.

For libraries meant to run across multiple environments, passing `Path baseDirectory` as a parameter or configuration dependency is usually easier to test than querying `user.dir` deep inside every function.

## 6. Joining Paths: `resolve` Is Not Arbitrary String Concatenation

`base.resolve(other)` appends a relative path onto `base`. Example:

```java
Path base = Paths.get("workspace");
Path report = base.resolve(Paths.get("reports", "monthly.csv"));
```

This is an illustrative code snippet. The component-wise result corresponds to `workspace/reports/monthly.csv`.

If `other` **is already an absolute path**, `resolve` typically returns `other` itself under the default file system contract in this example. This is critical when accepting paths from users: you cannot assume `base.resolve(userInput)` will always keep `userInput` "inside `base`".

**Do not concatenate with strings:** `base.toString() + "/" + fileName` easily gets separators, roots, double separators, or absolute inputs wrong. `Path` operations handle path structure according to the provider.

### 6.1. `resolveSibling` differs from `resolve`

- `file.resolveSibling("other.txt")` creates a path **in the same parent directory** as `file`.
- `dir.resolve("other.txt")` creates a path **under `dir`**.

Example:

```text
path = workspace/exports/log.txt

path.resolveSibling("status.txt")
     = workspace/exports/status.txt

path.resolve("status.txt")
     = workspace/exports/log.txt/status.txt
```

The second line in the example is a **lexical** join; it does not check whether `log.txt` is actually a file and does not require the file to exist. Thus, use `resolveSibling` when you want to replace a filename under the same parent.

### 6.2. `normalize` removes redundant elements lexically

Example:

```text
workspace/reports/../exports/./log.txt
                          |
                          v
normalize()
                          |
                          v
workspace/exports/log.txt
```

Lexically, `.` represents the current level and `name/..` can be collapsed. **However, collapsing `..` does not prove those elements existed on the file system** and may not be semantically equivalent when the path traverses a symbolic link. Therefore, `normalize` should not be presented as a way to "resolve all symlinks".

### 6.3. `relativize` computes a route from one path to another

`base.relativize(target)` creates a **relative path** to go from `base` to `target` in the path model.

Example:

```text
base   = workspace
target = workspace/exports/log.txt
relative = exports/log.txt
```

The two paths must be compatible in type and file-system provider. Do not blindly mix a relative path with an absolute path: the default provider throws `IllegalArgumentException` for incompatible pairs. On Windows, different roots/drives can also make `relativize` invalid.

## 7. Program C — `resolve`, `normalize`, `relativize`, `resolveSibling`

### File `PathOperationsDemo.java`

```java
import java.nio.file.Path;
import java.nio.file.Paths;

public final class PathOperationsDemo {
    private static String portable(Path path) {
        return path.toString().replace('\\', '/');
    }

    public static void main(String[] args) {
        Path base = Paths.get("workspace");
        Path raw = base.resolve(Paths.get(
                "reports", "..", "exports", ".", "log.txt"));
        Path normalized = raw.normalize();

        System.out.println("normalized=" + portable(normalized));
        System.out.println("parent=" + portable(normalized.getParent()));
        System.out.println("sibling=" +
                portable(normalized.resolveSibling("status.txt")));
        System.out.println("relativeFromBase=" +
                portable(base.relativize(normalized)));
        System.out.println("normalizeWithoutDisk=" +
                portable(Paths.get("data", "..", "report.txt").normalize()));

        Path absoluteOther = Paths.get("").toAbsolutePath().normalize()
                .resolve("other.txt");
        System.out.println("resolveAbsoluteOverridesBase=" +
                base.toAbsolutePath().normalize()
                        .resolve(absoluteOther).equals(absoluteOther));
        try {
            base.relativize(absoluteOther);
            System.out.println("mixedTypes=unexpected");
        } catch (IllegalArgumentException ex) {
            System.out.println("mixedTypes=IllegalArgumentException");
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 PathOperationsDemo.java
java PathOperationsDemo
```

**Exact stdout on the tested default file system:**

```text
normalized=workspace/exports/log.txt
parent=workspace/exports
sibling=workspace/exports/status.txt
relativeFromBase=exports/log.txt
normalizeWithoutDisk=report.txt
resolveAbsoluteOverridesBase=true
mixedTypes=IllegalArgumentException
```

### 7.1. Analyzing two easily confused cases

**Case `resolveAbsoluteOverridesBase=true`:** When `other` is absolute, calling `base.resolve(other)` does not force the result to stay inside `base`. If `other` comes from untrusted input and code intends to write files inside a restricted directory, this must be checked.

**Case `mixedTypes=IllegalArgumentException`:** `base` is relative (`workspace`), whereas `absoluteOther` is absolute. `relativize` requires two compatible paths; the call with this pair is rejected. When legitimately needed, convert both to a unified coordinate system **on the same file system**, then consider the roots.

### 7.2. Lexical operations do not create files

After `normalizeWithoutDisk=report.txt` is printed, the program has not created `report.txt`. Similarly, `resolveSibling` does not rename or move a file. To perform real operations:

- Create directories: `Files.createDirectories(path)`.
- Create/write files: `Files.write(...)` or `Files.newBufferedWriter(...)`.
- Move: `Files.move(source, target, ...)`.
- Delete: `Files.delete(...)` or `Files.deleteIfExists(...)`.

Do not confuse "creating a Path that looks right" with "creating a resource on disk".

## 8. `toAbsolutePath()`, `normalize()`, and `toRealPath()`: Three Different Operations

A major source of bugs is treating all three methods as "canonicalize", when their effects and preconditions differ.

| Method | Primary purpose | Requires file to exist? | Actually follows symbolic links? |
| --- | --- | --- | --- |
| `toAbsolutePath()` | Converts path to absolute form per file system/working directory | No | Does not perform link resolution like `toRealPath` |
| `normalize()` | Removes `.` and `..` elements lexically | No | Does not resolve symbolic link targets |
| `toRealPath()` | Gets the real path of an existing entry, resolving symbolic links by default | Usually yes | Yes by default; supports `NOFOLLOW_LINKS` option |

### 8.1. `toAbsolutePath()` does not verify physical existence

`Paths.get("missing.txt").toAbsolutePath()` can still return a valid absolute path even though `missing.txt` has not been created. If you need to read the file, converting to absolute alone does not guarantee `Files.readAllBytes(...)` will succeed.

### 8.2. `normalize()` is not a file security check

Suppose:

```text
base/link/../report.txt
```

If `link` is a symbolic link to elsewhere, lexically removing `link/..` can change the access meaning compared to stepping through the file system. Therefore `normalize` is a tool for processing **path components**, not a security boundary validator for every file system object.

### 8.3. `toRealPath()` accesses the file system

`toRealPath()` usually returns the real absolute path and can throw `IOException` if the file does not exist or cannot be accessed. By default, it follows symbolic links per the API contract; `LinkOption.NOFOLLOW_LINKS` can be specified if different behavior is needed.

This is a useful operation when **an entry exists** and you need to determine where it actually points. However, even if you check `toRealPath()` before opening a file, a **time-of-check/time-of-use race** can occur if directory contents or symlinks are modified between the two operations. Do not view `toRealPath` as a silver bullet against path attacks.

## 9. Program D — Real and Nonexistent Paths

To keep results independent of project location, the example creates a temporary directory with `Files.createTempDirectory`, creates a file inside, observes transformations, and then **deletes exactly what it created** in `finally`.

### File `RealPathDemo.java`

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

public final class RealPathDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("path-real-demo-");
        Path dir = root.resolve("docs");
        Path file = dir.resolve("notes.txt");
        try {
            Files.createDirectories(dir);
            Files.writeString(file, "hello", StandardCharsets.UTF_8);
            Path lexical = root.resolve("docs").resolve("..")
                    .resolve("docs").resolve("notes.txt");
            System.out.println("created=" + Files.exists(file));
            System.out.println("lexicalMatches=" +
                    lexical.normalize().equals(file));
            System.out.println("realIsAbsolute=" +
                    lexical.toRealPath().isAbsolute());
            System.out.println("realExists=" +
                    Files.exists(lexical.toRealPath()));
            Path missing = root.resolve("missing.txt");
            System.out.println("missingAbsolute=" +
                    missing.toAbsolutePath().isAbsolute());
            try {
                missing.toRealPath();
                System.out.println("missingReal=unexpected");
            } catch (NoSuchFileException ex) {
                System.out.println("missingReal=NoSuchFileException");
            }
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(dir);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 RealPathDemo.java
java RealPathDemo
```

**Verified stdout on Windows/JDK:**

```text
created=true
lexicalMatches=true
realIsAbsolute=true
realExists=true
missingAbsolute=true
missingReal=NoSuchFileException
```

### 9.1. What the program confirms

1. `Files.createTempDirectory(...)` creates a real directory, not just a `Path`.
2. `Files.createDirectories(dir)` actually creates the `docs` directory.
3. `Files.writeString(file,...)` creates and writes a file in that directory.
4. `lexical.normalize()` lexically removes `docs/..`, yielding a path equal to `file`.
5. `lexical.toRealPath()` succeeds because the file exists, and the result is an absolute path.
6. `missing.toAbsolutePath()` returns an absolute path even though `missing.txt` does not exist.
7. `missing.toRealPath()` throws `NoSuchFileException` in the tested environment.
8. `finally` deletes the temporary file and directories in inside-out order.

### 9.2. Example resources and compatibility

`Files.writeString` appeared in **Java 11**. It is a valid modern API when compiling/running with `--release 17`, but **not a method present in Java 7**. If a codebase must remain Java 7-compatible, use `Files.write(file, bytes)` with `StandardCharsets.UTF_8` per the Java 7 signature.

`Files.exists(path)` is useful for querying observable state, but it is not a guarantee that the file will still exist during the next operation. With insufficient permissions or unverifiable I/O, `Files.exists` can return `false` without proving definite non-existence. Likewise, `Files.notExists` is not always the logical negation of `Files.exists` when state is unknown.

**In real applications**, it is usually better to perform the required I/O and handle exceptions rather than repeatedly calling `exists` before `open`, because file system state can change between the two operations.

## 10. Relative Paths in Applications: Passing an Explicit Base

When a business function needs to read a configuration file, there are two design models:

### 10.1. Working-directory-dependent model

```java
Path config = Paths.get("config", "app.properties");
byte[] data = Files.readAllBytes(config);
```

This is an illustrative snippet, requiring imports for `Path`, `Paths`, and `Files` plus `IOException` handling. The relative path is interpreted in the default file system context. It may work when run from the project directory and fail when running a JAR from elsewhere.

This model is still appropriate **if the working directory is part of the deployment contract** and is explicitly configured. There is no rule saying "relative paths are always wrong"; the problem is **depending on an undefined base**.

### 10.2. Explicit base-directory model

```java
static Path configFile(Path baseDirectory) {
    return baseDirectory.toAbsolutePath().normalize()
            .resolve(Paths.get("config", "app.properties"));
}
```

This is an **illustrative method** inside a class with `Path` and `Paths` imports. If the caller passes `baseDirectory` from application configuration or a CLI option, the target path depends on **a specified parameter**, which is easier to test.

You may need to call `normalize()` after `resolve(...)` if joined parts come from inputs containing `.` or `..`. If `base` is a nonexistent path, joining still creates a `Path` object; reading may fail afterward.

**Important:** For externally supplied user paths, `normalize`/`startsWith` alone is insufficient as a final defense against symlinks and races; read the security section below.

### 10.3. Where can path configuration come from?

- CLI arguments such as `--config-dir ...`.
- Environment variables with a clear contract.
- Deployment/container configuration.
- OS- or organization-defined data directories.
- Parameters passed to constructors/services.
- Working directories explicitly set by a service manager.

Do not assume by default that "relative paths are relative to the classpath" — those are two different reference systems.

## 11. Files on the File System vs Resources on the Classpath

This is a real-world source of bugs: during development, you see a file under `src/main/resources` and write:

```java
Path config = Paths.get("src", "main", "resources", "config.json");
```

This is an illustrative snippet. It only represents **a relative file system path**. When packaging the application into a JAR and running elsewhere, the `src/main/resources` source tree may not exist at all. The file may have been **packaged into the JAR** and no longer have an ordinary physical path as it did during development.

If the data is a resource bundled with the application, you can use the classloader:

```java
try (InputStream input =
        Example.class.getResourceAsStream("/config.json")) {
    if (input == null) {
        throw new IllegalStateException("Missing resource: /config.json");
    }
    // Read content from stream per contract.
}
```

This is an **illustrative snippet**, requiring an `Example` class, `import java.io.InputStream`, and handling checked exceptions when reading. `getResourceAsStream` locates resources via class/resource loading, **which differs from** `Paths.get("config.json")` using the file system working directory. Not every classpath resource inside a JAR maps directly to a `Path` on the default file system.

If a resource is a **configuration file that must be editable at deployment**, it should usually live on the file system outside the JAR and be selected via a deployment-provided path/base rather than writing into packaged resources.

## 12. Portability: Path Components, Separators, and Roots

For code that must run on Windows and Unix-like systems, avoid hardcoding:

```java
String bad = "reports\\2026\\summary.txt"; // Windows-oriented.
Path good = Paths.get("reports", "2026", "summary.txt");
```

This is an illustrative snippet. The `\` character is not a directory name separator on every file system. When using `Paths.get` with multiple components, the provider handles joining appropriately.

### 12.1. Do not modify a `Path` with replace to perform I/O

In the demo programs, the method:

```java
private static String portable(Path path) {
    return path.toString().replace('\\', '/');
}
```

is used solely for **printing stdout that is easy to compare across systems**. It is not a file system codec or a conversion from a Windows path to a valid Linux path. Do not take the result of `portable(path)` and assume every system can open that file, especially if drives, UNC, escaping, or incompatible filename characters are involved.

To pass a `Path` to an API expecting a path, **keep the original `Path` object**. When transmitting a file location over a protocol, specify an appropriate URI or transport format.

### 12.2. Absolute paths do not always share the same root

`Path.getRoot()` can return `null` for a relative path, while for an absolute path it typically represents the root per provider. On Windows, drive paths and UNC paths have different roots; on Linux, the default root is `/`.

Do not assume all absolute paths in an application always belong to the same drive/file system so that `relativize` succeeds. If files must be referenced across machines, an absolute path from machine A has no inherent meaning on machine B.

### 12.3. Case sensitivity is a file system concern

`"Readme.txt"` and `"README.txt"` can be treated as the same file on one file system yet be two distinct names on another. Do not force `toLowerCase()`/`toUpperCase()` on paths for "cross-platform normalization" without understanding semantics. Doing so can corrupt valid filenames, cause collisions, or bypass authorization.

## 13. Program E — `Path` and File URIs

A file URI has a different structure from a file system path string. When converting for the default file system, use `Path.toUri()` and `Paths.get(URI)` instead of manually concatenating `"file://"` with a path by trial and error.

### File `FileUriDemo.java`

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

public final class FileUriDemo {
    public static void main(String[] args) throws IOException {
        Path file = Files.createTempFile("path-uri-demo-", ".txt");
        try {
            System.out.println("uriScheme=" + file.toUri().getScheme());
            Path restored = Paths.get(file.toUri());
            System.out.println("uriRoundTrip=" +
                    file.toAbsolutePath().normalize().equals(
                            restored.toAbsolutePath().normalize()));
            System.out.println("fileNameSuffix=" +
                    restored.getFileName().toString().endsWith(".txt"));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 FileUriDemo.java
java FileUriDemo
```

**Stdout:**

```text
uriScheme=file
uriRoundTrip=true
fileNameSuffix=true
```

### 13.1. When is a `file:` URI useful?

A `file:` URI represents a file location in URI syntax. It can percent-encode special characters like spaces. When an API requires a `URI`, pass `path.toUri()` rather than editing strings by hand.

**Do not confuse:** `Paths.get("file:///tmp/a.txt")` with `Paths.get(URI.create("file:///tmp/a.txt"))`. The `String` overload parses **a file system path**, whereas the `URI` overload interprets the URI via a provider. Using the wrong overload can yield a different path or throw an error.

Do not assume every URI scheme belongs to the default file system. Other schemes may require corresponding providers; some providers have their own constraints, and not every scheme can pass through `Paths.get(URI)`.

## 14. Path Security: `..`, Absolute Input, and Base Directory Boundaries

Suppose an application only lets users download files within a `sandbox` directory. A common temptation is:

```java
Path candidate = sandbox.resolve(userInput);
```

This is an illustrative snippet with `sandbox`/`userInput` variables. If `userInput` is absolute, `resolve` can select a path completely outside `sandbox`. If `userInput` contains `..`, the result can escape after `normalize()`. Moreover, symbolic links inside `sandbox` can point outside, so path syntax checks alone do not guarantee containment.

### 14.1. Basic lexical checks (not a complete security boundary)

For paths from a default file system:

```java
Path base = Paths.get("storage").toAbsolutePath().normalize();
Path request = Paths.get("reports", "data.csv");

if (request.isAbsolute()) {
    throw new IllegalArgumentException("Absolute input not accepted");
}
Path candidate = base.resolve(request).normalize();
if (!candidate.startsWith(base)) {
    throw new IllegalArgumentException("Path leaves base");
}
```

This is an **illustrative snippet**, not a standalone program. The checks above can prevent purely lexical path traversal cases **before I/O operations**. However, they are insufficient for a high-security system:

- `startsWith(Path)` compares by path components (per provider); do not replace it with `candidate.toString().startsWith(base.toString())` because `sandbox_evil` can pass a string prefix check for `sandbox`.
- Symbolic links/reparse points can make a path appear "inside base" while pointing elsewhere.
- Files or symlinks can change after checking and before opening (TOCTOU).
- Permission options, mounts, file system providers, archives, and container boundaries must be evaluated separately.
- A `Path.normalize` call is not a final verification of a file system object.

For systems handling untrusted input, rely on a proper file system sandbox architecture and access APIs (in supported environments, consider safe directory-relative operations like `SecureDirectoryStream`), combined with OS permissions and anti-symlink/anti-race policies rather than string checks alone.

### 14.2. Program F — Detecting some lexical escape cases

### File `SafeResolveDemo.java`

```java
import java.nio.file.Path;
import java.nio.file.Paths;

public final class SafeResolveDemo {
    private static String portable(Path path) {
        return path.toString().replace('\\', '/');
    }

    public static void main(String[] args) {
        Path base = Paths.get("").toAbsolutePath()
                .normalize().resolve("sandbox");
        Path good = Paths.get("reports", "report.txt");
        Path bad = Paths.get("..", "outside.txt");
        Path candidate = base.resolve(good).normalize();

        System.out.println("goodInside=" + candidate.startsWith(base));
        System.out.println("goodRelative=" +
                portable(base.relativize(candidate)));
        System.out.println("escapeInside=" +
                base.resolve(bad).normalize().startsWith(base));
        Path absoluteInput = base.getRoot()
                .resolve("absolute-outside.txt");
        System.out.println("absoluteOverrides=" +
                base.resolve(absoluteInput).equals(absoluteInput));
        System.out.println("pathPrefixFalse=" +
                Paths.get("sandbox_evil", "file.txt")
                        .startsWith(Paths.get("sandbox")));
        System.out.println("stringPrefixTrue=" +
                "sandbox_evil/file.txt".startsWith("sandbox"));
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 SafeResolveDemo.java
java SafeResolveDemo
```

**Verified stdout:**

```text
goodInside=true
goodRelative=reports/report.txt
escapeInside=false
absoluteOverrides=true
pathPrefixFalse=false
stringPrefixTrue=true
```

### 14.3. What is and is not proven

- `goodInside=true`: joining a normal relative child and normalizing keeps it inside `base` by path components.
- `escapeInside=false`: `../outside.txt` can escape `base` lexically.
- `absoluteOverrides=true`: absolute input can bypass `base` in `resolve`.
- `pathPrefixFalse=false`: `Path.startsWith` does not mistake a `sandbox_evil` component for `sandbox`.
- `stringPrefixTrue=true`: string prefix checks easily fall into that trap.

**No false claims:** this program has not prevented every path traversal. It is only a lesson to **distinguish proper path manipulation** from "complete file system protection". Handling real user files requires additional file-system-based and permission controls.

## 15. When to Use `toRealPath` to Verify a File's Location?

For **existing** files, `path.toRealPath()` can help you inspect a path after the provider resolves symlinks by default. For example, when operating on a directory of stable opened files in a trusted environment, you can observe the real path for logging/comparison.

However:

1. `toRealPath()` can throw `IOException` when permissions are missing or the file does not exist.
2. If the goal is **creating a new file**, the target file does not exist yet, so calling `target.toRealPath()` cannot be expected to succeed; you may need to resolve the real path of the existing parent directory and use safe I/O.
3. Checking the real path and then opening the file in another operation still has a race condition if an attacker can alter symlinks or directory entries.
4. `LinkOption.NOFOLLOW_LINKS` changes symlink handling per the provider contract; it is not an "automatic security toggle" for every operation.
5. Paths may reside on other providers, mounted file systems, or shares with separate rules.

In high-security systems, consider **holding a directory handle** and performing handle-relative operations where supported by APIs/providers, or separating permissions at the OS/container level. Avoid making security guarantees from a single `startsWith` comparison.

## 16. Common Bugs in Production Code

### 16.1. Assuming relative paths are resolved from the `.java` file location

Problem: code works by coincidence in the IDE and reports missing files in production. Relative paths are usually resolved against the process working directory, not source files.

Fix: define/configure the working directory or pass an explicit base; for packaged resources, use the appropriate classpath resource mechanism.

### 16.2. Thinking `toAbsolutePath` implies the file exists

Problem: `toAbsolutePath` succeeds, yet `Files.readAllBytes` still fails.

Fix: understand `toAbsolutePath` as a path representation operation; real I/O requires independent checks/exception handling.

### 16.3. Using `normalize` to "resolve all symlinks"

Problem: `normalize` does not read the file system; `name/..` can have a different meaning when symlinks are present.

Fix: when real state is needed, understand `toRealPath` and race/security constraints. Do not equate lexical paths with real paths.

### 16.4. Using fixed Windows separators in cross-platform code

Problem: `"dir\\file.txt"` can become a single filename containing `\` on another environment instead of two components.

Fix: `Paths.get("dir", "file.txt")` or `base.resolve("file.txt")`.

### 16.5. Passing absolute user input to `resolve` without checking

Problem: can produce a path outside the intended directory.

Fix: define a clear contract for accepted inputs; reject absolute paths if only relative children are allowed; apply appropriate file system/permission verification.

### 16.6. Comparing path strings with `startsWith`

Problem: `"sandbox_evil"` has text prefix `"sandbox"` yet is not inside the `sandbox` directory.

Fix: use `Path` structure when checking lexical containment, along with additional safeguards for symlinks and races.

### 16.7. Using `getParent()` and forgetting `null`

Problem: a relative path with exactly one name or a root may not have a parent as code expects.

Fix: check for `null` and define the contract for input path kinds.

### 16.8. Calling `relativize` between absolute and relative paths

Problem: `IllegalArgumentException` when paths are not of the same kind or have incompatible providers/roots.

Fix: standardize on one base/file system, normalize/convert to absolute when needed, and handle differing roots.

### 16.9. Changing `user.dir` via system property at runtime

Problem: the property may not alter the physical working directory and is not guaranteed to be consistent across all APIs.

Fix: configure the process at launch or pass `Path baseDirectory` into classes/methods.

### 16.10. Trusting `Files.exists` as a definitive answer

Problem: access permissions or I/O errors can make status unverifiable. After the check, the file can also be modified/deleted before use.

Fix: open/read/write and handle appropriate exceptions; do not rely on a check-then-use sequence as a guarantee.

### 16.11. Putting file system paths in the same bucket as URLs

Problem: `C:\data\report.txt` is not a URL; `file:///...` is a URI with its own syntax and escaping.

Fix: use `path.toUri()`/`Paths.get(URI)` when an API needs a URI; use `Path` for file system operations.

### 16.12. Packaging resources into a JAR while still reading `src/main/resources`

Problem: the source tree does not necessarily exist when deployed.

Fix: use classpath resources for packaged data or an external config path for runtime configuration files.

### 16.13. Hardcoding developer machine absolute paths

Problem: `C:\Users\Alice\project\...` or `/home/alice/...` makes no sense in other environments and can leak internal information.

Fix: configure base/paths per environment; never commit personal paths into source.

### 16.14. Treating path strings and file identity as identical

Two `Path` values can point to the same file via different routes, symlinks, or hard links. Conversely, a resolved path does not mean the file exists. To determine if two paths refer to the same real file, consider `Files.isSameFile` per contract and handle `IOException`, rather than comparing `toString()`.

## 17. Recommended Test Matrix

| Case | Action | Expectation |
| --- | --- | --- |
| Three-component relative | `Paths.get("reports","2026","summary.txt")` | `isAbsolute=false`, `getNameCount=3` |
| Absolute from relative | `relative.toAbsolutePath()` | Absolute path, file not required to exist |
| Resolve against CWD | `cwd.resolve(relative)` | Same location as relative interpreted against CWD |
| Normalize | `workspace/reports/../exports/./log.txt` | `workspace/exports/log.txt` (lexical) |
| Resolve sibling | `workspace/exports/log.txt` → `status.txt` | `workspace/exports/status.txt` |
| Relativize | Base `workspace` → target `workspace/exports/log.txt` | `exports/log.txt` |
| Mixed relative and absolute | `relative.relativize(absolute)` | Typically rejected |
| Absolute input with resolve | `base.resolve(absoluteOther)` | May return `absoluteOther` |
| Missing file | `missing.toAbsolutePath()` | Still returns absolute |
| Missing file real path | `missing.toRealPath()` | Throws I/O error, `NoSuchFileException` in test |
| Create real file | `Files.createDirectories` + `Files.writeString` | File exists in temporary directory |
| Produce file URI | `file.toUri()` | Scheme `file` |
| Decode URI back to Path | `Paths.get(file.toUri())` | Corresponding Path on supporting provider |
| Lexical traversal | `base.resolve("../outside").normalize()` | May fail `startsWith(base)` |
| Wrong string prefix | `"sandbox_evil".startsWith("sandbox")` | `true` yet does not prove containment |
| Symlink/race | Resolve/normalize then I/O on mutated path | Needs filesystem-security solution, not just lexical check |

### 17.1. Writing tests without hardcoding the working directory

Do not test by expecting `toAbsolutePath().toString()` to match a fixed laptop string. Instead:

- Create a **temporary directory** with `Files.createTempDirectory`.
- Write required test files into that directory.
- Make that temporary directory the `base` for the test suite.
- Use `base.resolve(...)` and assert path/file relationships.
- Clean up files/directories in the proper order.
- Avoid tests writing freely into the current working directory, which can conflict with CI environments.

For relative/absolute tests, assert properties like `isAbsolute`, `relativize`, or `Files.exists` of created test files rather than a machine-specific path.

### 17.2. Additional "unhappy path" test cases

- Empty relative path or `"."`.
- Paths containing `".."` and `"."`.
- Root-only or single-name paths, where `parent`/`fileName` may be null.
- Absolute input joined onto base.
- Two paths on different roots on Windows.
- Invalid name characters per OS/provider.
- Filenames with spaces/Unicode (when supported by filesystem and locale).
- Permission denied or file deleted between operations.
- Symlinks inside the directory used as base, if the system permits testing them.
- Classpath resources inside a JAR, not only the source tree.
- Security conditions when receiving filenames from untrusted sources.

## 18. Self-Practice Questions

**Exercise 1 — Classification:** Given `"logs/app.log"`, `"/var/log/app.log"`, and `"C:\\app\\logs\\app.log"`. On each suitable file system, which are absolute? Why shouldn't `string.startsWith("/")` be used as a general check?

**Exercise 2 — Working directory:** An application reads `Paths.get("config", "db.properties")`. When run with a different CWD, where will it look? Propose a CLI contract to avoid implicit CWD dependence.

**Exercise 3 — Resolve:** Base `workspace`, child `reports/2026/data.csv`. Predict the result of `resolve`. If child becomes an absolute path, what changes?

**Exercise 4 — Normalize:** Given `work/tmp/../reports/./final.txt`. Compute `normalize` by hand. Does this operation prove the file exists?

**Exercise 5 — Relativize:** Compute `workspace.relativize(workspace/exports/log.txt)`. Try `relative.relativize(absolute)` and inspect the exception.

**Exercise 6 — Parent/fileName:** Given `reports/2026/summary.txt`, predict `getParent` and `getFileName`. What is the parent for `Paths.get("summary.txt")`?

**Exercise 7 — Real path:** Create a temp directory and file `docs/notes.txt`; compare `toAbsolutePath`, `normalize`, and `toRealPath`. After deleting the file, which methods can still produce an absolute path and which can throw `IOException`?

**Exercise 8 — IDE vs JAR:** A file sits at `src/main/resources/config.json` and code reads it via `Paths.get(...)`. When packaged as a JAR, what can go wrong? When should `getResourceAsStream` be used instead of a filesystem path?

**Exercise 9 — URI:** Use `file.toUri()` and `Paths.get(URI)` to round-trip a temp file. Why is manually concatenating `"file://" + path` not a general solution?

**Exercise 10 — Path traversal:** A downloader joins `base.resolve(userInput)`. Test three inputs: `images/pic.png`, `../secret.txt`, and an absolute path. Propose lexical validation steps and what must be solved by file system access controls.

**Exercise 11 — Prefix trap:** Why is string comparison `"/var/app-evil".startsWith("/var/app")` dangerous? What does `Path.startsWith` improve? What does it still miss when symlinks exist?

**Exercise 12 — Test portability:** Refactor a test depending on `C:\Users\...` into one using `Files.createTempDirectory` and an explicit `base` variable.

**Exercise 13 — Symlink:** Explain why `normalize` may not accurately represent the result of a path with a symbolic link component. When is `toRealPath` useful, and why must you still watch for races?

**Exercise 14 — Contract:** Design a `load(Path base, Path relativeName)` API with clear preconditions. Does it accept an absolute `relativeName`? How does it handle missing files, permissions, symlinks, and size limits?

## 19. Project Application Checklist

- [ ] Know whether a path is relative or absolute and which file system provider it belongs to.
- [ ] Do not confuse the working directory with the source/project/JAR directory.
- [ ] Establish an explicit base at the application boundary; log/debug CWD only when needed.
- [ ] Use `Paths.get(parts...)` or `Path.resolve` instead of manually concatenating separators.
- [ ] Distinguish `resolve` (join), `resolveSibling` (same parent), `relativize` (compute route), and `normalize` (lexical cleanup).
- [ ] Do not call `relativize` between paths with incompatible kinds/roots.
- [ ] Do not treat `toAbsolutePath` as existence or physical verification.
- [ ] Use `toRealPath` when information about an existing file is needed, and handle `IOException`.
- [ ] Do not use `normalize`/`startsWith` as the sole defense against path traversal.
- [ ] Treat absolute input and `..` as cases needing an explicit contract.
- [ ] Do not mix up classpath resources with file system paths.
- [ ] Do not assume separators, drives, or case sensitivity are identical across machines.
- [ ] Do not hardcode personal absolute paths in source code.
- [ ] Have temporary-file tests that do not depend on IDE configuration.
- [ ] If data comes from users, enforce appropriate filesystem-level security, permissions, and symlink/TOCTOU mitigations.
- [ ] Distinguish Java 7 NIO.2 APIs (`Paths.get`, `Path`) from utilities added later (`Path.of` in Java 11, `Files.writeString` in Java 11).

## Official Documentation Still Applicable

- [Java SE 17 — `java.nio.file.Path` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): `isAbsolute`, `getRoot`, `resolve`, `relativize`, `normalize`, `toAbsolutePath`, `toRealPath`, and file-system provider semantics.
- [Java SE 17 — `java.nio.file.Paths` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Paths.html): `Paths.get(String, String...)` and `Paths.get(URI)`.
- [Java SE 17 — `java.nio.file.Files` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `exists`, `notExists`, `createDirectories`, `createTempDirectory`, `writeString`, `readAllBytes`, `isSameFile`, and I/O operations.
- [Java SE 17 — `java.nio.file.FileSystems` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystems.html): default file system and providers.
- [Java SE 17 — `java.nio.file.LinkOption` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/LinkOption.html): `NOFOLLOW_LINKS` when operating on links.
- [Java SE 17 — `java.nio.file.SecureDirectoryStream` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SecureDirectoryStream.html): directory-relative operations on supporting providers to reduce certain race conditions.
- [Java SE 17 — `java.lang.Class` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html): `getResourceAsStream` and locating resources on the classpath.

**Conclusion:** A `Path` does not inherently know the "project directory". A **relative path** needs a base (typically the working directory), while an **absolute path** has a root per the file system. `resolve` and `normalize` manipulate **path structure**, `toAbsolutePath` converts to absolute form, and `toRealPath` accesses the actual entry on the file system. Choose an explicit base, test in temporary directories, separate packaged resources from external files, and never use lexical transformations as a security guarantee when handling untrusted paths.
