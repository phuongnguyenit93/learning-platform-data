# Using `@argfile` to Manage Long Packaging Configurations and Quoting

`jpackage` creates an application image or installation package from a Java application and a runtime image. A real-world packaging command can include many paths, metadata fields, modules, launchers, JVM options, and `jlink` options. When commands become long, hard to review, or need to be reused in CI, move the arguments into a configuration file and invoke `jpackage @filename`.

Java 16 supported `@filename` in `jpackage`. This file contains options and their values; multiple argument files can be passed in a single invocation. This approach helps keep configuration reviewable in Git, though you still need to follow jpackage's tokenization and quoting rules accurately.

## 1. What Problem Does `@argfile` Solve?

Without a file, a command can become long and hard to read:

```powershell
jpackage --type app-image --name AcmeDesk --app-version 1.4.2 --vendor "Acme Corp" --input "build\package input" --main-jar "acme desk.jar" --main-class com.acme.Main --dest "build\dist" --icon "packaging\acme desk.ico" --java-options "-Dfile.encoding=UTF-8"
```

Put the arguments into `packaging.args` and run:

```powershell
jpackage '@packaging.args'
```

On Linux or macOS:

```bash
jpackage @packaging.args
```

In PowerShell, wrap `@packaging.args` in single quotes to pass the literal token to the native program. The argument file is read by jpackage and expanded into an argument list before processing options.

## 2. Basic Structure of an Argument File

Put each option and its value on separate lines. This is easier to review and reduces the chance of accidentally merging two values:

```text
# Application metadata
--type
app-image
--name
AcmeDesk
--app-version
1.4.2
--vendor
Acme Corporation

# Application source and output directory
--input
build/input
--main-jar
acme-desk.jar
--main-class
com.acme.Main
--dest
build/dist
```

Practical rules:

- Whitespace and newlines separate tokens.
- You can place an option and its value on the same line, though separate lines are usually easier to read.
- Use single quotes or double quotes to group a value containing spaces into a single token.
- Comment lines starting with `#` are allowed; put comments on their own lines.
- Do not append trailing `\` line continuations out of shell habit. Each line in the file is already part of the argument list.

A jpackage argument file is an argument file specifically for the packaging tool. Do not assume all rules of `java @argfile` apply identically to it.

## 3. Quoting Paths with Spaces

If a path contains spaces, wrap the entire value in a pair of quotes:

```text
--input
"build/package input"
--dest
"build/package output"
--main-jar
"Acme Desktop.jar"
```

jpackage receives each of these paths as a single argument. Without quotes, the parser may split the path at whitespace and treat the remainder as another option or value.

On Windows, when using backslashes inside a quoted value, escape backslashes according to command file rules:

```text
--input
"C:\Build Area\Acme\input"
--dest
"C:\Build Area\Acme\output"
--icon
"C:\Build Area\Acme\assets\app.ico"
```

Inside the file, each backslash needs to be written as two consecutive backslashes inside a quoted path; the parser restores a single backslash in the path after processing.

## 4. Two-Layer Quoting for `--arguments`

`--arguments` configures the default arguments passed to `main(String[] args)` when the user launches the application without passing custom arguments. If an application argument contains spaces, an inner layer of quotes must be preserved so the launcher produces a single element in the `args` array.

For example, to pass a single argument with the value `profile=desktop mode`:

```text
--arguments
"'profile=desktop mode'"
```

The outer double quotes group the entire value into one token for jpackage. The inner single quotes are preserved inside the value so the launcher treats the space-containing phrase as one argument. jpackage documentation also illustrates nesting single quotes inside double quotes or using escaped double quotes.

Multiple default arguments can be declared by repeating `--arguments`:

```text
--arguments
--mode
--arguments
"'desktop mode'"
--arguments
--config
```

When verifying the result, confirm the application receives the exact expected number of elements and exact contents of each element in `args`. Do not just look at the string printed in the terminal because a string with spaces could have been split into multiple arguments.

Note: default values from `--arguments` are used when the user does not pass arguments when running the launcher. If the user passes custom arguments, the launcher uses those arguments per jpackage's contract.

## 5. Two-Layer Quoting for `--java-options`

`--java-options` configures JVM options applied when the launcher starts the JVM. It does not pass arguments to `main()`. If a system property value contains spaces, preserve it as a single JVM option:

```text
--java-options
"'-Dapp.display-name=Acme Desktop'"
--java-options
-Dfile.encoding=UTF-8
--java-options
Xms256m
```

In this example, the first option contains a value with spaces; the inner quote layer keeps it as a single JVM argument. Options without spaces can be written directly. You can repeat `--java-options` to declare each option individually.

Do not confuse them:

| Option | Target Recipient |
| --- | --- |
| `--arguments` | Java application, via `main(String[] args)`. |
| `--java-options` | JVM, before the application begins running. |

If a JVM option must contain both quotes, slashes, or special characters, test on the exact target JDK and operating system and inspect the generated launcher configuration. Avoid guessing escape levels by copying a command verbatim from Bash to PowerShell or vice versa.

## 6. Quoting Values Containing Multiple Sub-Options

Some jpackage options take a string containing multiple sub-values. For instance, `--jlink-options` takes a list of options forwarded to `jlink`:

```text
--jlink-options
"--strip-debug --no-man-pages --no-header-files"
```

Here, the entire string is the value of one jpackage option; jpackage parses that string into options for jlink. Do not split sub-options into standalone jpackage options.

Similarly, `--module-path` can contain multiple paths separated by the platform's path separator. Use the separator for the operating system on which you are building:

| Operating System | Path Separator |
| --- | --- |
| Windows | `;` |
| Linux, macOS | `:` |

If a path component contains spaces, quote the full value and verify how jpackage accepts path lists on that platform.

## 7. Complete Configuration File Example

The following example creates an application image from a non-modular application. Suppose the input directory contains the main JAR and required dependencies:

```text
# Output type and metadata
--type
app-image
--name
AcmeDesk
--app-version
1.4.2
--vendor
Acme Corporation
--description
Acme desktop client

# Input and entry point
--input
"build/package input"
--main-jar
"Acme Desktop.jar"
--main-class
com.acme.desktop.Main

# Resources and output
--icon
"packaging/Acme Desktop.ico"
--dest
"build/package output"

# Runtime options
--java-options
-Dfile.encoding=UTF-8
--java-options
"'-Dapp.display-name=Acme Desktop'"
--arguments
"'--profile=desktop mode'"

# Runtime image options
--jlink-options
"--strip-debug --no-man-pages --no-header-files"

--verbose
```

Save the content as `packaging.args`. Run from the project root directory:

```powershell
jpackage '@packaging.args'
```

Or on Linux/macOS:

```bash
jpackage @packaging.args
```

In this example, `--main-jar` is a relative path inside the `--input` directory; the `--input`, `--icon`, and `--dest` paths are resolved relative to the packaging command's working directory. Adjust values to match your actual project layout.

## 8. Using Multiple Argument Files

jpackage allows using multiple `@filename` arguments in a single invocation. You can separate common configuration from platform-specific configuration:

```text
# common.args
--name
AcmeDesk
--app-version
1.4.2
--input
build/input
--main-jar
acme-desk.jar
--main-class
com.acme.Main
```

```text
# linux-image.args
--type
app-image
--dest
build/linux
```

Invoke both files:

```bash
jpackage @common.args @linux-image.args
```

The files are expanded in the order they appear on the command line. Keep each file responsible for a clear group of settings and avoid duplicating single-valued options unintentionally. Options documented as repeatable such as `--java-options`, `--arguments`, or `--add-modules` can be repeated as intended.

Do not treat `@file` as a recursive include mechanism. Pass all needed files directly on the command line instead of putting `@another.args` inside a configuration file expecting jpackage to expand it further.

## 9. Where Are Paths Resolved From?

Two kinds of paths must be distinguished:

1. **Path to the argument file:** `@packaging.args` is looked up relative to the working directory of the process running jpackage.
2. **Paths inside options:** paths such as `--input`, `--dest`, `--icon`, `--runtime-image`, and `--module-path` are typically absolute or relative to the current working directory, not automatically relative to the directory containing the argument file.

Example structure:

```text
project/
  packaging/
    packaging.args
  build/
    input/
      app.jar
```

If run from the `project` directory, the file can write `--input build/input`. If run from the parent directory, that relative value will point elsewhere. Therefore:

- Standardize on a consistent working directory in build scripts and CI.
- Or use absolute paths for critical paths.
- Document clearly in build docs where the command must be run from.
- Do not assume paths inside an argument file are resolved relative to that file itself.

Note that `--main-jar` for non-modular apps is a path relative to the input directory according to that option's contract.

## 10. Distinguishing `@argfile` from Other jpackage Configuration Files

`@argfile` contains command-line arguments for the `jpackage` command itself. Certain other options take files in their own format:

| Option | File Passed | Purpose |
| --- | --- | --- |
| `@packaging.args` | Argument file | Contains options and values for the jpackage command. |
| `--add-launcher` | Properties file | Configures an extra launcher, such as main class, arguments, or java-options. |
| `--file-associations` | Properties file | Configures extensions, MIME types, icons, and descriptions for file associations. |
| `--resource-dir` | Resource directory | Overrides jpackage templates, icons, or resources. |

Do not put `key=value` entries from a Properties file into `@argfile` expecting jpackage to automatically interpret it as launcher configuration. Inside the argument file, invoke the corresponding option and pass the path to the separate file.

## 11. Common Quoting Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Path is split into multiple tokens | Value contains spaces but is unquoted. | Wrap the entire path in a pair of quotes. |
| Windows path loses `\` | Backslash inside quoted value is treated as an escape by the parser. | Escape as `\` inside the file or use a tested path format. |
| `main()` receives multiple elements instead of one | Only outer quoting for jpackage, no quote layer preserved for launcher. | Use nested quoting for `--arguments`. |
| JVM option is split at spaces | `--java-options` value lacks proper two-layer quoting. | Use nested quoting and check launcher config. |
| File not found | `@filename` path is resolved from a different working directory than expected. | Run from the designated directory or pass an absolute path. |
| Unrecognized option | Option is unavailable in the active JDK version or package type. | Run `jpackage --help` with the exact target build JDK. |
| Second argument file is not expanded | Placed `@other.args` inside the first file expecting recursive includes. | Pass each `@file` directly on the command line. |
| Native package fails to build on another OS | jpackage does not support cross-platform packaging. | Build native package types on the target platform. |

## 12. Verifying Configuration Before Release

Do not rely solely on the command returning exit code 0. Check both the application image and launcher behavior:

1. Run `jpackage --version` and `jpackage --help` using the exact JDK used in the build.
2. Create an `app-image` first to verify packaging settings before building a native installer.
3. Use `--verbose` to view progress and sub-tool commands when diagnosing issues.
4. Verify that the input directory, main JAR, icon, runtime image, and output directory actually exist.
5. Inspect the generated launcher configuration file in the application image, especially the `ArgOptions` and `JavaOptions` sections.
6. Run the launcher without arguments to test default arguments.
7. Run the launcher with explicit arguments to confirm override behavior.
8. Check system properties and JVM options inside the application to verify quoting preserved space-containing values.
9. Only after the application image runs properly should you create an installation package suited to the target OS.

jpackage supports output types such as `app-image`, `exe`, `msi`, `rpm`, `deb`, `pkg`, and `dmg` depending on the platform. Each native format must be built on its corresponding platform; shared argument files do not turn jpackage into a cross-compiling installer tool.

## 13. Recommended Project Layout

A maintainable long-term organization:

```text
packaging/
  common.args
  windows.args
  linux.args
  macos.args
  launchers/
    diagnostics.properties
```

- `common.args` holds metadata, inputs, main entry point, and shared JVM options.
- Platform files hold package types, icons, resources, and platform-specific destinations.
- Properties files for secondary launchers are referenced via `--add-launcher`.
- The build script selects the right set of files and working directory.
- CI builds the application image or native package on a runner matching the platform.
- Review changes to argument files just like source code: check paths, quoting, new options, and launcher results.

Do not create one giant argument file holding every setting for every platform when paths and package types differ. Separating by responsibility helps catch conflicting configuration early and reduces the risk of building for the wrong platform.

## 14. Key Points to Remember

- `jpackage @filename` reads options from a file; Java 16 supports using multiple argument files.
- Put one option and one value per line to keep the file readable.
- Quote paths with spaces; for Windows paths inside quoted values, pay attention to escaping `\`.
- `--arguments` is for application arguments; `--java-options` is for the JVM.
- Values with spaces in those two options require nested quoting to preserve a single argument at the launcher layer.
- `--jlink-options` takes a string containing a list of sub-options.
- Relative paths are resolved from the command's working directory, not from the argument file's location.
- Pass multiple `@file` arguments directly on the command line; do not rely on recursive includes.
- `@argfile`, `--add-launcher` Properties files, and file association files are distinct configuration types.
- Verify with the exact JDK version, inspect launcher config, and test-run the application image before releasing an installer.

Use `@argfile` to turn long packaging commands into structured, reviewable, and reusable configuration. The key is keeping every option, path, and space-containing string as the exact token expected by jpackage and the launcher; testing the actual application image is the final confirmation step.

## References

- [The jpackage Command – Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jpackage.html)
- [Packaging Tool User's Guide – Java SE 16](https://docs.oracle.com/en/java/javase/16/jpackage/packaging-tool-user-guide.pdf)
- [Support Application Requirements – Java SE 16](https://docs.oracle.com/en/java/javase/16/jpackage/support-application-features.html)
- [The jpackage Command – Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html)
