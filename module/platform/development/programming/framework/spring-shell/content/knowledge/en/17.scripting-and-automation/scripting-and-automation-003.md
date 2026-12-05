# File Paths, Working Directory, and Text Encoding

Spring Shell scripts often read commands from a file, while the commands inside the script may read or write additional configuration, data, and reports. Errors such as "file not found", reading the wrong directory, Vietnamese characters turning into garbled text, or a script working in the IDE but failing on another machine usually stem from three factors: paths, working directory, and encoding.

For scripts to run reliably, you need to determine where files live, where relative paths are resolved from, and which charset is used to decode text. This lesson focuses on Spring Shell's built-in `script` command, Java NIO `Path`/`Files`, and how to organize files to run consistently across IDEs, terminals, CI, and packaged environments.

## 1. Three Concepts to Distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| File path | How a file or directory is located in the filesystem | `scripts/setup.shell` |
| Working directory | The current directory of the Java process | `/opt/task-cli` |
| Charset/encoding | Rules for converting bytes in a file into characters and vice versa | UTF-8 |

A relative path does not specify its root directory on its own. It must be combined with the working directory or a base directory defined by the application. Similarly, a file containing Vietnamese text is read correctly only if the program uses a charset matching the one used when saving the file.

Do not confuse the **script path** with **data paths used by commands inside the script**. For example, `script` opens `scripts/deploy.shell`, but a line inside the file calls `import-config config/app.yml`. The path `config/app.yml` is handled according to that command's rules; Java typically resolves relative paths against the process working directory, not automatically relative to the directory containing `deploy.shell`.

## 2. What Is the Working Directory?

The working directory (current working directory) is the directory that the Java process uses as the starting point when resolving relative paths. With Java's default filesystem, this directory is represented by the `user.dir` system property and is typically the directory from which the JVM was launched.

You can print it for diagnostics:

```java
System.out.println("user.dir = " + System.getProperty("user.dir"));
System.out.println("working directory = "
        + Path.of("").toAbsolutePath().normalize());
```

The working directory can vary depending on how the process is launched:

- An IDE uses the value in the Run/Debug configuration.
- A terminal usually uses the current directory at the time `java -jar` is invoked.
- A CI runner uses the checkout directory or the working directory specified by the job.
- A container uses `WORKDIR` from the image or the directory passed when running the container.
- A service manager may configure a dedicated working directory for the process.

Therefore, do not assume the working directory is always the directory containing the JAR file, the project directory, or the directory containing the script. Configure it explicitly and log the actual value when diagnosing issues.

## 3. Absolute Paths vs. Relative Paths

An absolute path specifies a location starting from the root of the filesystem or volume, for example:

```text
/opt/task-cli/scripts/deploy.shell
C:/work/task-cli/scripts/deploy.shell
```

A relative path is resolved against the working directory:

```text
scripts/deploy.shell
../shared/config.yml
data/output/report.csv
```

If the process has `user.dir=/opt/task-cli`, the path `scripts/deploy.shell` resolves to `/opt/task-cli/scripts/deploy.shell`. If the IDE runs with `user.dir=/tmp/run-config`, the exact same string points to `/tmp/run-config/scripts/deploy.shell`.

Absolute paths suit operational commands that need to point to a specific file. Relative paths suit a project directory structure when the application controls the working directory. For scripts used across multiple environments, pass the root path via configuration instead of relying on an implicit directory.

## 4. Using `Path` Instead of Concatenating Path Strings

Java NIO provides `Path` and `Paths` to represent paths in a more OS-independent way. Use `resolve` to join path segments, `normalize` to simplify `.` and `..`, and `toAbsolutePath` to produce an absolute path based on the current working directory.

```java
import java.nio.file.Path;

Path workingDirectory = Path.of(System.getProperty("user.dir"));
Path scriptPath = workingDirectory
        .resolve("scripts")
        .resolve("deploy.shell")
        .normalize();

Path absoluteScriptPath = scriptPath.toAbsolutePath().normalize();
System.out.println(absoluteScriptPath);
```

Avoid concatenating strings with `/` or `\\`:

```java
// Avoid OS-specific string concatenation
String path = root + "/scripts/" + fileName;

// Prefer Path
Path path = rootPath.resolve("scripts").resolve(fileName);
```

`Path.normalize()` only normalizes the path structure lexically; it does not check whether the file exists and does not resolve symbolic links. `toRealPath()` returns the resolved real path, requiring the target to exist and be accessible.

## 5. Built-in `script` Command and Differences Between Versions

The `script` command reads a file containing commands and executes them sequentially. How the file is passed and whether Spring resources are supported have changed across versions:

| Version | Documented way to specify the file |
| --- | --- |
| Spring Shell 3.4.3 | Accepts a local file argument; check `help script` on your running version to confirm option syntax |
| Spring Shell 4.0.3 | Uses the `--file` option with an absolute file path |
| Spring Shell 4.0.4 | Accepts an absolute file path or Spring resource references such as `classpath:` and `file:` |

Spring Shell 4.0.3 example:

```text
script --file /opt/task-cli/scripts/deploy.shell
```

On Windows, you can use an absolute path and wrap it in quotes when it contains spaces:

```text
script --file "C:/work/task cli/scripts/deploy.shell"
```

Spring Shell 4.0.4 also allows resource references:

```text
script --file classpath:scripts/bootstrap.shell
script --file file:/opt/task-cli/scripts/deploy.shell
```

`classpath:` is suitable for read-only sample scripts packaged with the application. `file:` is suitable for files outside the JAR that operators can update. This capability is documented in 4.0.4; do not assume resource reference syntax applies to Spring Shell 4.0.3 or 3.4.3. <Link url="https://docs.spring.io/spring-shell/reference/3.4/commands/builtin/script.html" title="Script — Spring Shell 3.4.3"/> · <Link url="https://docs.spring.io/spring-shell/reference/commands/builtin/script.html" title="Script — Spring Shell 4.0.4"/>.

## 6. Script File Syntax and Contents

The Spring Shell documentation describes a script file as a list of commands executed in order. Lines starting with `//` are comments. Spring Shell 3.4.3 also documents a trailing backslash at the end of a line to continue onto the next line. The Spring Shell 4.0.3/4.0.4 documentation describes one command per line and `//` comments; do not assume the 3.4 line-continuation feature behaves identically in all 4.x releases.

Example `deploy.shell` file:

```text
// Select deployment configuration
config use staging
environment show

// Pre-deployment checks
artifact verify --file build/app.jar
deploy --environment staging --version 2.5.0
deployment status
```

Command lines run in order. If a later command depends on the outcome of an earlier one, order them explicitly and define how failures are handled. Do not put passwords or tokens directly into scripts, as files may be stored in repositories, backups, or logs.

If a script needs another configuration file, pass its path according to that command's contract. To avoid depending on the working directory, use an absolute path or configure a root data directory that all commands follow.

## 7. Script Path vs. Paths Inside the Script

Suppose the deployment layout is:

```text
/opt/task-cli/
  app.jar
  scripts/
    deploy.shell
  config/
    staging.yml
  data/
    exports/
```

If the process runs with working directory `/opt/task-cli`, the script can invoke a command with the relative path `config/staging.yml`. However, if an operator runs the JAR from `/tmp`, the command will look for `/tmp/config/staging.yml` unless the application explicitly applies a different base directory.

The directory of the script file itself does not automatically become the working directory for commands inside the file. If you want relative paths inside a script to resolve relative to the script's directory, the application must actively design that convention: for example, a custom script runner passing the script base directory into context or requiring commands to accept an explicit root parameter.

An easy-to-operate convention is configuring `app.data-directory` or `app.workspace`, normalizing it into an absolute `Path` at startup, and having every command use a shared service to resolve files under that directory.

## 8. Checking Files and Directories Before Reading or Writing

The `Files` class provides operations for checking and creating directories:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path script = Path.of("scripts", "deploy.shell")
        .toAbsolutePath()
        .normalize();

if (!Files.exists(script)) {
    throw new IllegalArgumentException("Script not found: " + script);
}
if (!Files.isRegularFile(script)) {
    throw new IllegalArgumentException("Path is not a regular file: " + script);
}
if (!Files.isReadable(script)) {
    throw new IllegalArgumentException("No read permission for script: " + script);
}

Path outputDirectory = Path.of("data", "exports");
Files.createDirectories(outputDirectory);
```

`Files.createDirectories` creates any missing parent directories and does not throw an error just because the directory already exists. When writing a file, check the parent directory and write permission; when reading, check that the file exists, is a regular file, and is readable. These checks help report errors early, but read/write operations must still catch and handle `IOException` because files or permissions can change after the check.

## 9. Restricting Paths Within a Workspace

If a command is only allowed to read scripts inside a specific directory, do not validate with `String.startsWith`. String comparison can mistakenly treat `/workspace/scripts-old` as a child of `/workspace/scripts`. Use `Path` component-by-component and resolve symbolic links when the file already exists.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path allowedRoot = Path.of("/opt/task-cli/scripts").toRealPath();
Path requested = allowedRoot.resolve(userSuppliedName).normalize();

if (!requested.startsWith(allowedRoot)) {
    throw new IllegalArgumentException("Script is outside the allowed directory.");
}

Path realScript = requested.toRealPath();
if (!realScript.startsWith(allowedRoot)) {
    throw new IllegalArgumentException("Script points outside the allowed directory.");
}
if (!Files.isRegularFile(realScript) || !Files.isReadable(realScript)) {
    throw new IllegalArgumentException("Script is not a readable file.");
}
```

`normalize()` lexically prevents paths like `../secret.txt` from escaping the root; `toRealPath()` helps detect symbolic links pointing outside the root. If the application writes a new file, the target file may not exist yet, so verify the real parent directory first before resolving the file name. In environments where multiple processes may modify symlinks concurrently, design file permissions and safe file-opening operations to avoid race conditions.

## 10. Text File Encoding

Files store bytes; Java processes text as characters. A charset defines how bytes are decoded into characters when reading and how characters are encoded into bytes when writing. If a file is saved as UTF-8 but read by a program using a different charset, accented Vietnamese characters can become corrupted.

For scripts, YAML, JSON, CSV, and text configuration files, standardize on UTF-8. Do not rely on the machine's default charset or legacy constructors that may use the platform default, such as `FileReader`/`FileWriter` without an explicit charset.

In Java NIO:

- `Files.newBufferedReader(path)` reads UTF-8.
- `Files.readString(path)` reads UTF-8 starting in Java 11.
- You can specify a charset explicitly using the overloads that accept `Charset`.
- When writing, use `Files.newBufferedWriter(path, StandardCharsets.UTF_8, ...)` or `Files.writeString(..., StandardCharsets.UTF_8, ...)`.

The Java documentation confirms that the no-charset overloads of `Files.newBufferedReader` and `Files.readString` use UTF-8. <Link url="https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html" title="Java 17 — Files API"/>.

Spring Shell's built-in `script` documentation describes how to specify the file, commands per line, and comments, but does not publish a uniform charset guarantee across all release branches. Therefore, do not infer that built-in `script` always reads UTF-8 simply because Java NIO has UTF-8 default APIs. If a script contains Vietnamese or non-ASCII characters, test it with the exact Spring Shell release you are using; if the application reads scripts itself, specify `StandardCharsets.UTF_8` as shown in the examples below.

## 11. Reading and Writing UTF-8 with `Files`

For small files, you can read the entire content:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path configFile = Path.of("config", "staging.yml");
String content = Files.readString(configFile, StandardCharsets.UTF_8);
```

For large files or line-by-line processing, use `BufferedReader`:

```java
import java.io.BufferedReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path configFile = Path.of("config", "staging.yml");
try (BufferedReader reader = Files.newBufferedReader(
        configFile, StandardCharsets.UTF_8)) {
    String line;
    int lineNumber = 0;
    while ((line = reader.readLine()) != null) {
        lineNumber++;
        processLine(lineNumber, line);
    }
}
```

`processLine` is an application-defined method for processing each line; replace it with the command's configuration-reading or record-processing logic.

When writing, explicitly specify the charset and file-opening policy:

```java
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path report = Path.of("data", "exports", "deployment-report.txt");
Files.createDirectories(report.getParent());

try (BufferedWriter writer = Files.newBufferedWriter(
        report,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE)) {
    writer.write("Deployment succeeded");
    writer.newLine();
}
```

`TRUNCATE_EXISTING` erases existing content before writing. If you want to append to the end of the file, use `APPEND` and decide explicitly whether `CREATE` is needed when the file does not exist yet. Do not use overwrite mode on important files without an appropriate backup or atomic write strategy.

## 12. BOM, Line Endings, and Vietnamese Characters

UTF-8 does not require a byte order mark (BOM). Some editors may save UTF-8 files with a BOM; when decoded as standard UTF-8, the BOM character can appear at the start of the string as `\uFEFF`. If a parser does not handle this character, the first command in the script may be misidentified.

Recommendations:

- Save scripts as UTF-8 without BOM if the parser does not advertise BOM support.
- If receiving files from external sources, inspect the first character and handle BOM explicitly.
- Use a terminal font that supports Vietnamese; correct file encoding alone does not guarantee the terminal renders glyphs properly.
- Keep LF or CRLF line endings consistent within the same repository.
- Check that the final line ends with a newline if tools process line-by-line.

`BufferedReader.readLine()` reads lines ending in LF, CRLF, or CR and strips the line-ending characters from the returned string. If the application needs to preserve original line endings when writing content back, do not use `readLine()` as a round-trip because it does not retain the line separator.

## 13. `classpath:` Resources Differ from File Paths

A resource placed in `src/main/resources` is normally packaged inside the JAR. When running from an IDE, the resource may look like a file in the build directory; when running the JAR, the resource may reside inside an archive and have no corresponding filesystem path.

Therefore, you should not convert every `classpath:` resource into a `File` or `Path`. Use Spring `Resource` to read resources:

```java
import java.io.IOException;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.stream.Collectors;
import org.springframework.core.io.Resource;
import org.springframework.core.io.ResourceLoader;
import org.springframework.stereotype.Component;

@Component
public class ScriptTemplateLoader {

    private final ResourceLoader resourceLoader;

    public ScriptTemplateLoader(ResourceLoader resourceLoader) {
        this.resourceLoader = resourceLoader;
    }

    public String loadTemplate() throws IOException {
        Resource resource = resourceLoader.getResource(
                "classpath:scripts/bootstrap.shell");
        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(resource.getInputStream(), StandardCharsets.UTF_8))) {
            return reader.lines().collect(Collectors.joining(System.lineSeparator()));
        }
    }
}
```

`Resource` can represent a classpath entry, file, or other source; `getInputStream()` is the general way to read it. For files that users can edit, use a filesystem path outside the JAR. For read-only template scripts, `classpath:` helps package them with the application. Built-in `script` only supports the resource forms documented by the version in use; Spring Shell 4.0.4 documents `classpath:` and `file:` in the `--file` option.

## 14. Testing Scripts Across Multiple Working Directories

A test run from the project directory can hide path bugs. Test the same JAR and the same script from multiple different working directories:

| Scenario | What to verify |
| --- | --- |
| Running from the project root | Convention-based relative paths work |
| Running from another directory | No accidental dependency on the project location |
| Running in the IDE | Working directory matches the Run/Debug configuration |
| Running the executable JAR | External files outside the JAR are located properly |
| Running in a container | `WORKDIR` and volume mounts match configuration |
| Paths with spaces or Unicode | Parser and filesystem accept the path properly |
| UTF-8 file with Vietnamese | Content reads with proper accents and no replacement characters |
| File with BOM | Parser does not mistake BOM for the first character of the command |
| CRLF/LF files | Script is read line-by-line properly |

When testing the built-in `script` command, use the exact syntax of the running Spring Shell version. Test the first command, a command with a relative path, a `//` comment, and a command containing Vietnamese values. On Spring Shell 3.4.3, also test line continuation if the script uses a trailing `\\` at the end of a line.

## 15. Common Errors

| Symptom | Cause | How to resolve |
| --- | --- | --- |
| Runs in IDE but JAR cannot find the file | Different working directories | Print `user.dir`, configure the working directory, or use an explicit base directory |
| Script file cannot be opened | Using a relative path when the version requires an absolute path | Check the exact version's documentation and pass an absolute path |
| `classpath:` reported as not a file | Treating a Spring Resource as a filesystem path | Use the Resource API or a built-in `script` command that supports resources in that version |
| Command inside script cannot find config | Relative path is resolved against the process working directory | Use an absolute path or configure a workspace root |
| File name with spaces gets split | Option value is not quoted | Wrap the entire path in quotes suitable for the parser |
| Vietnamese text turns into garbled characters | Reading charset and saving charset differ | Standardize on UTF-8 and specify `StandardCharsets.UTF_8` |
| First command is not recognized | File has an unhandled UTF-8 BOM | Save as UTF-8 without BOM or strip BOM explicitly |
| Script behaves differently between Windows and Linux | Assuming path separators, file permissions, or line endings | Use `Path`, check permissions, and test on the target environment |
| Output file cannot be written | Parent directory does not exist or lacks permission | Call `Files.createDirectories` and check write permission |
| Path escapes the workspace | Only checking strings or ignoring `..`/symlinks | Use `Path.normalize`, `startsWith`, and `toRealPath` |

## 16. Comprehensive Hands-On Exercise

Create a CLI that runs a deployment script and reads a UTF-8 configuration file:

1. Create `scripts`, `config`, and `data/exports` directories in the workspace.
2. Create `scripts/deploy.shell` containing comments, a configuration-check command, a deployment command, and a status command.
3. Run the script using the built-in `script` command with the exact syntax for the Spring Shell version in your project.
4. Print `user.dir` and test running the JAR from the project root directory and then from a different directory.
5. Use `Path.resolve` to construct paths to the configuration file and report directory.
6. Read the configuration using `Files.newBufferedReader(..., UTF_8)` and write the report using `Files.newBufferedWriter(..., UTF_8, ...)`.
7. Put some accented Vietnamese content in the configuration file; verify there are no encoding errors.
8. Test UTF-8 files with BOM, CRLF, and LF; record the parser behavior of the running version.
9. Add validation so every script must stay within the allowed workspace, including checking symbolic links if needed.
10. Write a README documenting the working directory, directory layout, `script` syntax, charset, and example commands on Windows/macOS/Linux.

## 17. Completion Criteria

| Competency | Criterion |
| --- | --- |
| Working directory | Identify and diagnose `user.dir` across IDE, terminal, and container |
| Path | Use `Path.resolve`, `normalize`, `toAbsolutePath` instead of string concatenation |
| Spring Shell script | Know version-specific syntax and path/resource capabilities |
| Filesystem | Check files, directories, read/write permissions, and create directories |
| Encoding | Explicitly read and write UTF-8 |
| Script format | Understand comments, line endings, and version differences in line continuation |
| Resource | Distinguish `classpath:` resources from filesystem paths |
| Path safety | Confine paths within a workspace using `Path` and real paths |
| Testing | Run from multiple working directories and verify Vietnamese text |

## References

- [Spring Shell 3.4.3 — Script](https://docs.spring.io/spring-shell/reference/3.4/commands/builtin/script.html)
- [Spring Shell 4.0.3 — Script](https://docs.spring.io/spring-shell/reference/commands/builtin/script.html)
- [Spring Shell 4.0.4 — Script and Spring Resource](https://docs.spring.io/spring-shell/reference/commands/builtin/script.html)
- [Java 17 — `Path` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html)
- [Java 17 — `Files` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html)
- [Spring Framework — Resource abstraction](https://docs.spring.io/spring-framework/reference/core/resources.html)
