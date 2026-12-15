# Creating, Overwriting, and Appending with OpenOption (Java 11+)

## 1. Why Must You Explicitly Specify the File Write Mode?

When working with **text files**, the very same write statement can lead to three very different outcomes: creating a file when it does not exist, replacing the entire contents of an old file, or appending new content to the end. Choosing the wrong mode can cause data loss or leave unwanted trailing data behind.

Java NIO addresses this through **file open options**. `OpenOption` is an interface representing an option; `StandardOpenOption` is an enum implementing that interface, providing values such as `CREATE_NEW`, `CREATE`, `WRITE`, `TRUNCATE_EXISTING`, `APPEND`, and several others.

In Java 11+, `Files.writeString` is a concise way to write text strings; it accepts `OpenOption`s and uses UTF-8 by default. This is a current API, continuing to be supported on modern JDKs.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
```

Instead of checking the file manually and guessing how to write, **decide the data policy** before opening: create-once only, allowed to replace, or append-only.

## 2. Five StandardOpenOptions to Distinguish

| Option | Function | Notes |
| --- | --- | --- |
| `WRITE` | Opens the file for writing | Does not create the file, nor does it clear old contents by default |
| `CREATE` | Creates a new file if it does not exist | An existing file is not automatically truncated to `0` bytes |
| `CREATE_NEW` | Creates only a new file; fails if the path already exists | Existence check and creation are performed atomically at open time |
| `TRUNCATE_EXISTING` | If opening an existing file for writing, truncates its size to `0` bytes | Used to **replace the entire** content |
| `APPEND` | Positions writing at the end of the file | Used for **appending**; do not combine with `TRUNCATE_EXISTING` |

**`CREATE` does not mean overwrite**. It only states that when no file **yet exists at the path**, Java may create a new file. Clearing existing content must be specified separately using `TRUNCATE_EXISTING`.

**`CREATE_NEW` differs from `CREATE`**: if the path already exists, `CREATE_NEW` refuses to open for creation. `CREATE_NEW` also rejects paths that are symbolic links even if the link target no longer exists. Under concurrency, the existence check and creation of the new file are atomic per the API contract; that does not guarantee all bytes of the content are written as an atomic transaction.

## 3. Common Write Patterns in Java 11+

The following code snippets assume `file` is already a valid `Path`, its parent directory exists, and the calling method handles `IOException`. See the standalone program in Section 4 if you want to compile and run right away.

### 3.1. Create only the first time; never replace an existing file

```java
Files.writeString(file, "Nội dung mới\n",
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE);
```

If the file does not exist yet, Java creates and writes it. If the path already exists, the operation fails; on common filesystems it typically throws `FileAlreadyExistsException`, a subclass of `IOException`.

Use `CREATE_NEW` when existing content **must be preserved**: do not check `if (!Files.exists(file))` and then open the file in a mode that allows overwriting, because the file could appear between check time and write time. `CREATE_NEW` combines the check and creation into a single open operation.

### 3.2. Create if missing, overwrite completely if it already exists

```java
Files.writeString(file, "Nội dung thay thế\n",
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE);
```

`CREATE` allows creating the file if missing. `TRUNCATE_EXISTING` truncates existing content to length `0` if the file already exists; then `WRITE` writes the new data.

When **no options are passed**, `Files.writeString` defaults to the equivalent of **`CREATE + TRUNCATE_EXISTING + WRITE`**, while encoding the text as UTF-8:

```java
Files.writeString(file, "Nội dung thay thế\n");
```

Therefore, the short syntax `Files.writeString(file, text)` **is not append mode**. If the file already exists, its old contents can be completely replaced.

### 3.3. Create if missing, append if it already exists

```java
Files.writeString(file, "Bản ghi tiếp theo\n",
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND,
        StandardOpenOption.WRITE);
```

Combining `CREATE + APPEND + WRITE` creates the file if absent and appends new content to the end if it already exists. Using `APPEND` alone without `CREATE` is not a "create-if-missing" policy.

**`Files.writeString` does not automatically insert a newline**. If you want each append on its own line, the passed data must contain `\n` or `System.lineSeparator()`. Otherwise, two writes of `"hello"` and `"world"` can produce `"helloworld"`.

### 3.4. Replace only when the file already exists

```java
Files.writeString(file, "Nội dung mới\n",
        StandardCharsets.UTF_8,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING);
```

Without `CREATE`, a missing file causes an I/O error rather than being silently created. Use this pattern when a missing file must be detected.

### 3.5. Pitfall: `WRITE` alone can leave an old tail behind

```java
// File has content "abcdef".
Files.writeString(file, "XY",
        StandardCharsets.UTF_8,
        StandardOpenOption.WRITE);
```

With a file containing `abcdef`, writing from the beginning can yield **`XYcdef`**: the first two bytes are overwritten, and the remaining bytes are not truncated. If the new content is encoded in multi-byte UTF-8, the leftover tail bytes can even corrupt character data.

If the intent is to overwrite the **entire file**, always specify `TRUNCATE_EXISTING` explicitly rather than relying on `WRITE` alone.

## 4. Complete Program Ready to Compile and Run

The following example is designed to be safe while learning: it creates a temporary directory, writes three files **inside that directory**, and deletes them in `finally`. No external libraries beyond the JDK are needed.

Create the file **`TextOpenOptionDemo.java`**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import static java.nio.file.StandardOpenOption.*;

public class TextOpenOptionDemo {
    private static void show(String label, Path path) throws IOException {
        String text = Files.readString(path, StandardCharsets.UTF_8);
        System.out.println(label + ": " + text.replace("\n", "\\n"));
    }

    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("open-options-");
        Path file = dir.resolve("notes.txt");
        Path simple = dir.resolve("simple.txt");
        Path tail = dir.resolve("tail.txt");
        try {
            Files.writeString(file, "first\n", StandardCharsets.UTF_8,
                    CREATE_NEW, WRITE);
            show("create-new", file);

            try {
                Files.writeString(file, "wrong\n", StandardCharsets.UTF_8,
                        CREATE_NEW, WRITE);
            } catch (FileAlreadyExistsException e) {
                System.out.println("create-new again: blocked");
            }

            Files.writeString(file, "reset\n", StandardCharsets.UTF_8,
                    CREATE, TRUNCATE_EXISTING, WRITE);
            show("overwrite", file);

            Files.writeString(file, "more\n", StandardCharsets.UTF_8,
                    CREATE, APPEND, WRITE);
            show("append", file);

            Files.writeString(simple, "original\n");
            Files.writeString(simple, "new\n");
            show("defaults", simple);

            Files.writeString(tail, "abcdef");
            Files.writeString(tail, "XY", StandardCharsets.UTF_8, WRITE);
            show("write-only", tail);

            Files.writeString(tail, "OK", StandardCharsets.UTF_8,
                    WRITE, TRUNCATE_EXISTING);
            show("truncate", tail);
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(simple);
            Files.deleteIfExists(tail);
            Files.deleteIfExists(dir);
        }
    }
}
```

Run from the directory containing the file, using JDK 11 or later. The `--release 11` option ensures the code compiles against Java 11 syntax and APIs:

```bash
javac --release 11 TextOpenOptionDemo.java
java TextOpenOptionDemo
```

Output verified when compiling at Java 11 level:

```text
create-new: first\n
create-new again: blocked
overwrite: reset\n
append: reset\nmore\n
defaults: new\n
write-only: XYcdef
truncate: OK
```

The `show` method replaces real newline characters with the two characters `\` and `n`, making the file contents easy to inspect. The program performs step by step:

1. **Create new:** `CREATE_NEW, WRITE` creates `notes.txt` containing `first\n`.
2. **Create again:** the path already exists, so `CREATE_NEW` fails; `wrong\n` is not written over the existing content.
3. **Overwrite:** `CREATE, TRUNCATE_EXISTING, WRITE` leaves the file with only `reset\n`.
4. **Append:** `CREATE, APPEND, WRITE` adds `more\n`, producing `reset\nmore\n`.
5. **Defaults:** two calls to `writeString` without options leave the file with only `new\n`.
6. **Write from start:** writing `XY` with `WRITE` yields `XYcdef`; adding `TRUNCATE_EXISTING` leaves the file with only `OK`.

The example catches `FileAlreadyExistsException`, the specific exception common on the default filesystem. Depending on the provider, I/O errors may be represented differently; applications still need an `IOException` handling policy.

## 5. Quick Selection Table

| Requirement | Option Combination | File Absent | File Exists |
| --- | --- | --- | --- |
| Create uniquely only, never touch existing file | `CREATE_NEW, WRITE` | Creates, writes | Reports error |
| Create or overwrite **completely** | `CREATE, TRUNCATE_EXISTING, WRITE` | Creates, writes | Truncates to `0`, then writes |
| Create or **append to end** | `CREATE, APPEND, WRITE` | Creates, writes | Appends to end of file |
| Overwrite only if already existing | `WRITE, TRUNCATE_EXISTING` | Reports error | Truncates to `0`, then writes |
| Write from start and keep trailing bytes | `WRITE` | Reports error | May retain old trailing bytes |
| Call `Files.writeString(path, text)` with no options | Defaults to `CREATE, TRUNCATE_EXISTING, WRITE` | Creates, writes | Truncates to `0`, then writes |

The table above describes the semantics when writing via `Files.writeString`. Other file-opening methods may have their own default rules; when switching APIs, check that method's Javadoc.

## 6. UTF-8, Line Endings, and Parent Directories

### Text encoding

`Files.writeString(Path, CharSequence)` uses the **UTF-8** charset by default in Java 11+. You can pass `StandardCharsets.UTF_8` explicitly if project conventions call for making the encoding clear:

```java
Files.writeString(file, "Xin chào, Java!\n",
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND,
        StandardOpenOption.WRITE);
```

When reading back, use a matching charset:

```java
String content = Files.readString(file, StandardCharsets.UTF_8);
```

`writeString` writes the passed characters verbatim, **without adding `\n`**. Use `"\n"` if the file format specifies LF; use `System.lineSeparator()` if you want the line terminator of the runtime environment.

### Parent directories are not auto-created

`CREATE` allows creating a **new file**, not the entire parent directory tree. When `output/reports` does not exist yet, create it explicitly:

```java
// Snippet inside a method handling IOException.
Path file = Path.of("output", "reports", "note.txt");
Files.createDirectories(file.getParent());

Files.writeString(file, "Báo cáo\n",
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE);
```

Relative paths are resolved from the process's working directory. In real applications, obtain the path from configuration, verify write permissions, and only create directories if policy allows.

## 7. Invalid Cases, I/O Errors, and Safety Limits

### Do not combine `APPEND` with `TRUNCATE_EXISTING`

`APPEND` intends to preserve old content and add at the end, whereas `TRUNCATE_EXISTING` requests truncating the content. This is an invalid combination:

```java
// INTENTIONALLY WRONG: do not combine APPEND with TRUNCATE_EXISTING.
Files.writeString(file, "x", StandardCharsets.UTF_8,
        StandardOpenOption.APPEND,
        StandardOpenOption.TRUNCATE_EXISTING);
```

`APPEND` also cannot be combined with `READ` under `Files.newByteChannel` channel-opening rules. Choose either an append or overwrite policy as needed; do not mix contradictory options.

### Appending does not guarantee atomic writes across processes

`APPEND` positions writes at the end of the file. However, seeking to the end and writing data may **not be atomic across multiple processes** on all filesystems. When multiple threads or programs write to the same file concurrently, design synchronization/file locking or a reliable logging mechanism.

### `CREATE_NEW` is atomic at creation time, not across all written content

`CREATE_NEW` protects the **path-existence-check-and-file-creation** step. It does not guarantee the write completes if an I/O error, power loss, or out-of-disk condition occurs midway. Likewise, `TRUNCATE_EXISTING` may truncate the file before writing finishes; after an error, content may be empty or partial.

If a system needs safer replacement of critical files, it can write data to a temporary file on the same filesystem, then use `Files.move` with `StandardCopyOption.ATOMIC_MOVE` **when supported by the provider**. Move failures and separate sync/durability requirements still need handling; `writeString` itself is not a database transaction.

### Common error table

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `FileAlreadyExistsException` | `CREATE_NEW` encounters an existing path | Keep the existing file; switch to replace mode only if business rules allow |
| `NoSuchFileException` | Missing file with `WRITE` only, or missing parent directory | Consider `CREATE` or create parent directories via `createDirectories` |
| Old trailing content remains | `WRITE` used without `TRUNCATE_EXISTING` | For full overwrite, add `TRUNCATE_EXISTING` |
| Two records run together | `writeString` does not insert a newline | Add `\n`/`System.lineSeparator()` |
| `IllegalArgumentException` on options | Invalid combination, such as `APPEND` and `TRUNCATE_EXISTING` | Pick a policy-consistent option combination |
| `AccessDeniedException` or `IOException` | Permissions, path, device, I/O or file system failure | Inspect exception details and operational environment |
| Corrupted characters | Mismatched read/write charsets or file corrupted by partial write | Use UTF-8 consistently and handle write errors |

Never assume opening or writing always succeeds. In production code, handle exceptions per application policy, clearly report recoverable errors, and avoid ignoring write failures.

## 8. Multiple Writes: Files.newBufferedWriter

When you want to write multiple segments or lines in a single file open, `Files.newBufferedWriter` remains the right API. It accepts the same family of `StandardOpenOption`s and closes resources via `try`-with-resources. The example below is a **snippet** placed inside a method handling `IOException`:

```java
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import static java.nio.file.StandardOpenOption.*;

Path log = Path.of("logs", "events.txt");
Files.createDirectories(log.getParent());

try (BufferedWriter out = Files.newBufferedWriter(
        log, StandardCharsets.UTF_8, CREATE, APPEND, WRITE)) {
    out.write("event A");
    out.newLine();
    out.write("event B");
    out.newLine();
}
```

`BufferedWriter.newLine()` uses the platform's line separator. `try`-with-resources closes the writer automatically even if an exception occurs after opening. If the application requires multi-process logging, log rotation, and retention, use an appropriate logging framework; this example is meant to illustrate file-open policies.

## 9. Self-Check Exercises

**Exercise 1.** You want to create a new `invoice.txt` file without replacing an existing file. What should you use?

**Answer:** `CREATE_NEW + WRITE`. Do not check `Files.exists` and then write in replacement mode.

**Exercise 2.** A file contains `abcdef`; writing `XY` with `WRITE` can produce what result? What must you do if you want only `XY` to remain?

**Answer:** `XYcdef`, because old bytes in the tail may remain. Add `TRUNCATE_EXISTING`.

**Exercise 3.** You want to write event lines to the end of `events.txt` and automatically create the file if missing?

**Answer:** `CREATE + APPEND + WRITE`, along with newlines in the data or `BufferedWriter.newLine()`, and create the parent directory if it does not exist yet.

**Exercise 4.** Does `Files.writeString(file, "new")` without options default to append or replace?

**Answer:** **Replace completely**, because it defaults to `CREATE + TRUNCATE_EXISTING + WRITE`.

**Exercise 5.** When using `CREATE_NEW`, what is atomic and what is not guaranteed to be atomic?

**Answer:** The check-and-create step at file open is atomic; writing the entire content is not guaranteed to be an atomic transaction.

## 10. Takeaways

For Java 11+ text files, `Files.writeString` is a simple way to write UTF-8, provided you choose the file open policy explicitly:

- **Create uniquely, never overwrite:** `CREATE_NEW + WRITE`.
- **Create or replace completely:** `CREATE + TRUNCATE_EXISTING + WRITE`.
- **Create or append to end:** `CREATE + APPEND + WRITE`.
- **Replace existing file only:** `WRITE + TRUNCATE_EXISTING`.

`Files.writeString` does not automatically add a newline. Without options, it defaults to **create or overwrite completely**, while `WRITE` alone can keep old trailing bytes. These techniques remain applicable today; add error handling, path policies, concurrency controls, and data safety appropriate to the file's criticality.

### Official Documentation

- [Java SE 25 — StandardOpenOption](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/StandardOpenOption.html)
- [Java SE 25 — Files.writeString, newBufferedWriter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html)
- [Java SE 11 — Files.writeString (Since: 11)](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html)
- [Java SE 25 — OpenOption](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/OpenOption.html)