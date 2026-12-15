# ZIP FileSystem in Java: Creation Options and Entry-Name Charset

## 1. Problem Statement: Creating a New ZIP and Preserving Vietnamese Filenames

Suppose an application exports reports into `reports.zip` with entries inside:

```text
reports.zip
└── docs/
    ├── đề-cương.txt
    └── tổng-hợp.csv
```

The program needs to solve **two distinct problems**:

1. If `reports.zip` **does not exist yet**, how do you tell the ZIP filesystem provider to **create a new ZIP archive** instead of failing?
2. When writing and reading back entries with Vietnamese names like `đề-cương.txt`, how do you ensure Java decodes **entry names inside the ZIP** using the right character encoding?

In Java NIO.2, a ZIP or JAR file can be treated as a **`FileSystem`**, manipulating individual entries with `Path`, `Files.createDirectories`, `Files.writeString`, `Files.copy`, and similar APIs.

Two key environment options of the ZIP filesystem provider are:

- **`create`**: allows **creating the outer ZIP/JAR archive file** if it does not yet exist.
- **`encoding`**: specifies the **charset used for entry names** inside the ZIP/JAR.

Both are options **when opening/creating the ZIP filesystem**, not options for decoding the **contents** of text files inside the ZIP.

**Key takeaway:** `create=true` does not mean "create every entry anew" or "delete the old ZIP and recreate it"; `encoding=UTF-8` does not mean "the contents of every file inside are automatically read as UTF-8."

The ZIP filesystem provider has existed since JDK 7 and remains supported today. On JDK 9+, the standard implementation is supplied by the **`jdk.zipfs`** module; for custom runtime images, ensure this module/provider is present. Complete examples in this lesson use Java 17+ and were actually compiled and run.

## 2. ZIP as a `FileSystem`, Not Just a Byte Stream

A ZIP archive on the physical filesystem is **one file**:

```text
C:/data/reports.zip        <- Path of the archive on the host
```

When the ZIP filesystem is opened, its contents become a `Path` tree **belonging to a different provider**:

```text
/docs/đề-cương.txt         <- Path of an entry inside the ZIP FileSystem
/docs/tổng-hợp.csv
```

Both have the `Path` type, yet **do not share the same file system**.

| Concept | Example Value | Purpose |
| --- | --- | --- |
| Archive host path | `Path.of("output", "reports.zip")` | Identifies the ZIP file on disk |
| ZIP `FileSystem` | `FileSystems.newFileSystem(uri, env)` | Opens/grants filesystem-like operations |
| ZIP entry path | `zip.getPath("/docs/đề-cương.txt")` | Identifies an item **inside** the archive |
| Entry data | Strings, images, binary, JSON, etc. | Read/written using appropriate `Files` APIs |
| Entry name charset | `encoding=UTF-8` | Converts entry names via ZIP byte encoding |

Do not construct an entry via `archive.resolve("docs/đề-cương.txt")`: that builds a path **outside the archive** on the host file system, not a path inside the ZIP. Always create entry paths via **`zip.getPath(...)`** after opening the `FileSystem`.

Entry paths inside a ZIP typically start with `/` and use `/` as the ZIP filesystem separator. Never replace it with `\\` simply because the application runs on Windows.

### 2.1. What the ZIP Filesystem Handles for You

The provider lets you create directories, write files, read files, and list entries using the familiar NIO.2 APIs. For example:

```java
Path directory = zip.getPath("/docs");
Files.createDirectories(directory);

Path entry = directory.resolve("đề-cương.txt");
Files.writeString(entry, "Nội dung",
        java.nio.charset.StandardCharsets.UTF_8);
```

This is an **illustrative snippet** inside a method where `zip` is an open ZIP `FileSystem` and `IOException` is handled; `Files.writeString` is an API from **Java 11**. In real code, decide explicitly whether overwriting an entry is allowed rather than using optionless writes on existing files by default.

### 2.2. Why Not Just Use `java.util.zip.ZipOutputStream`?

`ZipOutputStream` is suitable when you want to write `ZipEntry` items sequentially into a stream and manage streaming directly. The ZIP filesystem fits when you want a **path model** to read, add, edit, delete, or walk entries using `Files`.

No single API wins in every scenario. For linear ZIP generation, `ZipOutputStream` can be simpler and more efficient. For apps performing many random-access operations by entry name, the ZIP filesystem is often easier to express. Both remain current Java APIs; this lesson focuses on two **ZIP filesystem environment options**.

## 3. Opening a ZIP Filesystem via URI

When passing an `env` map, a common approach compatible with ideas since Java 7 is building a **URI with the `jar` scheme** from the ZIP path:

```java
import java.net.URI;
import java.nio.file.Path;

Path archive = Path.of("reports.zip").toAbsolutePath();
URI uri = URI.create("jar:" + archive.toUri());
```

This snippet lives inside a method. For instance, `archive.toUri()` produces a URI like `file:///...`, and then the `jar:` prefix yields a URI recognized by the ZIP filesystem provider:

```text
jar:file:///C:/data/reports.zip
jar:file:///home/user/data/reports.zip
```

These are **URI format examples** only; never hardcode drive letters or OS paths in cross-platform code.

Do not pass a path string containing spaces/Unicode directly into `URI.create("jar:file:" + rawPath)` without proper escaping/encoding. Use `Path.toUri()` to build a valid file URI before prepending `jar:`.

### 3.1. Creating New or Opening an Archive

```java
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.util.Map;

Map<String, String> env =
        Map.of("create", "true", "encoding", "UTF-8");

try (FileSystem zip = FileSystems.newFileSystem(uri, env)) {
    // Work with zip.getPath(...) here.
}
```

This is an illustrative snippet with a `URI` variable `uri` inside a method handling `IOException`. `Map.of` appeared in Java 9; Java 7 source requires an equivalent `HashMap<String, String>`. `FileSystems.newFileSystem(URI, Map)` and the ZIP filesystem provider have existed since Java 7.

**Do not confuse the `URI` pointing to the archive with the `Path` pointing to an entry:** the first opens the file system, while the second is created **after** obtaining `zip`.

## 4. The `create` Option: Creating the Archive When Missing

The `create` option answers the question:

> When opening a ZIP filesystem on an archive file **that does not yet exist**, is the provider permitted to create a new ZIP/JAR file?

Per `jdk.zipfs` documentation, the default for `create` is **`false`**.

| `create` Value | Archive Does Not Exist | Archive Already Exists and Is Valid |
| --- | --- | --- |
| Omitted (defaults to `false`) | Open fails, usually `NoSuchFileException` | Opens archive per provider policy |
| `"false"` | Does not create a new archive | Opens existing archive |
| `"true"` | Allows provider to create a new ZIP/JAR archive | Opens existing archive; **does not delete contents by default** |

In modern Java, `create` can accept **`String` or `Boolean`** per the ZIPFS module contract. Using `"true"`/`"false"` in `Map<String,String>` is clear and consistent across JDK versions.

### 4.1. Creating New

```java
Map<String, String> env = Map.of("create", "true");

try (FileSystem zip = FileSystems.newFileSystem(uri, env)) {
    Files.createDirectories(zip.getPath("/docs"));
}
```

This is an illustrative snippet inside a method with a valid `uri` handling `IOException`. When `reports.zip` does not yet exist, the provider creates the archive; when a valid archive already exists, it is opened rather than erased and recreated.

**Do not use `create=true` as a policy to overwrite an old ZIP file.** If your application requires "brand-new archive, strictly never touch old data," you must design name/ownership checks and handle existing files explicitly. Choose a fresh output path, or a temp-file creation and publishing workflow per contract. `create=true` **is not equivalent** to "fail if archive already exists."

### 4.2. Opening Only an Existing ZIP

```java
Map<String, String> env =
        Map.of("create", "false", "encoding", "UTF-8");

try (FileSystem zip = FileSystems.newFileSystem(uri, env)) {
    Path entry = zip.getPath("/docs/đề-cương.txt");
    // Read if the entry exists.
}
```

If the archive is missing, standard providers typically throw `NoSuchFileException`. An existing file that is **not a valid ZIP file** also does not become a fresh ZIP when `create=true`; the provider can reject it with a format error/`IOException`.

### 4.3. `create` Does Not Pre-Create Folders or Entries Inside

The call:

```java
FileSystems.newFileSystem(uri, Map.of("create", "true"));
```

**only opens/creates the ZIP file system**; it does not automatically generate `/docs/đề-cương.txt`. If directories/entries are needed, create them with separate API calls:

```java
Files.createDirectories(zip.getPath("/docs"));

Files.writeString(zip.getPath("/docs/đề-cương.txt"),
        "Xin chào",
        java.nio.charset.StandardCharsets.UTF_8,
        java.nio.file.StandardOpenOption.CREATE_NEW);
```

These two snippets assume an open `zip` inside a method handling `IOException`. Here `CREATE_NEW` is an **option for creating an entry inside the ZIP**, not the `create` environment property.

## 5. Distinguishing Two Kinds of "Create New"

This is the most common misunderstanding in this topic.

| Goal | Control Mechanism | Scope of Effect |
| --- | --- | --- |
| Create the **`.zip` archive file** if missing | Environment property `"create" = "true"` in `newFileSystem` | Outer ZIP/JAR file |
| Create a **directory inside the ZIP** | `Files.createDirectory` or `Files.createDirectories` on a ZIP `Path` | Directory entry |
| Create a **new file entry, no overwrite** | `Files.writeString(..., CREATE_NEW)` or `Files.newOutputStream(..., CREATE_NEW)` | File entry |
| Create file if missing, allow existing | `StandardOpenOption.CREATE` with desired write semantics | File entry |
| Overwrite contents of an existing entry | Write API with appropriate truncate/replace option | Single entry's contents |
| Copy a file from host into ZIP | `Files.copy(hostPath, zipEntry)` with appropriate options | Copied entry |

### 5.1. `StandardOpenOption.CREATE_NEW` When Overwriting Is Forbidden

```java
Path entry = zip.getPath("/docs/đề-cương.txt");

Files.writeString(entry, "Nội dung đầu tiên",
        java.nio.charset.StandardCharsets.UTF_8,
        java.nio.file.StandardOpenOption.CREATE_NEW);
```

If the entry already exists, the standard ZIP filesystem provider typically throws **`FileAlreadyExistsException`**. The complete program in section 12 tested this behavior on JDK 17.

What matters is **explicitly stating a no-overwrite policy**. Do not call an optionless write API assuming it behaves like `CREATE_NEW`: for `Files.writeString`, omitting open options follows default write rules that create the file if missing and **truncate an existing file**.

### 5.2. `CREATE` Is Not `CREATE_NEW`

- `CREATE`: creates the file if missing; when it already exists, does not fail simply because the file exists. Truncation/appending depends on accompanying options and APIs.
- `CREATE_NEW`: requires creating a new entry and fails if the entry already exists per the create-new contract.
- `TRUNCATE_EXISTING`: when opened for writing and the file already exists, truncates existing data to length 0 per contract.
- `APPEND`: appends data in providers/modes that support it; do not assume the ZIP filesystem provider supports every option combination identically to a physical file system.

Certain option pairs may be invalid or unsupported by a provider. For critical ZIP archives, **never write code relying on untested option combinations**; test on your exact JDK/provider and plan recovery if closing fails.

### 5.3. Should You Check `Files.exists` Before Creating an Entry?

Do not write:

```java
if (!Files.exists(entry)) {
    Files.writeString(entry, content,
            java.nio.charset.StandardCharsets.UTF_8);
}
```

and believe overwriting is completely impossible. An entry can change between the check and the write (*time-of-check/time-of-use*). When the goal is **no overwriting**, pass `CREATE_NEW` on the creation call itself.

The snippet above is an example **not to use as-is** when preventing overwrites; it assumes variables `entry`, `content`, and `IOException` handling inside a method.

### 5.4. "Existing ZIP" vs "Already-Open ZIPFS"

When calling `FileSystems.newFileSystem(URI, env)` on an archive **already mounted under the same URI** in the process, you may receive **`FileSystemAlreadyExistsException`**. Do not assume you can open unlimited ZIP filesystems for the same URI without lifecycle management.

If multiple components must share one ZIP filesystem, establish an **owner, lifetime, and synchronization** policy instead of letting each component arbitrarily open/close the same archive. `FileSystems.getFileSystem(uri)` can fetch a reference to an already-created file system, yet it does not transfer ownership or revive a closed file system.

## 6. The `encoding` Option: Charset of **Entry Names**

Per the ZIP filesystem provider documentation, the `encoding` property defaults to **`UTF-8`** and accepts a charset name string.

```java
Map<String, String> env = Map.of(
        "create", "true",
        "encoding", "UTF-8");
```

In the ZIP filesystem context, `encoding` controls how the provider encodes/decodes **entry names** when working with a ZIP/JAR.

For example, names such as:

```text
/docs/đề-cương.txt
/docs/tổng-hợp.csv
/images/ảnh-đại-diện.png
```

all contain non-ASCII characters. New ZIPs should use **UTF-8** so entry names can represent Vietnamese and standard Unicode characters consistently.

### 6.1. Why Care About Entry-Name Encoding?

The ZIP format stores entry names as bytes in its archive structure. When reading those bytes into a name for `Path`, the provider must use the right charset. When creating new entries, the provider also converts Java names into bytes per its encoding policy.

If systems read/write names with mismatched charsets:

- Some entry names turn into garbled characters or corrupted diacritics.
- An archive may fail to open/read entry names because bytes are invalid under the chosen charset.
- An entry may not be found under its expected name due to mismatched decoding.
- When copying/migrating an archive, Unicode names can break even though **file contents** remain byte-identical.

Do not guess the charset from the OS language name, `Locale.getDefault()`, or `Charset.defaultCharset()`. When your software creates the ZIP, **standardize on UTF-8**; when reading legacy archives that do not use UTF-8, configure based on reliable format/source information.

### 6.2. `UTF-8` Is the Modern Default

If `encoding` is omitted, the standard `jdk.zipfs` provider uses UTF-8 for entry names. Thus:

```java
Map<String, String> env = Map.of("create", "true");
```

and

```java
Map<String, String> env =
        Map.of("create", "true", "encoding", "UTF-8");
```

express the same intent as the **default entry-name charset** in modern standard providers. Specifying `encoding=UTF-8` explicitly can clarify integration contracts for readers; omitting it is also valid when intentionally relying on the documented default.

### 6.3. When Is Another Encoding Needed?

If you must read a ZIP produced by an older system whose entry names were stored in another charset, the program **may** need to declare the corresponding charset name, such as `Cp437` in an environment supporting that charset.

```java
Map<String, String> env =
        Map.of("create", "false", "encoding", "Cp437");
```

**This is a legacy-data compatibility path, not a recommendation to create new ZIPs with `Cp437`.** In modern Java systems, prefer creating UTF-8 archives and migrating legacy data through verified workflows if needed.

Choosing the right charset must be grounded in the ZIP's origin and real data. Never "try every charset and pick whichever looks right" to fix important entry names, as that can mis-map names or re-write the archive with an incompatible charset.

### 6.4. Not Every Charset Supports Every Character

UTF-8 represents common Unicode names; a single-byte charset may be unable to encode Vietnamese characters or emojis. Attempting to store a name unrepresentable in the selected charset can cause the provider to fail. Do not assume non-UTF-8 charsets support all characters in a Java `String`.

The charset name must exist in the runtime. A minimal custom runtime image may omit extended charsets or needed modules/providers. If charset selection comes from configuration, validate it and report unsupported charsets clearly.

## 7. Entry-Name Encoding Is Not File-Content Encoding

Consider a file in a ZIP:

```text
ZIP entry path:  /docs/đề-cương.txt
ZIP entry name:  "đề-cương.txt"
File content:    "Xin chào ☕"
```

There are **two completely separate conversion layers** here:

| Layer | Conversion | Who Controls It? |
| --- | --- | --- |
| ZIP entry name | Entry name bytes ↔ `Path`/`String` name | `encoding` of the ZIP filesystem |
| File content (text) | Content bytes ↔ character string | `Charset` in `Files.writeString/readString` or text I/O APIs |
| File content (binary) | Bytes preserved verbatim | `Files.write`/`newInputStream`/`newOutputStream`; no default "text charset" for binary |

Two examples:

```java
Map<String, String> env =
        Map.of("create", "true", "encoding", "UTF-8");

try (FileSystem zip = FileSystems.newFileSystem(uri, env)) {
    Path text = zip.getPath("/đề-cương.txt");
    Files.writeString(text, "Xin chào ☕",
            java.nio.charset.StandardCharsets.UTF_8);
}
```

```java
Map<String, String> env =
        Map.of("create", "true", "encoding", "UTF-8");

try (FileSystem zip = FileSystems.newFileSystem(uri, env)) {
    Path text = zip.getPath("/đề-cương.txt");
    Files.writeString(text, "Xin chào ☕",
            java.nio.charset.StandardCharsets.UTF_16);
}
```

These are **two independent examples**, each assuming the archive is opened on a valid URI inside a method handling `IOException`. Both handle the entry name as **UTF-8**, while the file contents use different encodings. The second snippet is **not** a recommendation to use UTF-16 for text; it solely demonstrates the independence of the two encodings. When reading content, use the **exact charset** matching how the content was written.

### 7.1. Changing `encoding` Does Not Transcode Text Inside the ZIP

If an entry holds content written in UTF-16, opening the ZIP filesystem with `encoding=UTF-8` does not convert the file's content to UTF-8. Calling `Files.readString(path, UTF_8)` on UTF-16 bytes can produce garbled output or decoding errors.

To transcode content, you must **read using the original charset and rewrite using the target charset** per business requirements, not merely change an environment property when opening the ZIP.

### 7.2. Accented Filenames with ASCII Content

An entry named `tổng-hợp.txt` containing only ASCII text still needs the proper encoding for its **name**; ASCII content does not turn the name into ASCII. Conversely, an entry named `notes.txt` can hold Vietnamese UTF-8 text. Name charset and payload charset must be treated as two separate contracts.

### 7.3. ZIP Encoding and `Charset.defaultCharset()`

Do not rely on the OS/JVM default charset to interpret entry names when the provider offers the `encoding` property. In critical text-processing code, specify the charset explicitly when calling file-content APIs:

```java
String content =
        Files.readString(zip.getPath("/docs/đề-cương.txt"),
                java.nio.charset.StandardCharsets.UTF_8);
```

This snippet assumes an open ZIP filesystem and `IOException` handling; `Files.readString` is from Java 11. It specifies the **content charset**, without altering entry names or the ZIP filesystem's name-decoding policy.

## 8. Opening a ZIP and Closing Properly in Its Lifecycle

A ZIP filesystem is a closeable resource:

```java
try (FileSystem zip = FileSystems.newFileSystem(uri, env)) {
    Path entry = zip.getPath("/docs/report.txt");
    // Create/read/write entries here.
}
```

`FileSystem` implements `AutoCloseable/Closeable`; `try-with-resources` guarantees `close()` is called upon exiting the block, even if an exception occurs inside the body.

### 8.1. Why Is `close` Important When Writing a ZIP?

The provider may need to update archive structures and finalize the archive when closing the ZIP filesystem. Therefore, **do not treat a successful entry write inside the block as a guarantee that the outer archive is finalized and durable before `close`**.

Inspect/load the archive after the `try-with-resources` block completes cleanly. `close()` itself can throw `IOException`; ignoring a close failure risks reporting that the ZIP was created successfully when the outcome is uncertain.

### 8.2. Do Not Keep Using `Path`s of a Closed ZIPFS

```java
Path inside;
try (FileSystem zip = FileSystems.newFileSystem(uri, env)) {
    inside = zip.getPath("/docs/report.txt");
}

// Do not continue with Files.writeString(inside, ...) after the ZIP FileSystem closes.
```

This example intentionally highlights a lifecycle bug. `inside` is still a `Path` object, yet its backing provider/file system is closed. I/O operations may encounter `ClosedFileSystemException`.

Never keep a ZIP entry `Path` as an I/O handle shared across threads after the owner has closed the `FileSystem`.

### 8.3. Do Not Delete the Archive While Still Open

For applications recreating a fresh archive, never delete or replace the host ZIP file while the ZIP filesystem is open. Behavior differs across OSes; you may encounter file lock errors, data loss, or inconsistent state.

Establish a single owner and creation flow: create in a temp/target folder, write entries, close cleanly, verify, and then publish per contract. To guarantee old output is not overwritten, handle existing archive names explicitly.

### 8.4. An Already-Open ZIP URI

Attempting to open the same `jar:` URI twice without closing the previous filesystem can trigger `FileSystemAlreadyExistsException`. If another component needs access, share the `FileSystem` under an explicit ownership policy, or use the existing-filesystem lookup API when appropriate. Never let one component close a file system that another component still needs.

## 9. Unicode Filenames, Normalization, and Cross-Platform Applications

`encoding=UTF-8` solves **encoding entry names**, yet does not eliminate all filename subtleties:

- Unicode can represent accented characters using multiple code-point sequences (e.g., precomposed vs decomposed forms). Two visually identical strings can have different Unicode sequences.
- Different OSes/file systems have different case-sensitivity rules; do not assume ZIP entry name comparisons match every OS.
- Filenames may contain special characters, spaces, or bytes invalid in a chosen charset.
- A successfully decoded entry name is no proof that the name is trustworthy or safe everywhere.

**Suggestions when generating new ZIPs:** use stable entry names, normalize Unicode per business needs if required, avoid names differing only by case for sensitive integrations, and standardize on UTF-8.

If entry names come from user input, validate them against application policies; never concatenate untrusted strings into host or archive paths without validation. Correct encoding **is not security validation**.

## 10. Interacting with `Files.copy` and Binary Data

While the ZIP filesystem is open, `Files` APIs can transfer bytes between the host and ZIP entries:

```java
Path source = Path.of("images", "photo.png");
Path entry = zip.getPath("/images/photo.png");

Files.createDirectories(entry.getParent());
Files.copy(source, entry);
```

This is an illustrative snippet inside a method with an open ZIP `FileSystem zip` handling `IOException`. If the entry already exists, `Files.copy` usually fails unless an appropriate replace option is provided.

**Key point:** copying bytes does not transcode entry names or transcode image contents. ZIPFS handles entry names according to `encoding`; copying binary data preserves byte content under the `Files.copy` contract.

### 10.1. Reading an Entry Out to the Host

```java
Path archiveEntry = zip.getPath("/docs/report.txt");
Path output = Path.of("exports", "report.txt");

Files.createDirectories(output.getParent());
Files.copy(archiveEntry, output);
```

This is an illustrative snippet on **trusted** data, not a safe extraction workflow for arbitrary user archives. For untrusted archives, validate destination paths to prevent traversal/overwrites; never take an entry name and use it directly as an absolute host path.

### 10.2. Do Not Confuse `encoding` with Data Compression

A ZIP stores content bytes using an appropriate compression method. `encoding` only controls the **entry-name** charset, not compression algorithm, compression level, checksums, or encryption. Do not change the `encoding` property hoping to make a ZIP smaller or extract faster.

## 11. Common Errors and How to Respond

| Situation | Possible Symptom | Handling |
| --- | --- | --- |
| `create=false` and archive missing | `NoSuchFileException` on standard provider | Report missing archive or enable creation per contract |
| `create=true` without host file creation permission | `AccessDeniedException`/other `IOException` | Check permissions and target dir; do not elevate privileges |
| Existing archive is invalid | `ZipException`/`IOException` on open | Do not silently overwrite original file; report format error |
| Provider `jar` missing in runtime image | `ProviderNotFoundException` or matching provider error | Include `jdk.zipfs` module or use deployed alternative |
| Same `jar:` URI already opened via `newFileSystem` | `FileSystemAlreadyExistsException` | Manage owner/lifecycle or reuse open filesystem |
| Entry already exists when using `CREATE_NEW` | `FileAlreadyExistsException` | Rename or reject duplicate; do not delete old unconditionally |
| Entry name unrepresentable in charset | Encoding/`IOException` or provider error | Use UTF-8 for new ZIPs; investigate legacy archive source |
| Wrong encoding when reading legacy archive | Garbled names or archive rejected | Confirm charset from creator; do not guess blindly |
| `FileSystem` already closed | `ClosedFileSystemException` on entry path use | Restrict ZIP path usage to open window |
| `close()` fails | `IOException` finalizing filesystem | Do not treat archive as successfully completed |
| ZIP contains malicious entries on extraction | Traversal/overwrite risk, ZIP bomb | Validate paths, byte/entry quotas, control resources |
| Calling `Files.writeString` without charset | Ambiguous content semantics for integrations | Specify content charset, typically `UTF-8` |

**Do not classify errors solely by `exception.getMessage()`.** Provider messages can vary by JDK, OS, and locale. Prefer exception classes, operation context, and direct input/output checks.

### 11.1. `create=true` Is Not a License to Overwrite

A format error in an existing ZIP is **not** a signal to delete the archive and create a new one. The existing archive may hold user data or another process's output. If the archive must be replaced, design a new export workflow, write to a temporary file, verify it, and then replace per authorized business logic.

### 11.2. A Wrong Name Charset Does Not Mean Content Is Also Wrong

If entry names show garbled characters while binary contents read cleanly, never unconditionally transcode file contents. Identify **which layer is wrong**: entry name bytes, archive metadata, or content bytes. For text contents, determine the specific charset of each format.

### 11.3. Control Scale for External Archives

A small ZIP file can contain massive decompressed data or thousands of entries. When reading from untrusted sources, cap entry count, decompressed size, file size, processing time, and total bytes, while blocking extraction paths escaping the root. `encoding` and `create` **do not replace those protections**.

## 12. Tested Complete Java 17+ Program

The program demonstrates three goals:

1. **Do not create an archive** when `create=false`: missing `absent.zip` triggers `NoSuchFileException`.
2. **Create a ZIP with UTF-8**: add Vietnamese entry `/docs/đề-cương.txt`, use `CREATE_NEW` to prevent overwrites, close the archive, and reopen it to verify the Unicode name and UTF-8 content.
3. **Intentional legacy entry-name charset compatibility**: create a test fixture ZIP with name `café.txt` (representable in `Cp437`), read the name back using `Cp437`, yet **still write/read the text content in UTF-8**. This part only tests the independence of the two encodings; when creating new production archives, **prefer UTF-8**—`Cp437` is not recommended.

All test files are created under a temporary directory and cleaned up after execution. No real user ZIPs are modified or deleted.

### 12.1. Complete Runnable Code: `ZipCreateEncodingDemo.java`

```java
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Map;

public final class ZipCreateEncodingDemo {
    private static void check(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }

    private static URI zipUri(Path archive) {
        return URI.create("jar:" + archive.toUri());
    }

    public static void main(String[] args) throws IOException {
        Path work = Files.createTempDirectory("zip-encoding-demo-");
        Path modern = work.resolve("modern.zip");
        Path historical = work.resolve("historical.zip");
        Path absent = work.resolve("absent.zip");

        try {
            try {
                FileSystems.newFileSystem(zipUri(absent),
                        Map.of("create", "false", "encoding", "UTF-8")).close();
                throw new AssertionError("missing ZIP must not be created");
            } catch (NoSuchFileException expected) {
                System.out.println("create=false missing = NoSuchFileException");
            }

            try (FileSystem zip = FileSystems.newFileSystem(
                    zipUri(modern),
                    Map.of("create", "true", "encoding", "UTF-8"))) {
                Path docs = zip.getPath("/docs");
                Files.createDirectory(docs);
                Path note = docs.resolve("đề-cương.txt");
                Files.writeString(note, "Xin chào ☕\n",
                        StandardCharsets.UTF_8, StandardOpenOption.CREATE_NEW);

                System.out.println("ZIP entry created = " + Files.exists(note));

                try {
                    Files.writeString(note, "overwrite forbidden",
                            StandardCharsets.UTF_8, StandardOpenOption.CREATE_NEW);
                    throw new AssertionError("duplicate entry must fail");
                } catch (FileAlreadyExistsException expected) {
                    System.out.println(
                            "CREATE_NEW duplicate = FileAlreadyExistsException");
                }
            }

            check(Files.size(modern) > 0, "ZIP archive bytes");
            System.out.println("ZIP archive exists = " + Files.exists(modern));

            try (FileSystem zip = FileSystems.newFileSystem(
                    zipUri(modern),
                    Map.of("create", "false", "encoding", "UTF-8"))) {
                String name = zip.getPath("/docs/đề-cương.txt")
                        .getFileName().toString();
                String content = Files.readString(
                        zip.getPath("/docs/đề-cương.txt"),
                        StandardCharsets.UTF_8);

                check(name.equals("đề-cương.txt"), "Unicode name round-trip");
                check(content.equals("Xin chào ☕\n"), "UTF-8 payload round-trip");

                System.out.println("UTF-8 name = " + name);
                System.out.println("UTF-8 content = " + content.strip());
            }

            try (FileSystem zip = FileSystems.newFileSystem(
                    zipUri(historical),
                    Map.of("create", "true", "encoding", "Cp437"))) {
                Files.writeString(zip.getPath("/café.txt"), "Nội dung UTF-8",
                        StandardCharsets.UTF_8, StandardOpenOption.CREATE_NEW);
            }

            try (FileSystem zip = FileSystems.newFileSystem(
                    zipUri(historical),
                    Map.of("create", "false", "encoding", "Cp437"))) {
                String content = Files.readString(
                        zip.getPath("/café.txt"), StandardCharsets.UTF_8);
                check(content.equals("Nội dung UTF-8"),
                        "payload independent of name charset");
                System.out.println("Cp437 name = "
                        + zip.getPath("/café.txt").getFileName());
                System.out.println("Cp437 content = " + content);
            }
        } finally {
            Files.deleteIfExists(modern);
            Files.deleteIfExists(historical);
            Files.deleteIfExists(absent);
            Files.deleteIfExists(work);
        }
        System.out.println("cleanup = done");
    }
}
```

Compile and run:

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 ZipCreateEncodingDemo.java
java ZipCreateEncodingDemo
```

**Exact stdout verified on JDK 17 with `jdk.zipfs` and charset `Cp437`:**

```text
create=false missing = NoSuchFileException
ZIP entry created = true
CREATE_NEW duplicate = FileAlreadyExistsException
ZIP archive exists = true
UTF-8 name = đề-cương.txt
UTF-8 content = Xin chào ☕
Cp437 name = café.txt
Cp437 content = Nội dung UTF-8
cleanup = done
```

### 12.2. Why Does `create=false` Not Create the Archive?

`absent.zip` does not exist and the environment map specifies `create=false`. The ZIPFS provider rejects opening and throws `NoSuchFileException` in the test environment. That is the difference between **opening an existing ZIP** and **creating a new archive when missing**.

No statement creates `absent.zip`; the variable exists solely to name the error case.

### 12.3. Why Use `CREATE_NEW` When Creating an Entry?

`create=true` ensures the host archive is created if missing. It **does not control** whether `/docs/đề-cương.txt` already exists. `StandardOpenOption.CREATE_NEW` governs the **entry itself**: the second write attempting the same name fails with `FileAlreadyExistsException` without overwriting the initial content.

Reopening the archive and reading `"Xin chào ☕"` confirms the payload remained intact after the duplicate creation was rejected.

### 12.4. Why Close and Then Reopen?

ZIPFS has a write/close lifecycle. By exiting the `try-with-resources` block and opening the ZIP again with `create=false`, the program proves the archive on the host is an actual reopenable ZIP file containing the entry with its Unicode name and accurately written contents.

Reading only inside the still-open filesystem does not prove the archive was finalized and readable after close.

### 12.5. Why Does the Example Also Use `Cp437`?

`Cp437` in the example is a **test fixture for legacy entry-name compatibility**, not guidance to pick that charset for ZIPs exported by new software. The name `café.txt` contains `é`, which fits that charset. The program reads it back using the exact charset used when creating the fixture.

Crucially, the payload `"Nội dung UTF-8"` is still written and read using `StandardCharsets.UTF_8`, proving entry names and content can use **two independent charsets**.

Do not infer from this example that all old ZIP archives use `Cp437`. Real archives may use Unicode or another charset; rely on source/format metadata and verify rather than guessing.

### 12.6. Environmental Limitations of the Test

- The JDK/runtime image must include the ZIP filesystem provider (`jdk.zipfs` on JDK 9+).
- Permissions to create/read/write/delete files in the temporary directory are required.
- Charset `Cp437` must be supported by the runtime.
- No external actor may alter the test filenames on the filesystem.
- If a different provider is used or an I/O error occurs, the test may throw an exception instead of printing all lines; that is a runtime/I/O boundary, not something `create/encoding` can fix by themselves.

The `finally` block deletes only files created by the program inside the temporary directory; it never cleans up arbitrary user directories from random input names.

## 13. Targeted Testing and Success Criteria

A practical test suite should be organized by **behavior** rather than merely checking "the API was called":

| Test Case | Setup | Verification |
| --- | --- | --- |
| Missing archive, `create=false` | Path has no ZIP file | No new archive created; open fails |
| Missing archive, `create=true` | New path, writable parent dir | ZIP created, can be closed/reopened |
| Existing valid ZIP, `create=true` | Pre-create archive | Existing entries are not automatically wiped |
| Non-existent entry + `CREATE_NEW` | Open ZIP, parent entry exists | Entry created successfully |
| Existing entry + `CREATE_NEW` | Pre-create entry | Old content not overwritten; appropriate error thrown |
| Vietnamese entry name | Use `encoding=UTF-8` | Unicode name reads back accurately after close/reopen |
| UTF-8 content | Write/read with `StandardCharsets.UTF_8` | Exact content or byte match |
| Legacy archive with verified charset | Test fixture for matching charset | Entry name decoded accurately, content decoded separately |
| Corrupt archive | File is not a valid ZIP | Controlled failure without deleting original file |
| ZIPFS unavailable | Runtime image lacks provider | Clear condition report, no silent crash |
| Same URI already open | Pre-register ZIP filesystem | Duplicate mount/lifecycle handled cleanly |
| Close after writing | Create entry then close | Archive can be reopened; close errors handled |

### 13.1. Do Not Test Charsets Using Only ASCII Names

The name `hello.txt` uses ASCII bytes, which many charsets decode identically. If a test aims to prove UTF-8 support for names, it needs a name containing **non-ASCII characters**, such as `đề-cương.txt`, followed by close/reopen and exact name comparison.

### 13.2. Compare After Closing to Avoid "Only Works in Memory"

When testing ZIP creation, close the `FileSystem` and reopen the archive to confirm results were persisted and readable by a fresh mount. Checking `Files.size(archive) > 0` helps indicate the file has bytes, yet **is insufficient** to prove the ZIP/entries are valid; actually read back the names and contents.

### 13.3. Avoid Tests Dependent on OS Error Messages

For `NoSuchFileException` or `FileAlreadyExistsException`, prefer verifying **exception type** and file state rather than comparing `getMessage()` to a specific English string. Providers can vary messages across OSes and JDKs.

### 13.4. No Need to Probe Every Charset on One Archive

To support legacy archives, build a fixture with a known charset and expected entry name and test it explicitly. Trying multiple charsets on an undocumented archive and picking whichever "looks right" can corrupt data, collide names, or rewrite broken archives.

## 14. Common Mistakes and Misconceptions

| Misconception | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| `create=true` always creates a brand-new ZIP, erasing the old one | If a valid archive exists, it can be opened | Do not treat as a replace mode; have an explicit output policy |
| `create=true` makes `/docs/file.txt` appear automatically | Only creates the host archive if missing | Create entries via `Files` on `zip.getPath` |
| Entry `CREATE_NEW` means the same as env `create` | Two independent option layers | Separate archive creation from entry creation |
| `encoding=UTF-8` transcodes all text file contents | Controls entry names | Pass content charset explicitly to `readString/writeString` |
| On Windows, ZIP names must use the Windows code page | ZIPFS has its own encoding policy, defaulting to UTF-8 | Use UTF-8 for new archives |
| Using `Charset.defaultCharset()` for Unicode-named ZIPs | JVM/OS default does not dictate ZIP standard in use | Specify encoding intentionally |
| Using `Cp437` for every historical ZIP | Not all old archives use `Cp437` | Rely on origin and reliable metadata |
| Switching to another charset arbitrarily when UTF-8 fails | Can garble names even worse | Diagnose encoding from archive creator |
| A ZIP entry `Path` works after `zip.close()` | `FileSystem` is already closed | Restrict entry path use to open lifetime |
| `Files.exists(archive)` guarantees a valid ZIP | Only checks point-in-time existence | Open the ZIP and handle errors |
| Invalid existing ZIP gets recreated by `create=true` | Does not repair corrupt archives | Report error; do not destroy existing file |
| Duplicate `FileSystems.newFileSystem` URIs carry no risk | Can throw `FileSystemAlreadyExistsException` | Manage mounts and ownership |
| No need to close ZIPFS after writing entries | Archive may remain unfinalized | `try-with-resources`, handle close errors |
| `Path.of("reports.zip").resolve(...)` is an entry path | That is a host path | Use `zip.getPath("/")` and `resolve` |
| Using backslash as entry separator on Windows | ZIPFS uses its own path rules | Use `/` via ZIPFS APIs |
| `Files.copy` transcodes text data automatically | Copies bytes per contract | Handle text charsets separately if needed |
| Correctly decoded entry name is safe to extract | Can still contain malicious/traversal names | Validate host destination, quotas, and ownership |
| Seeing `size > 0` means the ZIP is valid | May still fail to open or read | Reopen and verify entries |
| Deleting old output before opening ZIP solves replacement | Can destroy valid data | Design controlled overwrite/rollback |
| Treating ZIPFS as an unsynchronized thread-shared filesystem | Risks concurrent update/lifecycle bugs | Define owner and manage concurrency |

## 15. Practice Exercises with Answers

### Exercise 1 — Two Types of Creation

An application creates `result.zip` and adds `report.txt` inside. Which option controls creating the archive, and which prevents overwriting `report.txt`?

**Answer:** Environment property `"create"="true"` for the ZIP filesystem; `StandardOpenOption.CREATE_NEW` on `Files.writeString`/`newOutputStream` for the entry. The two options have different scopes.

### Exercise 2 — Default of `create`

If `create` is omitted and the archive file does not exist, does ZIPFS create the file automatically?

**Answer:** No. The default is `false`; the standard provider can throw `NoSuchFileException` when opening a missing archive.

### Exercise 3 — Reopening an Existing ZIP

Suppose a valid ZIP already contains `docs/report.txt`. Does opening it with `create=true` delete that entry?

**Answer:** No, because `create=true` only permits creating the archive if absent; it is not a command to wipe/recreate an existing archive.

### Exercise 4 — Vietnamese Entry Names

To create `/docs/đề-cương.txt` and read accents back cleanly after closing/reopening the ZIP on modern Java, which `encoding` should you pick?

**Answer:** `UTF-8`, which is also the standard ZIPFS default. Use the same policy when creating and reading names, and verify after reopening.

### Exercise 5 — Name Charset vs Content Charset

A ZIP uses `encoding=UTF-8`, yet `/notes.txt` inside contains UTF-16 text bytes. Can you assume `Files.readString(path, UTF_8)` returns the right result?

**Answer:** No. `encoding` governs entry names, while content bytes must be read using the matching charset—UTF-16 if that is the content file's encoding.

### Exercise 6 — Is an ASCII Name Enough to Test Encoding?

A test creates `a.txt` and reads it back fine under `encoding=UTF-8`. Does that prove the ZIP preserves Vietnamese names?

**Answer:** Not yet. ASCII decodes identically across many charsets. Use a fixture name with non-ASCII characters like `đề-cương.txt` to verify round-trip fidelity.

### Exercise 7 — ZIP from a Legacy Application

You have an archive from an older system whose entry names show corrupted accents under default decoding. Should you automatically convert all contents from UTF-8 to `Cp437`?

**Answer:** No. Determine the charset of the **entry names** from the source, pass the appropriate `encoding` property if needed, and handle each file's contents separately. Never rewrite an archive based on charset guesswork.

### Exercise 8 — Invalid ZIP File

`reports.zip` exists but contains random bytes that are not ZIP format. Does calling `newFileSystem(uri, Map.of("create","true"))` force creating a new ZIP overwriting the old file?

**Answer:** No. `create=true` is not a "repair corrupt ZIP" or "wipe and recreate" mode. The provider can report a format error; the app must handle it without destroying original data.

### Exercise 9 — Duplicate Entry Name

In ZIPFS, `Files.writeString(path, text, UTF_8, CREATE_NEW)` is called on an existing entry. What is expected on the standard provider?

**Answer:** `FileAlreadyExistsException`. The call must not silently overwrite the entry under the `CREATE_NEW` policy.

### Exercise 10 — Closed ZIPFS

You store `Path entry = zip.getPath("/notes.txt")` and close `zip`. Can you call `Files.writeString(entry,...)` immediately afterward?

**Answer:** No. The entry `Path` is bound to a closed file system, so the call may throw `ClosedFileSystemException`. To continue, open a new filesystem and obtain a `Path` inside the new scope.

### Exercise 11 — Using a Host `Path` as an Entry?

Does `Path archive = Path.of("a.zip"); Path entry = archive.resolve("inside.txt");` place `inside.txt` inside the ZIP?

**Answer:** No. `archive.resolve` simply produces a host path like `a.zip/inside.txt`. You must open ZIPFS and call `zip.getPath("/inside.txt")`.

### Exercise 12 — When to Use `Map.of`?

Is `FileSystems.newFileSystem(uri, Map.of("create","true"))` a pure Java 7 snippet requiring no edits?

**Answer:** The ZIPFS method and `create` property date to Java 7, whereas `Map.of` only exists since Java 9. For Java 7 source, use `HashMap<String,String>`; on JDK 17, use `Map.of` as in the complete example.

### Exercise 13 — Already-Open File System Error

You already have a `FileSystem` open for a `jar:` URI and call `newFileSystem(uri,env)` again. What must you account for?

**Answer:** `FileSystemAlreadyExistsException` can occur. Manage the open file system's lifecycle, closing when the owner finishes or sharing references per policy.

### Exercise 14 — Verifying an Archive After Creation

Why reopen and read entries after closing instead of checking only `Files.exists(archive)`?

**Answer:** Existence alone does not confirm valid ZIP structure, name encoding, or content bytes. Reopening and comparing Unicode names and contents verifies the real outcome.

### Exercise 15 — Protection During Extraction

Why can an entry name cleanly decoded as UTF-8 still pose a risk if used directly as a host path?

**Answer:** Valid encoding is not a security check. The name can contain traversal, separators, or disallowed segments. When extracting, validate the destination directory, normalize/bound to root, guard against symbolic links, and enforce quotas to prevent overwrites or exhaustion.

### Exercise 16 — ZIPFS Missing in a Custom Runtime

An application running on a custom Java runtime cannot find the `jar` provider. Will changing `encoding` from UTF-8 to another charset fix the error?

**Answer:** No. The issue is a missing or unloaded **provider/module**, not the entry-name charset. Ensure the runtime includes `jdk.zipfs` or switch to an alternative ZIP reading approach.

## 16. Production Application Checklist

- [ ] Distinguish the **ZIP host file** from an **entry `Path`** inside the `FileSystem`.
- [ ] Construct `jar:` URIs from `archive.toUri()` instead of concatenating unescaped raw OS paths.
- [ ] Use env `create=true` only when you genuinely want the provider to create an archive **if missing**.
- [ ] Do not treat `create=true` as a command to truncate/wipe an old archive.
- [ ] Use `CREATE_NEW` on entries to reject duplicate names, rather than relying on check-then-write.
- [ ] Use UTF-8 as the entry-name policy for new ZIPs; understand `jdk.zipfs`'s UTF-8 default.
- [ ] If forced to read legacy ZIPs in another charset, verify the source charset and build matching test fixtures.
- [ ] Distinguish ZIPFS `encoding` from the `Charset` used to read/write text contents.
- [ ] Do not apply text charsets to binary data or blindly transcode unknown-format data.
- [ ] Create directories/entries via `zip.getPath(...)` and `Files` APIs on the ZIP filesystem.
- [ ] Manage `FileSystem` lifecycle via `try-with-resources` and handle close errors.
- [ ] After closing, never reuse entry `Path`s bound to the old filesystem.
- [ ] Handle missing archives, corrupt archives, duplicate entries, missing providers, and duplicate mounts via appropriate exceptions.
- [ ] Do not classify errors using OS/provider `getMessage()` strings.
- [ ] For critical archives, write to temporary files with verification and avoid destroying old data on failure.
- [ ] For untrusted archives, validate paths on extraction, entry/byte quotas, and resource controls.
- [ ] Test Unicode names after **close then reopen**, not just ASCII names.
- [ ] Test text content with explicit charsets and verify exact bytes/strings.
- [ ] Ensure the runtime includes the ZIP filesystem provider; on Java 9+ this is normally `jdk.zipfs`.
- [ ] Note APIs from Java 7 while recognizing the complete example uses `Map.of`/`Files.writeString`/`Path.of` and `strip` from Java 9/11+, compiled with JDK 17.

## 17. Official API References

- [Oracle JDK 17 — jdk.zipfs module](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.zipfs/module-summary.html): ZIP filesystem provider, meanings and defaults of `create` and `encoding`.
- [Oracle Java 8 — ZIP File System Properties](https://docs.oracle.com/javase/8/docs/technotes/guides/io/fsp/zipfilesystemproviderprops.html): ZIPFS property descriptions from earlier JDK generations, still helpful for understanding the two core options.
- [Java SE 17 — FileSystems](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystems.html): factories to create/open file systems.
- [Java SE 17 — StandardOpenOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/StandardOpenOption.html): semantics of `CREATE_NEW` and entry open options.

## 18. Conclusion

In Java NIO.2, the ZIP filesystem turns a ZIP/JAR archive into a `FileSystem` whose entries are manipulated with `Path`. **`create`** is the property governing whether to **create the archive file** when missing; it defaults to **`false`**. **`encoding`** governs how **ZIP entry names** are encoded/decoded, defaulting to **`UTF-8`** on the standard ZIP filesystem provider. Neither property controls **entry** creation or the **content** charset of individual files.

When creating a new ZIP, prefer **UTF-8**, guard against entry collisions with `CREATE_NEW` when needed, use `zip.getPath` for entry names, close the filesystem with `try-with-resources`, and verify by **reopening the archive**. When supporting legacy ZIPs, pick another charset only based on reliable metadata and never equate filenames with payloads. Combining no-overwrite policies, lifecycle management, Unicode testing, exception handling, and untrusted-archive controls makes modern ZIP programs portable and resilient against data loss.
