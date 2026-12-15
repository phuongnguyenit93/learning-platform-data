# Creating Paths from Components or URIs with java.nio.file.Path

**Topic:** Java 7 — Path  
**Lesson:** Creating paths from components or URIs  
**Practice version:** Java 17+; using current NIO.2 APIs. `Path` and `Paths.get(...)` have existed since Java 7; `Path.of(...)` is the modern factory from Java 11. The standalone examples below use `Path.of` for consistency with Java 17+.

A file path is not just a string with slashes. It represents a location within a **specific file system**, with rules for roots, separators, component names, relative/absolute path representations, and URI conversions.

This lesson focuses on two sources for creating a `Path`:

1. **Path components**: when you have directory names, a file name, or a path beneath a root directory.
2. **URI**: when data is already represented in URI syntax, such as `file:///...` or a file system provider URI.

**Important rule:** `Path.of("...")` is **not** URI parsing. `Path.of(URI)` is **not** a way to download an arbitrary URL. Choose the right overload based on the input source and the file system in use.

## 1. What Is Path?

`java.nio.file.Path` is an interface modeling a path in a file system. A `Path` can be **relative** or **absolute**, can contain `.` and `..` components, and can belong to the **default file system** or another provider (such as a ZIP/JAR file system).

A newly created `Path` **does not prove that the file or directory exists**. Parsing path names and performing I/O are two separate operations.

Example:

```java
Path report = Path.of("reports", "2026", "summary.csv");
```

This is a code snippet inside a method with `import java.nio.file.Path;`. It only creates a relative path object. No `reports` directory exists yet, no `summary.csv` file exists yet, and neither `Files.createDirectories` nor `Files.writeString` has been called.

**When you need to check/create real data**, use APIs like `Files.isRegularFile`, `Files.createDirectories`, `Files.readString`, and `Files.writeString` according to contract and access permissions. Do not confuse creating a `Path` with opening a file.

### 1.1. Why shouldn't you concatenate Strings manually?

An error-prone approach:

```java
// Do not manually concatenate separators when modeling paths:
String file = base + "/" + folder + "/" + name;
```

This is illustrative code. Even if `/` may be accepted by the default provider on many platforms, string concatenation can cause bugs when `base` already has a trailing separator, `folder` is empty, or a component is an absolute path.

Write instead:

```java
Path file = base.resolve(folder).resolve(name);
```

or:

```java
Path file = Path.of(baseText, folder, name);
```

These snippets require valid variables and imports in an application. `Path` knows how to handle syntax per the **file system provider**, without forcing source code to manually insert `"/"` or `"\\"` for every machine.

**Do not equate "syntactically correct joining" with "safe against untrusted data"**. If a filename comes from a client, `Path.resolve` does not automatically block `..`, absolute paths, or symbolic links. Section 10 explains this further.

## 2. Creating a Path from Components

Two related factories:

```java
// Since Java 11:
Path a = Path.of("data", "reports", "summary.csv");

// API available since Java 7, still usable:
Path b = Paths.get("data", "reports", "summary.csv");
```

This is an illustrative snippet, requiring imports for `Path` and `Paths`. For the default file system, the two creation forms are semantically equivalent. `Paths.get(...)` is **not a deprecated API**; `Path.of(...)` is usually shorter and more direct on Java 11+.

Signatures to remember:

```java
static Path Path.of(String first, String... more);
static Path Path.of(URI uri);

static Path Paths.get(String first, String... more);
static Path Paths.get(URI uri);
```

These are **abbreviated signatures for learning**; the actual overloads are defined in the Javadoc. The `String...` signature interprets arguments according to the **path syntax** of the default file system; the `URI` signature interprets according to the URI's **scheme/provider**.

### 2.1. Multi-component relative path

```java
Path relative = Path.of("project", "images", "logo.png");
```

- `project` is the first component.
- `images` is the directory under `project`.
- `logo.png` is the final component.
- There is no explicit root, so this is a **relative path** in the default file system.

On Unix, the display representation is usually `project/images/logo.png`; on Windows, it is usually `project\images\logo.png`. **Do not treat `toString()` as a fixed wire format** if data needs to be transmitted across different platforms.

If data comes from configuration, you can store separate components or use an agreed-upon format. Do not infer from a `"/"` or `"\\"` string that the application is running on a corresponding operating system.

### 2.2. Standalone runnable example: components, resolve, and Paths.get

Create `PathComponentsDemo.java`:

```java
import java.nio.file.Path;
import java.nio.file.Paths;

public class PathComponentsDemo {
    static String display(Path path) {
        return path.toString().replace('\\', '/');
    }

    public static void main(String[] args) {
        Path parts = Path.of(
                "data", "reports", "2026", "summary.csv");
        Path resolved = Path.of("data")
                .resolve("reports")
                .resolve("2026")
                .resolve("summary.csv");
        Path otherFactory = Paths.get(
                "data", "reports", "2026", "summary.csv");

        System.out.println("path=" + display(parts));
        System.out.println(
                "same-resolve=" + parts.equals(resolved));
        System.out.println(
                "same-paths-get="
                + parts.equals(otherFactory));
        System.out.println(
                "relative=" + !parts.isAbsolute());
        System.out.println(
                "parent=" + display(parts.getParent()));
        System.out.println(
                "filename=" + parts.getFileName());
        System.out.println(
                "names=" + parts.getNameCount());
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PathComponentsDemo.java
java PathComponentsDemo
```

**Exact stdout:**

```text
path=data/reports/2026/summary.csv
same-resolve=true
same-paths-get=true
relative=true
parent=data/reports/2026
filename=summary.csv
names=4
```

The `display` method only normalizes separators **when printing illustrative output** so stdout looks the same on Windows and Unix. It **does not** modify the `Path` object. Do not use `path.toString().replace(...)` to fix permissions, clarify URI semantics, or build secure paths.

For program-controlled components, `Path.of(first, more)` is usually more readable than string concatenation. When you already have `Path base`, `base.resolve(other)` is especially useful.

### 2.3. File names and components with spaces/Unicode

Strings like `"báo cáo 2026.txt"` or `"ảnh đại diện.png"` are path component names, **not URIs**. You can write:

```java
Path document = Path.of(
        "documents", "báo cáo 2026.txt");
```

`Path.of(String...)` does not require manually encoding spaces as `%20`. Percent-encoding belongs to **URI syntax**, not regular path syntax.

Do not assume every Unicode character is accepted on every file system: providers and operating systems may restrict names, separators, control characters, or reserved names. `Path.of(...)` can throw `InvalidPathException` when a name is invalid; creating a file can still fail due to permissions, file system limits, or an existing file.

## 3. resolve, resolveSibling, getParent, and relativize

Once you have a `Path`, common methods include:

| Method | Purpose | Points to understand |
| --- | --- | --- |
| `base.resolve(other)` | Creates a path by combining base and other | With an absolute path, resolve rules can make the input path replace base; do not use as a security check |
| `path.resolveSibling(other)` | Replaces the final component with a sibling path under parent | Useful for creating sibling file names |
| `path.getParent()` | Gets the lexical parent | Can be `null` for a single-name path or a root |
| `path.getFileName()` | Gets the final name component | Can be `null` for a root |
| `a.relativize(b)` | Finds a path from `a` to `b` by path relationship | Requires two compatible paths, usually the same absolute/relative kind and same provider |
| `path.startsWith(base)` | Checks prefix by **Path components** | Not a String prefix comparison; does not prove the real file cannot escape via symlink |

**Do not use `String.startsWith` to check a root.** For example, `"/data/safe-extra"` starts with the string `"/data/safe"` but is not inside the `"/data/safe"` directory. `Path.startsWith` inspects path components according to provider rules, avoiding this character-prefix confusion; even so, `Path.startsWith` **still does not address symbolic links or races**.

### 3.1. Standalone runnable example: relationships between Paths

Create `PathLexicalDemo.java`:

```java
import java.nio.file.Path;

public class PathLexicalDemo {
    static String show(Path path) {
        return path.toString().replace('\\', '/');
    }

    public static void main(String[] args) {
        Path messy = Path.of(
                "reports", "draft", "..", "final",
                ".", "summary.txt");
        Path normalized = messy.normalize();

        System.out.println(
                "normalized=" + show(normalized));
        System.out.println(
                "file-name=" + normalized.getFileName());
        System.out.println(
                "name-count=" + normalized.getNameCount());

        Path incoming = Path.of("reports", "incoming");
        System.out.println(
                "sibling="
                + show(incoming.resolveSibling("processed")));

        Path base = Path.of("reports");
        Path target = Path.of(
                "reports", "final", "summary.txt");
        System.out.println(
                "relative="
                + show(base.relativize(target)));
        System.out.println(
                "starts-with-reports="
                + normalized.startsWith(base));
        System.out.println(
                "absolute="
                + normalized.toAbsolutePath().isAbsolute());
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PathLexicalDemo.java
java PathLexicalDemo
```

```text
normalized=reports/final/summary.txt
file-name=summary.txt
name-count=3
sibling=reports/processed
relative=final/summary.txt
starts-with-reports=true
absolute=true
```

`normalize()` removes `.` elements and processes `..` where possible **syntactically**, without checking real files. `toAbsolutePath()` converts a path to absolute form based on the file system and working directory, which is not synonymous with `toRealPath()`.

The example does not need a real `reports` directory to compute `normalize()`, `getFileName()`, or `relativize()`. Creating path objects does not perform I/O just to calculate these results.

## 4. Relative, Absolute, and the Program's Working Location

A relative path such as:

```java
Path file = Path.of("data", "notes.txt");
```

is resolved against the application's **working directory** when I/O APIs need an actual location. It is **not necessarily** the directory containing `.java` files, the directory storing `.class` files, or the repo path you see in your IDE.

For example, a process launched from a different directory may look at a different file when using the same relative path.

Methods to distinguish:

- `isAbsolute()`: asks whether the path has a root according to the provider.
- `toAbsolutePath()`: creates an absolute path using the working directory and provider rules; does not prove the file exists.
- `normalize()`: processes `.`/`..` syntactically; does not access the file system.
- `toRealPath()`: accesses the file system to retrieve the real path per options, usually requiring the target to exist and handling symbolic links per contract.
- `Files.exists(path)`: checks observed existence on the file system, though `false` can also occur when status cannot be determined due to access restrictions; do not use it alone for security verification or lock design.

A path can be **syntactically valid** while the file does not yet exist. This is completely normal when you want to create a new file:

```java
Path output = Path.of("exports", "new.csv");
Files.createDirectories(output.getParent());
Files.writeString(output, "id,name\n",
                  StandardCharsets.UTF_8);
```

This is **illustrative code**, requiring imports for `Files`, `Path`, and `StandardCharsets`, handling `IOException`, and selecting a root owned by the application. `Files.createDirectories` creates parent directories as required; `Path.of` itself does not do that work.

### 4.1. Absolute paths change resolve semantics

When `other` is an **absolute** path, `base.resolve(other)` can return `other` instead of placing it under `base`. Therefore, it is not safe enough to simply write:

```java
Path destination = uploadRoot.resolve(userSuppliedPath);
```

to let users choose a write location. You must check whether the user-supplied path is absolute, normalize against the root, and verify boundary conditions; see the security section.

**Extra caution on Windows:** `C:\files`, `C:files`, `\files`, and UNC `\\server\share` do not have the same semantics. Specifically, `C:files` can be relative to the drive's current directory, not synonymous with the absolute path `C:\files`. Do not hard-code Windows forms into cross-platform code without understanding the provider.

## 5. What Is a URI and How Does It Differ from a Path String?

`java.net.URI` contains components according to URI syntax: **scheme**, authority, path, query, and fragment (depending on the URI type). It is not simply a file path.

Examples:

```text
file:///home/app/reports/annual%20summary.txt
https://example.org/files/report%20final.csv?version=2#details
jar:file:///home/app/lib/resources.zip!/docs/readme.txt
```

- `file:`: typically points to a resource in a file system.
- `https:`: a network URL; **does not become a local file Path** merely because it has a path component.
- `jar:`: can point to a resource inside an archive when a suitable **file system provider** is present.
- `%20` is how a space is percent-encoded in a URI; it is not a literal filename segment containing `%`, `2`, `0`.

**Do not confuse the two factories:**

```java
Path filePath = Path.of("reports", "annual summary.txt");
URI fileUri = filePath.toAbsolutePath().toUri();
Path restored = Path.of(fileUri);
```

This is **illustrative code** (requires imports) for the default file system. `Path.of(String...)` takes path components; `Path.of(URI)` takes a parsed URI and routes by scheme/provider.

### 5.1. URI strings with spaces and special characters

A string like `"file:///tmp/annual summary.txt"` contains a raw space and is not a valid percent-encoded URI representation under standard URI syntax. `URI.create` can throw `IllegalArgumentException` if given an invalid string.

**Do not manually concatenate `"file://" + pathString`** to build a URI. It easily breaks with spaces, Unicode characters, Windows drives, UNC paths, and escaping rules. For files in Java:

```java
URI uri = localPath.toUri();
```

`Path.toUri()` constructs a URI via the provider. If you need to transmit the URI in pure ASCII, `uri.toASCIIString()` percent-encodes non-ASCII characters according to URI rules.

Also do not extract `uri.getPath()` and pass it straight into `Path.of(...)` as a universal conversion for every URI. That loses **scheme/authority**, ignores non-default providers, and can break cases involving encoding or non-default file systems.

## 6. Creating a Path from a `file:` URI

With a valid file URI and a supporting provider, you can use:

```java
Path fromUri = Path.of(uri);        // Java 11+
Path fromUri7 = Paths.get(uri);    // Java 7+, still valid
```

This is a snippet with variable `uri` of type `java.net.URI`. `Path.of(URI)` uses the **file system provider** matching the scheme to convert the URI into a `Path`. The default provider supports the `file` scheme within the OS's syntax/authority constraints.

Usually the **most reliable** URI is one produced by `path.toUri()` on the same system/provider and converted back to a `Path`.

**Practical notes:**

- A URI passed to `Path.of(URI)` must be suitable for a provider; a relative URI without a scheme does not automatically become a relative path.
- Not every URI scheme has a provider. `https://...` is not a call to open a local system file via `Path.of`.
- Some providers require the corresponding file system to be opened before internal URIs can be resolved.
- For file URIs with authority, query, or fragment, **validity rules depend on the provider**; do not assume every URI field is allowed in a file path.
- Converting a `Path` to a URI **does not upload a file or send data**. It merely represents the location in URI form.

### 6.1. Runnable example: URI round-trip with spaces and Vietnamese characters

Create `PathUriRoundTripDemo.java`:

```java
import java.net.URI;
import java.nio.file.Path;
import java.nio.file.Paths;

public class PathUriRoundTripDemo {
    public static void main(String[] args) {
        Path relative = Path.of(
                "data", "báo cáo 2026.txt");
        Path absolute =
                relative.toAbsolutePath().normalize();
        URI uri = absolute.toUri();

        Path again = Path.of(uri);
        Path legacyFactory = Paths.get(uri);

        System.out.println("scheme=" + uri.getScheme());
        System.out.println(
                "recreated-absolute=" + again.isAbsolute());
        System.out.println(
                "roundtrip=" + again.equals(absolute));
        System.out.println(
                "paths-get=" + again.equals(legacyFactory));
        System.out.println(
                "has-escaped-space="
                + uri.toASCIIString().contains("%20"));
        System.out.println(
                "has-escaped-unicode="
                + uri.toASCIIString().contains("%C3%A1"));
        System.out.println(
                "filename-ok="
                + again.getFileName().toString()
                    .equals("báo cáo 2026.txt"));
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PathUriRoundTripDemo.java
java PathUriRoundTripDemo
```

```text
scheme=file
recreated-absolute=true
roundtrip=true
paths-get=true
has-escaped-space=true
has-escaped-unicode=true
filename-ok=true
```

This test uses `toASCIIString` instead of printing the full URI because the URI can contain working directory paths that differ across machines.

**Analysis:** The original `Path` is relative, `toAbsolutePath()` resolves it against the working directory, and `toUri()` converts it to a `file:` URI. Converting the URI back yields an **absolute** `Path`. The file may **not yet exist**, and creation, URI conversion, and round-trip remain valid.

Having `%20` and `%C3%A1` only proves the URI carries spaces and Unicode under proper ASCII representation; it does not create the file or guarantee read permissions.

## 7. Parsing a Web URI Without Turning It into a Path

An `https:` URL has a path part such as `/files/report%20final.csv`, but **a web URI's path component is not a path on a local disk**.

Create `UriPartsDemo.java`:

```java
import java.net.URI;

public class UriPartsDemo {
    public static void main(String[] args) {
        URI web = URI.create(
                "https://example.org/files/report%20final.csv"
                + "?version=2#download");

        System.out.println(
                "scheme=" + web.getScheme());
        System.out.println(
                "host=" + web.getHost());
        System.out.println(
                "raw-path=" + web.getRawPath());
        System.out.println(
                "decoded-path=" + web.getPath());
        System.out.println(
                "query=" + web.getQuery());
        System.out.println(
                "fragment=" + web.getFragment());
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all UriPartsDemo.java
java UriPartsDemo
```

```text
scheme=https
host=example.org
raw-path=/files/report%20final.csv
decoded-path=/files/report final.csv
query=version=2
fragment=download
```

`getRawPath()` preserves the `%20` escape sequence, while `getPath()` returns the percent-decoded path with spaces. However, if you take `getPath()` and call `Path.of(...)`, you only create a **path in the default file system**, without automatically downloading content from a server.

If your real goal is downloading HTTP content, use an appropriate HTTP library such as `java.net.http.HttpClient` on Java 17+, validate the URI, and handle the response; **do not** use `Files.readString(Path.of(httpUri))` in place of an HTTP client.

### 7.1. URI and URL are not synonyms for local file path

`URI` describes a resource name/address using URI syntax. `URL` represents a locator usable to access corresponding resources via a protocol. `Path` models a path within a `FileSystem` backed by a compatible provider.

Do not try to force one API to substitute for all three:

- You have a local `Path` and want a file URI → `path.toUri()`.
- You have a `file:` URI for a compatible file system → `Path.of(uri)` or `Paths.get(uri)`.
- You have an `https:` URI to fetch data from → use an HTTP client, do not force it into the default file system.
- You have a URI belonging to another provider like `jar:` → handle it according to that provider and file system lifecycle.

## 8. Working in Practice with Path and Files

`Path` only represents a location. `Files` works with contents and metadata. A typical workflow is:

1. Determine the root using `Path`.
2. Combine relative names via `resolve`.
3. Create parent directories if needed.
4. Read/write using APIs with an explicit charset.
5. If a file URI must be shared, call `toUri` on the actual path.
6. Close resources or delete temporary files according to lifecycle.

### 8.1. Runnable example: create temp file, write, convert to URI, and read back

Create `PathFileIoDemo.java`:

```java
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class PathFileIoDemo {
    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("path-lesson-");
        Path file = dir.resolve("báo cáo.txt");

        try {
            Files.writeString(
                    file, "Xin chào",
                    StandardCharsets.UTF_8);
            URI uri = file.toUri();
            Path fromUri = Path.of(uri);

            System.out.println(
                    "scheme=" + uri.getScheme());
            System.out.println(
                    "same-path=" + fromUri.equals(file));
            System.out.println(
                    "is-file=" + Files.isRegularFile(fromUri));
            System.out.println(
                    "text-ok="
                    + Files.readString(
                        fromUri, StandardCharsets.UTF_8)
                        .equals("Xin chào"));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PathFileIoDemo.java
java PathFileIoDemo
```

```text
scheme=file
same-path=true
is-file=true
text-ok=true
```

**Only at `Files.writeString` is an actual file created**. `Path.of(URI)` neither writes nor downloads any data. The file and directory are cleaned up in `finally`, leaving no artifacts in the project directory. I/O calls can still throw `IOException` (for example due to missing permissions or full disk), so file-handling code must handle errors.

`Files.readString`/`writeString` explicitly specify UTF-8 here to avoid guessing the default charset. If a protocol or file specifies a different encoding, use the charset required by that contract.

### 8.2. Working with subdirectories

Example of a service receiving a system-generated report name:

```java
Path root = Path.of("storage", "reports")
                .toAbsolutePath().normalize();
Path output = root.resolve("monthly")
                  .resolve("result.csv");

Files.createDirectories(output.getParent());
Files.writeString(
        output, "month,total\n",
        StandardCharsets.UTF_8);
```

This is **illustrative code**, requiring imports and `IOException` handling. If `monthly` or `result.csv` is supplied by an untrusted user, boundary validation is required before writing the file. A simple `resolve` operation **is not enough to prevent path traversal**.

## 9. URIs in ZIP/JAR: Depending on a FileSystem Provider

Not every `Path` belongs to the default disk. NIO.2 allows providers to represent resources inside ZIP/JAR archives as a `FileSystem`.

For example, a URI of the form:

```text
jar:file:///.../archive.zip!/docs/guide.txt
```

The part before `!` identifies the archive, and the part after is the path inside. When using the file system provider API, these URIs can become `Path` instances to read/write ZIP contents.

However, **do not assume `Path.of(jarUri)` always opens the archive automatically**. With the ZIP/JAR provider, you may need to open the corresponding `FileSystem` first using `FileSystems.newFileSystem(...)` and **close the FileSystem** when finished.

### 9.1. Runnable example: creating a ZIP FileSystem and converting a path to a URI

Create `ZipPathDemo.java`:

```java
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

public class ZipPathDemo {
    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("zip-path-");
        Path archive = dir.resolve("archive.zip");

        try {
            URI zipUri = URI.create(
                    "jar:" + archive.toUri());

            try (FileSystem zipFs =
                    FileSystems.newFileSystem(
                        zipUri, Map.of("create", "true"))) {
                Path inside = zipFs.getPath(
                        "/docs", "guide.txt");
                Files.createDirectories(inside.getParent());
                Files.writeString(
                        inside, "inside-zip",
                        StandardCharsets.UTF_8);

                Path restored = Path.of(inside.toUri());

                System.out.println(
                        "scheme=" + inside.toUri().getScheme());
                System.out.println(
                        "same-entry=" + restored.equals(inside));
                System.out.println(
                        "read-ok="
                        + Files.readString(
                            restored, StandardCharsets.UTF_8)
                            .equals("inside-zip"));
            }
        } finally {
            Files.deleteIfExists(archive);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ZipPathDemo.java
java ZipPathDemo
```

```text
scheme=jar
same-entry=true
read-ok=true
```

Here `Map.of("create","true")` tells the ZIP provider to create the archive if it does not already exist. `FileSystems.newFileSystem` initializes a `FileSystem` from the archive URI, after which `zipFs.getPath("/docs", "guide.txt")` creates a path **inside the ZIP**. While the file system is open, `inside.toUri()` has scheme `jar` and `Path.of(uri)` can resolve via the opened provider.

This mechanism depends on the JDK/runtime having a suitable **ZIP file system provider** (included in standard full JDKs). On a custom runtime image missing the module/provider, opening a ZIP may fail. This is why business logic should not assume every environment can open every URI scheme.

**Ownership:** `FileSystem` is used inside `try-with-resources` and closed on completion. Do not return an internal `Path` to a caller, close the `FileSystem`, and expect the caller to keep using it as if the archive were still open. Explicitly manage provider lifecycle when code spans multiple layers.

## 10. Security: Creating a Path from Untrusted Input

Suppose an application has a root directory for user uploads:

```text
/app/uploads/
```

One user enters `"photos/avatar.png"`, while another submits `"../secret.txt"` or an absolute path. If you only write `root.resolve(input)`, the application risks writing or reading outside the root directory.

A **syntactic check** (lexical check) can start with:

1. Convert the root to an absolute path and normalize it.
2. Create a path from input, **rejecting absolute paths** if the API only accepts relative ones.
3. Combine root with input and call `normalize()`.
4. Use `candidate.startsWith(root)` at the **Path component level**, not as a String prefix.

### 10.1. Runnable example: lexical boundary check

Create `PathBoundaryDemo.java`:

```java
import java.nio.file.Path;

public class PathBoundaryDemo {
    static Path resolveLexically(Path root, String input) {
        Path relative = Path.of(input);
        if (relative.isAbsolute()) {
            throw new IllegalArgumentException(
                    "absolute path rejected");
        }

        Path normalizedRoot =
                root.toAbsolutePath().normalize();
        Path candidate = normalizedRoot
                .resolve(relative).normalize();

        if (!candidate.startsWith(normalizedRoot)) {
            throw new IllegalArgumentException(
                    "outside root");
        }
        return candidate;
    }

    public static void main(String[] args) {
        Path root = Path.of("storage", "uploads");

        Path safe = resolveLexically(
                root, "photos/avatar.png");
        System.out.println(
                "safe-absolute=" + safe.isAbsolute());

        Path normalized = resolveLexically(
                root, "temp/../photos/avatar.png");
        System.out.println(
                "normalized-same=" + safe.equals(normalized));

        try {
            resolveLexically(root, "../secret.txt");
            System.out.println("unexpected-accepted");
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "traversal-rejected="
                    + ex.getMessage());
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PathBoundaryDemo.java
java PathBoundaryDemo
```

```text
safe-absolute=true
normalized-same=true
traversal-rejected=outside root
```

**Critical limitation:** this is only **lexical validation**. It **does not** guarantee safety when the file system contains symbolic links, junctions/reparse points, mount points, or directory entries modified between check time and open time. For example, `storage/uploads/photos` could be a symbolic link pointing outside root, even though the path passes `startsWith`.

**For genuinely sensitive file operations**, you need additional file-system-level controls: restricting writable directories, disallowing/controlling symlinks, verifying parent directories, and operating via descriptors where applicable (e.g., `SecureDirectoryStream` when supported by the provider), considering TOCTOU risks and permissions. `toRealPath` helps resolve actual state at call time, but **a single check does not eliminate race conditions** when data can change concurrently.

An often safer approach for uploads is **not letting clients choose arbitrary file paths**: the application generates storage names using server-managed IDs, restricts extensions/file types, and keeps the root folder in trusted configuration.

### 10.2. Separators across different operating systems

`Path.of("dir", "name")` uses the current file system. A `"\\"` character may be interpreted as a separator on Windows, yet be an ordinary filename character on Unix. Therefore, a filter that only replaces `"../"` or only replaces `"..\\"` based on one OS assumption is **insufficient**.

Do not invent a "sanitizer" with a couple of `String.replace` calls and declare every name safe. Construct `Path` via the right provider and validate against **structure, policy, symlinks, and permissions**. When receiving URIs, account for percent-encoding and scheme as well, without arbitrarily decoding multiple times.

## 11. Common Mistakes

| Mistake | Why it is wrong | Solution |
| --- | --- | --- |
| Writing `Path.of("file:///tmp/a.txt")` to read a file URI | The `String` overload treats it as a *file path string*, not parsing a URI | Create a `URI` then `Path.of(uri)` if supported by provider |
| Writing `URI.create("file://" + path)` | Spaces, Unicode, Windows drives, and authority easily break | Use `path.toUri()` |
| Writing `Path.of(httpUri)` to "download a URL" | HTTP is not a local filesystem scheme | Use an HTTP client |
| Using `Path.of("a/b")` and assuming identical separators on every OS | Syntax depends on provider | Pass components `Path.of("a","b")` when building portable paths |
| Creating a `Path` and thinking the file exists | Path is a location descriptor object | Use `Files` and perform I/O |
| Treating `toAbsolutePath()` as a verified path | Only converts using working directory | For real files, use APIs like `toRealPath` with a clear contract |
| Calling `normalize()` and trusting the path is completely safe | Does not handle symlinks/races | Needs boundary and filesystem-level protections |
| Using `String.startsWith` to check root | Character prefix is not a component prefix | Use `Path.startsWith` plus additional security policies |
| Ignoring `..` or absolute user input | Can escape the allowed root | Validate before resolving and opening files |
| Using `getParent()` without a null check | Single-name or root-only paths may have no parent | Handle the null case |
| Using a `jar:` URI before opening the filesystem provider | Can throw `FileSystemNotFoundException` | Open `FileSystem` first and manage lifecycle |
| Taking `getPath()` of an arbitrary URI and using it as a local Path | Loses scheme/authority and provider semantics | Use URIs from proper sources; convert only via matching provider |
| Comparing `toString()` against hardcoded paths from another OS | Separators and roots differ | Compare `Path`/name components instead of text when appropriate |
| Using `Files.exists` as the sole permission/security check | Result does not prove safety under concurrent changes | Choose policy-appropriate I/O operations and handle exceptions |
| Returning a ZIP `Path` and closing `FileSystem` immediately | Path may no longer be usable for access | Return read contents or transfer lifecycle ownership |

### 11.1. InvalidPathException, IOException, and provider errors

Do not conflate three error layers:

- **Path name errors:** `Path.of(String...)` can throw `InvalidPathException` when syntax is rejected.
- **Filesystem I/O errors:** `Files.readString`, `Files.writeString`, `Files.createDirectories` can throw `IOException` due to permissions, missing files, disk issues, etc.
- **URI/provider errors:** `Path.of(URI)` can throw `IllegalArgumentException`, `FileSystemNotFoundException`, `FileSystemNotFoundException`/`ProviderNotFoundException` depending on scheme and provider, or provider-specific errors.

Each layer needs appropriate error reporting. Do not turn every exception into "file not found" when the actual cause is an invalid URI, missing provider, blocked path traversal, or lack of write permission.

## 12. Code Review Checklist

1. **Is the input a path name or a URI?** If already parsed as a `URI`, use the URI overload; if component names, use the String overload.
2. **Are you using Java 17+?** `Path.of` is valid from Java 11; if supporting Java 7 source code, use the equivalent `Paths.get`.
3. **Are OS-specific separators or roots hardcoded?** Prefer `Path.of(first,more)`, `resolve`, and configured roots.
4. **Are URIs built using `toUri()`?** Avoid manually assembling `file://` with Strings.
5. **Are spaces, Unicode, and percent-encoding handled?** Do not ambiguously decode URIs as path Strings.
6. **Does the scheme have a provider?** `file:` is usually supported, `https:` is HTTP, `jar:` requires an appropriate provider/lifecycle.
7. **Are relative paths used without controlling the working directory?** Require a trusted root or clearly document where execution runs.
8. **Is `normalize()` called for the right purpose?** Lexical cleanup differs from `toRealPath` and does not create files.
9. **Is input untrusted?** Reject absolute/path traversal per policy, validate after resolve, and guard against symlinks/races.
10. **Is path construction separated from file I/O?** `Path.of` does not open/create files; `Files` operates on data.
11. **Is `getParent() == null` handled?** Creating parent directories requires a syntactically present parent.
12. **Are owned FileSystems closed?** Especially the ZIP/JAR provider.
13. **Tested on the target OS/provider?** Windows path roots/UNC and Unix separators can carry different semantics.
14. **Tested behavior for nonexistent paths, bad URIs, and missing permissions?** Test failure paths explicitly, not just happy paths.

## 13. Exercises

**Exercise 1 — From multiple components.** Run `PathComponentsDemo`, changing the last component to a name with spaces. Predict `getNameCount()`, `getParent()`, and `getFileName()`, then verify in code.

**Exercise 2 — Lexical operations.** Run `PathLexicalDemo`, changing `"draft", ".."` to `"draft", ".", ".."` and observe `normalize()`. Contrast `toAbsolutePath` with `toRealPath` when the file does not exist.

**Exercise 3 — URI round-trip.** Run `PathUriRoundTripDemo`, changing the filename to `"tài liệu #1.txt"` and observe `toASCIIString()`. Explain why `#` is percent-encoded in the path instead of becoming a fragment.

**Exercise 4 — Web URI.** Run `UriPartsDemo`; change the query and fragment. Explain why `getRawPath()` differs from `getPath()`, and why `Path.of` cannot be used to download HTTP.

**Exercise 5 — Real files.** Run `PathFileIoDemo`, creating a subdirectory before writing the file. Try calling `Files.readString` on a nonexistent file and handle `NoSuchFileException` per contract.

**Exercise 6 — ZIP FileSystem.** Run `ZipPathDemo`, creating an additional file `/docs/second.txt` in the archive. Keep all operations inside the `try (FileSystem zipFs = ...)` scope without letting internal paths escape before reading.

**Exercise 7 — Path traversal.** Run `PathBoundaryDemo`, trying `"../../private.txt"` and an absolute input. Explain why a lexical check does not prove safety if `uploads/photos` is a symlink pointing outside root.

**Exercise 8 — API design.** Write two separate methods: `Path targetFor(String[] components)` accepting trusted components; `Path localFileFromUri(URI uri)` accepting only the `file` scheme per contract. Test with a file URI and an https URI.

**Exercise 9 — Comparing options.** A system receives two strings `"reports/2026.csv"` and `"file:///tmp/reports/2026.csv"`. Show how to handle each string properly and why a single `Path.of(String)` call cannot serve both.

## 14. Takeaways

- **When input consists of path components:** use `Path.of(first, more)` on Java 11+ or `Paths.get(first,more)` when the Java 7 API is needed.
- **When input is a URI:** use `Path.of(uri)`/`Paths.get(uri)` when supported by the corresponding file system provider; `file:` differs from `https:`.
- **Do not construct file URIs by concatenating Strings:** use `path.toUri()` to handle spaces, Unicode, Windows roots, and provider-specific escaping.
- **`resolve` joins paths, `resolveSibling` creates sibling paths, `normalize` cleans `.`/`..` syntactically.** None of these methods create files automatically.
- **Relative paths depend on the working directory**; `toAbsolutePath` does not guarantee the file exists, while `toRealPath` involves the real file system.
- **ZIP/JAR paths require a provider and FileSystem lifecycle**; do not use a path from a closed FileSystem.
- **Boundary security is not just `normalize + startsWith`.** Untrusted input requires symlink/race protections, permission control, and proper I/O scoping.
- **Java 17+ prefers modern NIO.2 APIs** without calling `Paths.get` legacy or removed. These techniques remain widely applicable.

## Official Documentation

- [Path — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Path.html): `of`, `resolve`, `normalize`, `toAbsolutePath`, `toUri`, `startsWith`.
- [Paths — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Paths.html): `get(String...)` and `get(URI)`.
- [URI — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): scheme, path, raw path, percent-encoding.
- [Files — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html): I/O operations, resolving files and directories.
- [FileSystems — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/FileSystems.html): opening and managing file systems by provider.
- [JDK ZIP File System Provider](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jar.html): ZIP/JAR is a structured container; with NIO.2, use the ZIP file system provider in the JDK if available.
