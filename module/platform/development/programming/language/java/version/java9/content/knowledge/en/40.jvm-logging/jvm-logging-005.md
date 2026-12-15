# File Rotation and Size Limits with `java.util.logging.FileHandler`

`java.util.logging.FileHandler` writes logs to files and supports rotating across multiple files based on a size limit. When the current file approaches the configured threshold, the handler switches to the next generation; the number of retained generations is determined by `count`. This is a built-in JDK mechanism suitable for applications that need file logging without manually managing file renaming and reopening.

`FileHandler`'s limit is an approximate threshold per file, not a strict hard cap on total bytes. A record that exceeds the threshold can still be written to the current file before the handler rotates. If the requirement is to never write beyond an absolute byte count, an additional limit at the storage layer or a handler with a custom policy is needed.

## 1. Components of Log Rotation

Log rotation typically consists of four components:

- **Pattern:** rule for generating log filenames and locations.
- **Limit:** size threshold in bytes for each file.
- **Count:** number of file generations used in the rotation cycle.
- **Append:** whether to append to existing files when opening the handler.

Configuration example:

```java
FileHandler handler = new FileHandler(
    "logs/application-%g.log",
    1_048_576,
    5,
    true
);
```

In this example, each file has a threshold of approximately 1 MiB and the handler uses five generations. The pattern `%g` generates names like `application-0.log`, `application-1.log` ... `application-4.log`.

## 2. `limit` — Size Limit Per File

The `limit` parameter of the `FileHandler(pattern, limit, count, append)` constructor is measured in bytes:

```java
int limit = 10 * 1024 * 1024; // approximately 10 MiB
```

- `limit > 0`: the handler rotates when the amount of data written to the file reaches the threshold.
- `limit == 0`: size-based rotation is not applied.
- Negative values are invalid.

Do not confuse bytes with characters. A Unicode character may occupy multiple bytes depending on the encoding; the formatter may also add timestamps, levels, logger names, stack traces, and newlines. Thus, actual log size depends on the formatter and encoding.

### Why can a file grow larger than `limit`?

`FileHandler` writes logs record by record. A record that pushes the counter past the threshold can finish writing before the handler rotates. For example, if the limit is 220 bytes and the next record is 35 bytes long, the file can exceed the threshold by that record before switching to the next generation.

Therefore, `limit` is an approximate limit per file. Do not treat it as a guarantee that a file will never exceed an absolute size, nor treat `limit * count` as a hard cap on total disk usage.

## 3. `count` — Number of Retained Generations

`count` specifies the number of files in the rotation cycle and must be at least 1.

For example, `count = 3` with pattern `application-%g.log` produces three generation names:

```text
application-0.log
application-1.log
application-2.log
```

When the handler needs to rotate past the last generation, old generations are cycled to reuse the configured number of files; the oldest log data is cyclically replaced. Thus `count` determines how much log history is kept locally.

If only one file is needed, use `count = 1`. If longer history is required, increase `count` or ship older logs to a separate storage/log collection system.

## 4. Filename Patterns

`FileHandler` supports special tokens in the pattern:

| Token | Meaning | Example |
| --- | --- | --- |
| `%t` | Operating system temporary directory | `%t/app-%g.log` |
| `%h` | Current user's home directory | `%h/logs/app-%g.log` |
| `%g` | Generation number in the rotation cycle | `app-%g.log` |
| `%u` | Unique number to resolve naming/lock conflicts | `app-%u-%g.log` |
| `%%` | Literal `%` character | `app-%%-log.txt` |

`%g` is useful when `count > 1`. If the pattern omits `%g` while count is greater than 1, `FileHandler` automatically appends the generation number to the filename. `%u` helps avoid conflicts when multiple handlers or processes share a pattern; `FileHandler` uses file locks to prevent concurrent writes to the same log file.

Absolute path example:

```java
String pattern = "%h/my-app/logs/application-%u-%g.log";
```

Ensure the parent directory exists and the process has write permissions. The pattern only constructs the filename; do not assume intermediate directories are created automatically.

## 5. `append` — Appending or Starting a New File

The `append` parameter controls how existing files are opened:

- `true`: appends to matching existing files if they already exist.
- `false`: opens files in overwrite mode, replacing old content according to handler behavior.

In production, choose the value based on log retention policy across restarts. If you want to preserve previous content when the application restarts, consider `append=true`; if each run needs a fresh set of logs, use `append=false` with a pattern containing a run identifier or dedicated directory.

Do not share the same pattern across unrelated applications if they could contend for file locks. Use `%u`, the application name, or separate directories to reduce conflicts.

## 6. Configuring via Java Code

Example creating a logger and `FileHandler`:

```java
Logger logger = Logger.getLogger("com.example.service");
logger.setLevel(Level.INFO);
logger.setUseParentHandlers(false);

FileHandler handler = new FileHandler(
    "logs/application-%g.log",
    1_048_576,
    5,
    true
);
handler.setLevel(Level.INFO);
handler.setFormatter(new SimpleFormatter());
logger.addHandler(handler);
```

`setUseParentHandlers(false)` stops records from propagating up to parent logger handlers, avoiding duplicate writes to the console when the application only intends to use this file handler.

Both logger level and handler level affect whether a record is written. Setting the logger to `INFO` and the handler to `INFO` allows `INFO` and higher records to pass through both layers.

### Properly closing the handler

`FileHandler` holds file handles and locks while active. When the application stops or changes configuration, call `close()` to flush, close the file, and release locks:

```java
logger.removeHandler(handler);
handler.close();
```

If creating the handler in an application initialization method, retain a reference to it and close it during the shutdown lifecycle. Do not create a new handler for each log record.

## 7. Configuring via `logging.properties`

An application can configure `FileHandler` using a properties file instead of invoking the constructor in code:

```properties
handlers=java.util.logging.FileHandler
.level=INFO

java.util.logging.FileHandler.level=INFO
java.util.logging.FileHandler.pattern=%h/my-app/logs/application-%g.log
java.util.logging.FileHandler.limit=1048576
java.util.logging.FileHandler.count=5
java.util.logging.FileHandler.append=true
java.util.logging.FileHandler.formatter=java.util.logging.SimpleFormatter
java.util.logging.FileHandler.encoding=UTF-8
```

Start the JVM with the configuration file:

```bash
java -Djava.util.logging.config.file=logging.properties -jar application.jar
```

The configuration file is read by `LogManager` when logging initializes. If the application calls `LogManager.readConfiguration(...)` itself, perform this at an appropriate startup point and avoid reconfiguring after loggers/handlers are already in use without managing their lifecycles.

`java.util.logging` belongs to the `java.logging` JDK module. For minimal runtime images built with `jlink`, ensure this module is included in the image.

## 8. Complete Java 17 Program Testing Rotation

The following example writes 18 fixed-size records across three generations. A single-line formatter makes record size predictable; after closing the handler, the program verifies there are strictly three files and each file does not exceed `limit` plus the size of one record. This condition reflects the fact that a threshold-crossing record can be written before rotation occurs.

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.List;
import java.util.logging.FileHandler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;
import java.util.logging.SimpleFormatter;
import java.util.stream.Stream;

public class Main {
    private static final class OneLineFormatter extends SimpleFormatter {
        @Override
        public synchronized String format(LogRecord record) {
            return record.getMessage() + System.lineSeparator();
        }
    }

    public static void main(String[] args) throws Exception {
        Path directory = Path.of(args[0]);
        Files.createDirectories(directory);

        final int limit = 220;
        final int count = 3;
        int maxRecordBytes = ("record-01-" + "x".repeat(24)
            + System.lineSeparator()).getBytes(StandardCharsets.UTF_8).length;

        Logger logger = Logger.getLogger("rotation-" + directory.getFileName());
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.ALL);

        FileHandler handler = new FileHandler(
            directory.resolve("app-%g.log").toString(),
            limit,
            count,
            false);
        handler.setEncoding(StandardCharsets.UTF_8.name());
        handler.setLevel(Level.ALL);
        handler.setFormatter(new OneLineFormatter());
        logger.addHandler(handler);

        try {
            for (int i = 1; i <= 18; i++) {
                String sequence = (i < 10 ? "0" : "") + i;
                logger.info("record-" + sequence + "-" + "x".repeat(24));
            }
        } finally {
            logger.removeHandler(handler);
            handler.close();
        }

        try (Stream<Path> files = Files.list(directory)) {
            List<Path> paths = files
                .filter(path -> path.getFileName().toString().endsWith(".log"))
                .sorted(Comparator.comparing(Path::toString))
                .toList();

            if (paths.size() != count) {
                throw new AssertionError(
                    "expected " + count + " generations, got " + paths.size());
            }

            boolean withinApproximateLimit = paths.stream()
                .allMatch(path -> {
                    try {
                        return Files.size(path) <= limit + maxRecordBytes;
                    } catch (java.io.IOException error) {
                        throw new java.io.UncheckedIOException(error);
                    }
                });
            if (!withinApproximateLimit) {
                throw new AssertionError("a file exceeded the limit plus one record");
            }

            System.out.println("generation count: " + paths.size());
            System.out.println(
                "all files within limit plus one record: " + withinApproximateLimit);
        }
    }
}
```

Save as `Main.java`, compile, and run on JDK 17 or later:

```bash
javac --release 17 -Xlint:all Main.java
java Main ./logs
```

Exact stdout:

```text
generation count: 3
all files within limit plus one record: true
```

The example writes logs to the `./logs` directory. Generated filenames follow the pattern `app-0.log`, `app-1.log`, and `app-2.log`. Actual sizes may differ by operating system and newline handling; the program checks against the limit plus one record instead of hard-coding individual file sizes.

## 9. Estimating Storage Usage

With `limit = L` and `count = N`, log storage can be estimated at roughly `L × N`, plus the per-file threshold overrun caused by individual records. This is only an estimate because:

- The final record before rotation can push the file past `limit`.
- Formatters can produce very long records, such as stack traces or multi-line payloads.
- Multiple handlers/applications may write to different patterns or directories.
- Lock files and auxiliary files may exist while handlers are active.
- Older files may be retained elsewhere by a log collector process or backup job.

If the system has strict maximum disk usage requirements, apply policies at the storage layer: filesystem quotas, log collectors, retention jobs, or custom handlers enforcing record size limits. Do not treat `limit × count` as an absolute cap.

## 10. Choosing a Rotation Strategy

| Need | Suggested configuration |
| --- | --- |
| Small app needing only recent logs | Moderate `limit`, `count=1` |
| Keep history for several generations | `limit` sized to record volume, `count` from 3 to 10 |
| Multiple instances on the same host | Pattern with `%u` or per-instance directories |
| Preserve logs across restarts | `append=true` and stable pattern |
| Fresh logs on each run | `append=false` and pattern with session/run identifier |
| Daily retention needed | Use time-based rotation from an appropriate logging system; standard `FileHandler` rotates by size |
| Hard disk quota needed | Combine storage-layer quota/retention or a handler with strict policies |

Standard `FileHandler` rotates by size and has no parameter for daily rotation. If time-based rotation is required, use a scheduler or a modern logging framework with time-based rolling policies; do not simulate daily rotation by altering clocks or manually renaming files while the handler is open.

## 11. Common Pitfalls

1. **Treating `limit` as a hard cap.** A record crossing the threshold can still be written; it is an approximate per-file limit.
2. **Confusing bytes with characters.** Encoding and formatter determine actual byte counts.
3. **Setting `count` too small.** Old generations are overwritten quickly, leaving short log history.
4. **Omitting `%g` when explicit generation names are wanted.** If count is greater than one, the handler appends the generation automatically when `%g` is missing, but explicit patterns are easier to operate.
5. **Sharing a pattern across multiple processes.** Lock contention or unique suffixes can occur; use `%u` and separate directories.
6. **Failing to close the handler.** File handles and locks may remain held, and final data may remain unflushed.
7. **Creating a FileHandler per request.** Repeatedly opening/closing handlers causes overhead and file contention; tie handler creation to application lifecycle.
8. **Not checking write permissions or directory existence.** The handler can throw `IOException` when unable to open files.
9. **Logging duplicates to console and file.** Check `useParentHandlers` and parent logger handler configuration.
10. **Setting logger level while forgetting handler level.** Records can be filtered out at either layer.
11. **Using `append=false` without considering old logs.** Matching generation files can be overwritten; choose append according to retention policy.
12. **Treating `count × limit` as exact total storage.** Threshold-crossing records and files outside the cycle can make the actual total larger.
13. **Expecting FileHandler to rotate daily.** Standard FileHandler rotates by size; time-based rotation requires a different mechanism.

## 12. Key Takeaways

1. `java.util.logging.FileHandler` writes logs to files and supports size-based rotation.
2. `limit` is measured in bytes and acts as an approximate per-file threshold; a crossing record may be written before rotating.
3. `count` is the number of file generations in the cycle; older generations are reused on rotation.
4. `%g` represents generation; `%u` avoids name/lock conflicts; `%t` is the temp directory; `%h` is home.
5. `append` determines whether to append to existing files when opening the handler.
6. Configuration can be done via constructor or `logging.properties`.
7. Always close the handler when its lifecycle ends to flush and release file locks.
8. `limit × count` is only a storage estimate, not a hard total cap.
9. Standard `FileHandler` rotates by size; time-based rotation or hard quotas require additional mechanisms.