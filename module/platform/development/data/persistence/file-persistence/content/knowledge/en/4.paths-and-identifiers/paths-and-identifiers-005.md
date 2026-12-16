# Verifying That a Path Lies Within an Allowed Directory

An application often receives file names from users, configuration, HTTP requests, or entries inside an archive. It might need to read images from an uploads directory, store reports in a dedicated data area, or extract documents into a destination directory. If path strings are simply concatenated without validation, an input such as **../secrets/config.json** can cause the program to access outside the intended data area.

Verifying that a path stays within an allowed directory is an important safeguard when working with files in Java. You need to distinguish lexical path structure checks (lexical check) from real-location checks on the file system (real path), understand the effects of symbolic links, and account for the window between checking and using. A simple string check is not enough to protect data.

## 1. The Problem of Paths Escaping the Root Directory

Suppose an application only allows users to download files from the directory:

~~~text
/var/app/uploads
~~~

The application takes a file name from the request and concatenates it directly:

~~~java
Path file = Path.of("/var/app/uploads/" + userInput);
byte[] data = Files.readAllBytes(file);
~~~

If the user sends **avatar.png**, the path points to the expected file. But if they send **../../etc/passwd**, the path resolved by the operating system can point outside the uploads directory. This is a path traversal vulnerability, also commonly called directory traversal.

Another example arises when extracting ZIP files. An archive may contain an entry named **../../outside.txt**. If the program takes the entry name and writes directly into the extraction directory, the entry can overwrite files outside the destination directory. This bug is commonly known as Zip Slip.

The goal of validation is not merely stripping the substring **..**. The application must ensure that the processed path remains a valid descendant of the allowed root directory, considering both provider rules and actual file system structure.

## 2. Path Is a Structure, Not a Character String

Java NIO uses **Path** to represent a path. A Path consists of components according to the file system provider's rules, and may contain a root, directory names, a file name, and special elements such as **.** or **..**.

Commonly used methods:

| Method | Meaning |
|---|---|
| **isAbsolute()** | Indicates whether the path is an absolute path |
| **getRoot()** | Gets the root part if present |
| **resolve(other)** | Joins another path onto the current path |
| **normalize()** | Removes redundant elements like **.** and syntactically collapses name pairs with **..** |
| **startsWith(other)** | Checks whether a path starts with another path along component boundaries |
| **toAbsolutePath()** | Converts the path to absolute based on the working directory |
| **toRealPath()** | Obtains the real path on the file system, usually resolving symbolic links and requiring the object to exist |

Do not join paths using string operators or manually insert slashes. Windows has different separators and drive rules than Unix; providers may also have their own interpretations. Using Path lets Java handle these differences.

A common mistake is checking using strings:

~~~java
String root = "/var/app/uploads";
String candidate = "/var/app/uploads-backup/secret.txt";

System.out.println(candidate.startsWith(root)); // true
~~~

The result above is **true** even though the file is not inside the uploads directory. The two paths merely share a character prefix. With Path, comparison operates by components:

~~~java
Path root = Path.of("/var/app/uploads");
Path candidate = Path.of("/var/app/uploads-backup/secret.txt");

System.out.println(candidate.startsWith(root)); // false
~~~

**Path.startsWith** is not a string comparison; it checks component boundaries according to the path's provider.

## 3. Syntactic Normalization and Containment Checks

For an existing root directory, the basic checking approach is:

1. Convert the root directory to an absolute path.
2. Normalize the root directory.
3. Parse the input into a Path using the same file system provider.
4. Reject inputs that are absolute or have their own root.
5. Resolve the input against the root directory and normalize.
6. Verify the resulting path still starts with the root directory.

Example:

~~~java
import java.nio.file.Path;

static Path resolveLexicallyInside(Path allowedRoot, String userInput) {
    Path root = allowedRoot.toAbsolutePath().normalize();

    if (userInput == null || userInput.isBlank()) {
        throw new IllegalArgumentException("Input path is empty");
    }

    Path requested = root.getFileSystem().getPath(userInput);

    // Block absolute paths and provider-specific rooted forms.
    if (requested.isAbsolute() || requested.getRoot() != null) {
        throw new SecurityException("Only relative paths are accepted");
    }

    Path candidate = root.resolve(requested).normalize();

    if (!candidate.startsWith(root)) {
        throw new SecurityException("Path lies outside the permitted directory");
    }

    return candidate;
}
~~~

The function name includes **Lexically** to emphasize that this is only a check on path syntax. It prevents relative paths containing multiple **..** components from escaping the root. It does not yet verify symbolic links or the real file location.

### Why Check for Absolute Paths Before resolve?

If the argument passed to **resolve** is an absolute path, the result may be that absolute path itself rather than a path appended under the root. Therefore, absolute paths must be rejected before joining.

On some providers, a path form that has a root yet is not considered absolute still carries special meaning. Checking **getRoot()** as well helps avoid accepting such rooted paths. Exact details depend on the file system provider, so test against the target deployment OS.

### Why Use Path.startsWith?

**startsWith** compares by path components. For example, **/srv/data** is a component prefix of **/srv/data/reports/a.csv**, but not a component prefix of **/srv/data-old/a.csv**.

Both Paths must belong to compatible file system providers. In the example, the input is created via **root.getFileSystem().getPath(...)** to stay on the same provider as the root. This is also useful when the application uses another file system such as a ZIP file system.

## 4. Example: Saving a File Within an Allowed Directory

Suppose an application saves exports into **data/exports**. We can use a function that checks the real parent directory before creating the file:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path exportRoot = Path.of("data", "exports");
// The monthly directory was created and has access permissions managed by the app.
Path destination = resolveNewFileParentInside(exportRoot, "monthly/report.txt");

Files.writeString(
    destination,
    "Monthly report",
    StandardCharsets.UTF_8,
    StandardOpenOption.CREATE_NEW,
    StandardOpenOption.WRITE
);
~~~

**CREATE_NEW** requires creating a new file and fails if the destination already exists. This option is useful when you do not want to accidentally overwrite an old file. It does not by itself solve all symbolic link issues in parent directories; those must be checked separately.

In real applications, obtain the root directory from trusted configuration, initializing and verifying it at startup. Never take the root directly from a user request, or users could choose whichever area they wish to control.

## 5. Symbolic Links: Syntactically Valid Paths That Point Outside

Normalization only processes path name components. It does not traverse the file system to learn whether a directory is a symbolic link.

Suppose the directory tree looks like this:

~~~text
/var/app/uploads/
├── images/
│   └── avatar.png
└── external -> /etc
~~~

The input **external/passwd** contains no **..**. After resolving and normalizing, the path still appears syntactically under **/var/app/uploads**. Yet when the operating system follows the **external** symbolic link, the real object is **/etc/passwd**.

This is why we must distinguish:

- **Lexical containment:** the path after resolve and normalize lies under the root by name structure.
- **Physical containment:** the real object after the file system resolves symbolic links still lies under the real root.

### Checking Existing Objects with toRealPath

For an existing file or directory, you can obtain the real path of both the root and the candidate and compare them:

~~~java
import java.io.IOException;
import java.nio.file.Path;

static Path resolveExistingInside(Path allowedRoot, String userInput)
        throws IOException {
    Path lexicalCandidate =
        resolveLexicallyInside(allowedRoot, userInput);

    Path realRoot = allowedRoot.toRealPath();
    Path realCandidate = lexicalCandidate.toRealPath();

    if (!realCandidate.startsWith(realRoot)) {
        throw new SecurityException(
            "Real object lies outside the permitted directory");
    }

    return realCandidate;
}
~~~

**toRealPath()** follows symbolic links by default and returns the real path. If a symbolic link inside the root leads outside, the candidate's real path no longer starts with realRoot and the check fails.

This method requires the object to exist and be accessible. If the file does not exist, it can throw **NoSuchFileException**. If permissions are lacking to traverse a directory or read metadata, I/O or access errors may occur. Do not catch all errors and treat the path as valid.

### Checking a New File to Be Created

The target file does not exist yet, so **toRealPath()** cannot be called on the file itself. A typical verification approach is:

1. Check path syntax and containment.
2. Obtain the parent directory of the target file.
3. Call **toRealPath()** on the existing parent directory.
4. Check that the real parent directory lies inside the real root.
5. Use the final file name to construct the destination under the real parent directory.

Example skeleton:

~~~java
import java.io.IOException;
import java.nio.file.Path;

static Path resolveNewFileParentInside(Path allowedRoot, String userInput)
        throws IOException {
    Path lexicalCandidate =
        resolveLexicallyInside(allowedRoot, userInput);

    Path realRoot = allowedRoot.toRealPath();
    Path parent = lexicalCandidate.getParent();

    if (parent == null) {
        throw new SecurityException("No valid parent directory");
    }

    Path realParent = parent.toRealPath();

    if (!realParent.startsWith(realRoot)) {
        throw new SecurityException(
            "Real parent directory lies outside the permitted area");
    }

    Path fileName = lexicalCandidate.getFileName();
    if (fileName == null) {
        throw new SecurityException("Missing target file name");
    }

    Path destination = realParent.resolve(fileName).normalize();

    if (!destination.startsWith(realRoot)) {
        throw new SecurityException("Creation target lies outside the permitted area");
    }

    return destination;
}
~~~

This snippet assumes the parent directory already exists. If the application must create multiple subdirectories, each new component must be created and controlled under an appropriate protocol. Checking a path once and then creating a complex directory tree can leave room for symbolic links or concurrent changes.

## 6. TOCTOU: Paths Can Change After Checking

Even if the real path check succeeds, another process with write permission on the directory tree can modify the structure after the check and before the file is opened. For example:

1. The application checks **uploads/user-1/report.txt** and finds it inside the root.
2. Another process renames the **user-1** directory and places a symbolic link of the same name pointing outside.
3. The application opens the path using the old name.
4. The operating system follows the new symbolic link and accesses a different object.

This gap between checking and using is called TOCTOU (time-of-check to time-of-use). Checking a path and then opening by that path does not automatically form an atomic operation.

Measures to reduce risk:

- Do not grant untrusted accounts permission to create, delete, or rename parent directories of the storage area.
- Use a dedicated root directory with clear ownership and least-privilege permissions.
- Create new files with **CREATE_NEW** when overwriting is not permitted.
- When needing to reject symbolic links at the final component, use file-opening APIs supporting **LinkOption.NOFOLLOW_LINKS**.
- For high security requirements, use relative operations through a directory handle such as **SecureDirectoryStream** if supported by the provider.
- Avoid checking a path and reusing the input string at a later time.

**NOFOLLOW_LINKS** is not a universal solution for every component of a path. In many APIs, this option only controls symbolic links at the final object; parent directories may still be resolved per the provider's rules.

## 7. SecureDirectoryStream for Safer Relative Operations

**SecureDirectoryStream** is a Java NIO API that enables operations relative to an already-open directory. Instead of re-resolving the entire path from the root name on each operation, the program holds a handle to the directory and operates on relative names within that handle.

A provider might not support this API. You can check when opening the directory:

~~~java
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SecureDirectoryStream;

Path root = Path.of("data", "exports").toRealPath();

try (DirectoryStream<Path> stream = Files.newDirectoryStream(root)) {
    if (stream instanceof SecureDirectoryStream<?>) {
        System.out.println("Provider supports SecureDirectoryStream");
    } else {
        System.out.println("Provider does not support SecureDirectoryStream");
    }
} catch (IOException e) {
    throw new IllegalStateException("Cannot open root directory", e);
}
~~~

When supported, you can cast after checking the stream type and use relative methods such as **newByteChannel**, **newDirectoryStream**, **deleteFile**, or **move**. Example creating a new file directly inside the open directory:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SeekableByteChannel;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SecureDirectoryStream;
import java.nio.file.StandardOpenOption;
import java.nio.file.OpenOption;
import java.util.Set;

Path root = Path.of("data", "exports").toRealPath();

try (DirectoryStream<Path> stream = Files.newDirectoryStream(root)) {
    if (!(stream instanceof SecureDirectoryStream<?>)) {
        throw new UnsupportedOperationException(
            "File system does not support secure directory operations");
    }

    @SuppressWarnings("unchecked")
    SecureDirectoryStream<Path> secure =
        (SecureDirectoryStream<Path>) stream;

    Path fileName = root.getFileSystem().getPath("report.txt");
    Set<OpenOption> options = Set.of(
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE
    );

    try (SeekableByteChannel channel =
             secure.newByteChannel(fileName, options)) {
        channel.write(ByteBuffer.wrap("Report".getBytes(
            java.nio.charset.StandardCharsets.UTF_8)));
    }
} catch (IOException e) {
    throw new IllegalStateException("Cannot safely create report", e);
}
~~~

The example only creates a file name directly inside the open directory. For multi-level paths, traverse component by component using relative directory streams and pass **NOFOLLOW_LINKS** when opening subdirectories to avoid following unintended symbolic links. Each child stream must be closed properly.

SecureDirectoryStream reduces reliance on re-resolving paths from the start and guards against certain directory swaps during operations. It is not supported by every provider and does not replace proper permission design on the directory tree.

## 8. Preventing Zip Slip During Extraction

When extracting a ZIP archive, do not trust entry names. Each name must be converted to a Path, checked not to be an absolute/rooted path, normalized under the destination directory, and checked for containment before writing.

Example entry name check:

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.util.zip.ZipEntry;

static Path resolveZipEntry(Path destinationRoot, ZipEntry entry) throws IOException {
    Path root = destinationRoot.toRealPath();
    Path relative = root.getFileSystem().getPath(entry.getName());

    if (relative.isAbsolute() || relative.getRoot() != null) {
        throw new SecurityException("ZIP entry uses an absolute path");
    }

    Path output = root.resolve(relative).normalize();

    if (!output.startsWith(root)) {
        throw new SecurityException("ZIP entry escapes the extraction directory");
    }

    return output;
}
~~~

For an archive with entry **docs/readme.txt**, the result is a child file of the destination directory. For entry **../../outside.txt**, after normalize the path escapes outside and is rejected.

When writing entry contents, create necessary parent directories and use **CREATE_NEW** if entries must not overwrite existing files. If policy allows overwriting, define explicit rules for name collisions and protect existing files.

Lexical containment checking is a necessary condition but not sufficient if the destination directory already contains symbolic links or another process can alter the directory tree. Extract into a new staging directory whose access permissions are controlled by the application, then verify the results before moving to the active location. If the environment may face concurrent interference, apply additional anti-symlink and TOCTOU measures.

## 9. Common Mistakes When Verifying Paths

| Mistake | Issue | Solution |
|---|---|---|
| Using String.startsWith | Confuses character prefixes with directory boundaries | Use Path.startsWith |
| Only calling normalize | Does not resolve symbolic links | Check real path when object exists |
| Not rejecting absolute paths | resolve can bypass the root | Check isAbsolute and getRoot before resolve |
| Concatenating with slashes | Differences between Windows and Unix | Use Path.resolve |
| Checking and reopening later | Path can be modified between operations | Reduce directory write permissions; use directory-handle operations when needed |
| Checking only the final file | Misses symbolic links in parent directories | Verify the full real path or use secure directory operations |
| Ignoring toRealPath errors | May treat nonexistent or inaccessible files as valid | Classify and handle errors explicitly |
| Extracting directly into shared directories | Archives can overwrite data or interact with symlinks | Use isolated staging, containment checks, and clear file creation policies |

Do not rely on regular expressions to strip all **..** strings as a primary defense. A string may be encoded, use different separators, or be interpreted differently by the provider. Parsing with Path and checking containment matches file system semantics better.

If input comes from a URL, decode it per protocol rules once at the request-ingestion boundary before converting it to a Path. Avoid repeated decoding, because a previously checked string can turn into separators or traversal components after another decoding pass.

## 10. Designing a Safe Path-Accepting API

A storage layer should receive a configured root and expose only restricted operations. Avoid letting every layer of the application concatenate strings and decide root directories on its own.

Small API example:

~~~java
import java.io.IOException;
import java.nio.file.Path;

final class UploadPaths {
    private final Path realRoot;

    UploadPaths(Path configuredRoot) throws IOException {
        this.realRoot = configuredRoot.toRealPath();
    }

    Path resolveExisting(String userInput) throws IOException {
        Path lexical = resolveLexicallyInside(realRoot, userInput);
        Path realCandidate = lexical.toRealPath();

        if (!realCandidate.startsWith(realRoot)) {
            throw new SecurityException("File lies outside the upload area");
        }

        return realCandidate;
    }

    private static Path resolveLexicallyInside(Path root, String input) {
        if (input == null || input.isBlank()) {
            throw new IllegalArgumentException("Missing path");
        }

        Path relative = root.getFileSystem().getPath(input);
        if (relative.isAbsolute() || relative.getRoot() != null) {
            throw new SecurityException("Absolute paths are not accepted");
        }

        Path candidate = root.resolve(relative).normalize();
        if (!candidate.startsWith(root)) {
            throw new SecurityException("Path escapes the upload area");
        }

        return candidate;
    }
}
~~~

The class above provides operations for existing objects. To create a new file, a separate method is needed to inspect the real parent directory and handle file creation using an appropriate anti-symlink protocol. Separating reading existing files from creating new files helps avoid assuming the same check applies to both cases.

The root is normalized and resolved to its real path once during initialization. This requires the root to already exist and be accessible to the application. If root configuration changes during the application's lifecycle, recreate the manager object or provide a synchronized root-update mechanism.

## 11. Testing Containment and Symbolic Links

Tests should cover valid paths, traversal, absolute paths, similar prefixes, and symbolic links. With JUnit, **@TempDir** creates an isolated test area:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class PathContainmentTest {
    @TempDir
    Path temporaryDirectory;

    private static Path resolveLexicallyInside(Path allowedRoot, String userInput) {
        if (userInput == null || userInput.isBlank()) {
            throw new IllegalArgumentException("Input path is empty");
        }

        Path root = allowedRoot.toAbsolutePath().normalize();
        Path relative = root.getFileSystem().getPath(userInput);
        if (relative.isAbsolute() || relative.getRoot() != null) {
            throw new SecurityException("Only relative paths are accepted");
        }

        Path candidate = root.resolve(relative).normalize();
        if (!candidate.startsWith(root)) {
            throw new SecurityException("Path lies outside the permitted directory");
        }
        return candidate;
    }

    private static Path resolveExistingInside(Path allowedRoot, String userInput)
            throws IOException {
        Path candidate = resolveLexicallyInside(allowedRoot, userInput);
        Path realRoot = allowedRoot.toRealPath();
        Path realCandidate = candidate.toRealPath();
        if (!realCandidate.startsWith(realRoot)) {
            throw new SecurityException("Real object lies outside the root directory");
        }
        return realCandidate;
    }

    @Test
    void acceptsAChildPath() throws IOException {
        Path root = Files.createDirectory(temporaryDirectory.resolve("uploads"));

        Path result = resolveLexicallyInside(root, "images/avatar.png");

        assertTrue(result.startsWith(root.toAbsolutePath().normalize()));
    }

    @Test
    void rejectsTraversalOutsideRoot() throws IOException {
        Path root = Files.createDirectory(temporaryDirectory.resolve("uploads"));

        assertThrows(
            SecurityException.class,
            () -> resolveLexicallyInside(root, "../../secret.txt")
        );
    }

    @Test
    void rejectsAbsolutePath() throws IOException {
        Path root = Files.createDirectory(temporaryDirectory.resolve("uploads"));
        Path absolute = temporaryDirectory.resolve("secret.txt");

        assertThrows(
            SecurityException.class,
            () -> resolveLexicallyInside(root, absolute.toString())
        );
    }

    @Test
    void rejectsSymbolicLinkThatLeavesRoot() throws IOException {
        Path root = Files.createDirectory(temporaryDirectory.resolve("uploads"));
        Path outside = Files.createDirectory(temporaryDirectory.resolve("outside"));
        Files.writeString(outside.resolve("secret.txt"), "secret");

        try {
            Files.createSymbolicLink(root.resolve("external"), outside);
        } catch (IOException | UnsupportedOperationException | SecurityException e) {
            assumeTrue(false, "Environment does not permit creating symbolic links");
        }

        assertThrows(
            SecurityException.class,
            () -> resolveExistingInside(root, "external/secret.txt")
        );
        assertFalse(root.resolve("external/secret.txt").toRealPath()
            .startsWith(root.toRealPath()));
    }
}
~~~

When testing symbolic links, create a target directory outside the root and create a link from inside the root to that directory. Not every file system or CI account permits creating symbolic links. A JUnit assumption can be used to skip the case when the environment does not support it; do not treat skipping as proof that the code defends against symlinks.

A useful test matrix:

| Input / state | Expected result |
|---|---|
| Valid child file name | Accepted |
| Path with subdirectories | Accepted if inside root |
| Contains **../** escaping root | Rejected |
| Absolute path | Rejected |
| Path with its own root/drive | Rejected |
| Directory name matching only root prefix | Rejected |
| Symbolic link pointing outside | Rejected after real path verification |
| Target file does not exist yet | Uses parent directory verification workflow |
| No access permissions | Reports I/O or permission error, not treated as valid |
| Directory tree modified concurrently | Tests anti-TOCTOU measures |

## 12. Key Principles to Remember

- Use **Path** to parse and join paths; avoid manual string concatenation.
- Reject absolute paths and rooted paths when input must be a relative path.
- Use **normalize()** to remove redundant components, then check **startsWith(root)** along component boundaries.
- Do not confuse lexical containment with physical containment; symbolic links can lead outside the root.
- For existing objects, use **toRealPath()** on both root and candidate and compare them.
- For new files, verify the real parent directory and apply an appropriate file-creation protocol.
- Understand TOCTOU limits; do not grant untrusted parties permission to modify parent directories.
- Use **SecureDirectoryStream** when supported by the provider and security requirements call for relative operations via a directory handle.
- When extracting ZIP archives, check every entry before writing and prefer an isolated staging directory.
- Test on the real file systems and operating systems where the application will be deployed.

## Self-Check Exercises

1. Why can checking strings with **String.startsWith** mistakenly accept a path outside the root directory?
2. What problem does **normalize()** solve, and what does it not solve?
3. Why must absolute paths be rejected before calling **root.resolve(input)**?
4. A symbolic link resides inside the root but points to an external directory. Will a lexical containment check detect it? Explain.
5. Why is **toRealPath()** suitable for existing files but not directly applicable to new files not yet created?
6. How does TOCTOU arise when another process can alter directories after the check step?
7. When extracting a ZIP archive, what checks are needed before creating destination files?
8. What type of risk does **SecureDirectoryStream** help mitigate, and why can't you assume every file system supports it?

When designing a path-accepting API, clearly define the trusted root, operation type (reading an existing object vs. creating a new one), possibility of symbolic links, and permissions of other processes on the directory tree. Those conditions determine the level of verification needed to keep all operations within the permitted area.
