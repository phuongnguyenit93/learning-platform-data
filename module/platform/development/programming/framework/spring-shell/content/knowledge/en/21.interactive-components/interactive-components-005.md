# PathSearch for Path Discovery Experiences

When a command requires the user to choose a file or directory, forcing them to type the entire path easily leads to typos and is hard to use in large directory trees. Spring Shell 3.x provides `PathSearch`, an interactive component that lets users enter a root directory, type a search expression, and pick a path from a list of results.

`PathSearch` returns a `java.nio.file.Path`. The component has configuration options to limit the number of paths scanned and displayed, toggle case-sensitive search, text normalization, and search direction. You can customize path resolution or supply a custom scanner to restrict the search scope according to application policy.

## 1. What problem does PathSearch solve?

Suppose an `import-config` command needs a YAML file. The user might otherwise have to remember a long path like:

```text
/workspace/customer-platform/config/environments/staging/application.yml
```

With `PathSearch`, the user enters a root directory to scan, adds a search keyword, and chooses one result. The component shows results in a single-item selector list, helping users find files by name without needing to type the exact full path.

Suitable scenarios:

- Choosing a configuration file to import or validate.
- Choosing a project directory to build or deploy.
- Finding log files, reports, or artifacts in a workspace.
- Choosing an input directory for a batch-processing command.
- Finding a file using a few characters from its name or path.

`PathSearch` is an interactive terminal component. It is not a file-search API for batch jobs and does not replace read/write permission checks in business services.

## 2. Path input and selection flow

Path search requires a base directory to scan and an optional search expression. The user enters the base path, followed by a space, and then enters the search keyword. Results are displayed in a single-select list.

Example input intent:

```text
/workspace/customer-platform config
```

Where:

- `/workspace/customer-platform` is the root directory to scan.
- `config` is the keyword used to filter results.
- The user selects a path from the result list.

You can start with only the base directory and narrow down by typing an expression afterward. The exact syntax of the input string, especially when directory names contain spaces, should be tested with the parser and Spring Shell version in use. Do not assume quotes in paths are handled like a standard command-line shell.

## 3. Using PathSearch in a Spring Shell 3.x command

In Spring Shell 3.x, `PathSearch` belongs to the `org.springframework.shell.component` package. A simple approach is to create the component inside a `@ShellComponent` extending `AbstractShellComponent`, and use the terminal, resource loader, and template executor provided by the superclass.

```java
import java.nio.file.Path;

import org.springframework.shell.component.PathSearch;
import org.springframework.shell.standard.AbstractShellComponent;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class ComponentCommands extends AbstractShellComponent {

    @ShellMethod(key = "component path search", value = "Search and select a path")
    public String pathSearch() {
        PathSearch component = new PathSearch(getTerminal(), "Select path");
        component.setResourceLoader(getResourceLoader());
        component.setTemplateExecutor(getTemplateExecutor());

        PathSearch.PathSearchContext context =
                component.run(PathSearch.PathSearchContext.empty());
        Path selected = context.getResultValue();

        if (selected == null) {
            return "No path selected.";
        }
        return "Selected path: " + selected;
    }
}
```

`run(...)` launches the search UI and returns the updated context. `getResultValue()` returns the selected `Path`. The example checks for `null` before using the result to handle cases where the user exits or selects nothing.

`setResourceLoader(...)` and `setTemplateExecutor(...)` supply the services needed for the component to load and render templates. This is the usage illustrated in the Spring Shell 3.4.3 documentation. <Link url="https://docs.spring.io/spring-shell/reference/3.4/components/ui/pathsearch.html" title="Path Search — Spring Shell 3.4.3"/>.

## 4. Configuring result counts and search behavior

`PathSearchConfig` controls the number of paths searched, the number of results displayed, and several options of the search algorithm.

```java
import org.springframework.shell.component.PathSearch;

PathSearch.PathSearchConfig config = new PathSearch.PathSearchConfig();
config.setMaxPathsShow(8);
config.setMaxPathsSearch(200);
config.setSearchForward(true);
config.setSearchCaseSensitive(false);
config.setSearchNormalize(false);

PathSearch component = new PathSearch(
        getTerminal(), "Select configuration file", config);
```

| Property | Effect | Usage Tip |
| --- | --- | --- |
| `maxPathsShow` | Limits the number of results shown in the list | Choose a reasonable number so users can browse easily |
| `maxPathsSearch` | Limits the number of paths included in the search pass | Reduces overhead on large directory trees |
| `searchForward` | Configures the search direction of the algorithm | Keep the default unless there is a special need |
| `searchCaseSensitive` | Enables/disables case sensitivity | Usually `false` for file names |
| `searchNormalize` | Enables/disables text normalization before matching | Useful when data contains Unicode character variants |

The two limits `maxPathsSearch` and `maxPathsShow` play different roles. The search limit controls how many candidates are processed; the display limit controls how many items appear in the list. Increasing both does not always improve the experience because it can increase scan time and make the list harder to pick from.

These properties are exposed via getters/setters on `PathSearch.PathSearchConfig`. <Link url="https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/PathSearch.PathSearchConfig.html" title="PathSearchConfig API — Spring Shell 3.4.3"/>.

## 5. Fuzzy and exact search

Spring Shell uses search algorithms inspired by `fzf`. Fuzzy search allows characters of the keyword to appear in order within the target name, even if they are not adjacent. Exact search is suitable when the user knows the exact substring that must appear.

Syntax examples from the Search Algorithms section:

| Expression | Match Type | Meaning |
| --- | --- | --- |
| `conf` | Fuzzy match | May match `config.yml` |
| `apcfg` | Fuzzy match | May match `application-config.yml` |
| `'application` | Exact match | Finds items containing the string `application` |

`FuzzyMatchV2Search` is a port of fzf's fuzzy algorithm aimed at fast matching. `ExactMatchNaive` performs straightforward exact matching. Syntax and algorithm selection are handled by Spring Shell; users do not need to write algorithms themselves for common cases.

When using fuzzy search, results may contain names that match loosely rather than as a contiguous substring. If a file name must contain an exact piece of text, use the exact syntax described in the documentation. <Link url="https://docs.spring.io/spring-shell/reference/3.4/appendices/techintro/searchalgorithm.html" title="Search Algorithms — Spring Shell 3.4.3"/>.

## 6. Customizing base path resolution

`PathSearch` has `setPathProvider(Function<String, Path>)`. The path provider takes the raw path string entered by the user and converts it into a `Path`. You can use this extension point to support aliases or normalize paths according to application conventions.

Example supporting the `~/` prefix to start from the home directory:

```java
import java.nio.file.Path;

// component created as in the section 3 example.
component.setPathProvider(rawPath -> {
    if (rawPath.startsWith("~/")) {
        return Path.of(System.getProperty("user.home"))
                .resolve(rawPath.substring(2))
                .toAbsolutePath()
                .normalize();
    }

    return Path.of(rawPath).toAbsolutePath().normalize();
});
```

A path provider only resolves how a string becomes a `Path`. It does not grant access permissions or prove the file is safe. After the user selects a result, the service must still check file existence, file type, and permissions per business rules.

The `setPathProvider` API accepts `Function<String, Path>` in `PathSearch` 3.4.3. <Link url="https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/PathSearch.html" title="PathSearch API — Spring Shell 3.4.3"/>.

## 7. Customizing the path scanner

When the default scanning approach is unsuitable, `PathSearchConfig` provides `setPathScanner(...)`. The API takes a `Supplier` returning a `BiFunction<String, PathSearchContext, PathScannerResult>`.

This extension point is appropriate when the application needs to:

- Search only within certain allowed directories.
- Skip build, cache, or hidden directories.
- Include only files with specific extensions in results.
- Limit scan depth or the number of inspected files.
- Use a custom data source instead of the default filesystem scanner.

The scanner receives the search expression and context, then returns a `PathScannerResult`. The result can contain a list of `ScoredPath`, directory count, file count, and a flag indicating whether filtering was applied. Each `ScoredPath` holds a `Path` along with a `SearchMatchResult`, allowing the component to sort and display match scores.

This is an advanced API. If you only need to alter the base path or normalize paths, `setPathProvider` is simpler. Only implement a custom scanner when you need to change the scope or collection algorithm; in that case, test speed, result ordering, and behavior when no matching items are found.

## 8. Context of PathSearch

`PathSearchContext` is the component's dedicated context. It extends `TextComponentContext<Path, ...>`, so you can read input, message, and the `Path` result value.

Key members:

| API | Meaning |
| --- | --- |
| `PathSearchContext.empty()` | Creates the initial context |
| `getInput()` | Gets the content the user is typing |
| `getResultValue()` | Gets the selected `Path` |
| `getPathViewItems()` | Gets the items currently used to render the result list |
| `getPathSearchConfig()` | Gets the current search configuration |
| `getMessage()` / `getMessageLevel()` | Gets the message and message level in the component |

The context also has `model` to inherit template variables from parent components. The PathSearch documentation describes `pathViewItems` and `model` as template variables. If customizing a renderer or template, read from the context instead of maintaining a separate result list that could diverge from the current selection.

## 9. Customizing how results are rendered

`PathSearch` has a constructor accepting a renderer of type `Function<PathSearchContext, List<AttributedString>>`; the component also inherits `setRenderer(...)` from `AbstractComponent`. Thus, you can customize how file names, directories, or extra details are shown.

A custom renderer can display:

- Path name and item type (file/directory).
- Path relative to the base directory.
- File size or modification time if the application needs it.
- Highlighting on the part of the name matching the search expression.
- A notice when there are no results or results are truncated.

Avoid performing heavy I/O inside the renderer because it may be invoked repeatedly as the user edits input or moves selection. If metadata like file size or modification time is needed, fetch it in the scanner and pass the required data through the context/model or cache it within the component run scope.

## 10. Validating results after user selection

`PathSearch` helps find and choose a `Path`; the command is responsible for confirming the selection is valid for the next operation.

Example accepting only YAML configuration files:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

private Path validateConfigFile(Path selected) throws IOException {
    if (selected == null) {
        throw new IllegalArgumentException("No configuration file selected.");
    }

    Path realPath = selected.toRealPath();
    if (!Files.isRegularFile(realPath)) {
        throw new IllegalArgumentException("Selected path is not a regular file.");
    }
    if (!Files.isReadable(realPath)) {
        throw new IllegalArgumentException("No permission to read the selected file.");
    }
    if (!realPath.getFileName().toString().endsWith(".yml")
            && !realPath.getFileName().toString().endsWith(".yaml")) {
        throw new IllegalArgumentException("Only YAML files are accepted.");
    }
    return realPath;
}
```

If the command only allows files under a workspace, verify the real path after resolving symbolic links:

```java
Path allowedRoot = Path.of("/workspace/config").toRealPath();
Path selectedRealPath = selected.toRealPath();

if (!selectedRealPath.startsWith(allowedRoot)) {
    throw new IllegalArgumentException("File is outside the allowed configuration directory.");
}
```

Comparing `Path` values after `toRealPath()` detects symbolic links pointing outside the root directory. Do not use `String.startsWith` on raw paths as a security check.

## 11. Allowing only files or only directories

PathSearch returns a `Path`; a command might need a file, a directory, or either. Check the item type after selection:

```java
import java.nio.file.Files;
import java.nio.file.Path;

if (Files.isDirectory(selected)) {
    // Handle directory
} else if (Files.isRegularFile(selected)) {
    // Handle regular file
} else {
    throw new IllegalArgumentException("Unsupported path type.");
}
```

If you want the suggestion list to contain only files or only directories, configure a custom scanner to filter up front. Post-selection validation is still necessary because the filesystem state can change between scanning and when the command uses the result.

## 12. Performance when searching large directory trees

Path searching can take time when the base directory contains many files, deep directory hierarchies, or network mounts. Several guidelines keep the experience responsive:

- Pick as specific a base directory as possible; do not scan an entire drive unnecessarily.
- Set `maxPathsSearch` appropriately for the data scale.
- Keep `maxPathsShow` moderate so the list is easy to scan.
- Use a custom scanner to skip `target`, `build`, `.git`, caches, and unrelated directories.
- Avoid reading individual file contents just to search by name.
- For network filesystems, impose time limits or scan bounds in a custom scanner.
- Do not perform network queries or slow metadata reads inside the renderer.

Limiting results speeds up the experience, though it can also prevent a target file from appearing among the processed candidates. If users cannot find a file, guide them to pick a narrower base directory or raise limits in a controlled manner.

## 13. PathSearch requires an interactive terminal

PathSearch is an interactive UI component using terminal/JLine. It fits when the user is in a shell and can type, browse a list, and select an item.

In scripts, CI, or non-interactive mode, do not invoke PathSearch and wait for user selection. Provide the path explicitly through an argument/option, for example:

```text
import-config --file /workspace/config/staging.yml
```

Then run the same validation service as the interactive command. This keeps the command automatable without depending on a keyboard or terminal.

## 14. Testing PathSearch

Testing should cover configuration, selection outcomes, and post-selection file validation.

| Scenario | What to Verify |
| --- | --- |
| Valid base directory | Component scans the chosen area properly |
| Nonexistent base directory | Displays an appropriate error and does not let the command proceed with an empty Path |
| No search expression | Result list matches default policy |
| Fuzzy expression | Finds names with characters matching in order |
| Exact expression | Returns only results containing the target substring |
| Case sensitivity | Behavior matches `searchCaseSensitive` |
| Unicode normalization | Behavior matches `searchNormalize` |
| Results exceeding limits | `maxPathsSearch` and `maxPathsShow` are enforced |
| User exits | Command handles the absence of `resultValue` |
| Wrong file type selected | Service rejects incompatible file/directory |
| Symbolic link escaping root | `toRealPath()` check rejects the path |
| Non-interactive terminal | Command automatically uses path option instead of opening PathSearch |

You can unit-test `PathProvider`, scanner, and validation logic. For the real input and selection experience, use integration tests with a pseudo-terminal or interactive terminal; also test paths with spaces, Unicode characters, and varying file permissions.

## 15. Common mistakes

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| Desired file missing from list | Wrong base directory or search limit too low | Pick the exact specific root and adjust `maxPathsSearch` |
| Keyword fails to find similar names | Using exact syntax or case-sensitive config | Use fuzzy expression, check `searchCaseSensitive` |
| Too many results | Base directory too broad or display limit too high | Narrow the root and reduce `maxPathsShow` |
| `~/...` path does not work | Path provider does not expand home alias | Configure `setPathProvider` |
| Command errors right after selection | Path changed, does not exist, or wrong type | Re-verify with `Files` before processing |
| User selects file outside workspace | Scanner does not restrict search area | Restrict scanner and verify real path in service |
| Component fails to run in CI | No interactive terminal | Accept path via argument/option |
| Slow search | Scanning too large a tree or I/O in renderer | Narrow base path, limit candidates, and optimize scanner |

## 16. Comprehensive practice exercise

Build an `import-config` command for users to select a YAML file in the workspace:

1. Create a `component path search` command using `PathSearch` and `AbstractShellComponent`.
2. Configure `maxPathsShow=8`, `maxPathsSearch=200`, case-insensitive search.
3. Let users search by approximate names like `stg yml` or an exact expression when the substring is known.
4. Use `setPathProvider` to support `~/` and normalize absolute paths.
5. Restrict the scanner to the `workspace/config` directory and skip build/cache directories.
6. After selection, verify the file exists, is readable, has a `.yml` or `.yaml` extension, and lies within the allowed root.
7. If the user exits without selecting, display a message and exit the command safely.
8. Add a `--file` option so scripts/CI can pass a path directly without opening the PathSearch UI.
9. Write unit tests for the path provider, scanner, and validation; test interactively in a terminal as well.

After finishing the exercise, you should be able to explain how the base path and search expression combine, how fuzzy search differs from exact search, how limits affect performance, and why `Path` must still be validated after user selection.

## 17. Completion criteria

| Competency | Criterion |
| --- | --- |
| Component usage | Create and run `PathSearch` from a Spring Shell 3.x command |
| Result handling | Read `Path` from `PathSearchContext.getResultValue()` |
| Configuration | Tune `maxPathsSearch`, `maxPathsShow`, and search options |
| Search syntax | Distinguish fuzzy match and exact match |
| Path provider | Normalize or map base paths per application convention |
| Scanner | Know when a custom path scanner is needed |
| Safety | Verify file type, permissions, and workspace root after selection |
| Performance | Bound search scope and candidate count |
| Automation | Provide a path option for scripts/non-interactive mode |
| Testing | Cover results, cancellation, limits, and invalid paths |

## References

- [Spring Shell 3.4.3 — Path Search](https://docs.spring.io/spring-shell/reference/3.4/components/ui/pathsearch.html)
- [Spring Shell 3.4.3 — `PathSearch` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/PathSearch.html)
- [Spring Shell 3.4.3 — `PathSearchConfig` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/PathSearch.PathSearchConfig.html)
- [Spring Shell 3.4.3 — `PathSearchContext` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/PathSearch.PathSearchContext.html)
- [Spring Shell 3.4.3 — `PathScannerResult` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/PathSearch.PathScannerResult.html)
- [Spring Shell 3.4.3 — Search Algorithms](https://docs.spring.io/spring-shell/reference/3.4/appendices/techintro/searchalgorithm.html)
- [Spring Shell 3.4.3 — `AbstractShellComponent` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/standard/AbstractShellComponent.html)
