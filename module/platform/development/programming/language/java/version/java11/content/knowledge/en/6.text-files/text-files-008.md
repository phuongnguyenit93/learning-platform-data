# Java 11 — Handling Encoding Errors, Access Permissions, and Missing Files

**Topic:** Java 11 → Text files. This lesson explains how to diagnose and properly handle three groups of failures when reading/writing text files: **bytes that cannot be decoded with the chosen charset**, **operating system/filesystem permission denials**, and **paths that do not point to an existing file**. The selected knowledge remains applicable to modern Java and systems; examples use APIs built into **Java 11**, with no external library dependencies.

**After this lesson, you can:** choose UTF-8 deliberately, catch `NoSuchFileException` and `AccessDeniedException`, distinguish charset errors from path errors, write code that does not mask real errors, process large files via streaming, preserve data when writing, and write tests that reproduce reliably across operating systems.

## 1. What Steps Does Reading a Text File Actually Involve?

Even though a line of code looks very short:

~~~java
String content = Files.readString(path, StandardCharsets.UTF_8);
~~~

the system has to perform several tasks:

1. **Path resolution (`Path`):** locate the file via working directory, filesystem, symlinks, and file name.
2. **Open permissions:** the OS/file provider confirms the process may read the file, parent directories are traversable, and the file is not blocked by another mechanism.
3. **Byte reading:** data must be read from device, cache, filesystem, or network.
4. **Decoding:** the byte sequence must be valid in the chosen **charset**, such as UTF-8.
5. **Content processing:** validate data structure, length limits, schema, and business rules.

Errors at those steps are not the same. For example, **the file exists but cannot be read**, **the file can be read as bytes but cannot be decoded as UTF-8**, and **the file does not exist** require different remedies. You cannot simply catch every `Exception` and return `""` and still know what happened.

### 1.1. Choosing the right Java 11 API

| Scenario | Java 11 API | Notes |
| --- | --- | --- |
| Read small/medium text file, preserving newlines | `Files.readString(path, StandardCharsets.UTF_8)` | Reads everything into RAM; can fail on I/O or decoding. |
| Read line by line without holding the whole file | `Files.newBufferedReader(path, StandardCharsets.UTF_8)` | `try-with-resources`; `readLine()` omits line terminators. |
| Process lines as a Stream | `Files.lines(path, StandardCharsets.UTF_8)` | Must close stream; errors during traversal can be wrapped in `UncheckedIOException`. |
| Write small/medium text | `Files.writeString(path, text, StandardCharsets.UTF_8)` | Defaults can create new or **overwrite existing** file content. |
| Preserve raw source bytes or handle charset manually | `Files.readAllBytes(path)` and `CharsetDecoder` | Only load all bytes when size is already bounded. |

`Files.readString` and `Files.writeString` have existed since **Java 11**. Their overloads without a charset parameter use **UTF-8**, though specifying `StandardCharsets.UTF_8` explicitly still helps the data contract and code reviews. Do not infer from this that every I/O API in Java 11 or every file on disk defaults to UTF-8.

## 2. Encoding Errors: Bytes and Characters Are Not the Same Thing

**Encoding/charset** is the rule that converts Unicode characters into bytes when writing and converts bytes back into characters when reading. A Java `String` stores character content; a file on disk stores bytes. Both sides must agree on the charset, or there must be a deterministic conversion process.

For example, "Tiếng Việt" saved as UTF-8 uses multiple bytes for accented characters. If the file is truly UTF-8 yet code reads it with another charset, the result can turn into **mojibake** (garbled characters) even **without throwing an exception**. If the bytes are invalid in the chosen charset, strict decoding can fail.

### 2.1. Symptoms to check

- Vietnamese text turns into strange characters or shows replacement symbols `�`: likely read with the wrong charset or the source data is already corrupted.
- `MalformedInputException`: a byte sequence is invalid for the charset being decoded, often seen when treating non-UTF-8 data as UTF-8.
- `UnmappableCharacterException`: data has valid encoded form but cannot be mapped to a corresponding character, depending on charset/encoder.
- File starts with a **BOM** character: a BOM may be part of a format convention; handle it according to the file contract rather than blindly deleting every first character.
- File contains `\r\n`, `\n`, `\r`: this is a **line ending** difference, not necessarily a charset error. Keep them intact when comparing bytes or verifying digital signatures.

### 2.2. Reading UTF-8 and catching decoding errors

~~~java
Path path = Path.of("data", "input.txt");
String text = Files.readString(path, StandardCharsets.UTF_8);
~~~

This is an **illustrative snippet inside a method**, requiring imports for `java.nio.file.Files`, `java.nio.file.Path`, `java.nio.charset.StandardCharsets`, and `IOException` handling. `Path.of` is available on JDK 11.

`Files.readString` throws `IOException` when reading fails or the content contains malformed/unmappable bytes for the charset. You can classify decoding errors via the superclass `CharacterCodingException`, and use specific subclasses when detailed reporting is needed:

~~~java
try {
    String text = Files.readString(path, StandardCharsets.UTF_8);
    process(text);
} catch (MalformedInputException e) {
    reportInvalidEncoding(e);
} catch (UnmappableCharacterException e) {
    reportUnmappableCharacter(e);
}
~~~

This is an **illustrative snippet**; `process`, `reportInvalidEncoding`, and `reportUnmappableCharacter` are application-defined methods, and you still must catch/declare `IOException` for other filesystem errors. Both decoding exceptions are subclasses of `CharacterCodingException`, which extends `IOException`.

**Do not automatically try a list of charsets and pick whichever "looks readable."** Many single-byte charsets can decode nearly any byte sequence while producing wrong text without throwing errors. When data has an input contract, get the charset from **the protocol/source specification, trusted metadata, or a user-chosen import configuration**, or standardize the entire pipeline on UTF-8.

### 2.3. CharsetDecoder and corrupted-data policies

When you need explicit control to "fail on error" or "replace bad bytes", use `CharsetDecoder`:

~~~java
CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
    .onMalformedInput(CodingErrorAction.REPORT)
    .onUnmappableCharacter(CodingErrorAction.REPORT);

CharBuffer chars = decoder.decode(ByteBuffer.wrap(bytes));
String result = chars.toString();
~~~

This is an **illustrative snippet** with `bytes` as an existing `byte[]`; it requires importing `java.nio.ByteBuffer`, `java.nio.CharBuffer`, `java.nio.charset.CharsetDecoder`, `java.nio.charset.CodingErrorAction`, `java.nio.charset.StandardCharsets`, and handling `CharacterCodingException`. `REPORT` ensures decoding errors are caught. `REPLACE` substitutes a replacement character for bad data, which can cause **information loss**; use it only when business rules allow and log the substitution.

By contrast, constructors like `new String(bytes, charset)` have a policy of replacing malformed input instead of throwing. When accurate data import is required, do not assume "decoding into a String succeeded" means the file was valid. For small data, use `Files.readString` to surface errors; for large streams, use `newBufferedReader` or a streaming decoder to bound memory.

### 2.4. Rules for resolving charset errors

1. Determine **where the file came from**, whether its encoding was declared, and whether it was re-encoded along the way.
2. Retain a safe sample of raw bytes for analysis, avoiding logging or uploading sensitive data.
3. Read using the exact source charset, validate the result, and then **rewrite as UTF-8** if your pipeline normalizes formats.
4. If bytes are corrupted, report the error clearly or route the record to an error-handling stream; do not silently merge corrupted data into valid data.
5. Check length, BOM, and line endings per the actual format; test with Vietnamese text, emojis, empty files, and malformed inputs.

**You cannot reliably identify every charset from raw bytes alone** without trustworthy metadata or specifications. "Fixing Vietnamese accents" must rely on the data's true origin to avoid corrupting already valid files.

## 3. Missing Files: NoSuchFileException and Business Semantics

Java NIO.2 defines `java.nio.file.NoSuchFileException`, a subclass of `FileSystemException` and `IOException`. It can occur when attempting to open a non-existent path. For example:

~~~java
Path path = Path.of("config", "settings.txt");
String settings = Files.readString(path, StandardCharsets.UTF_8);
~~~

This statement can throw `NoSuchFileException` if the required file/path does not exist yet, has a misspelled name, or was deleted before opening. When investigating, check:

- **Working directory:** `Path.of("config/settings.txt")` is **relative** to the process's working directory, not automatically relative to the `.java` or JAR directory. IDEs, CLIs, containers, services, and CI can all have different working directories.
- **File name and case sensitivity:** operating systems/filesystems differ in case sensitivity; `Config.txt` is not always equivalent to `config.txt`.
- **Parent path:** does the `config/` directory exist? A parent component that is not a directory can trigger other filesystem errors such as `NotDirectoryException`.
- **Symlinks:** a symbolic link may point to a missing target or outside the expected directory.
- **Timing:** the file may be moved or deleted between when you check and when you open it.

### 3.1. Why not simply check exists before reading?

~~~java
if (Files.exists(path)) {
    String text = Files.readString(path, StandardCharsets.UTF_8);
}
~~~

This is an **error-prone illustrative snippet**: the file can disappear after `Files.exists`, so `readString` can still throw an exception. `Files.exists`/`Files.notExists` can also both return `false` if the status cannot be determined due to access or I/O errors; they are not a guarantee mechanism.

**Practical approach:** perform the actual read inside a `try` block and handle `NoSuchFileException` if it occurs. You can use `exists` for UI display hints, but it does not replace exception handling at access time.

### 3.2. Optional file or required file?

How you respond depends on the contract:

| Situation | Handling |
| --- | --- |
| Optional config file is absent | Use a clearly defined default and log the event at an appropriate level. |
| Required config file is absent | Fail fast with a controlled relative/absolute path message and instructions on providing the file. |
| User data file does not exist | Return a "not found" error or prompt to select another file; do not assume an empty file. |
| Log/output file does not exist yet | May be created on write **if the contract allows**; do not create a missing input file when told to read. |
| File is deleted during processing | Treat as an I/O error on the actual operation; consider retrying when the scenario allows. |

Do not catch `NoSuchFileException` and automatically run `Files.writeString(path, "")` in every situation: that can hide configuration mistakes or corrupt data pipelines.

## 4. Access Permissions: AccessDeniedException and OS Behavior

`java.nio.file.AccessDeniedException` is a checked exception for a rejected filesystem operation, usually due to permission checks or other access controls. It is not an assertion that the cause is **definitely** just a "read-only" bit.

Common factors:

- The process runs under a user/service account lacking read permission on the file, write permission on the directory, or traversal permission on parent directories.
- **ACL** (access control list) rules, container/volume mount permissions, or system security policies restrict access.
- The file/directory or destination path has write restrictions; some platforms have distinct file-locking/sharing mechanisms.
- The path maps to a network resource or a filesystem provider returning a provider-specific denial.
- The application appears to work with the IDE user's permissions, yet runs under a different service identity when deployed.

**`AccessDeniedException` is not guaranteed to be the only exception type thrown on denial.** Java NIO talks to many filesystem providers/OSes; other specific failures may still be `FileSystemException` or `IOException`. The message from `getReason()` is provider-supplied, may be empty, and is not stable across machines.

### 4.1. Do not treat Files.isReadable as an authorization guarantee

~~~java
boolean apparentlyReadable = Files.isReadable(path);
~~~

`Files.isReadable` is a point-in-time check for readability and may not fully reflect actual opening/reading behavior, especially if filesystems or ACLs change. A `false` value is not enough to conclude "the file does not exist"; it could mean unreadable or indeterminate status.

**Attempt to open/read the file and catch errors on the actual operation.** No pre-check API can guarantee access permissions will remain valid afterward.

### 4.2. Fix permissions in the proper administrative place

When access is denied, inspect the path, service account, and actual permissions on both **the file and parent directories**; in containers, inspect the user, volume mounts, and read-only mount flags. Do not automatically elevate process privileges, make entire directories world-writable, or disable security controls just to "make it work."

If a file belongs to another user, the proper action is to **request permission or choose a permitted path**. The application should return clear error codes/guidance and never print tokens or file contents into logs. If the system supports permission reconfiguration, that belongs in an **authorized operational workflow**, not silently executed from an exception handler.

### 4.3. Distinguishing read permissions and write permissions

A process may be able to read a file but not write to it; or create a new file in a directory without being able to modify a specific existing file. Operations have different requirements:

| Operation | Typically Required Conditions |
| --- | --- |
| `Files.readString(file)` | File read permission and parent path traversal permission. |
| `Files.writeString(existingFile, ...)` | File write permission; also depends on filesystem policy. |
| Create a new file | Write/create permission in the parent directory; name unused when using `CREATE_NEW`. |
| Delete/move a file | Permission to modify the directory entry or related OS/provider permissions. |
| Read directory listing | Directory read/list permission, distinct from permission to read individual file contents. |

Do not hardcode assumptions that POSIX chmod works on Windows. To test denied permissions, use an integration test environment with controlled permissions/ACLs for the target platform; do not rely on `setReadable(false)` and expect every OS to always throw `AccessDeniedException` (especially when tests run with elevated privileges).

## 5. Java 11 Exception Hierarchy and Catch Ordering

Error types to remember:

| Exception | Error Type | Typically Appropriate Action |
| --- | --- | --- |
| `NoSuchFileException` | Required file or path component does not exist | Inspect path; distinguish optional vs. required file. |
| `AccessDeniedException` | Operation rejected | Check identity, ACL, parent directories, mounts; report access error. |
| `MalformedInputException` | Invalid bytes for the reading charset | Fix encoding/source contract, reject corrupted data. |
| `UnmappableCharacterException` | Data cannot be mapped under the charset/encoder | Switch charset per spec or handle transcoding error. |
| `FileSystemException` | A filesystem error carrying file/reason context | Inspect provider info and classify further. |
| `IOException` | Remaining I/O errors | Do not ignore; preserve cause when propagating to caller. |
| `InvalidPathException` | Syntactically invalid path string when creating `Path` | Validate input; this is a runtime exception, not a subclass of `IOException`. |

`NoSuchFileException` and `AccessDeniedException` are both `FileSystemException`s. `MalformedInputException` and `UnmappableCharacterException` both extend `CharacterCodingException`, which extends `IOException`. **Place specific catch blocks before general ones**.

~~~java
try {
    String text = Files.readString(path, StandardCharsets.UTF_8);
    consume(text);
} catch (NoSuchFileException e) {
    handleMissingFile(e);
} catch (AccessDeniedException e) {
    handlePermissionFailure(e);
} catch (CharacterCodingException e) {
    handleDecodeFailure(e);
} catch (IOException e) {
    handleOtherIoFailure(e);
}
~~~

This is an **illustrative snippet**: `path` and `consume`/`handle...` belong to the application. It requires imports for `java.io.IOException`, `java.nio.charset.CharacterCodingException`, `java.nio.charset.StandardCharsets`, and classes in `java.nio.file`.

When an error at a low layer cannot be handled locally, you can **rethrow** the exception or wrap it in a domain-appropriate exception preserving the **cause** and non-sensitive context:

~~~java
throw new IOException("Cannot load required settings", e);
~~~

This is an illustrative snippet inside `catch (IOException e)`; do not lose the stack trace by doing `throw new IOException(e.getMessage())` without keeping the cause, or by only calling `printStackTrace()` and continuing as if reading succeeded.

## 6. Standalone Java 11 Program to Verify Three Scenarios

The example below creates temporary files inside a JDK-provided directory, writes a valid UTF-8 file, writes a file with invalid UTF-8 bytes, and attempts to read a non-existent path. The program **needs no internet or external dependencies**, is complete, and has deterministic output. The `AccessDeniedException` branch is included in the classifier, but **denied permissions are not simulated** because doing so is not portable across Windows, Linux, macOS, and other filesystems.

Save the file **`TextFileErrorsDemo.java`**:

~~~java
import java.io.IOException;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.StandardCharsets;
import java.nio.file.AccessDeniedException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

public final class TextFileErrorsDemo {
    private TextFileErrorsDemo() {
    }

    static String readResult(Path path) {
        try {
            String text = Files.readString(path, StandardCharsets.UTF_8);
            return "OK:" + text.replace("\n", " | ");
        } catch (NoSuchFileException e) {
            return "NOT_FOUND";
        } catch (AccessDeniedException e) {
            return "ACCESS_DENIED";
        } catch (CharacterCodingException e) {
            return "BAD_ENCODING";
        } catch (IOException e) {
            return "IO_ERROR";
        }
    }

    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("java11-text-");
        Path valid = dir.resolve("valid.txt");
        Path invalid = dir.resolve("invalid.txt");
        Path missing = dir.resolve("missing.txt");

        try {
            Files.writeString(
                valid, "Xin chào\nJava 11", StandardCharsets.UTF_8);
            Files.write(
                invalid, new byte[] {(byte) 0xC3, (byte) 0x28});

            System.out.println("valid=" + readResult(valid));
            System.out.println("missing=" + readResult(missing));
            System.out.println("invalid=" + readResult(invalid));
        } finally {
            Files.deleteIfExists(valid);
            Files.deleteIfExists(invalid);
            Files.deleteIfExists(dir);
        }
    }
}
~~~

Compile/run with JDK 11 or later:

~~~bash
javac -encoding UTF-8 TextFileErrorsDemo.java
java TextFileErrorsDemo
~~~

**Exact stdout when temporary files can be created/read/written normally:**

~~~text
valid=OK:Xin chào | Java 11
missing=NOT_FOUND
invalid=BAD_ENCODING
~~~

**Why?**

1. `Files.createTempDirectory` creates an isolated directory; the program does not depend on pre-existing files before running.
2. `valid.txt` contains valid UTF-8, including a newline `\n`. `replace("\n", " | ")` is only used for compact example output, not as a charset step.
3. `missing.txt` was never created, so `Files.readString` normally throws `NoSuchFileException`. This branch returns `NOT_FOUND`.
4. The two bytes `0xC3 0x28` **do not form valid UTF-8**: `0xC3` expects a continuation byte, whereas `0x28` is not a continuation byte; the strict decoder throws a coding error, caught as `CharacterCodingException`.
5. `finally` cleans up temporary files. If the environment disallows creating/deleting files, resource management can still throw `IOException` — the program does not disguise that as an encoding error.
6. `AccessDeniedException` is handled as a classification case without a stdout line for it: the OS and execution permissions govern when it occurs.

**In production:** returning status strings is an easy way to illustrate. Do not swallow every `IOException` into `IO_ERROR` without logging or preserving the cause in a real system; instead use a result type with an error category, exception cause, controlled path, or propagate the exception to a handling layer. Allow fallback only when business rules accept a missing file.

## 7. Large Files, Streaming, and Errors Occurring After Opening

`Files.readString` suits small/medium files; all data is held in a single `String`. For logs or large data, use `BufferedReader` to read line by line and close resources properly:

~~~java
try (BufferedReader reader =
         Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        processLine(line);
    }
}
~~~

This is an **illustrative snippet** where `path` is an existing `Path` and `processLine` is an application method; it requires importing `java.io.BufferedReader`, `java.nio.file.Files`, `java.nio.charset.StandardCharsets`, and handling `IOException`. `readLine` strips line terminators from the returned strings; if you need to preserve every byte/line ending, read with an appropriate buffer/byte stream.

With `Files.lines`:

~~~java
try (Stream<String> lines =
         Files.lines(path, StandardCharsets.UTF_8)) {
    long nonBlank = lines.filter(s -> !s.isBlank()).count();
    System.out.println(nonBlank);
}
~~~

This is an illustrative snippet requiring importing `java.util.stream.Stream` and `Files/Path/StandardCharsets`. `isBlank()` was introduced in Java 11. **Crucially:** `Files.lines` may open the file successfully while an I/O or decoding error occurs **during Stream traversal**; in that case, the exception is typically wrapped in `UncheckedIOException`. Therefore, catching `IOException` only around stream creation can miss errors thrown when executing the terminal operation.

~~~java
try (Stream<String> lines =
         Files.lines(path, StandardCharsets.UTF_8)) {
    lines.forEach(line -> processLine(line));
} catch (UncheckedIOException e) {
    IOException cause = e.getCause();
    reportIoFailure(cause);
}
~~~

This is an illustrative snippet requiring importing `java.io.UncheckedIOException` alongside the other imports and still handling/declaring checked `IOException` from `Files.lines` on open. In multi-step pipelines, record **which line/record** failed if possible, without putting sensitive data in logs. Do not lump parser errors and I/O errors into one catch block that misreports the cause.

**Note on streaming encoding:** with `newBufferedReader`, a malformed-byte error may not appear until line N, after N-1 lines have already been processed. If business logic requires **atomicity**, do not commit line-by-line data before the entire file is validated; consider staging/transactions or partial imports with explicit rollback/compensation.

## 8. Writing Files: Permissions, New Files, and Preventing Data Loss

Writing files can also fail due to permissions, missing parent directories, full disk, invalid paths, read-only filesystems, or output encoding errors. With `Files.writeString(path, text, UTF_8)` and **no options**, Java 11 defaults to `CREATE` + `TRUNCATE_EXISTING` + `WRITE`: if the file already exists, old content is erased before writing the new content. This behavior must be evaluated carefully when the file holds important data.

### 8.1. Create only if it does not yet exist

~~~java
Files.writeString(
    target,
    text,
    StandardCharsets.UTF_8,
    StandardOpenOption.CREATE_NEW,
    StandardOpenOption.WRITE);
~~~

This is an **illustrative snippet** with `Path target` and `String text`, requiring importing `java.nio.file.StandardOpenOption`. `CREATE_NEW` combines checking non-existence and creating the file as an atomic operation of the filesystem provider; if the name is already in use, it can throw `FileAlreadyExistsException`, preventing accidental overwrites. Do not check `Files.exists` separately and then write in default mode, because a race can occur between check and write.

### 8.2. Parent directory must exist when writing

~~~java
Path parent = target.getParent();
if (parent != null) {
    Files.createDirectories(parent);
}
Files.writeString(
    target, text, StandardCharsets.UTF_8,
    StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
~~~

This is an illustrative snippet; `createDirectories` can throw `IOException` when permissions are lacking or the path is invalid for the provider. Only auto-create directories if the contract allows and the path lies within an application-permitted write area; do not create directories arbitrarily from unvalidated input.

### 8.3. Write the new version before replacing the old one

For critical configuration files, avoid losing the old version if writing fails partway through. One technique is **write to a temporary file in the same directory → close/flush → replace destination via move**, checking overwrite policies and atomic-move support:

~~~java
Path temp = Files.createTempFile(target.getParent(),
                                ".settings-", ".tmp");
try {
    Files.writeString(temp, text, StandardCharsets.UTF_8);
    Files.move(temp, target,
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING);
} finally {
    Files.deleteIfExists(temp);
}
~~~

This is an **illustrative snippet** for a destination `target` whose parent directory exists and whose `text` has been validated; it requires importing `StandardCopyOption`, `Files/Path`, and handling `IOException`. `ATOMIC_MOVE` may be unsupported by the filesystem/provider and throw `AtomicMoveNotSupportedException`; replacing an existing target with `ATOMIC_MOVE` varies by provider. Design an explicit fallback and manage permissions/ACLs, ownership, and durability (fsync) according to real requirements. Do not assume the snippet above guarantees absolute transaction/durability semantics on every OS.

### 8.4. When is append needed?

~~~java
Files.writeString(
    logPath,
    record + System.lineSeparator(),
    StandardCharsets.UTF_8,
    StandardOpenOption.CREATE,
    StandardOpenOption.APPEND);
~~~

This is an illustrative snippet. `APPEND` does not mean a text record from multiple threads/processes is always written atomically; when concurrent logging is required, use an appropriate logging framework and sink. Do not use append to update JSON configs or data requiring a monolithic schema.

## 9. User-Supplied Paths: Security and Portability

File paths coming from users or configs must be **confined to an allowed directory** and normalized before use. Conceptual example:

~~~java
Path root = Path.of("data").toAbsolutePath().normalize();
Path candidate = root.resolve(userSuppliedName).normalize();
if (!candidate.startsWith(root)) {
    throw new IllegalArgumentException("Path outside allowed directory");
}
~~~

This is an **illustrative snippet**, where `userSuppliedName` is untrusted input. Calling `normalize` and `startsWith` is only a **basic lexical filter** against `..` traversal, **not complete protection against symlinks or race conditions**. For high security requirements, resolve symbolic links, check actual file identity, use authorized directory access, and apply filesystem techniques that prevent time-of-check/time-of-use issues. Never let an API path parameter arbitrarily choose where sensitive files are read or written.

- Avoid assuming Windows and Linux separators are the same: use `Path.of(...)`, `resolve(...)`, and the `Path` API.
- Do not hardcode developer-machine absolute paths; use configuration, packaged resources, or context-appropriate application data directories.
- Do not put file names containing PII, full home paths, tokens, or raw file content into logs/metrics outside approved operational requirements.
- Enforce limits on file size, file name, data type, and processing time; a huge file can exhaust memory in `readString` even with valid encoding.
- Do not treat `Files.probeContentType` as a reliable way to determine charset; MIME type and charset are two different properties.

## 10. Error Contracts at the Application Layer

A useful file-handling layer separates **error classification** from **business decisions**:

~~~text
Read file
  ├─ Success: decode → validate → process
  ├─ NoSuchFileException: optional file? default : report missing input
  ├─ AccessDeniedException: report access restriction, check identity/ACL
  ├─ CharacterCodingException: report invalid encoding, preserve source data
  └─ Other IOException: preserve cause and report appropriate I/O error
~~~

The diagram above is an **illustrative flow**, not Java code. Whether to retry depends on the error:

| Error | Is Immediate Retry Reasonable? |
| --- | --- |
| File missing per contract | Usually no; require providing the right path or use a defined default. |
| File not yet present due to an asynchronous producer | May wait/retry **boundedly with a deadline** if the design expects the file to arrive. |
| Persistent permission denial | Usually no; permissions/identity/config must be fixed. |
| Invalid encoding | No; unchanged bad bytes will still fail when reread. |
| Transient network/device I/O error | May retry with bounds, logging attempts and deadlines. |

For services, classify errors clearly in logs/metrics: `operation=read_text`, `result=not_found/access_denied/bad_encoding/io_error`, expected charset, duration, and a **normalized/safe-to-expose** file label; do not use arbitrary raw file names as metric labels due to high cardinality and potential data leaks. For user-facing errors, return friendly messages and stable error codes; keep detailed stack traces in internal logs with proper access controls.

**Do not jump to unverified conclusions:** `NoSuchFileException` does not automatically mean "user error"; `AccessDeniedException` does not definitely mean "file is locked"; `CharacterCodingException` does not prove which other charset the file uses. Record only what Java actually observed.

## 11. Testing and Reproducing Errors

Tests should create resources under temporary directories, avoiding dependence on developer machine paths. With **JUnit Jupiter** compatible with JDK 11, `@TempDir` provides an automatically managed test directory:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;

class TextFileErrorsDemoTest {
    @TempDir
    Path tempDir;

    @Test
    void missingFileIsReported() {
        Path missing = tempDir.resolve("absent.txt");
        assertEquals("NOT_FOUND",
            TextFileErrorsDemo.readResult(missing));
    }

    @Test
    void invalidUtf8IsReported() throws IOException {
        Path broken = tempDir.resolve("bad.txt");
        Files.write(broken, new byte[] {(byte) 0xC3, (byte) 0x28});
        assertEquals("BAD_ENCODING",
            TextFileErrorsDemo.readResult(broken));
    }

    @Test
    void utf8VietnameseIsPreserved() throws IOException {
        Path good = tempDir.resolve("good.txt");
        Files.writeString(good, "Tiếng Việt", StandardCharsets.UTF_8);
        assertEquals("OK:Tiếng Việt",
            TextFileErrorsDemo.readResult(good));
    }
}
~~~

This is a **complete unit test class when placed in the same package as `TextFileErrorsDemo` with JUnit Jupiter/JUnit Platform dependencies configured**; it will not compile with plain JDK 11 `javac` alone because JUnit is not part of Java SE. All three tests create isolated temporary files/paths and can run on any suitable machine. Configure a Java 11-compatible JUnit Jupiter version in Maven/Gradle and run via the build tool's test task; this document does not claim these tests were executed here.

**Do not test permissions with chmod across every machine and expect identical exceptions:** Windows uses ACLs, POSIX permissions have distinct semantics, and some processes have bypass privileges. Instead of flaky unit tests, use integration tests with controlled user/volume permissions and assert I/O errors per environment. For unit-testing classification logic, inject a file-reading abstraction that throws `AccessDeniedException`, avoiding reliance on real OS permissions.

**Scenario test checklist:**

1. Valid UTF-8: Vietnamese text, emojis, empty files, multi-line files.
2. Invalid UTF-8: malformed byte sequences; verify they are not silently read as "valid" data.
3. Missing file: required files must fail, while only optional files use defaults.
4. Bad name/path: relative paths, differing working directories, a directory instead of a file.
5. Permissions: run only in permission-controlled environments; verify cause and ensure messages leak no sensitive data.
6. File writing: existing file with `CREATE_NEW`, missing parent directory, full disk/read-only filesystem with suitable fixtures.
7. Large files/mid-stream decoding failure: resources are closed, and rollback/partial import adheres to the contract.

## 12. Common Programming Mistakes

| Bad Practice | Consequence | Fix |
| --- | --- | --- |
| `catch (Exception e) { return ""; }` | Cannot tell a valid empty file apart from a read failure. | Catch specific exceptions, preserve cause; default only when the contract permits. |
| `new String(bytes, UTF_8)` and treating all returned text as valid | Invalid bytes may be silently replaced by another character. | Use `Files.readString` or a `REPORT` decoder, and validate content. |
| Reading every file with the machine's default charset | Behavior varies across machines and environments. | Choose charset per specification; prefer UTF-8 for new data. |
| Checking `Files.exists` then assuming `readString` cannot fail | File/permissions can change between check and open. | Handle exceptions on the actual I/O operation. |
| `Files.isReadable(path) == false` → reporting "file does not exist" | Misclassifies an access failure. | Inspect the error on open/read; do not draw all conclusions from one check. |
| Overwriting via default `Files.writeString` | Can lose old content before writing finishes. | Choose explicit options; create with `CREATE_NEW` or write temp then move when suitable. |
| Using `Files.readString` on huge files | Memory pressure or even OOM. | Stream by line or chunk and bound data size. |
| Closing files late or forgetting to close streams | Descriptor/lock leaks, errors on rename/delete. | `try-with-resources` for readers, writers, and streams. |
| Decoding fails yet partially imported data stays committed | Inconsistent state. | Use transactions/staging or a defined partial-import strategy. |
| Broadening permissions indiscriminately to fix AccessDenied | Security risk; masks configuration bugs. | Fix identity/ACL using least privilege through authorized workflows. |
| Auto-retrying encoding or permission errors | Wastes time and adds needless load. | Retry only genuinely transient errors, with limits and deadlines. |
| Ignoring symlinks/`..` in user-supplied file names | Can read/write outside permitted directories. | Protect paths and enforce filesystem controls per the trust model. |

## 13. Practical Diagnostic Procedure

When a user reports "Cannot read file":

1. **Identify the operation:** read, write, append, move, or delete? Which file per configuration? Is the path relative?
2. **Capture the specific exception:** `NoSuchFileException`, `AccessDeniedException`, `CharacterCodingException`, or another `IOException`? Record the cause without exposing sensitive content.
3. **Inspect path and permissions in the actual environment:** which user runs the process, what is the working directory, and what are file/directory/mount permissions? Do not infer from the user logged into the IDE.
4. **If the file opens but content is garbled:** determine charset from the source; inspect bytes/BOM/line endings against the schema; use a strict decoder.
5. **Check size and streaming flow:** is the file too large, or did an error happen mid-stream? Are cleanup and partial-processing policies in place?
6. **Fix the right layer:** update path config, system permissions, encoding spec, or validation logic; do not paper over all errors with an empty default.
7. **Write a reproduction test:** missing file, malformed bytes, UTF-8 Vietnamese, and permission tests in a controlled environment.
8. **Re-verify:** after fixing, confirm outputs, error counts by category, and that existing file contents are not lost.

## 14. Self-Study Exercises

**Exercise 1 — Encoding:** run `TextFileErrorsDemo` and explain why `0xC3 0x28` is not valid UTF-8. Try dropping one byte and observe the error. If you switch the decoder to `REPLACE`, explain why integrity is lost and when that policy is unacceptable.

**Exercise 2 — Paths:** explain why `Path.of("data/input.txt")` works in an IDE yet fails when running `java -jar` from another directory. Propose a way to pass the data directory via configuration without hardcoding a personal path.

**Exercise 3 — Permissions:** suppose an application runs in a container with a read-only volume. Identify which operations can succeed, which can be denied, and what information to inspect in logs/config; do not assume exceptions are identical across all OSes.

**Exercise 4 — Safe writing:** create `result.txt` using `CREATE_NEW`. A second write must fail if the file already exists; explain why `Files.exists` + default `writeString` does not protect against races and data loss.

**Exercise 5 — Streaming:** refactor reading a large text file from `Files.readString` to `BufferedReader`, add line-count/size limits, and distinguish an error on open from an error at line N. Choose rollback or partial-import behavior suited to business logic.

**Exercise 6 — Comprehensive scenario:** an API accepts a UTF-8 file at a user-provided path. Sketch three layers of defense covering **allowed path → file open permissions → valid charset/schema**, classify errors into meaningful return codes, and list details that must never appear in logs.

## 15. Official References and Takeaways

- [Java SE 11 — Files](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html): `readString`, `writeString`, `newBufferedReader`, `lines`, `exists`, `isReadable`, read/write options.
- [Java SE 11 — NoSuchFileException](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/NoSuchFileException.html): file does not exist.
- [Java SE 11 — AccessDeniedException](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/AccessDeniedException.html): filesystem operation denied.
- [Java SE 11 — CharsetDecoder](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/CharsetDecoder.html): controlling behavior on malformed/unmappable input.

**Remember:** When a text file fails, separate **path**, **permissions**, **I/O**, and **decoding**. With Java 11, use `Path` and `Files` with an explicit charset; catch exceptions on the actual operation, preserve the root cause, test reproducible errors, and fall back only when the business contract permits. This approach remains sound for modern Java applications.