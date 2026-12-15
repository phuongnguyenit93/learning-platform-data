# Hands-on: Reading and Writing Configuration with Path.of, Files.readString, and Files.writeString (Java 11+)

This hands-on exercise uses APIs that remain available in modern Java: `Path.of` to locate a file, `Files.readString` to read all text content, and `Files.writeString` to create or update content. The examples use Java 11 or later, UTF-8 encoding, and a simple `.properties` format. File read/write operations work with text strings; format parsing, validation rules, and configuration data are handled separately.

## 1. Objectives and Use Cases

After this lesson, you will be able to:

1. Construct a `Path` pointing to a configuration file in an OS-independent way.
2. Create the containing directory, read a UTF-8 string, and write it back with explicitly chosen file open options.
3. Read values from `.properties`, validate required configuration keys, and update a property.
4. Distinguish between overwriting, creating new files, and appending; handle file, encoding, size, and partial-write corruption risks.
5. Know when to write safely via a temporary file and replace the target file.

This approach fits **small or medium-sized text** configuration files, such as local development settings or application parameters. `Files.readString` loads the entire file into memory; for large files or continuous streams, use `Files.newBufferedReader`/`Files.newBufferedWriter` and process incrementally.

## 2. Three Core APIs

### `Path.of(...)`: locating the file

~~~java
Path config = Path.of("config", "app.properties");
Path absolute = config.toAbsolutePath().normalize();
~~~

- `Path.of("config", "app.properties")` joins path components using the operating system's rules, so you do not need to manually concatenate `/` or `\`.
- This is a **relative** path: the program looks for `config/app.properties` under the current working directory (`user.dir`). Running from a different directory can resolve to a different file or cause a not-found error.
- `toAbsolutePath()` makes the resolved path explicit, while `normalize()` collapses `.` and `..` segments syntactically. It does not by itself guarantee that a user-supplied path is safe against path traversal or symbolic links.
- `Path.of("app.properties").getParent()` can return `null`. Only call `Files.createDirectories(parent)` when `parent != null`.

### `Files.readString(...)`: reading the entire file

~~~java
String text = Files.readString(config, StandardCharsets.UTF_8);
~~~

- Reads all bytes from `config` and decodes them into a `String` using UTF-8. Memory exhaustion is a risk if the file is too large.
- The `Files.readString(config)` overload also uses UTF-8. Writing `StandardCharsets.UTF_8` explicitly in examples makes the encoding contract with the file clear.
- The method preserves existing line-break characters in the file, does not strip whitespace, and does not parse configuration syntax.
- It can throw `IOException`, such as when the file does not exist, permissions are insufficient, or the byte content cannot be decoded with the chosen charset.

### `Files.writeString(...)`: creating or updating a file

~~~java
Files.writeString(config, text, StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE);
~~~

- Encodes `text` as UTF-8 and writes it to the target file. It does not append a newline automatically; the stored content matches the supplied string verbatim.
- The options above mean: create the file if it does not exist, truncate old content if it already exists, and open the file for writing.
- If no `OpenOption` is specified, the default behavior is also equivalent to `CREATE`, `TRUNCATE_EXISTING`, `WRITE`.
- `writeString` only creates the file; it **does not automatically create parent directories**. Call `Files.createDirectories` before writing if needed.
- An error may occur after the file has already been truncated or partially written. For critical configuration files, see the safe replacement section below.

## 3. Runnable Example: Writing, Reading, Validating, and Updating `app.properties`

The following program intentionally creates/overwrites `demo-config/app.properties` on each run so that exercise results are repeatable. **Only run this against this practice directory; never point the sample program at a configuration file used in a real environment.**

Create `ConfigFileDemo.java` with the following content:

~~~java
import java.io.IOException;
import java.io.StringReader;
import java.io.StringWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Properties;

public final class ConfigFileDemo {
    public static void main(String[] args) throws IOException {
        Path configPath = Path.of("demo-config", "app.properties");

        Path parent = configPath.getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }

        // Step 1: Create sample configuration as a UTF-8 string.
        String initialText = "# Config demo UTF-8\n"
                + "app.name=Demo Java 11\n"
                + "server.port=8080\n"
                + "feature.enabled=false\n";

        Files.writeString(configPath, initialText, StandardCharsets.UTF_8,
                StandardOpenOption.CREATE,
                StandardOpenOption.TRUNCATE_EXISTING,
                StandardOpenOption.WRITE);

        // Step 2: Read the entire content back.
        String readText = Files.readString(configPath, StandardCharsets.UTF_8);

        // Step 3: Parse .properties text into key/value pairs.
        Properties properties = new Properties();
        try (StringReader reader = new StringReader(readText)) {
            properties.load(reader);
        }

        String name = required(properties, "app.name");
        int port = parsePort(required(properties, "server.port"));
        boolean enabled = parseBoolean(required(properties, "feature.enabled"));

        System.out.println("app.name=" + name);
        System.out.println("server.port=" + port);
        System.out.println("feature.enabled=" + enabled);

        // Step 4: Update a value and serialize Properties to a string.
        properties.setProperty("feature.enabled", "true");
        StringWriter writer = new StringWriter();
        properties.store(writer, "Updated by ConfigFileDemo");

        // Step 5: Write the UTF-8 content back.
        Files.writeString(configPath, writer.toString(), StandardCharsets.UTF_8,
                StandardOpenOption.CREATE,
                StandardOpenOption.TRUNCATE_EXISTING,
                StandardOpenOption.WRITE);

        System.out.println("written.feature.enabled="
                + properties.getProperty("feature.enabled"));
    }

    private static String required(Properties properties, String key) {
        String value = properties.getProperty(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing or blank: " + key);
        }
        return value.trim();
    }

    private static int parsePort(String raw) {
        final int port;
        try {
            port = Integer.parseInt(raw);
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException(
                    "server.port must be an integer: " + raw, e);
        }
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException(
                    "server.port must be in range 1..65535");
        }
        return port;
    }

    private static boolean parseBoolean(String raw) {
        if ("true".equalsIgnoreCase(raw)) {
            return true;
        }
        if ("false".equalsIgnoreCase(raw)) {
            return false;
        }
        throw new IllegalArgumentException(
                "feature.enabled accepts only true or false");
    }
}
~~~

Compile and run in the directory containing `ConfigFileDemo.java`, using JDK 11 or later:

~~~bash
javac --release 11 ConfigFileDemo.java
java ConfigFileDemo
~~~

**Exact stdout output:**

~~~text
app.name=Demo Java 11
server.port=8080
feature.enabled=false
written.feature.enabled=true
~~~

After running, `demo-config/app.properties` contains the saved properties, with `feature.enabled=true`. `Properties.store(Writer, ...)` may add a comment/timestamp line, change key ordering, and alter escaping; therefore, do not predict the entire output file verbatim or use byte-level comparison to verify this example. Using `StringReader`/`StringWriter` allows `Properties` to handle Unicode text read/written in UTF-8; this differs from the encoding rules applied by the `InputStream`/`OutputStream` overloads.

### Why Do We Need `Properties`?

`Files.readString` only returns raw text; it does not know what the `server.port` key means. `Properties.load(Reader)` understands `.properties` syntax: key-value separation, comments, escaping, and line continuations. `Properties.store(Writer, ...)` writes configuration back in a format readable by `load(Reader)`. For JSON, YAML, TOML, or custom formats, use an appropriate parser/serializer—**do not** use `split("=")` under the assumption that all configurations share the same syntax.

Choose the update approach according to your needs: if original ordering, comments, or human-maintained formatting must be preserved, `Properties.store` does not guarantee preserving those details; use a format-aware editing tool that preserves structure or design an appropriate write operation.

## 4. Choosing the Right Write Mode

| Requirement | Example options | Meaning |
| --- | --- | --- |
| Create new or replace entire file | `CREATE, TRUNCATE_EXISTING, WRITE` | Creates if missing; overwrites existing file |
| Create new file only | `CREATE_NEW, WRITE` | Fails with an error if the file already exists |
| Overwrite existing file only | `TRUNCATE_EXISTING, WRITE` | Does not create a new file; requires the file to exist |
| Append | `CREATE, APPEND` | Appends string to the end, creates if missing |

Standalone snippet illustrating appending, **use only when the file format allows appending**:

~~~java
Files.writeString(Path.of("logs", "config-changes.txt"),
        "feature.enabled=true\n",
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND);
~~~

Before running the snippet above, the `logs` directory must be created if it does not already exist. For `.properties`, appending a duplicate key can cause confusion and depends on parsing rules; updating a property should read -> parse -> modify data -> write back according to the chosen policy, rather than simply appending to the end.

**Note:** `APPEND` and `TRUNCATE_EXISTING` cannot be combined; a failed write operation must not be treated as a success. If a file must be created exactly once, use `CREATE_NEW` instead of checking `Files.exists` and then writing, because separate check-then-create steps can suffer from a race condition.

## 5. Practical Workflow for Real Configuration Files

1. **Determine the path source:** accept it from program arguments, environment variables, or a defined configuration location. For example: `Path.of("config", "app.properties")`. Do not rely on an implicit working directory if the runtime environment can vary.
2. **Standardize the charset:** UTF-8 is the standard choice for new text files. Use the same charset for both reading and writing; if a file uses another encoding, know it explicitly before converting.
3. **Read and parse according to format:** `Files.readString` returns a string; then use `Properties.load(new StringReader(text))` for `.properties`, or the corresponding parser.
4. **Validate data before use:** required keys, integer parsing and valid ranges, strict booleans, allowed values, referenced paths, and business rules.
5. **Write only when truly necessary:** clearly decide whether the operation is creating a new file, replacing, or updating. Avoid logging passwords/tokens or committing sensitive configuration to a repository.
6. **For critical files, write to a temporary file and then replace:** avoid losing the old version if writing is interrupted partway through. When multiple processes modify the file concurrently, add a synchronization or version-control strategy.

Snippet to read an existing file without creating it automatically (illustrative snippet placed inside a method that handles `IOException`):

~~~java
Path configPath = Path.of("config", "app.properties");
String text = Files.readString(configPath, StandardCharsets.UTF_8);
Properties settings = new Properties();
settings.load(new StringReader(text));
String portText = settings.getProperty("server.port");
~~~

This snippet throws a read error if the file does not exist. That is usually desirable behavior for **required** configuration: the application clearly reports missing configuration instead of silently creating an empty file and running with invalid data. Handle the error and provide an actionable message at the application startup layer.

## 6. Safer Replacement via a Temporary File

Because `TRUNCATE_EXISTING` truncates the old file before writing completes, for critical configuration files you can follow the cycle: create a temporary file in the **same directory** -> finish writing the temporary file -> move/rename it to the target file. The example below is a **helper method**, not a standalone program:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void replaceConfig(Path destination, String content) throws IOException {
    Path target = destination.toAbsolutePath().normalize();
    Path directory = target.getParent();
    Files.createDirectories(directory);

    Path temporary = Files.createTempFile(directory, ".config-", ".tmp");
    try {
        Files.writeString(temporary, content, StandardCharsets.UTF_8,
                StandardOpenOption.TRUNCATE_EXISTING,
                StandardOpenOption.WRITE);

        try {
            Files.move(temporary, target,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        } catch (AtomicMoveNotSupportedException e) {
            Files.move(temporary, target,
                    StandardCopyOption.REPLACE_EXISTING);
        }
    } finally {
        Files.deleteIfExists(temporary);
    }
}
~~~

- `ATOMIC_MOVE` depends on the file system and provider; if unsupported, the snippet falls back to `REPLACE_EXISTING`, which **no longer guarantees atomic replacement**. Design an error/backup policy appropriate for how critical the configuration is.
- If another process writes concurrently, moving the file does not resolve update conflicts; you need locking, version checks, or another coordination mechanism. Nor does it guarantee by itself that all bytes are flushed/synced to storage in the event of a power loss.
- If the file has special permissions or attributes, creating a temporary file and replacing the target may alter those attributes. Check permission requirements and behavior on the actual target system.
- Do not treat `normalize()` as protection against path traversal/symlinks when `destination` comes from untrusted input; restrict accessible directories and validate the resolved path entity according to security policy.

## 7. Common Errors and How to Handle Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `NoSuchFileException` when reading | File missing; working directory differs from expectation | Print the absolute path to diagnose; place the config file in the right location |
| `AccessDeniedException` or `IOException` | Insufficient permissions, file/disk error | Check permissions and environment; report a specific error, do not swallow exceptions |
| Missing directory when writing | `writeString` does not create parent directories | Call `Files.createDirectories(parent)` after checking `parent != null` |
| Garbled Vietnamese characters, read failure | File charset does not match passed charset | Standardize on UTF-8 for new files, convert legacy data properly |
| Old file disappears after a run | `TRUNCATE_EXISTING` overwrote content | Use `CREATE_NEW` or a backup / temp-file replacement mechanism |
| Invalid `port`/`enabled` values yet program still runs | Missing validation; loose `Boolean.parseBoolean` | Require keys, validate numeric ranges and explicit `true/false` strings |
| Comments/key order in `.properties` changed | `Properties.store` re-serialized content | Do not use this method if original formatting must be preserved |
| High memory usage reading very large config files | `readString` loads entire file | Use streaming read APIs and process incrementally |

Do not catch `IOException` and return an empty string by default: that hides errors and easily causes broken configuration to be treated as valid. Return default values only when an explicit policy exists for optional keys or optional files.

## 8. Self-Practice Exercises and Verification Criteria

1. Run `ConfigFileDemo`, verify the four stdout lines above, and open `demo-config/app.properties` to inspect the updated value.
2. Change `server.port=8080` in `initialText` to `server.port=70000`. Re-run and verify the program rejects the out-of-range value.
3. Change `feature.enabled=false` to `feature.enabled=maybe`. Re-run and verify boolean validation reports a clear error.
4. Change `StandardOpenOption.TRUNCATE_EXISTING` in the sample creation step to `CREATE_NEW` (while removing `CREATE`). Run once when the file does not exist and a second time when it already exists to observe `FileAlreadyExistsException`. You can delete the practice directory between runs.
5. Extract reading/parsing/validation and writing into separate methods, then let the program accept the config file path from `args[0]`. Define handling for missing arguments and missing files.
6. Try using `replaceConfig` with a separate sample file; evaluate the case where the file system does not support atomic move and how errors are propagated to the caller.

**Completion criteria:** You can identify the actual resolved path, read/write UTF-8 correctly, distinguish overwriting from creating new files, avoid ignoring configuration errors, recognize the limitations of `Properties.store`, and explain why critical configuration files should be written via a temporary file before replacement.

## 9. Official API References

- [Path (Java SE 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Path.html): `Path.of`, paths, and `normalize`.
- [Files (Java SE 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): `readString`, `writeString`, `createDirectories`, `createTempFile`, `move`.
- [StandardOpenOption (Java SE 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/StandardOpenOption.html): semantics of `CREATE`, `CREATE_NEW`, `TRUNCATE_EXISTING`, `APPEND`, and `WRITE`.
- [Properties (Java SE 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Properties.html): `load(Reader)`, `store(Writer, String)`, and `.properties` syntax.

The core methods have existed since Java 11 and remain present in the Java SE 25 documentation; the sample program does not require syntax or libraries added after Java 11.