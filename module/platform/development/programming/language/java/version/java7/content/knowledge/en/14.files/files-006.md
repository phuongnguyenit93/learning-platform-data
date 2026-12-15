# Java 7 — Files: Options for Creating New, Appending, Truncating, and Syncing Writes

## 1. Why Do File Open Options Matter?

With `java.nio.file.Files`, the exact same filename can lead to **very different behaviors** depending on the write options:

- Create only when the file **does not exist**, strictly never overwrite: `CREATE_NEW`.
- Create the file if missing, yet still open an existing file: `CREATE`.
- Append to **the end of the file**: `APPEND`.
- Clear old content immediately upon opening for writing: `TRUNCATE_EXISTING`.
- Allow writing bytes: `WRITE`.
- Request writing updates down to the storage device under a sync contract: `SYNC` or `DSYNC`.

These choices are represented by the enum **`java.nio.file.StandardOpenOption`**, which implements the `OpenOption` interface. They have existed since Java 7 and **remain current APIs** on JDK 17+. Knowing each option prevents three serious bug categories: **overwriting or truncating away data**, **appending in the wrong place**, and **equating "called write" with data being durable on storage**.

This lesson focuses on **using options when creating/opening/writing files** via `Files` and `FileChannel`. Outdated file APIs are avoided where NIO.2 expresses the intent more clearly. Examples run on **Java 17+**; methods like `Files.writeString` were added in Java 11, while `StandardOpenOption` has existed since Java 7.

## 2. `StandardOpenOption` Values and Their Exact Meanings

| Option | Effect When Opening File | What to Watch Out For |
| --- | --- | --- |
| `READ` | Open for reading | Does not permit writing by default |
| `WRITE` | Open for writing | **Does not automatically truncate** old file content |
| `CREATE` | Create if absent; if present, open existing | **Not** synonymous with "fail if exists" |
| `CREATE_NEW` | Create a new file only; fail if name already exists | Existence check + creation is performed **atomically** per contract |
| `APPEND` | Each write targets the end of the file | Does not promise multiple writes form an atomic transaction |
| `TRUNCATE_EXISTING` | If file exists and is opened with `WRITE`, truncate length to **0 bytes** | Old data can be lost before new content finishes writing |
| `SYNC` | Request synchronous updates of **content and metadata** to storage device | High I/O cost; does not replace transactions or atomic rename |
| `DSYNC` | Request synchronous updates of **content** to storage device | Does not offer the same metadata guarantee as `SYNC` |
| `DELETE_ON_CLOSE` | Attempt to delete file when closing channel/stream | Best effort with security/portability limitations |
| `SPARSE` | Hint to create a sparse file where applicable | Provider may ignore; not central to text writing |

`StandardOpenOption` has existed since Java 7 and remains valid on Java 17+. Options are passed via varargs to various `Files` methods, for example:

```java
Files.writeString(path, text, StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.APPEND);
```

This is a **snippet placed inside a method** with `Path path`, `String text`, imports for `java.nio.file.Files`, `java.nio.charset.StandardCharsets`, `java.nio.file.StandardOpenOption`, and `IOException` handling. Options are combined per the contract of **the method being called**; not every combination of options is valid for every API or provider.

**Principle:** An option states a **request when opening a file**, not an assertion that the file definitely exists, the process has write access, the operation will succeed, or every file system supports the feature.

## 3. Which APIs Accept These Options?

### 3.1. `Files.writeString`: Writing Text with a Charset

```java
Files.writeString(path, "Xin chào", StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE);
```

This is a snippet inside a method. `writeString(Path, CharSequence, Charset, OpenOption...)` was added in Java 11 and works on Java 17+. It encodes text using the chosen charset, writes to the file, and closes related resources upon completion or failure.

**Does not append a newline automatically:** if data needs a newline, include `"\n"` or the desired line-ending structure in the string. A single `writeString` call is not equivalent to a guaranteed atomic "log record".

### 3.2. `Files.write`: Writing `byte[]` and Lines of Text

```java
byte[] bytes = "HELLO".getBytes(StandardCharsets.UTF_8);
Files.write(path, bytes,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE);
```

Snippet inside a method. `Files.write(Path, byte[], OpenOption...)` is from Java 7. It fits when you already have a byte payload rather than a `String`. When writing text, specify the charset explicitly when converting `String` → `bytes`.

The overload `Files.write(path, Iterable<? extends CharSequence> lines, charset, options...)` writes multiple lines and appends the **platform line separator** per its API contract. That differs from `Files.writeString`, which preserves characters in the `CharSequence` verbatim without adding a newline.

### 3.3. `Files.newBufferedWriter`: Creating a Writer for Large Files

```java
try (var writer = Files.newBufferedWriter(path,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND,
        StandardOpenOption.WRITE)) {
    writer.write("event=ready");
    writer.newLine();
}
```

This is a Java 17+ snippet with `Path path` and `IOException` handling. `newBufferedWriter` is from Java 7; `var` is from Java 10. For multi-line files or streaming writes, a writer avoids pre-building a huge `String`. **Try-with-resources** closes the writer even on exceptions; write errors can surface at `write`, `flush`, or `close`.

### 3.4. `Files.newOutputStream` and `newByteChannel`

```java
try (var out = Files.newOutputStream(path,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.APPEND)) {
    out.write(new byte[] {65, 66, 67});
}
```

Snippet inside a method; appends the ASCII bytes for `"ABC"` to the end of the file. `newOutputStream` opens a byte stream; `newByteChannel` opens a seekable byte channel supporting reads/writes and positional access. Both accept `OpenOption`, though they have **their own combination rules and defaults**.

### 3.5. `FileChannel.open` and `FileChannel.force`

```java
try (FileChannel channel = FileChannel.open(path,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.SYNC)) {
    ByteBuffer buffer = StandardCharsets.UTF_8.encode("record");
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
    channel.force(true);
}
```

This is a snippet inside a method with imports for `java.nio.channels.FileChannel` and `java.nio.ByteBuffer`, requiring `IOException` handling. `SYNC` requests syncing updates on write; `force(true)` is an **explicit command requesting data + metadata flush**. In the snippet above, `force(true)` illustrates the API and may be **redundant** when the channel was already opened with `SYNC`; it need not be called on every loop iteration in real applications.

**Distinction:** `StandardOpenOption.SYNC/DSYNC` is a **policy of the channel at open time**, whereas `FileChannel.force(boolean)` is an **active operation** requesting synchronization of updates. A buffered writer may still hold data in JVM memory: you must flush the buffer or close the writer so bytes actually reach the channel before expecting channel sync mechanisms to take effect.

## 4. Defaults of Write APIs: A Frequent Source of Data Loss

Overloads without options have specific behavior. On Java 17:

| Method Without OpenOption | Default Behavior When Opening to Write |
| --- | --- |
| `Files.write(path, byte[])` | `CREATE + TRUNCATE_EXISTING + WRITE` |
| `Files.writeString(path, text, charset)` | `CREATE + TRUNCATE_EXISTING + WRITE` |
| `Files.writeString(path, text)` | UTF-8 and `CREATE + TRUNCATE_EXISTING + WRITE` |
| `Files.newBufferedWriter(path, charset)` | `CREATE + TRUNCATE_EXISTING + WRITE` |
| `Files.newBufferedWriter(path)` | UTF-8 and `CREATE + TRUNCATE_EXISTING + WRITE` |
| `Files.newOutputStream(path)` | `CREATE + TRUNCATE_EXISTING + WRITE` |
| `Files.newByteChannel(path)` with no options | Defaults to `READ`, **not** writing |
| `FileChannel.open(path)` with no options | Defaults to `READ`, **not** writing |

Notable pitfall: **`Files.writeString(path, "abc")` can wipe out the entire previous file content** because it truncates before writing by default. Never treat "passing no options" as a safe way to preserve existing content.

If **you do pass options**, do not assume the API adds the rest of the default set above. For instance, calling `Files.writeString(path, text, UTF_8, WRITE)` requests opening for writing **without requesting `CREATE` or `TRUNCATE_EXISTING`**; for an existing file, writing starts at offset 0 while trailing old bytes may remain.

**Readable design:** always write out all critical options explicitly in data-sensitive code, even if a provider might infer one option from another.

## 5. `CREATE_NEW`: Create for the First Time and Strictly Never Replace an Existing File

### 5.1. Contract

`StandardOpenOption.CREATE_NEW` requests:

1. Create the file if at open time **no entry** with that name exists.
2. If it already exists, **do not open to overwrite**: fail the operation, typically with `FileAlreadyExistsException`.
3. **Checking existence and creating the file** is **atomic** with respect to other file system operations per contract, avoiding the *check-then-act race* during creation.

Example:

```java
Files.writeString(file, "first version",
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE);
```

This is a snippet inside a method with `Path file` and `IOException` handling. It succeeds when the file does not exist yet. If the file exists, do not treat catching the exception and retrying with `TRUNCATE_EXISTING` as a "safe fallback": that **destroys the very no-overwrite guarantee**.

### 5.2. Why Shouldn't You Use `Files.exists` Before `CREATE`?

Example **carrying a race risk**:

```java
if (Files.notExists(file)) {
    Files.writeString(file, data, StandardCharsets.UTF_8);
}
```

This is an unsafe illustrative snippet: between `notExists` and `writeString`, another process can create the file. Because `writeString` without options **truncates by default**, the second call can overwrite the new file created by the other process.

The fix is to **embed the "must not exist" condition directly into the open call**:

```java
try {
    Files.writeString(file, data, StandardCharsets.UTF_8,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE);
} catch (FileAlreadyExistsException ex) {
    // Business handling: file already exists, do not overwrite.
}
```

Requires importing `FileAlreadyExistsException` and handling other `IOException` cases. In practice, if the file already exists as a **symbolic link**, `CREATE_NEW` will likewise not silently overwrite through that link. Still, `CREATE_NEW` **does not automatically make subsequent I/O steps atomic or eliminate all symlink/race risks in parent directories**.

### 5.3. `CREATE_NEW` vs. `Files.createFile`

`Files.createFile(path)` also creates a new file with an atomic check-and-create, failing if it exists; however, it **only creates an empty file**. If you want to create a file and write content, splitting `createFile` and `writeString` into two calls can leave a window for another writer to interfere. When you want to **create and write in a single open**, `Files.writeString(..., CREATE_NEW, WRITE)` or `FileChannel.open(..., CREATE_NEW, WRITE)` expresses that intent more accurately.

Do not confuse `CREATE_NEW` with code-generated "unique" filenames. If names are predictable or directories are shared, you still need directory permissions, parent-component symlink checks, and write-contention coordination.

## 6. `CREATE`: Open If Present, Create If Absent

`CREATE` **does not require the file to be new**. If the file does not exist, it creates it; if it exists, it opens the existing file according to the remaining options.

Example for appending logs:

```java
Files.writeString(log, "event=login\n",
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.APPEND);
```

This is a snippet inside a method. If `log` does not exist yet, it is created; if it already exists, it **appends** without truncating. Because `APPEND` is present, data is written to the end of the file (subject to concurrency limits described in Section 8).

Conversely:

```java
Files.writeString(log, "event=login\n",
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING);
```

Still creates when missing, yet **clears old content when already present** before writing the new text. Both examples use `CREATE`, differing in `APPEND` vs. `TRUNCATE_EXISTING`. Therefore, the claim "use `CREATE` to avoid losing data" is **false**.

**`CREATE + CREATE_NEW`:** per specification, when both are present `CREATE` is ignored and `CREATE_NEW` takes precedence. However, do not specify both unnecessarily, as it makes intent harder to read.

## 7. `TRUNCATE_EXISTING`: Truncating a File to 0 Bytes When Opening for Write

`TRUNCATE_EXISTING` requests that when an existing file is opened with `WRITE`, **the file's length is set to 0 bytes**, and subsequent writes begin from an empty file.

Suppose the file currently contains `"abcdef"`:

```java
Files.writeString(file, "xy", StandardCharsets.UTF_8,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING);
// New content: "xy"
```

This is a snippet inside a method; `file` **must already exist** because `CREATE` is absent. If the file does not exist, you may get `NoSuchFileException` instead of creating a new file.

If `TRUNCATE_EXISTING` is omitted:

```java
Files.writeString(file, "xy", StandardCharsets.UTF_8,
        StandardOpenOption.WRITE);
// When previously containing "abcdef", the result can be "xycdef".
```

For a regular file with initial write position 0, only the first two bytes are replaced; trailing old bytes **are not automatically truncated**. This is a very dangerous bug when an application intends to "overwrite the entire config" yet uses plain `WRITE`.

### 7.1. `TRUNCATE_EXISTING` Does Not Provide Rollback

If opening already truncated the file, and encoding/writing subsequently throws `IOException`, **the old content may already be lost**, leaving the file empty or partially written. Javadoc does not promise whole-file transactional writes. To avoid exposing a half-written config file, design writing to a temp file and replacing the target via an appropriate mechanism rather than truncating critical data directly in place.

### 7.2. `TRUNCATE_EXISTING` Is Ignored If Opened Read-Only

Per `StandardOpenOption`, `TRUNCATE_EXISTING` **has no effect** if the file is opened only for reading. However, that does **not** mean every read API permits passing `TRUNCATE_EXISTING`: you must still respect valid option combinations supported by each method.

## 8. `APPEND`: Writing at the End Rather Than Merging in Memory

### 8.1. Use Cases

`APPEND` fits sequential logs, incremental reports, or text files where business rules require **keeping all prior content**.

```java
try (var writer = Files.newBufferedWriter(log,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.APPEND)) {
    writer.write("event=created");
    writer.newLine();
}
```

Snippet inside a method, `log` is `Path`, handling `IOException`. The writer is opened for writing and directs writes to the end of the file. Calling `writer.newLine()` adds the **platform line separator**. If the format requires a consistent `\n` newline across Windows/Linux, write `"\n"` explicitly per schema.

### 8.2. Does `APPEND` Create a File Automatically?

Do not equate `APPEND` with `CREATE`. With the `Files.writeString` API in this lesson, **explicitly combine `CREATE + WRITE + APPEND`** when you want to create the file if absent. Opening strictly to append when the file is missing without requesting creation can produce `NoSuchFileException`.

### 8.3. `APPEND` Is Not an Atomic Transaction for Whole Records

Per Javadoc, whether advancing the write position to EOF and writing bytes is performed as a single atomic operation **depends on the file system**. If two processes or multiple threads write concurrently, unexpected ordering or interleaved content can occur, especially when a log line is split across multiple write calls.

Do not assume:

- A single `Files.writeString` call is a transaction on every provider/OS.
- A `writer.write(...)` call followed by `writer.newLine()` always forms an unbroken record with multiple writers.
- `APPEND` fully replaces locks, queues, or dedicated logging systems.
- `APPEND + SYNC` makes concurrent appends logically atomic.

For application logging, typically use a logging framework with clear thread-safety, rotation, and flush policies rather than letting multiple processes append uncoordinatedly to a shared file.

### 8.4. Do Not Combine `APPEND` with `TRUNCATE_EXISTING` or `READ`

For channel-opening APIs under the Java NIO contract, `APPEND` **cannot be used with `READ` or `TRUNCATE_EXISTING`**. Their intents contradict: "every write at the end" vs. "truncate to 0" or opening for reading. Do not rely on a provider "ignoring one option" to make contradictory combinations work.

If you want to replace the file, choose `TRUNCATE_EXISTING + WRITE`; if you want to preserve old content and add to it, choose `APPEND + WRITE`.

## 9. `SYNC`, `DSYNC`, and Durable Writes: Accurate Definitions Without Overpromising

These two open options are often misunderstood as meaning "100% safe against power loss":

- `SYNC`: requests that **every update to file content or metadata** be written synchronously to the underlying storage device per contract.
- `DSYNC`: requests that **every update to file content** be written synchronously, narrower in scope than metadata.
- `FileChannel.force(true)`: requests flushing **content and metadata** updates to the device.
- `FileChannel.force(false)`: requests content only, not requiring all metadata.

Sync requests **do not** mean:

1. Writing a large file **atomically** (all-or-nothing). The file can still change across multiple writes.
2. Being able to **roll back** if an error occurs after an initial truncate.
3. Guaranteeing concurrent writes are **ordered** and non-interleaved.
4. Guaranteeing a **rename** is durable after crash just because file data was synced; **parent directory entry** metadata is a separate OS/file-system concern.
5. Absolute protection against hardware faults, device write caches, remote filesystems, network issues, or OS bugs.
6. Replacing database transactions, journaling, backups, and business integrity checks.

### 9.1. Using `SYNC` and `DSYNC`

```java
try (FileChannel channel = FileChannel.open(path,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE,
        StandardOpenOption.SYNC)) {
    ByteBuffer bytes = StandardCharsets.UTF_8.encode("important");
    while (bytes.hasRemaining()) {
        channel.write(bytes);
    }
}
```

This is a Java 17+ snippet inside a method, with imports for `FileChannel`, `ByteBuffer`, and `IOException` handling. `SYNC` is passed when opening the channel. `DSYNC` can replace `SYNC` if requirements target only content updates per contract. Some providers/file systems may not support the option; in that case handle the error or adjust the design—**never silently drop `SYNC`** in a system with durability requirements.

### 9.2. `FileChannel.force` for Milestone Syncing

If writing in multiple batches without needing to sync on **every** write call, one approach is:

```java
try (FileChannel channel = FileChannel.open(path,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING)) {
    ByteBuffer data = StandardCharsets.UTF_8.encode("payload");
    while (data.hasRemaining()) {
        channel.write(data);
    }
    channel.force(true);
}
```

This is an illustrative snippet. `force(true)` is called after all bytes have been written through the channel. This can reduce the number of sync operations compared to opening the channel with `SYNC` across many writes, though you must evaluate maximum acceptable data loss on crash **between `force` calls**.

Per `FileChannel.force` Javadoc, strong guarantees apply when the file resides on a **local storage device**; for files not on local storage, the API gives no equivalent guarantee. Sync scope covers modifications made through **the `FileChannel`'s own methods**. If data remains in a `BufferedWriter` or mapped buffer, it must be flushed/forced using the matching mechanism (`MappedByteBuffer.force()` serves modifications made via mapped buffers).

### 9.3. Sync Cost

`SYNC/DSYNC` can reduce throughput due to waiting for storage I/O. For high-rate logs or large batches, benchmark real requirements: per-record sync vs. batch sync, acceptable data loss window, maximum latency, and recovery capability. Do not turn `SYNC` on by default for every file to "be safer" without understanding cost and goals.

## 10. Complete Java 17+ Program: Four Open Modes and a `SYNC` File

Create file **`FilesOpenOptionsDemo.java`**. The program creates files solely inside a **random temporary directory**, prints reproducible output, and deletes its own files/directory afterward. It writes nothing to project files.

```java
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class FilesOpenOptionsDemo {
    public static void main(String[] args) throws Exception {
        Path directory = Files.createTempDirectory("files-open-options-");
        Path text = directory.resolve("events.txt");
        Path durable = directory.resolve("durable.dat");

        try {
            Files.writeString(text, "first\n", StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
            System.out.println("created = " + Files.exists(text));

            try {
                Files.writeString(text, "ignored", StandardCharsets.UTF_8,
                        StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
            } catch (FileAlreadyExistsException ex) {
                System.out.println("create again = FileAlreadyExistsException");
            }

            Files.writeString(text, "second\n", StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE, StandardOpenOption.WRITE,
                    StandardOpenOption.APPEND);
            System.out.println("appended = " +
                    Files.readString(text, StandardCharsets.UTF_8)
                            .replace("\n", "|"));

            Files.writeString(text, "short", StandardCharsets.UTF_8,
                    StandardOpenOption.WRITE, StandardOpenOption.TRUNCATE_EXISTING);
            System.out.println("truncated = " +
                    Files.readString(text, StandardCharsets.UTF_8));

            Files.writeString(text, "+", StandardCharsets.UTF_8,
                    StandardOpenOption.WRITE);
            System.out.println("overwrite without truncate = " +
                    Files.readString(text, StandardCharsets.UTF_8));

            try (FileChannel channel = FileChannel.open(durable,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.SYNC)) {
                ByteBuffer data = StandardCharsets.UTF_8.encode("SYNC");
                while (data.hasRemaining()) {
                    channel.write(data);
                }
                channel.force(true);
            }
            System.out.println("synced bytes = " + Files.size(durable));
            System.out.println("synced content = " +
                    Files.readString(durable, StandardCharsets.UTF_8));
        } finally {
            Files.deleteIfExists(durable);
            Files.deleteIfExists(text);
            Files.deleteIfExists(directory);
        }
    }
}
```

Compile and run:

```bash
javac --release 17 FilesOpenOptionsDemo.java
java FilesOpenOptionsDemo
```

**Exact stdout on a default filesystem supporting `SYNC`, as tested on JDK 24:**

```text
created = true
create again = FileAlreadyExistsException
appended = first|second|
truncated = short
overwrite without truncate = +hort
synced bytes = 4
synced content = SYNC
```

Meaning of each line:

1. `created = true`: opening with `CREATE_NEW + WRITE` creates the new file `events.txt`.
2. `create again = FileAlreadyExistsException`: attempting to create the same name again rejects overwriting; `"ignored"` is not written.
3. `appended = first|second|`: `"second\n"` is appended after `"first\n"`, without replacing the first record. The `|` symbol merely replaces newlines for stable stdout display.
4. `truncated = short`: opening `WRITE + TRUNCATE_EXISTING` truncates the file first, then writes `"short"`.
5. `overwrite without truncate = +hort`: writes one byte `"+"` at the beginning **without truncating**; the four old bytes `"hort"` remain.
6. `synced bytes = 4`: the separate file `durable.dat` is opened with `SYNC` and receives the UTF-8 bytes of `"SYNC"`.
7. `synced content = SYNC`: reading the closed synced file matches the expected content. This result **confirms the demo's behavior**, not an empirical crash-survival test across all failure modes.

Notes:

- `CREATE_NEW` can fail with an already-exists exception; the program catches that exact error so the demo continues. In applications, handle other `IOException` causes per policy.
- `FileChannel.write(ByteBuffer)` may write only **part** of the bytes in the buffer; therefore, the code loops `while (data.hasRemaining())` rather than assuming one `write` writes all bytes.
- `try-with-resources` closes the channel. `finally` deletes demo-created files; if temp directory write permissions are lacking or the provider lacks `SYNC`, the program may throw an error instead of printing all lines.
- `channel.force(true)` in the `SYNC`-opened scenario demonstrates both APIs; in practice an explicit call may be unnecessary if policy already requests syncing every update.

## 11. Recipes for Choosing Options by Requirement

### 11.1. Write a File Only Once, Never Overwrite

```java
Files.writeString(target, content, StandardCharsets.UTF_8,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE);
```

Use for new exports, fixed-name snapshots that must never be overwritten, or new checkpoints. If the file exists, **fail intentionally** and let the business layer decide whether to rename or stop; do not unconditionally switch to `TRUNCATE`.

### 11.2. Create If Missing, Append to End

```java
Files.writeString(target, "new event\n", StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.APPEND);
```

Use when maintaining text/log history. Do not omit newlines per schema. Never assume multi-writer append is atomic.

### 11.3. Replace the Entire Content of an Existing File

```java
Files.writeString(target, content, StandardCharsets.UTF_8,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING);
```

Suitable only if the file **must already exist** and business logic **accepts old content being cleared on open**. To create when missing, add `CREATE`. For critical configuration files, this approach can leave an empty/partial file if writing fails; consider writing to a temp file and replacing in a controlled manner.

### 11.4. Write a Few Leading Bytes While Keeping Trailing Content

```java
Files.write(target, new byte[] {65}, StandardOpenOption.WRITE);
```

When the old file holds bytes `"ABCDE"`, this produces `"A" + "BCDE"` (still `"ABCDE"`). Replacing byte 0 with `'X'` produces `"XBCDE"`. This is a **partial overwrite starting at offset 0**, not append or truncate. Use only when there is a real binary byte/offset schema; never use to "replace the whole file's content".

### 11.5. Request Syncing Every Update

```java
try (FileChannel channel = FileChannel.open(target,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.SYNC)) {
    // Write ByteBuffer via channel, handle write/close/errors.
}
```

Illustrative snippet for channel configuration; lacks payload so it is not a complete program. If syncing only at milestones is needed, call `FileChannel.force(...)` after completed write batches. Choose based on real crash-recovery requirements, not blindly from option names.

## 12. Safer Replacement Writes: Temp File, Sync, and Move

A design generally preferable to **truncating critical files directly in place**:

1. Create a temp file **in the same target directory/file store** with no name collision; `Files.createTempFile(parent, prefix, suffix)` creates a fresh file.
2. Write complete content to the temp file. Check encoding, write, flush/close, disk space, and permission errors.
3. If durability is required, sync the temp file via channel/`force` per policy.
4. Call `Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE, ...)` **if the provider supports atomic move and target semantics fit**. If unsupported, the API may throw `AtomicMoveNotSupportedException`; the application must choose a fallback policy rather than assuming atomicity everywhere.
5. For strict **crash consistency**, consider syncing directory metadata and platform-specific rename/file-store behavior, plus backups/rollback. Standard Java APIs do not provide one absolute formula across every provider.
6. If an error occurs and the temp file still exists, clean it up when safe; do not delete old data not yet confirmed replaced.

**Attention:** `ATOMIC_MOVE` is a `StandardCopyOption` for **`Files.move`**, **not** a `StandardOpenOption` passed to `Files.writeString`. Even when move is supported, rules for replacing an existing target in atomic mode depend on the provider contract; do not assume `REPLACE_EXISTING` works identically on every system.

This approach reduces the chance readers observe a **half-truncated target file**, yet is not sufficient by itself to build a transactional storage system across all crashes, volumes, or regulatory requirements. Never call it "100% atomic and durable" without verifying the target infrastructure's guarantees.

## 13. Concurrent Writers, Races, and Business Data

### 13.1. `CREATE_NEW` Prevents Name Collisions, Not All Contention

Two processes attempting `CREATE_NEW` on the same name will see **one succeed and one fail** per the atomic create contract; that is useful for single-writer reservation. However, after creation, other processes may still modify the file if permissions allow. If using file creation as a lock, design **lifecycle, post-crash lock cleanup, ownership, and races**; do not treat `CREATE_NEW` as a complete distributed lock.

### 13.2. `APPEND` and Multi-Line Records

A log record may split across multiple `write` calls due to buffering and buffer limits. With multiple writers, data can interleave or reorder. Use a logger with serialization, a queue, file locks where appropriate, or a dedicated event store when record-level guarantees are needed.

### 13.3. `TRUNCATE` and Concurrent Readers

A consumer can open the file right after the writer truncates it and before writing finishes; the consumer then observes an empty or partial file. This is why concurrently read config/report files should generally not be updated via **in-place truncation** when readers must always see a complete version.

### 13.4. Do Not Use `Files.exists` as the "Final Decision"

`Files.exists(path)`/`Files.notExists(path)` only returns state at the moment of inspection and can go stale immediately. For creating new files without overwriting, delegate enforcement to `CREATE_NEW`. For overwrites, use explicit policies and appropriate permissions.

## 14. Errors and Exceptions to Handle

Cases to anticipate:

| Scenario | Possible Symptom | Countermeasure |
| --- | --- | --- |
| `CREATE_NEW` when file already exists | `FileAlreadyExistsException` (specific case) | Do not overwrite; report conflict or rename per policy |
| Writing missing file without `CREATE` | `NoSuchFileException` | If creation is allowed, add `CREATE` or `CREATE_NEW` |
| Missing parent directory | `NoSuchFileException`/`IOException` | Create parent intentionally with `Files.createDirectories` and check permissions |
| No write permission | `AccessDeniedException` or `IOException` | Check permissions/ACLs, do not suppress |
| Conflicting option combination | `IllegalArgumentException` or equivalent error | Fix combination; avoid `APPEND + TRUNCATE` |
| Provider does not support option | `UnsupportedOperationException` or `IOException` | Choose appropriate provider/design |
| Out of disk space / mid-write I/O error | `IOException` | File may already be truncated/partially written; needs recovery |
| Wrong encoding or unencodable data | Encode/write error or replacement depending on API | Choose UTF-8, check charset/encoder and data contract |
| `SYNC`/`DSYNC` slow or unsupported | High latency or cannot open | Benchmark, choose durability policy, check platform |
| Readers need complete file during update | Observing partial file | Design temp file + publish/move workflow |

`FileAlreadyExistsException` and `NoSuchFileException` are specific subclasses of `IOException`. Catch specific errors when business logic can handle them; other I/O errors should propagate/be logged with sufficient context rather than hiding root causes. Do not assume every provider returns the exact same subclass; the documentation designates many exceptions as **optional specific exceptions**.

**Do not assume an exception means "zero bytes were altered".** When writing to an existing file, an error can occur **after** truncation or **after** partial writes. Retry logic must know what state the file is in.

## 15. Text Formatting and Newlines When Appending

When writing logs or text files, open options **do not handle charsets automatically**. Specify the appropriate charset:

```java
Files.writeString(log, "Chào\n",
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND,
        StandardOpenOption.WRITE);
```

Snippet inside a method. If the file already contains text encoded in a different charset, appending UTF-8 can produce a file with **mixed encodings**, very hard to read properly. Therefore appended data must match the **charset and line-ending convention defined for the whole file**.

- `Files.writeString` **preserves** newlines already present in the string; it does not add `\n` automatically.
- `BufferedWriter.newLine()` uses the system-provided line separator.
- `Files.write(path, Iterable<CharSequence>, charset, options...)` writes each line followed by the platform line separator.
- If a protocol format mandates CRLF or LF, write per protocol rather than arbitrarily relying on the OS default.

UTF-8 is a common choice for new files, but when continuing a file created by another system, obey the **original charset** instead of switching encodings mid-file.

## 16. Scenarios Where Direct Writes Like This Should Be Avoided

### 16.1. Databases Instead of Config Files Needing Transactions

If updating multiple related records and needing commit/rollback, open options do not create transactions. Consider a database or proper journaling/application-log mechanism rather than chaining `writeString` calls on files and calling that a transaction.

### 16.2. Every HTTP Request Calling `Files.writeString` Directly on the Same Log

Under many concurrent requests, opening and appending from every thread creates bottlenecks and races. Use a logger or ordered write pipeline with proper rotation, backpressure, and durability policies.

### 16.3. Small Updates to Huge Files

`TRUNCATE_EXISTING` destroys all old data. If you only need to update one record in a binary file with a defined layout, use `FileChannel.position(...)`/offset writes or an appropriate storage engine. Never treat `Files.write(..., WRITE)` as "updating one record" without a byte/offset schema.

### 16.4. Files on Network Shares / Object Storage

Guarantees of `SYNC`, `force`, and rename operations can differ from local devices. `FileChannel.force` Javadoc does not provide the same guarantee outside local storage. For object storage, use provider-specific APIs/contracts instead of assuming NIO.2 over virtual filesystems behaves identically to local disk.

## 17. Common Misconceptions and Pitfalls

**1 — "`CREATE` means create new and fail if it already exists."** False. `CREATE` opens an existing file; `CREATE_NEW` requires it not to exist.

**2 — "`CREATE_NEW` overwrites if I checked with `Files.exists` beforehand."** Wrong about API intent; it rejects an existing name at open time. Never check existence and then switch to unprotected writing.

**3 — "`WRITE` means overwrite the entire content."** False. It only enables writing; without truncating, old trailing bytes after the new content can remain.

**4 — "`Files.writeString` without options appends."** False. Default is typically `CREATE + TRUNCATE_EXISTING + WRITE`.

**5 — "`APPEND` automatically creates the file across all APIs without `CREATE`."** Do not assume so. If creation when absent is required, pass `CREATE` explicitly.

**6 — "`APPEND` is an atomic transaction for a log line."** False. Atomicity of positioning to EOF and writing depends on the file system; multiple writes do not automatically form a transaction.

**7 — "`APPEND + TRUNCATE_EXISTING` conveniently clears old content and writes at the end."** Contradictory combination; forbidden on NIO channel APIs per contract.

**8 — "`TRUNCATE_EXISTING` happens after `write` succeeds."** False. It applies when opening the file for writing; if `write` fails, old data may already be lost.

**9 — "No need to handle `IOException` because `Files.writeString` always writes everything or nothing."** False. I/O can fail partway; recovery handling is needed.

**10 — "`SYNC` means a file write is completely atomic."** False. Syncing updates to storage and atomicity are two separate concepts.

**11 — "`DSYNC` and `SYNC` are identical."** No. `SYNC` covers metadata; `DSYNC` focuses on content per contract.

**12 — "Calling `FileChannel.force(true)` after `SYNC` always increases safety."** Not necessarily. It can be redundant; what matters is that data was written through the channel and the durability policy is clear.

**13 — "Closing `BufferedWriter` guarantees never losing data on power failure."** False. Close/flush does not guarantee crash durability on every filesystem.

**14 — "`SYNC` also makes the containing directory's metadata durable for new files on every OS."** Do not assume so. Directory entry/rename durability is a separate issue.

**15 — "`Files.createFile` followed by `Files.writeString` is one atomic operation by default."** False. Those are **two operations**; the second write may truncate or face interference from another writer.

**16 — "Enabling `-Werror` or using `try-with-resources` gives the file transactions."** No. Compiler flags and TWR do not create database transactions; TWR primarily manages resource lifecycles/closing.

**17 — "If `Files.exists` returns false, I am guaranteed to be able to create a new file."** No; state can change. Use `CREATE_NEW` to enforce the condition at creation time.

**18 — "Writing to a file on a ZIP/network provider definitely supports `SYNC`."** Do not assume so; verify provider support or handle unsupported options.

## 18. Code Review Checklist Before Writing Files

1. **Goal:** unique new creation, append, truncating overwrite, partial update, or durable write?
2. **Option set:** is `CREATE_NEW` used instead of `CREATE` when overwriting is strictly forbidden?
3. **Missing file state:** if the file does not exist, should the method be allowed to create it? If so, is `CREATE` included?
4. **Truncate risk:** is clearing all old content intentional, or is a no-option overload being used accidentally?
5. **Partial overwrite:** if not truncating, could trailing old bytes corrupt the data?
6. **APPEND:** are `WRITE` and (if creation is allowed) `CREATE` present? Are `READ`/`TRUNCATE` combinations avoided?
7. **Concurrency:** can multiple writers write concurrently? Are coordination, a logger, a queue, or locks needed?
8. **Durability:** is `SYNC`, `DSYNC`, or batched `force` needed? Are local/network and metadata limits understood?
9. **Atomicity:** is "sync" being confused with "all-or-nothing"? For critical files, is temp+move or another data strategy needed?
10. **Encoding:** what charset does the text file use? Do all appends share the same encoding and newline convention?
11. **Error handling:** are `FileAlreadyExistsException`, `NoSuchFileException`, `AccessDeniedException`, `IOException`, and unsupported options handled?
12. **Rollback/retry:** if writing partially fails, what is the recovery procedure for the file state?
13. **Symlinks/path input:** does the path come from user input? Are root, valid names, directory permissions, and races checked?
14. **Resource lifecycle:** are streams/writers/channels closed with try-with-resources?
15. **Tests:** are missing file, existing file, existing file longer than new payload, repeated appends, and create-new conflicts tested?
16. **Platform:** does it work across target Windows/Linux/macOS, filesystem providers, network shares, and target JDK?
17. **Performance:** if `SYNC` causes heavy I/O, have throughput/latency been benchmarked under workload?
18. **Audit:** if overwriting important data, are reason, origin, and outcome safely logged without exposing sensitive content?

## 19. Self-Check Questions

**1.** How does `CREATE` differ from `CREATE_NEW`? — `CREATE` creates if missing but opens the file if it already exists; `CREATE_NEW` requires absence and fails if it already exists.

**2.** What does `Files.writeString(path, "x")` do when the file already contains `"hello"`? — By default, it opens with `CREATE + TRUNCATE_EXISTING + WRITE` and writes `"x"`, so old content is truncated.

**3.** A file contains `"hello"`; what can `Files.writeString(file, "X", UTF_8, WRITE)` produce? — **`"Xello"`**; `WRITE` does not automatically truncate remaining bytes.

**4.** If a file does not exist yet, does `WRITE + TRUNCATE_EXISTING` create it automatically? — No; lacking `CREATE`/`CREATE_NEW`, it may throw `NoSuchFileException`.

**5.** Want to append text and create the file if missing? — `CREATE + WRITE + APPEND`, along with an explicit charset.

**6.** Does `APPEND` guarantee lines written by two processes never interleave? — No; consider provider behavior and number of write calls, and add coordination if needed.

**7.** Why is `Files.notExists(file)` followed by write unsafe for "create new only"? — Because of the race between check and write; use `CREATE_NEW` to attach the condition to the open operation.

**8.** Does `TRUNCATE_EXISTING` occur after writing completes? — No; it takes effect when opening the file for writing, which can erase old data before writing succeeds.

**9.** How does `SYNC` differ from `DSYNC`? — `SYNC` requests syncing content **and metadata**; `DSYNC` requests content.

**10.** What is `FileChannel.force(true)` for? — Requesting synchronization of file updates written through the channel, including content and metadata within the contract's scope.

**11.** Should you call `force(true)` after every `channel.write` if the channel was opened with `SYNC`? — That may be redundant and costly in I/O; base the decision on durability policy.

**12.** When writing through `BufferedWriter`, what should you consider before expecting durability? — Data may still sit in the buffer; flush/close and appropriate channel/filesystem sync mechanisms are needed.

**13.** Does `SYNC` turn a large file write into an atomic transaction? — No. Atomicity and durability are distinct.

**14.** To prevent readers from seeing a half-written config file, what should you consider? — Write a complete temp file and publish/move with verified atomicity, along with error/crash policies.

**15.** Which enum does `ATOMIC_MOVE` belong to? — `StandardCopyOption`, used with `Files.move`, **not** `StandardOpenOption`.

**16.** If `Files.writeString` throws `IOException`, is the old file guaranteed intact? — No. It may already have been truncated or partially written.

**17.** Why should file-writing code be tested at the byte level rather than only viewing text? — Because charsets, newlines, and partial overwrites can create differences that visual text rendering hides.

**18.** When should `SYNC` not be used? — When latency/throughput requirements and acceptable data-loss tolerance fit batched syncing or another storage layer; decide based on risk and benchmarks.

## Applicable Official Documentation

- [Java SE 17 — StandardOpenOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/StandardOpenOption.html): definitions of `CREATE`, `CREATE_NEW`, `APPEND`, `TRUNCATE_EXISTING`, `SYNC`, and `DSYNC`.
- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `writeString`, `write`, `newOutputStream`, `newByteChannel`, `newBufferedWriter`, `createFile`, and default behaviors.
- [Java SE 17 — FileChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/FileChannel.html): `open`, `write`, `force(boolean)`, `position`, and `truncate`.
- [Java SE 17 — StandardCopyOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/StandardCopyOption.html): `ATOMIC_MOVE` and `REPLACE_EXISTING` when moving files.
- [Java SE 17 — Charset/StandardCharsets](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html): explicit charsets when converting text to bytes.
- [Java SE 17 — Filesystem Provider API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/spi/FileSystemProvider.html): details and options that may vary by provider.

**Remember:** With NIO.2, **`CREATE_NEW` protects creating new files without overwriting**, **`CREATE` permits opening existing files**, **`APPEND` writes at the end**, **`TRUNCATE_EXISTING` erases old content on write-open**, and **`WRITE` only grants write access without auto-truncating**. **`SYNC/DSYNC` and `FileChannel.force` concern syncing data with storage, not creating all-or-nothing transactions**. Choose options per data contract, specify charsets explicitly, coordinate multiple writers when needed, and test on the target file system.
