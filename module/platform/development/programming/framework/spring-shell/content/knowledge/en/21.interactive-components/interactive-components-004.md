# PathInput for Paths and Validation Conditions

Many commands need the user to select a source file, a working directory, or a destination path. If you only ask for a string input, the application has to convert the string into a `Path` itself and explain errors when the path is wrong. Spring Shell 3.x provides the `PathInput` component to prompt for a path in the terminal and return a `java.nio.file.Path` object.

`PathInput` collects paths through an interactive UI and displays path-related information. After receiving the result, the application still needs to validate business conditions: whether the file exists, is a regular file, is readable, whether the destination directory is writable, or whether the path is within an allowed region.

## 1. What is PathInput?

`PathInput` is a built-in component in the `org.springframework.shell.component` package. This component extends `AbstractTextComponent<Path, PathInput.PathInputContext>`, so its result value has type `Path` instead of `String`.

Key parts:

| Component | Role |
|---|---|
| `PathInput` | Displays the prompt and reads the path |
| `PathInput.PathInputContext` | Stores the input, `Path` result, and component message |
| `setPathProvider(Function<String, Path>)` | Configures how the input string is converted to a `Path` |
| `ResourceLoader` | Provides resources and templates for the component |
| `TemplateExecutor` | Executes the component's display template |

`PathInput` is suitable when you need to prompt the user to enter a path. If you need to scan a directory, search by expression, and choose a result from a list, see the `PathSearch` component.

## 2. Creating PathInput in a command

In the Spring Shell 3.x command annotation model, you can extend `AbstractShellComponent` to access the terminal, resource loader, and template executor:

~~~java
import java.nio.file.Path;

import org.springframework.shell.component.PathInput;
import org.springframework.shell.standard.AbstractShellComponent;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class PathCommands extends AbstractShellComponent {

    @ShellMethod(key = "component path input", value = "Enter a path")
    public String pathInput() {
        PathInput component = new PathInput(getTerminal(), "Enter path");
        component.setResourceLoader(getResourceLoader());
        component.setTemplateExecutor(getTemplateExecutor());

        PathInput.PathInputContext context =
                component.run(PathInput.PathInputContext.empty());

        Path path = context.getResultValue();
        return "Entered path: " + path;
    }
}
~~~

Basic workflow:

1. Create the component with the current terminal and prompt name.
2. Attach Spring Shell's `ResourceLoader` and `TemplateExecutor`.
3. Create an empty context with `PathInputContext.empty()`.
4. Call `run(context)` to display the prompt and read input.
5. Retrieve the path using `context.getResultValue()`.

The result is a `Path` object. You can use it directly with Java NIO such as `Files.exists(path)`, `Files.isDirectory(path)`, or `Files.isReadable(path)`.

## 3. Reading data from PathInputContext

`PathInputContext` extends `AbstractTextComponent.TextComponentContext<Path, PathInputContext>`. Key properties include:

| Method | Meaning |
|---|---|
| `getInput()` | String the user is typing or has typed |
| `getResultValue()` | Result of type `Path` |
| `getName()` | Prompt name |
| `getMessage()` | Current message |
| `getMessageLevel()` | Message level: INFO, WARN, or ERROR |
| `setMessage(message, level)` | Attaches a message and severity level |

Example reading the result and handling the case where no path is present:

~~~java
PathInput.PathInputContext context =
        component.run(PathInput.PathInputContext.empty());

Path path = context.getResultValue();
if (path == null) {
    return "No path selected.";
}

return "Received: " + path.toAbsolutePath().normalize();
~~~

`getInput()` is useful when you need to inspect the raw string, while `getResultValue()` is the value already converted by the component into a `Path`. In business logic, prefer using the `Path` result.

## 4. Customizing path resolution

`PathInput` provides `setPathProvider(Function<String, Path>)` so the application can customize how a raw string is converted into a `Path` object. For example, if the application wants to support a leading `~` to represent the home directory:

~~~java
import java.nio.file.Path;
import java.nio.file.Paths;

PathInput component = new PathInput(getTerminal(), "Source file");
component.setResourceLoader(getResourceLoader());
component.setTemplateExecutor(getTemplateExecutor());
component.setPathProvider(rawPath -> {
    String expanded = rawPath;
    if (rawPath.startsWith("~")) {
        expanded = System.getProperty("user.home")
                + rawPath.substring(1);
    }
    return Paths.get(expanded).toAbsolutePath().normalize();
});
~~~

`setPathProvider` is an extension point for customizing path resolution. It does not automatically verify file existence, check read/write permissions, or enforce application security rules. Those conditions must be checked after receiving the result.

If the application does not need custom resolution rules, use the default path resolution. Do not normalize or rewrite paths according to a custom rule if users need to preserve relative paths.

## 5. Checking that a source file exists and is readable

`PathInput` reads a path; Java NIO provides the actual checks. For example, a command needs an existing and readable CSV file:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

private boolean isReadableRegularFile(Path path) {
    return path != null
            && Files.isRegularFile(path)
            && Files.isReadable(path);
}
~~~

Meaning of each condition:

- `Files.exists(path)` checks whether the path exists at the time of inspection.
- `Files.isRegularFile(path)` confirms the path points to a regular file.
- `Files.isDirectory(path)` confirms the path points to a directory.
- `Files.isReadable(path)` checks whether the current process can read it.
- `Files.isWritable(path)` checks whether the current process can write to it.
- `Files.isExecutable(path)` checks whether the current process can execute it.

`Files.isRegularFile` and similar check methods normally return `false` when the path does not exist or attributes cannot be determined. If you need the detailed I/O cause, use operations like `Files.readAttributes` or open the file and handle `IOException`.

## 6. Requirements differ for source files and destination directories

Validity conditions depend on how the path is used. You should not apply the same check to every scenario.

| Purpose | Conditions to Check |
|---|---|
| Reading a source file | File exists, is a regular file, and is readable |
| Reading a directory | Exists, is a directory, and contents can be listed if needed |
| Writing a new file | Parent directory exists and is writable |
| Overwriting a file | Destination file if existing must be the right type and writable; parent directory must also be writable |
| Running a program | File exists, is a suitable file, and has execute permission |

Example checking a source file:

~~~java
private Path requireReadableFile(Path input) {
    Path path = input.toAbsolutePath().normalize();

    if (!Files.isRegularFile(path)) {
        throw new IllegalArgumentException(
                "Path is not a regular file: " + path);
    }
    if (!Files.isReadable(path)) {
        throw new IllegalArgumentException(
                "No permission to read file: " + path);
    }
    return path;
}
~~~

Example checking a destination directory:

~~~java
private Path requireWritableDirectory(Path input) {
    Path path = input.toAbsolutePath().normalize();

    if (!Files.isDirectory(path)) {
        throw new IllegalArgumentException(
                "Destination directory does not exist: " + path);
    }
    if (!Files.isWritable(path)) {
        throw new IllegalArgumentException(
                "No permission to write to directory: " + path);
    }
    return path;
}
~~~

`Files.isWritable` is a point-in-time check when called. It does not guarantee that a subsequent write operation will succeed; the disk could fill up, permissions could change, or another process could replace the file.

## 7. Requiring an output file path

An output file might not exist yet. Therefore, you cannot require `Files.exists(output)` as you would for a source file.

A common validation approach:

~~~java
private Path requireWritableOutput(Path input) {
    Path output = input.toAbsolutePath().normalize();
    Path parent = output.getParent();

    if (parent == null || !Files.isDirectory(parent)) {
        throw new IllegalArgumentException(
                "Parent directory of the output file does not exist.");
    }
    if (!Files.isWritable(parent)) {
        throw new IllegalArgumentException(
                "No permission to write to the destination directory.");
    }
    if (Files.exists(output)
            && (!Files.isRegularFile(output) || !Files.isWritable(output))) {
        throw new IllegalArgumentException(
                "Existing output file is not writable: " + output);
    }
    return output;
}
~~~

After the check, you must still catch `IOException` when actually creating or writing the file:

~~~java
try (var writer = Files.newBufferedWriter(output)) {
    writer.write("report content");
} catch (IOException ex) {
    throw new IllegalStateException(
            "Unable to write output file: " + output, ex);
}
~~~

Pre-checking helps provide friendly error messages. The actual file-open operation is the final confirmation that the operating system permits writing.

## 8. Re-prompting the user when the path is invalid

`PathInput` does not declare a dedicated validator property like some form frameworks. A simple approach is to run the component, check the result, and display a message before asking again:

~~~java
private Path askForReadableFile() {
    PathInput component = new PathInput(
            getTerminal(), "Enter source file");
    component.setResourceLoader(getResourceLoader());
    component.setTemplateExecutor(getTemplateExecutor());

    while (true) {
        PathInput.PathInputContext context =
                component.run(PathInput.PathInputContext.empty());
        Path path = context.getResultValue();

        if (path == null) {
            return null;
        }
        if (Files.isRegularFile(path) && Files.isReadable(path)) {
            return path.toAbsolutePath().normalize();
        }

        System.out.println(
                "File does not exist, is not a regular file, or is not readable. Please try again.");
    }
}
~~~

The loop keeps validation rules in the application. If the user exits the component or produces no result, the command can take an alternate exit branch instead of continuing with a null value.

For messages that should appear right inside the component UI, the context supports `setMessage(message, MessageLevel)`. You can use a custom renderer or template to present the message and state. However, validation logic is still defined by the application.

## 9. Using ComponentFlow for multiple paths

When you need to enter a source file and a destination directory in the same wizard, `ComponentFlow` helps connect multiple components into a flow. `ComponentFlow.Builder` provides `withPathInput(id)`; `PathInputSpec` supports name, default value, renderer, pre/post handlers, and a `next` function to pick the next component.

Example flow prompting for a source file, validating it, and then prompting for a destination directory:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.shell.component.support.AbstractTextComponent.TextComponentContext.MessageLevel;

class ImportWizard {

    @Autowired
    private ComponentFlow.Builder componentFlowBuilder;

    public void run() {
        ComponentFlow flow = componentFlowBuilder.clone().reset()
                .withPathInput("source")
                    .name("Source file")
                    .next(context -> {
                        Path path = context.getResultValue();
                        if (path != null
                                && Files.isRegularFile(path)
                                && Files.isReadable(path)) {
                            return "destination";
                        }
                        context.setMessage(
                                "Select an existing regular file that is readable.",
                                MessageLevel.ERROR);
                        return "source";
                    })
                    .and()
                .withPathInput("destination")
                    .name("Destination directory")
                    .next(context -> {
                        Path path = context.getResultValue();
                        if (path != null
                                && Files.isDirectory(path)
                                && Files.isWritable(path)) {
                            return null;
                        }
                        context.setMessage(
                                "Select an existing directory that is writable.",
                                MessageLevel.ERROR);
                        return "destination";
                    })
                    .and()
                .build();

        ComponentFlow.ComponentFlowResult result = flow.run();
        Path source = result.getContext().get("source", Path.class);
        Path destination = result.getContext().get("destination", Path.class);

        // Continue import processing once both paths are valid.
    }
}
~~~

In the example, `next` receives the context of the PathInput that just ran:

- If the source file is valid, return id `destination` to move to the next step.
- If invalid, attach an ERROR-level message and return id `source` to ask for input again.
- For the destination directory, only finish the flow when the directory exists and is writable.
- Returning `null` stops the flow.

`ComponentFlowResult.getContext()` returns the shared context. Each component saves its result under its id; you can retrieve it with an explicit type via `get("source", Path.class)`. Result storage is enabled by default in `PathInputSpec`, though it can be adjusted with `storeResult(boolean)`.

## 10. Choosing PathInput or PathSearch?

Spring Shell 3.x has two path-related components:

| Component | Interaction Style | Appropriate Scenario |
|---|---|---|
| `PathInput` | User types a path | Entering a known file or directory |
| `PathSearch` | Scans a base directory, searches by expression, and chooses from a result list | User does not know the exact file name or wants to browse results |

`PathSearch` accepts a base directory and an optional search expression. `PathSearchConfig` allows limiting the number of paths searched/displayed and configuring search direction, case sensitivity, or string normalization.

Example:

~~~java
import org.springframework.shell.component.PathSearch;

PathSearch.PathSearchConfig config =
        new PathSearch.PathSearchConfig();
config.setMaxPathsShow(5);
config.setMaxPathsSearch(100);
config.setSearchForward(true);
config.setSearchCaseSensitive(false);
config.setSearchNormalize(false);

PathSearch component =
        new PathSearch(getTerminal(), "Search file", config);
component.setResourceLoader(getResourceLoader());
component.setTemplateExecutor(getTemplateExecutor());

PathSearch.PathSearchContext context =
        component.run(PathSearch.PathSearchContext.empty());
Path selected = context.getResultValue();
~~~

`PathSearch` is well-suited for discovery and choosing from results. After selection, you still need to check access permissions and business conditions just as with `PathInput`.

## 11. Restricting and protecting paths

Converting a string into a `Path` does not mean that path is safe. When a command only permits operations within a root directory, you must inspect the path after normalizing and resolving symbolic links.

For example, with an existing source file:

~~~java
Path allowedRoot = configuredRoot.toRealPath();
Path candidate = input.toRealPath();

if (!candidate.startsWith(allowedRoot)) {
    throw new SecurityException(
            "Path is outside the allowed directory.");
}
~~~

`normalize()` only removes redundant segments such as `.` and `..` from the path representation. It does not resolve symbolic links. `toRealPath()` requires the path to exist and returns the filesystem-resolved path, making it suitable for verifying source files.

For output files that do not exist yet, verify the parent directory with `toRealPath()` and ensure that directory lies under the allowed root directory. If the destination file already exists, also verify the file's real path to prevent symbolic links from pointing outside the permitted area.

Do not rely on a single `Files.isWritable` check to guarantee subsequent operations succeed. Permissions and file state can change between the check and opening the file. Always catch I/O errors at read or write time.

## 12. Common error handling

| Symptom | Cause | How to Fix |
|---|---|---|
| `getResultValue()` returns `null` | User exited or did not complete input | Handle cancellation branch before calling file APIs |
| Path converts cleanly but file does not exist | Only resolved string into `Path` | Check `Files.exists` or specialized check |
| Accidentally picked a directory instead of a file | Only checked existence | Use `Files.isRegularFile` |
| File exists but cannot be read | Process lacks read permission | Check `Files.isReadable` and handle `IOException` |
| Destination directory exists but cannot be written | Write permission or filesystem policy denies it | Check `Files.isWritable` and catch errors on file creation |
| Relative path points to the wrong place | Current working directory differs from expected | Display absolute path and normalize when appropriate |
| Path escapes root directory | Used `..` or symbolic links | Check `toRealPath` and `startsWith` against root |
| Flow does not proceed to the next step | `next` returns wrong id or nonexistent id | Use an id matching the one declared in `withPathInput` |
| Flow terminates early | `next` returns `null` or invalid id | Only return `null` when you want to end the wizard |
| Component does not render properly in tests | Test does not supply a suitable interactive terminal | Use Spring Shell's terminal test harness and verify TTY |

## 13. Practice exercise

Build an `import-data` command with two inputs:

- The source CSV file must exist, be a regular file, and be readable.
- The destination directory must exist and be writable.

Requirements:

1. Create `PathInput` for the source file and destination directory.
2. Attach `ResourceLoader` and `TemplateExecutor` to each component.
3. Obtain the `Path` result from `PathInputContext`.
4. Validate the source file with `Files.isRegularFile` and `Files.isReadable`.
5. Validate the destination directory with `Files.isDirectory` and `Files.isWritable`.
6. If the input is invalid, clearly inform which condition failed and prompt again.
7. Run the import only after both paths are valid.
8. Add real-path checking if the application restricts access within a root directory.

Test these cases:

| Input | Expected Result |
|---|---|
| Valid CSV file and writable directory | Proceed with import |
| File does not exist | Re-prompt for source file |
| Path points to a directory instead of a file | Report that source file must be a regular file |
| Unreadable file | Report read permission error |
| Destination directory does not exist | Re-prompt for directory |
| Unwritable destination directory | Report write permission error |
| Path lies outside the allowed root | Reject operation |

Once finished, be able to explain the difference between resolving a string into a `Path` and verifying that a path meets business conditions.

## References

- [Spring Shell 3.4 – Path Input](https://docs.spring.io/spring-shell/reference/3.4/components/ui/pathinput.html)
- [Spring Shell 3.4 API – PathInput](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/PathInput.html)
- [Spring Shell 3.4 API – PathInput.PathInputContext](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/PathInput.PathInputContext.html)
- [Spring Shell 3.4 – Path Search](https://docs.spring.io/spring-shell/reference/3.4/components/ui/pathsearch.html)
- [Spring Shell 3.4 – Flow Components](https://docs.spring.io/spring-shell/reference/3.4/components/ui/)
- [Spring Shell 3.4 API – PathInputSpec](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/PathInputSpec.html)
- [Spring Shell 3.4 API – ComponentFlow.ComponentFlowResult](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ComponentFlow.ComponentFlowResult.html)
- [Java API – Files](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html)
- [Java API – Path](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Path.html)
