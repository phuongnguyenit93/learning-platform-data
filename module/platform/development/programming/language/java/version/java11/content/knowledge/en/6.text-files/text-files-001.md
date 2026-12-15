# Path.of with Path Strings or URI (Java 11+)

## 1. The Problem: From Location Information to a Path Object

When working with **text files** in Java, we often start from a string such as a file name `notes.txt`, directory components such as `data` and `reports`, or a **URI** received from another API. To read or write a file using `java.nio.file.Files`, the first step is to have a `Path` object describing the file location.

Since **Java 11**, the `java.nio.file.Path` interface provides two commonly used static methods:

```java
Path.of(String first, String... more)
Path.of(URI uri)
```

Both return a `Path`, but they handle **two different types of input**:

- `Path.of("data", "notes.txt")`: takes one or more **path component strings** according to the syntax of the default filesystem on the machine.
- `Path.of(uri)`: takes a `java.net.URI` object. Java selects the **filesystem provider** corresponding to the URI scheme (for example, `file`), then asks the provider to interpret that URI.

A `Path` object **is not the file itself or the file's contents**. Creating a `Path` does not create the file, does not read its contents, does not guarantee the location exists, and does not prove the application has access permissions. Actual operations such as `Files.readString`, `Files.writeString`, `Files.exists`, and `Files.createDirectories` are what interact with the filesystem.

Lesson objectives: choose the right `Path.of` overload, understand relative and absolute paths/URIs, write UTF-8 file read/write operations, and avoid incompatibility errors across machines or filesystems.

## 2. Using `Path.of(String first, String... more)`

### 2.1. A single path string

```java
import java.nio.file.Path;

Path one = Path.of("notes.txt");       // Relative file
Path two = Path.of("data/notes.txt");  // A string containing a separator
```

These two lines are an **illustrative code snippet** and need to be placed inside a method/class when compiled standalone. How the syntax is interpreted depends on the default filesystem: on different operating systems, drive names, roots, separators, or invalid characters may differ.

`Path.of("notes.txt")` is a **relative path**. When the application actually opens the file, the location is interpreted based on the process's **working directory** and the rules of the filesystem; it does not implicitly point to the directory containing the `.java`, `.class`, or JAR file.

### 2.2. Joining name components

```java
Path report = Path.of("data", "reports", "2026.txt");
System.out.println(report.getFileName()); // 2026.txt
```

The elements `first, more...` are joined according to the rules of the **default filesystem provider**, usually with the operating system's directory separator. Passing each component separately is a clear approach when directory/file names are built independently. There is no need to concatenate manually with `"\\"` or `"/"` in typical application code.

`Path.of("data", "reports", "2026.txt")` does not create the `data` or `reports` directories. It only creates an object describing the path. If you need to write there, create the parent directories first with `Files.createDirectories`, then use `Files.writeString`.

### 2.3. Common Path operations

```java
Path relative = Path.of("docs", "notes.txt");

relative.isAbsolute();                 // false for this relative example
relative.getFileName();                // notes.txt
relative.getParent();                  // docs
relative.toAbsolutePath();             // Combines with the default working directory
relative.toAbsolutePath().normalize(); // Absolute path, syntactically normalized
```

- `getFileName()` and `getParent()` return the last name component and the parent path (in some cases returning `null` depending on the `Path` form).
- `toAbsolutePath()` produces an absolute form based on the filesystem/working directory; **it does not check whether the file exists**.
- `normalize()` removes **syntactically** redundant segments, such as `.` and directory-name/`..` pairs where possible. It **does not access disk**, does not verify symlinks, and does not guarantee that two paths after normalization reference the same actual file.
- `toRealPath()` is a different operation: it involves the actual filesystem, checks that the path exists, and resolves links according to options; it can throw `IOException`.

For example, `Path.of("docs", ".", "drafts", "..", "notes.txt").normalize()` usually produces a `Path` syntactically equivalent to `Path.of("docs", "notes.txt")`. If symbolic links exist, removing `..` syntactically can differ in meaning from actual access; do not use `normalize()` as a substitute for access control or security checks.

## 3. Using `Path.of(URI uri)`

### 3.1. What is a URI and how does it differ from a path string?

`java.net.URI` describes a *resource identifier* that may have a **scheme**, for example:

```text
file:///var/app/notes.txt
https://example.org/notes.txt
jar:file:///app/archive.zip!/docs/notes.txt
```

The three lines above are **URI format examples**, not file paths usable by every operating system or provider. The `file` scheme typically corresponds to the default filesystem; `https` points to a web resource and does not mean a file in the filesystem; `jar` may involve the filesystem provider for ZIP/JAR archives.

`Path.of(URI uri)` selects a filesystem provider based on the **scheme**. For the default provider, the URI must have the `file` scheme and an absolute path, without a query or fragment. Some other parts such as authority/UNC paths have platform-dependent rules.

**You cannot use an HTTP URI with `Path.of(uri)` to automatically download data over the network.** If the task is to read content from HTTP(S), you must use an HTTP API; `Path.of` is for filesystems, including supported providers.

### 3.2. A safe way to create a file URI from a known Path

```java
Path file = Path.of("docs", "notes.txt").toAbsolutePath();
URI uri = file.toUri();
Path restored = Path.of(uri);
```

The code above is an illustrative snippet and requires importing `java.net.URI` and `java.nio.file.Path`. `toUri()` generates a compatible URI for the filesystem that owns the `Path`; with the default provider, the generated URI has the `file` scheme. `Path.of(uri)` interprets that URI to return a `Path`.

For the **default filesystem**, Java guarantees `Path.of(p.toUri()).equals(p.toAbsolutePath())` when the objects are created in the same JVM under the API's conditions. For other providers, the guarantee may differ. Using an existing `Path` to generate a URI is more convenient than manually concatenating `"file://"` with an operating system path.

**Note:** `file.toUri()` may encode spaces and special characters in the URI (for example, a space becomes `%20` in ASCII form). Do not manually concatenate unencoded strings from file names with accents or spaces; do not use the result of `URI.getRawPath()` as an unencoded path.

### 3.3. Creating a Path from an externally received URI

```java
URI uri = URI.create("file:///tmp/notes.txt");
Path file = Path.of(uri);
```

This snippet illustrates the syntax of a file URI using a **Unix-style path**. On Windows, a local file URI typically contains a drive letter (for example `file:///C:/data/notes.txt`); how the URI is interpreted depends on the provider and platform. Do not hardcode Unix/Windows paths for a program intended to run across multiple operating systems. Prefer receiving a valid `URI` from a trusted API or generating it from `Path.toUri()`.

`URI.create(...)` parses the URI string itself and can throw `IllegalArgumentException` if the string is invalid (such as raw spaces). `Path.of(uri)` further checks whether the scheme/provider and components are valid for the filesystem.

A **relative** URI such as `URI.create("docs/notes.txt")` has no scheme, and therefore is not suitable for `Path.of(URI)` under the default file provider contract. If the input is actually a **relative path string**, use `Path.of("docs", "notes.txt")`.

### 3.4. Providers: file, jar, and unsupported schemes

With `Path.of(URI)`, the provider is looked up by scheme. You may encounter:
- `IllegalArgumentException` if the URI does not satisfy the provider's preconditions, for example a URI without a suitable scheme or with a query/fragment when the file provider does not accept it.
- `FileSystemNotFoundException` if a provider for the scheme is not installed, or the specified filesystem does not yet exist/cannot be created automatically.
- `SecurityException` in environments with corresponding permission controls.
- Earlier URI parsing errors from `URI.create` if the URI string is syntactically invalid.

With `jar:...`, usability depends on the ZIP/JAR provider and whether the associated filesystem has been initialized properly. `Path.of(URI)` makes no promise that any arbitrary URI is automatically converted to a `Path`. Handling filesystems inside ZIP/JAR archives is a separate topic; when writing library code that supports multiple filesystems, you should keep the `Path` you received and call `resolve` on it, rather than arbitrarily converting through the default filesystem.

## 4. Comparing the Two Overloads by Example

| Criterion | `Path.of(String, String...)` | `Path.of(URI)` |
| --- | --- | --- |
| Input | One or more **path strings**. | A `java.net.URI` object. |
| Filesystem selection | **Default filesystem**. | Looks up **provider by URI scheme**. |
| Relative paths | Allowed, e.g., `Path.of("data", "notes.txt")`. | The default `file` provider requires a file URI with an absolute path. |
| Joining directory names | Can pass multiple components to `first, more...`. | Reads location from URI components; does not join directory names from multiple strings. |
| Reads/writes file immediately? | No; creates a `Path`. | No; creates a `Path`. |
| Common usage | File names, paths in config, directories chosen by the application. | Converting a valid file URI into a `Path`; round-tripping from `Path.toUri()`. |
| Common invalid input errors | `InvalidPathException` for strings invalid under the default filesystem. | `IllegalArgumentException` or `FileSystemNotFoundException` due to unsuitable URI/provider. |

When an API has already given you a `Path`, it is generally better to **keep that `Path`** and call `resolve("child.txt")` rather than converting to a string and recreating it with `Path.of(...)`; that way, information about the filesystem provider is not lost.

## 5. Complete Java Example: String, URI, and Reading a UTF-8 File

Create a file named **`PathOfDemo.java`** with the following content (using Java 11+):

```java
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class PathOfDemo {
    public static void main(String[] args) throws IOException {
        // 1) Create a Path from path strings without reading/writing a file yet.
        Path relative = Path.of("notes", "draft.txt");
        Path longer = Path.of("notes", ".", "drafts", "..", "draft.txt");
        System.out.println("relative=" + !relative.isAbsolute());
        System.out.println("name=" + relative.getFileName());
        System.out.println("normalizedEqual=" + relative.equals(longer.normalize()));

        // 2) Create an actual file in a temp directory; the directory is cleaned up in finally.
        Path folder = Files.createTempDirectory("path-of-demo-");
        Path file = folder.resolve("greeting.txt");
        try {
            Files.writeString(file, "Xin chào Java 11\n", StandardCharsets.UTF_8);

            // 3) Convert the Path to a file URI and obtain the Path back.
            URI uri = file.toUri();
            Path restored = Path.of(uri);
            System.out.println("scheme=" + uri.getScheme());
            System.out.println("absolute=" + restored.isAbsolute());
            System.out.println("roundTrip=" + restored.equals(file.toAbsolutePath()));

            // 4) Files actually checks the file and reads its content.
            System.out.println("exists=" + Files.exists(restored));
            System.out.println("content=" +
                    Files.readString(restored, StandardCharsets.UTF_8).trim());
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(folder);
        }
    }
}
```

Compile and run commands with a compiler that supports Java 11 level:

```bash
javac -encoding UTF-8 --release 11 PathOfDemo.java
java PathOfDemo
```

**Output verified on JDK 24 when compiled with `--release 11`:**

```text
relative=true
name=draft.txt
normalizedEqual=true
scheme=file
absolute=true
roundTrip=true
exists=true
content=Xin chào Java 11
```

Line-by-line explanation:

1. `Path.of("notes", "draft.txt")` creates a relative path in the example; `getFileName()` is `draft.txt`. `normalize()` reduces the path with `.` and `..` to the same name structure, **without requiring the `notes` directory to exist**.
2. `Files.createTempDirectory(...)` actually creates a temporary directory. `folder.resolve("greeting.txt")` gets the child file path; `Files.writeString` writes the UTF-8 file. There is no need to manually create a `Path` from an OS-dependent absolute string.
3. `file.toUri()` and `Path.of(uri)` perform a round trip via the `file` URI scheme for the default filesystem; `restored` is an absolute path.
4. `Files.exists(restored)` checks that the file has been created; `Files.readString` reads the content as UTF-8. `trim()` only removes the newline from the read string to print the result on one line.
5. The `finally` block deletes the temporary file and directory that were created. The example only cleans up the exact paths created by the program; in a real application, I/O errors and data retention policies must be handled carefully.

`Files.readString` and `Files.writeString` have existed since Java 11 and remain the appropriate APIs for **small/medium text files that can be handled directly as a single `String`**. For very large files, consider reading/writing line by line or streaming to avoid loading the entire content into memory.

## 6. Relative Paths, Absolute Paths, and Resolving the Root Directory

### 6.1. `Path.of` does not "start in the source code directory"

```java
Path config = Path.of("config", "app.txt");
Path absolute = config.toAbsolutePath().normalize();
```

`config` is a **relative** path. `toAbsolutePath()` relies on the JVM's working directory (often viewed with `System.getProperty("user.dir")`), which can differ from the project directory or the executable file's location. Running the same program from different terminal/IDE directories can look for files in different locations.

When a deterministic location is needed, use an explicitly configured **base directory**:

```java
Path base = Path.of("storage").toAbsolutePath().normalize();
Path log = base.resolve("events.txt");
```

`resolve` appends a child path to an existing `Path`, preserving the filesystem provider of `base`. Use this approach when the base comes from a user-configured or system-configured data directory.

### 6.2. `normalize`, `toAbsolutePath`, and `toRealPath`

| Operation | Requires existing file? | Meaning |
| --- | --- | --- |
| `Path.of(...)` | No | Creates an object representing a location. |
| `normalize()` | No | Normalizes syntax, removing redundant parts such as `.`/`..`. |
| `toAbsolutePath()` | No | Converts to an absolute path according to the filesystem. |
| `Files.exists(path)` | Accesses/checks filesystem | Checks existence; `false` can also occur if status cannot be determined. |
| `toRealPath()` | Usually yes | Returns the real path and resolves symlinks according to options; can throw `IOException`. |

**Do not use `normalize()` as proof that a file is safe or guaranteed to be inside an intended directory**, especially when users can control the file name or the filesystem has symbolic links.

## 7. Strings Containing Special Characters, Spaces, and Unicode

A **path string** and a **URI string** have different syntax rules:

```java
Path name = Path.of("my documents", "ghi chú.txt"); // Filesystem path
URI fileUri = name.toAbsolutePath().toUri();         // URI encoded as needed
Path again = Path.of(fileUri);                       // Convert back to Path
```

With URIs, characters like spaces must be properly encoded according to URI rules. For example, `URI.create("file:///tmp/my notes.txt")` has a raw space in the string and can be rejected right at the URI parsing step. Do not solve this by arbitrarily replacing a few characters by guesswork; use the `Path.toUri()` API or a properly structured URI builder from a trusted source.

Unicode file names such as `"ghi chú.txt"` are handled according to the filesystem; note that each operating system/filesystem may have its own rules regarding valid characters, case sensitivity, or Unicode normalization. Successfully creating a `Path` on one machine does **not** prove the same name will work identically on every machine.

In addition, the `~` character in `Path.of("~/notes.txt")` or the string `"$HOME"` is not automatically expanded by Java to the user's home directory. That is behavior performed by a shell, configuration, or application code if needed. If you want the home directory, use an explicit configuration, for example:

```java
Path homeNote = Path.of(System.getProperty("user.home"), "notes.txt");
```

This still only creates a `Path`; reading/writing requires `Files` and permissions on the target directory.

## 8. Practical Error Handling When Converting String/URI to Path

### 8.1. `InvalidPathException` with string input

`Path.of("...")` can throw `java.nio.file.InvalidPathException` when the name contains characters/syntax invalid under the default filesystem. There is no single identical set of forbidden characters across Windows, Linux, and macOS.

The same string may be a valid path on one platform but invalid on another. Do not rely solely on checking with a custom regex to guarantee a path is valid on every filesystem.

### 8.2. Unsuitable URI/provider errors

Common cases of confusion:
- `Path.of(URI.create("https://example.org/notes.txt"))` does not turn an HTTP URI into a file. If no suitable provider exists, `FileSystemNotFoundException` may occur; handle HTTP using an HTTP API.
- `Path.of(URI.create("notes.txt"))`: the URI has no scheme and thus does not satisfy the preconditions of `Path.of(URI)`. For relative paths, use `Path.of("notes.txt")`.
- A file URI with a query/fragment or structure unsuitable for the default provider may be rejected with `IllegalArgumentException`.
- A ZIP/JAR URI can only be resolved when the associated filesystem/provider has been properly provided/initialized.

### 8.3. Having a Path does not mean Files operations will succeed

`Files.readString` or `Files.writeString` can still throw `IOException` if the file does not exist, permissions are lacking, the parent path does not exist, the directory is not writable, a disk error occurs, or encoding is invalid. Handle exceptions at the layer appropriate to your business logic.

`Files.createDirectories(parent)` can create the chain of parent directories if needed, but creating directories and files are **actual write operations**, requiring an explicit target path choice and access permissions. The complete example code uses a program-created temporary directory to avoid modifying existing data.

## 9. Security Notes When Paths Come from User Input

When using input from users, distinguish between **creating a `Path`** and **permitting access to that file**:

```java
Path allowedRoot = Path.of("workspace").toAbsolutePath().normalize();
Path requested = allowedRoot.resolve(userInput).normalize();

if (!requested.startsWith(allowedRoot)) {
    throw new IllegalArgumentException("Outside allowed directory");
}
```

This is an **illustration of syntactic location checking**, not a complete security mechanism. `userInput` is an external string. `startsWith(Path)` evaluates path component relationships on the same filesystem; it is better than string prefix checking with `startsWith(String)` because a string prefix like `"/safe"` also matches `"/safe-other"`.

However, syntactic checks can be bypassed when the filesystem has **symlinks**, the path is modified between check time and open time, mount points exist, or complex permission policies apply. When sensitive data needs protection, you must design actual filesystem checks and file-opening mechanisms suited to the threat model, rather than relying solely on `normalize()/startsWith()`.

For applications that only construct file names from trusted data, `Path.of(base, child)` or `base.resolve(child)` is usually clear enough; do not turn simple situations into cumbersome checking mechanisms.

## 10. Common Learner Mistakes

| Mistake | Cause | Correct Approach |
| --- | --- | --- |
| Thinking `Path.of("notes.txt")` has created the file | `Path.of` only creates a path descriptor. | Call `Files.writeString` or a file creation API when you want to write. |
| Using `Path.of("https://example.org/a.txt")` to read the web | This string is not an HTTP filesystem; `:` may also be invalid on some OSes. | Use an HTTP client for HTTP(S); use `Path` for filesystems. |
| Using `Path.of(URI.create("notes.txt"))` for a relative path | The URI lacks an appropriate scheme. | `Path.of("notes.txt")`. |
| Manually concatenating `"file://" + rawPath` | OS-dependent, error-prone with escaping and special characters. | Use `path.toUri()` or construct a valid URI using the right API. |
| Hardcoding `"/"` or `"\\"` into every path | Breaks easily when switching OS/provider. | Use components `Path.of("a", "b")` or `path.resolve("b")`. |
| Thinking `toAbsolutePath()` checks existence | It only creates an absolute path form. | Use `Files.exists`/`toRealPath` and handle I/O errors when needed. |
| Thinking `normalize()` protects against all `..`/symlinks | It only normalizes syntax. | Build access boundaries based on the actual filesystem and policy. |
| Using relative paths, but IDE/CLI reads different files | The working directory may differ. | Fix an explicit base directory. |
| Believing `Path.of(uri)` downloads `https` files | `Path.of` selects a provider, not an HTTP downloader. | Use an HTTP client if the resource is on the web. |
| Using `Files.readString` for multi-GB files | Reading the entire content into a single `String` can consume excessive memory. | Choose a stream/reader API suited to the data scale. |

## 11. Self-Check Exercises

**Question 1.** You need to open `notes.txt` inside the `data` directory of the working directory on Windows/Linux. What is a clear `Path.of` form to write?

**Answer:** `Path.of("data", "notes.txt")`. It joins the components according to the default filesystem; to actually open it, call `Files.readString` or the corresponding `Files` API.

**Question 2.** If a `URI` was created from `file.toUri()`, can `Path.of(uri)` be used to get the file path back?

**Answer:** Yes, for a `file` URI generated by the default filesystem, and the API guarantees round-trip equality to the absolute form under the stated conditions. Do not generalize this guarantee to every arbitrary provider.

**Question 3.** Why is `Path.of(URI.create("https://example.org/file.txt"))` not the way to read a text file from a website?

**Answer:** Because `Path.of(URI)` requires a corresponding filesystem provider; it does not download HTTP(S) over the network. Use the Java HTTP Client or a suitable HTTP tool.

**Question 4.** Does `Path.of("data", "..", "secret.txt").normalize()` guarantee that it cannot escape the data directory?

**Answer:** No. `normalize()` only processes path syntax; you need base directory constraints and must consider symlink/filesystem permission risks when input is untrusted.

**Question 5.** How do `Path.of("logs", "today.txt")` and `Files.writeString(path, "...")` differ?

**Answer:** The first statement creates a `Path` without performing I/O; only the second statement writes the file and can throw `IOException`.

**Question 6.** A file name with spaces and Vietnamese accents needs to be converted to a URI. Should you use `"file://" + path.toString()`?

**Answer:** No. Using `path.toUri()` creates the proper URI for the filesystem provider, including encoding the necessary characters.

## 12. Conclusion and Official Documentation

- `Path.of(String, String...)` and `Path.of(URI)` have existed since **Java 11** and remain the standard APIs in modern Java.
- Choose the right input type: for **path strings**, use `Path.of(String...)`; for a **valid file URI**, use `Path.of(URI)`.
- `Path.of(String...)` uses the default filesystem; `Path.of(URI)` looks up the provider by URI scheme. Not every URI represents a path of an existing filesystem.
- `Path` is a path descriptor and does not mean the file already exists. Use `Files` for actual operations; for UTF-8 text, `Files.readString` and `Files.writeString` are convenient choices when the content fits in memory.
- Avoid OS-hardcoded paths, manually concatenated URI strings, confusing relative paths with the source directory, and treating `normalize()` as a complete security measure.

Official Java API references:
- [Java SE 11 — Path.of(String...) and Path.of(URI)](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Path.html).
- [Java SE 11 — java.net.URI](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/URI.html).
- [Java SE 11 — Files.readString, Files.writeString, and createTempDirectory](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html).
- [Java SE 11 — FileSystemProvider](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/spi/FileSystemProvider.html).