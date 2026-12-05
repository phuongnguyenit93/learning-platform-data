# Text Encoding, Paths, and Execution Permissions Across Platforms

A Spring Shell application may run properly on a development machine yet fail once packaged and moved to another machine. Vietnamese text turns into garbled characters, script files fail to execute, paths split at spaces, or a launcher works on Linux but fails on Windows. These issues usually stem from differences across operating systems, terminals, encodings, line endings, and file permissions.

When distributing a CLI, text, paths, and execution permissions must be treated as part of the deployment contract. Configuration files must be read with an agreed encoding; paths must be parsed according to the filesystem and shell in use; and launchers must have line endings and execution permissions appropriate for the platform.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish between Unicode, UTF-8, code pages, BOM, and line endings.
- Choose consistent encodings for configuration files, data, and Java application output.
- Understand the default charset change from JDK 17 and earlier to JDK 18 and later.
- Distinguish file encoding from console and process stream encodings.
- Handle encoding differences between Windows PowerShell 5.1 and PowerShell 7+.
- Use Path and Files to construct cross-platform paths.
- Safely pass paths containing spaces and Unicode characters through shells and ProcessBuilder.
- Recognize relative, absolute, and UNC paths, reserved characters, and length limits.
- Configure line endings for shell scripts and Windows batch files.
- Manage the executable bit on Linux/macOS and file mode metadata in Git.
- Design appropriate launchers for Windows, Linux, and macOS.
- Verify artifacts after packaging, extraction, and execution on each operating system.

## 1. Three Commonly Confused Problem Categories

When a CLI reads files, accepts arguments, and prints results, at least three independent layers are involved:

| Layer | Example | Question to Answer |
|---|---|---|
| Text encoding | UTF-8, UTF-16LE, Windows-1258 | How are bytes in a file or stream decoded into characters? |
| Paths and arguments | C:\Tools\Support CLI\config.yml, /opt/support/config.yml | How do the OS and shell parse filenames and arguments? |
| Permissions and invocation | chmod +x, .cmd, .ps1, java -jar | Who can read/execute the file, and which program runs it? |

A UTF-8 file can still fail to run if the shell does not understand the launcher. A valid path can still be split into multiple arguments if quotes are missing. A script with valid contents can still be rejected due to a missing execute permission or a PowerShell policy block.

Therefore, when investigating distribution failures, identify which layer the error belongs to before changing system settings.

## 2. Unicode and UTF-8

Unicode is a character representation standard. UTF-8 is a way to encode Unicode code points into bytes. The same Vietnamese string can be represented as UTF-8 bytes; if a program decodes those bytes using a different code page, the content can turn into mojibake, i.e., a garbled character string.

For example, a configuration file:

~~~yaml
application:
  name: Customer Administration Tool
  welcome-message: Hello, Nguyễn Văn An!
~~~

If the file is saved as UTF-8 but a program reads it using Windows-1258 or another code page, Vietnamese diacritics can become corrupted. Conversely, if the file was actually saved in a legacy encoding while the program always assumes UTF-8, decoding can also fail.

For configuration and data artifacts shared across Windows, Linux, and macOS, standardize on UTF-8 unless a format or integrated system requires another encoding. Document the encoding in distribution notes so file producers and consumers follow the same convention.

### 2.1. What Is a BOM?

A Byte Order Mark (BOM) is a marker at the beginning of a file that can help identify the encoding or byte order. UTF-8 does not need a BOM to determine byte order. Many Unix tools and some parsers do not expect a BOM at the start of a file, especially when the file starts with syntax that carries meaning, such as a shebang.

Practical rules:

- Shared JSON, YAML, CSV, properties, and configuration data files: prefer UTF-8 without BOM unless the format or consumer requires otherwise.
- Shell scripts with a shebang: do not put a BOM before `#!`; the shebang must be at the very start of the file.
- PowerShell scripts that must support Windows PowerShell 5.1 and contain non-ASCII characters: use UTF-8 with BOM so PowerShell 5.1 detects the source encoding properly.
- PowerShell 7+ reads and writes UTF-8 without BOM by default in modern versions; still specify encoding explicitly in file generation workflows.

Do not choose a BOM simply because one editor displays Vietnamese properly. Check the final consumer that will read the file.

## 3. Java's Default Charset Changed in JDK 18

Before JDK 18, Java's default charset depended on the environment and OS configuration. On Windows, it was typically a locale-based code page; on macOS and Linux, it was typically UTF-8, except in certain locales.

Starting with JDK 18, under JEP 400, UTF-8 became the default charset of Java SE APIs across all operating systems. This makes read/write behavior based on the default charset more consistent, though it does not mean every I/O stream uses the same encoding.

| Java Platform | Default Charset |
|---|---|
| JDK 17 and older | Dependent on environment, locale, and configuration |
| JDK 18 and newer | UTF-8 by default |

Inspect runtime configuration:

~~~bash
java -XshowSettings:properties -version
~~~

Look for the `file.encoding` property in the output. On Windows, you can filter with `findstr`; on Linux/macOS, you can filter with `grep`.

Do not rely on the default charset for critical business files. Specify the charset explicitly in code so the application behaves consistently across different JDKs and environments.

Oracle documentation: [JDK 18 Release Notes — JEP 400](https://www.oracle.com/java/technologies/javase/18-relnote-issues.html), [Supported Encodings](https://docs.oracle.com/en/java/javase/18/intl/supported-encodings.html).

## 4. Specifying Encoding Explicitly in Java

Convenience APIs like FileReader, FileWriter, InputStreamReader, or PrintStream can fall back to the default charset if no encoding is specified. For data files, pass `StandardCharsets.UTF_8` explicitly.

Reading a file:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public List<String> readLines(Path path) throws IOException {
    try (BufferedReader reader =
            Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
        return reader.lines().toList();
    }
}
~~~

Writing a file:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public void writeReport(Path path, String report) throws IOException {
    try (BufferedWriter writer =
            Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
        writer.write(report);
    }
}
~~~

With JDK 11 and later, `Files.readString(Path)` and `Files.writeString(Path, CharSequence)` default to UTF-8. When you want to make the encoding contract explicit, use the overload taking a `Charset`:

~~~java
String content = Files.readString(path, StandardCharsets.UTF_8);
Files.writeString(path, content, StandardCharsets.UTF_8);
~~~

When working with byte arrays:

~~~java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
String decoded = new String(bytes, StandardCharsets.UTF_8);
~~~

Do not convert bytes to a `String` using a constructor without a charset if the data comes from a file or system with a known encoding.

### 4.1. File Encoding Differs from Console Encoding

An important distinction: Java's default charset is not necessarily the encoding used for the console. Java documentation states that `System.out` and `System.err` use the console charset when a console is present, via `Console.charset()` on runtimes that support that API.

Consequently, the following scenarios can occur:

- A UTF-8 file is read accurately, yet the terminal displays Vietnamese incorrectly.
- The terminal displays properly, yet exported files are corrupted because the writer uses a different encoding.
- Output redirected to a file has a different encoding than output displayed directly.
- A Java process receives data over a pipe from a program using a different code page.

When a Spring Shell command prints Vietnamese text, inspect the Java string, the shell writer, the terminal emulator, and how output is redirected. Do not change a file's encoding just because the terminal uses an unsuitable font or code page.

## 5. Encoding in Windows PowerShell and PowerShell 7

PowerShell exhibits significant differences between Windows PowerShell 5.1 and PowerShell 6+/7+.

| Environment | Typical Behavior |
|---|---|
| Windows PowerShell 5.1 | Default encodings across many cmdlets are inconsistent; scripts without a BOM may be read using the ANSI code page |
| PowerShell 6+ | UTF-8 without BOM is the default for many text operations |
| PowerShell 7.1+ | Provides explicit encoding names such as `utf8`, `utf8NoBOM`, and `utf8BOM` |

Windows PowerShell 5.1 can misinterpret a UTF-8 script without a BOM if it contains non-ASCII characters. When 5.1 support is required, save PowerShell scripts as UTF-8 with BOM. For data files shared across Java/Linux/macOS, continue using UTF-8 without BOM per the data contract; do not convert every file in the project to UTF-8 BOM just to satisfy a legacy PowerShell parser.

Example reading and writing files with PowerShell 7:

~~~powershell
$content = Get-Content -LiteralPath '.\config.yml' -Raw -Encoding utf8
Set-Content -LiteralPath '.\report.txt' -Value $content -Encoding utf8
~~~

Example compatible with Windows PowerShell 5.1 when writing a UTF-8 file with BOM:

~~~powershell
Set-Content -LiteralPath '.\script.ps1' -Value $scriptText -Encoding utf8
~~~

In PowerShell 5.1, the cmdlet `utf8` value produces UTF-8 with BOM. In PowerShell 7+, `utf8` is usually UTF-8 without BOM; if explicit control is needed, use `utf8BOM` or `utf8NoBOM` depending on the version.

Additional notes:

- In Windows PowerShell 5.1, `Out-File` and the `>` redirection operator often produce UTF-16LE.
- `Set-Content`/`Add-Content` for new files may use the ANSI code page if no encoding is specified.
- In PowerShell 7+, text output defaults to UTF-8 without BOM.
- File output encoding differs from the encoding used when PowerShell communicates over pipes with native programs; the `$OutputEncoding` variable partially controls this stream.

Microsoft documentation: [about_Character_Encoding — PowerShell 5.1](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding?view=powershell-5.1), [about_Character_Encoding — PowerShell 7](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding?view=powershell-7).

## 6. Terminal Encoding and Redirected Output

Terminal emulators, shells, and native programs may use different encoding conventions. Changing the terminal's code page does not modify the bytes of a configuration file, nor does it automatically alter the encoding Java uses when reading files.

When Vietnamese text renders incorrectly, check in this order:

1. Is the original string in the file or database intact?
2. Which charset does Java use to read the source?
3. Is the Java string valid before writing to output?
4. Which encoding is the shell/terminal using to receive and decode output?
5. Does the terminal font include glyphs for the characters being displayed?
6. If output is redirected to a file, which encoding does that file's consumer expect?

On Windows, the `chcp` command displays or changes the active console code page in `cmd.exe`. This is a console environment diagnostic tool, not a substitute for specifying UTF-8 in file I/O. Avoid putting global code page changes into a launcher unless you have verified they suit every program the launcher invokes.

## 7. Line Endings: LF and CRLF

A line ending is a byte sequence marking the end of a line:

| Type | Bytes | Common Platforms |
|---|---|---|
| LF | \n | Linux, macOS, Unix |
| CRLF | \r\n | Windows |

Most modern editors can read both types. However, scripts and command-line tools can be sensitive to line endings.

Shell scripts should use LF. If the first line has a shebang but the file uses CRLF, some Unix environments may read the CR character as part of the interpreter name and report an error such as `/bin/bash^M: bad interpreter`.

Windows batch files (`.bat`, `.cmd`) should generally use CRLF for compatibility with older Windows tools. PowerShell supports modern line endings, though repository conventions should be consistent.

## 8. Normalizing Line Endings with Git

Git can normalize line endings in the repository and convert them on checkout. Use a `.gitattributes` file to specify rules explicitly per script type:

~~~gitattributes
* text=auto
*.sh text eol=lf
*.bash text eol=lf
*.bat text eol=crlf
*.cmd text eol=crlf
~~~

The example above enforces LF for shell scripts and CRLF for batch files in the working tree. Git normalizes text content in the index according to the `gitattributes` rules.

Key concepts:

- `text`: Git treats the file as text and applies line ending conversion.
- `text=auto`: Git automatically detects text files for normalization.
- `eol=lf`: checks out the file with LF.
- `eol=crlf`: checks out the file with CRLF.
- `-text` or `binary`: disables text conversion.

Do not rely on `core.autocrlf` as the sole way to handle all file types in a cross-platform project. Extension-based attributes allow shell scripts and batch files to have distinct rules.

Example for inspecting line-ending changes:

~~~bash
git diff --check
git config --get core.autocrlf
~~~

Git documentation: [gitattributes — End-of-line conversion](https://git-scm.com/docs/gitattributes.html), [Git FAQ — Line endings](https://git-scm.com/docs/gitfaq).

## 9. Absolute and Relative Paths

An absolute path starts from the root or volume. A relative path is resolved relative to the process's current working directory.

Examples:

| Operating System | Absolute Path | Relative Path |
|---|---|---|
| Windows | C:\Apps\Support\config.yml | config\config.yml |
| Linux | /opt/support/config.yml | config/config.yml |
| macOS | /Applications/Support/config.yml | config/config.yml |

In Java, relative paths are resolved from the process working directory, which typically corresponds to the `user.dir` system property. They are not automatically relative to the directory containing the JAR or classes.

This directly affects CLIs. The following two invocations can produce different outcomes if a command uses a relative path:

~~~bash
cd /opt/support
java -jar support-cli.jar report export --output reports/daily.csv
~~~

~~~bash
cd /tmp
java -jar /opt/support/support-cli.jar report export --output reports/daily.csv
~~~

In the second case, `reports/daily.csv` resolves relative to `/tmp` if the application uses the default working directory. If you want outputs to always live beside the application, define the app home explicitly in the launcher or configuration.

## 10. Using Path Instead of Concatenating Path Strings

Do not concatenate paths manually using slashes or backslashes:

~~~java
// Avoid: separator-dependent and prone to producing invalid paths.
String config = baseDirectory + "\\" + "config" + "\\" + "app.yml";
~~~

Use `Path` and `resolve`:

~~~java
import java.nio.file.Path;
import java.nio.file.Paths;

Path baseDirectory = Paths.get("config");
Path configFile = baseDirectory.resolve("app.yml");
~~~

When you need an absolute path with `.` and `..` segments normalized:

~~~java
Path output = Paths.get(userInput)
        .toAbsolutePath()
        .normalize();
~~~

`Path` uses the current filesystem provider, so Java automatically chooses the appropriate separator representation. Use `Path.resolve` to join path segments and `Files` for reading and writing.

Do not assume a Windows path string like `C:\data\file.csv` can be resolved as a Windows path when the application runs on Linux. `Path` is created by the default filesystem provider of the running operating system.

## 11. Working Directory and Application Home

A CLI typically needs two distinct concepts:

- **Working directory:** where the process was launched; user-supplied relative paths are usually resolved from here.
- **Application home:** the directory containing the JAR, launcher, or distribution configuration.

Do not conflate the two concepts. A user can invoke the launcher from any directory via `PATH`.

In a shell script, you can determine the directory containing the script:

~~~bash
SCRIPT_DIR=$(CDPATH= cd "$(dirname "$0")" && pwd)
APP_JAR="$SCRIPT_DIR/support-cli.jar"
exec java -jar "$APP_JAR" "$@"
~~~

In a Windows batch file:

~~~bat
@echo off
setlocal
set "APP_HOME=%~dp0"
java -jar "%APP_HOME%support-cli.jar" %*
exit /b %ERRORLEVEL%
~~~

In PowerShell, the `$PSScriptRoot` variable indicates the directory containing the script:

~~~powershell
$jarPath = Join-Path $PSScriptRoot 'support-cli.jar'
& java -jar $jarPath @args
exit $LASTEXITCODE
~~~

The launchers above illustrate locating the JAR relative to the script's location. If users need to specify a working directory or output directory, expose a dedicated option for it.

## 12. Spaces and Unicode Characters in Paths

Directory names may contain spaces or Unicode characters. When entering paths in a shell, wrap them in quotes so the entire path is passed as a single argument.

PowerShell:

~~~powershell
& 'C:\Program Files\Java\bin\java.exe' -jar 'C:\Tools\Support CLI\support-cli.jar' report export --output 'C:\Reports Tháng 11\daily report.csv'
~~~

Bash:

~~~bash
java -jar "$HOME/tools/Support CLI/support-cli.jar" report export --output "$HOME/reports/Tháng 11/daily report.csv"
~~~

Do not include quotes in the actual filename or store quotes as part of the path. Quotes are shell syntax for grouping arguments, not path characters.

### 12.1. When Launching Processes from Java

If an application launches a child process with `ProcessBuilder`, pass the executable and each argument as separate elements:

~~~java
Path jar = Paths.get("C:/Tools/Support CLI/support-cli.jar");
Path output = Paths.get("C:/Reports Tháng 11/daily report.csv");

ProcessBuilder builder = new ProcessBuilder(
        "java",
        "-jar",
        jar.toString(),
        "report",
        "export",
        "--output",
        output.toString());

Process process = builder.start();
~~~

Do not concatenate everything into a single command string and guess at quoting. `ProcessBuilder` takes a list of executable and arguments; an argument containing spaces remains a single list element.

If you genuinely need to invoke `cmd.exe`, PowerShell, or Bash to use shell syntax, you must escape according to the exact shell invoked. Bash quoting rules cannot be reused verbatim in PowerShell or `cmd.exe`.

Java documentation: [ProcessBuilder API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html).

## 13. UNC Paths and Windows Filename Restrictions

Windows supports drive-letter paths and UNC paths:

~~~text
C:\Apps\Support\config.yml
\\fileserver\shared\Support\config.yml
~~~

A UNC path starts with two backslashes, followed by the server and share name. When distributing a CLI on an internal network, do not assume a share path exists or that the account running the process has read/write permissions.

Several Windows differences to keep in mind:

- Filenames must not contain: `< > : " / \ | ? *`.
- Device names such as `CON`, `PRN`, `AUX`, `NUL`, `COM1`, and `LPT1` have reserved rules.
- The system is typically case-insensitive for filenames by default, although NTFS supports per-directory case-sensitivity configuration.
- Long paths may hit the `MAX_PATH` limit of roughly 260 characters in APIs or applications lacking long-path support.
- Spaces in paths must be quoted when passed on the command line.

To maximize portability, prefer short filenames, avoid special characters, and do not rely on case sensitivity. If your product handles user-supplied filenames, validate them against the target OS rules.

Microsoft documentation: [Naming Files, Paths, and Namespaces](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file), [Maximum Path Length Limitation](https://learn.microsoft.com/en-us/windows/win32/fileio/maximum-file-path-limitation).

## 14. Path Normalization and Preventing Path Traversal

If a command accepts a user-supplied filename and should only allow access within a root directory, do not simply concatenate strings and open the file. A user could pass `..` segments to traverse up to parent directories.

Example:

~~~java
Path base = Paths.get("/var/lib/support/uploads")
        .toAbsolutePath()
        .normalize();

Path requested = base.resolve(userSuppliedName).normalize();

if (!requested.startsWith(base)) {
    throw new IllegalArgumentException("Path is outside the allowed directory");
}
~~~

Checking `startsWith` after `normalize` prevents lexical paths from escaping the root directory. However, `normalize` does not resolve symbolic links. A file or subdirectory inside `base` could be a symlink pointing outside.

If directory boundaries are a security requirement:

- Explicitly define the allowed root directory.
- Use `toRealPath` when the file exists to resolve symlinks and compare real paths.
- For files that do not yet exist, validate the real parent directory and restrict symlink creation permissions.
- Use provider-safe file operation APIs if the application must guard against race conditions.
- Check read/write permissions at execution time, not solely during input parsing.

Do not treat string normalization as a complete authorization mechanism.

## 15. Shebang and Shell Scripts on Linux/macOS

A shebang is the first line of a script, beginning with `#!` and specifying the interpreter. Example:

~~~bash
#!/usr/bin/env bash

SCRIPT_DIR=$(CDPATH= cd "$(dirname "$0")" && pwd)
APP_JAR="$SCRIPT_DIR/support-cli.jar"

exec java -jar "$APP_JAR" "$@"
~~~

When the user runs:

~~~bash
./support-cli
~~~

the operating system uses the interpreter specified in the shebang to execute the script. The interpreter path should exist on the target machine; `/usr/bin/env bash` locates `bash` via `PATH`.

Rules:

- The shebang must start at the very first byte of the file.
- Do not place a UTF-8 BOM before `#!`.
- Use LF line endings.
- Forward arguments using `"$@"` to preserve each argument, including those containing spaces.
- Use `exec` so the Java process replaces the shell wrapper process, allowing signals and exit statuses to propagate cleanly.

If a script may run across multiple shells, choose syntax compatible with the declared interpreter. A script using Bash-specific syntax should not declare `/bin/sh` unless that shell is guaranteed to be Bash.

## 16. Executable Permissions on POSIX

Linux and macOS use permission bits to govern who can read, write, and execute files. For a shell launcher, the file needs execute permission if users invoke it directly by path:

~~~bash
chmod +x bin/support-cli
./bin/support-cli
~~~

A script file may be readable yet fail to run directly if its execute bit is missing. Users can still pass the file to an interpreter:

~~~bash
bash bin/support-cli
~~~

In that case, `bash` reads the file, so the script's own execute bit is unnecessary, though the user still needs read permission on the file and traversal permission on parent directories.

Common modes:

| Mode | General Meaning |
|---|---|
| 644 | Owner read/write; group and others read |
| 755 | Owner read/write/execute; group and others read/execute |
| 700 | Owner only read/write/execute |

For publicly distributed launchers, mode `755` is typically used so all users can run it. For scripts containing sensitive configuration, do not apply `755` blindly; file permissions must follow data security policies.

Verify:

~~~bash
ls -l bin/support-cli
test -x bin/support-cli
~~~

The execute bit on a directory grants traverse/enter permission. Do not recursively change permissions across an entire directory just to fix one launcher.

## 17. How Does Git Store the Executable Bit?

Git does not store full POSIX permissions for regular files. For regular files, Git primarily records two modes:

| Git Mode | Meaning |
|---|---|
| 100644 | Regular non-executable file |
| 100755 | Regular executable file |

To mark a launcher as executable:

~~~bash
chmod +x bin/support-cli
git add bin/support-cli
git ls-files --stage bin/support-cli
~~~

The index entry should show mode `100755`. You can inspect mode changes with:

~~~bash
git diff --summary
~~~

On filesystems that do not represent the executable bit, or when a repository is used through a Windows-compatible environment, Git may set `core.fileMode=false` and ignore mode changes in the working tree. When you need to record the mode in the index, use:

~~~bash
git update-index --chmod=+x bin/support-cli
git ls-files --stage bin/support-cli
~~~

Only use this command on files that genuinely must be executable. Do not toggle `core.fileMode` globally just to mask a permission discrepancy without understanding the root cause.

Git documentation: [core.fileMode](https://git-scm.com/docs/git-config#Documentation/git-config.txt-corefileMode), [Git User Manual — Tree Object](https://git-scm.com/docs/user-manual.html).

## 18. Windows Does Not Use the POSIX Executable Bit

Windows does not use a POSIX-style execute bit on regular files as Linux/macOS does. Execution depends on file type, file extension, file associations, command interpreter, and system policy.

Common launcher types:

| File | How It Runs |
|---|---|
| .exe | Executed directly as a binary |
| .cmd / .bat | Executed via Command Prompt |
| .ps1 | Executed in PowerShell |
| .jar | Invoked via `java -jar`, unless a dedicated launcher exists |

PowerShell has an Execution Policy that governs script execution conditions. Policy can be scoped by process, user, machine, or Group Policy. Execution Policy is an operational control, not a security boundary; do not instruct users to disable machine-wide policy solely to make a launcher work.

When distributing PowerShell scripts within an organization, adhere to administrative policies, script signing, and release procedures of the target environment. If a script is blocked, inspect the effective policy and work with administrators to establish an approved deployment approach.

Microsoft documentation: [about_Execution_Policies](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies).

## 19. Designing Launchers for Each Platform

Do not ship a single shell script and expect Windows to run it like Bash. A cross-platform CLI package can typically provide:

~~~text
support-cli/
  support-cli.jar
  bin/
    support-cli
    support-cli.cmd
    support-cli.ps1
  config/
    application.yml
  README.txt
~~~

POSIX launcher:

~~~bash
#!/usr/bin/env bash
SCRIPT_DIR=$(CDPATH= cd "$(dirname "$0")" && pwd)
exec java -jar "$SCRIPT_DIR/../support-cli.jar" "$@"
~~~

Windows CMD launcher:

~~~bat
@echo off
setlocal
set "SCRIPT_DIR=%~dp0"
java -jar "%SCRIPT_DIR%..\support-cli.jar" %*
exit /b %ERRORLEVEL%
~~~

PowerShell launcher:

~~~powershell
$scriptDir = $PSScriptRoot
$jarPath = Join-Path $scriptDir '..\support-cli.jar'
& java -jar $jarPath @args
exit $LASTEXITCODE
~~~

These examples assume the JAR resides in the parent directory of `bin`. If your package layout differs, update the paths accordingly and verify by running from a different working directory.

A JAR does not need the execute bit when invoked via `java -jar`. The execute bit is required for the shell wrapper if users execute `./bin/support-cli` directly.

## 20. Passing Arguments and Preserving Exit Status Across Launchers

A launcher must preserve each argument verbatim and return the Java process's exit status.

In Bash, `"$@"` preserves argument boundaries. Do not replace it with `$*` if values may contain spaces.

In batch files, `%*` forwards remaining arguments; callers must quote values containing spaces at invocation time.

In PowerShell, splatting `@args` forwards remaining arguments to native programs. `$LASTEXITCODE` holds the exit code of the most recent native program.

Bash example:

~~~bash
exec java -jar "$APP_JAR" "$@"
~~~

CMD example:

~~~bat
java -jar "%APP_JAR%" %*
exit /b %ERRORLEVEL%
~~~

PowerShell example:

~~~powershell
& java -jar $jarPath @args
exit $LASTEXITCODE
~~~

If a wrapper always returns `0` or discards the exit code, schedulers and CI systems may treat a failed run as successful. Verify both output and exit status from the launcher.

## 21. Packaging and Extraction Can Strip Metadata

ZIP archives, TAR archives, package managers, or storage systems can handle permissions and line endings differently. Do not assume every extraction tool restores the executable bit identically.

For TAR on POSIX, mode metadata is typically stored with each entry. For ZIP, Unix file attributes can be stored, yet some extraction tools or target filesystems do not restore them as expected. On Windows, the POSIX execute bit does not carry the same meaning.

After creating an artifact:

1. Extract into a fresh directory, not the current working tree.
2. Inspect launcher contents and line endings.
3. Verify execute permissions on Linux/macOS.
4. Run the launcher from a different directory.
5. Test paths containing spaces and Unicode characters.
6. Verify UTF-8 output and exit status.
7. Confirm the JAR and configuration files are in the expected relative locations.

If a ZIP archive does not preserve the executable bit, installation docs must provide the appropriate `chmod` command or instructions for invoking via an interpreter. With package managers, declare permissions in package metadata per that ecosystem's conventions.

## 22. Useful Git Configurations for Cross-Platform Repositories

You can configure `.gitattributes` to standardize text handling and line endings:

~~~gitattributes
* text=auto

*.sh text eol=lf
*.bash text eol=lf
*.bat text eol=crlf
*.cmd text eol=crlf

*.jar binary
*.zip binary
*.png binary
~~~

Mark a POSIX script file executable in Git:

~~~bash
git update-index --chmod=+x bin/support-cli
git ls-files --stage bin/support-cli
~~~

Do not mark JAR, ZIP, or binary files as text. Git must never convert line endings inside binary files.

If changing line-ending rules on an existing repository, do not run mass renormalization without inspecting the diff. Identify which files genuinely need normalization, verify the working tree, and coordinate a dedicated commit so reviewers can inspect it easily.

## 23. Testing Encoding, Paths, and Permissions in CI

A cross-platform pipeline should include at least a test matrix covering Windows, Linux, and macOS if the product claims support for all three.

| Test Group | Windows | Linux | macOS |
|---|---|---|---|
| Reading UTF-8 files with Vietnamese | PowerShell/cmd and Java | Java | Java |
| Writing UTF-8 files and reading back | Verify bytes and content | Verify bytes and content | Verify bytes and content |
| Paths with spaces | C:\Tools\Support CLI | /opt/Support CLI | /Applications/Support CLI |
| Unicode paths | Vietnamese directory names | Vietnamese directory names | Vietnamese directory names |
| Relative paths | Run from another working directory | Run from another working directory | Run from another working directory |
| Launcher | .cmd/.ps1 | shell script | shell script |
| Execute permission | Check launcher type/policy | Check mode 100755 and chmod | Check mode 100755 and chmod |
| Line endings | CRLF for batch | LF for shell | LF for shell |
| Exit status | Check %ERRORLEVEL%/$LASTEXITCODE | Check $? | Check $? |

### 23.1. Encoding Round-Trip Test

Create a file containing ASCII characters, accented Vietnamese characters, and other Unicode characters. Write using UTF-8, read back using UTF-8, and perform an exact string comparison:

~~~java
String expected = "Hello, Nguyễn Văn An — 東京";
Files.writeString(path, expected, StandardCharsets.UTF_8);

String actual = Files.readString(path, StandardCharsets.UTF_8);
assertThat(actual).isEqualTo(expected);
~~~

If the application supports multiple import/export formats, create dedicated fixtures for each format and verify that consumers can read the files.

### 23.2. Testing Paths with Spaces

Create a test directory whose name contains spaces and Unicode characters. Run the launcher with an output path inside that directory. Confirm that exactly one file is created, its filename contains no quotes, and its contents read back accurately.

### 23.3. Testing Launchers from Another Directory

Do not run the launcher solely from the directory containing it. Change the working directory to another folder and invoke the launcher via its absolute path. This catches bugs where the wrapper assumes `user.dir` always equals app home.

### 23.4. Testing After Artifact Extraction

CI must verify that the artifact is actually produced, extract it into a clean directory, and run the launcher from there. Testing directly inside the build directory will not catch permissions or line endings altered during packaging.

## 24. Common Errors and How to Diagnose Them

### Corrupted Vietnamese Diacritics in Output

Inspect the source string, file reading encoding, output stream encoding, code page/terminal, and font. Distinguish file output from direct terminal output.

### Config File Reads Properly on JDK 21 but Fails on JDK 17

Check whether the code depends on the default charset. JDK 18+ defaults to UTF-8; JDK 17 and older depend on the environment. Use `StandardCharsets.UTF_8` for files with a UTF-8 contract.

### PowerShell 5.1 Misreads Vietnamese Scripts

Check whether the script file has a BOM. Windows PowerShell 5.1 may interpret BOM-less scripts using the ANSI code page. When 5.1 support is needed, save scripts as UTF-8 with BOM; keep shared data files in their separately defined encoding.

### Shell Reports bad interpreter or /bin/bash^M

Verify that the shebang is at byte zero, the file has no BOM, and the line endings are not CRLF. Use UTF-8 without BOM and LF for shell scripts.

### Launcher Reports permission denied

On POSIX, check the execute bit, parent directory permissions, mount options, and user privileges. Confirm the Git index records mode `100755` if the launcher is distributed via Git.

### Launcher Works on Windows but Fails on Linux

Verify whether the file is `.cmd`/`.bat` vs. a shell script, check the shebang, line endings, execute permission, and interpreter invocation. Provide platform-specific launchers.

### Path with Spaces Splits into Multiple Arguments

Quote the path when invoking from a shell. When using `ProcessBuilder`, pass the path as a single element in the arguments list; do not concatenate command strings manually.

### Relative Path Writes File to an Unexpected Location

Check the process's working directory. If a path must be relative to app home, resolve it from the launcher location or configure application home explicitly.

### File Not Found on Windows but Present on Linux

Check case sensitivity, separators, reserved names, current drive, and UNC paths. Do not rely on Windows' case-insensitive behavior if the application must run on case-sensitive filesystems.

### File Not Found When Path Is Too Long

Check the `MAX_PATH` limit and long-path support in Windows APIs, the runtime, and packaging tools. Reduce directory depth or filename length where possible; verify long-path configuration in the target environment if needed.

## 25. Pre-Distribution CLI Checklist

- [ ] Encoding for configuration and data files is clearly defined, preferring UTF-8.
- [ ] Java reads/writes files using an explicit charset.
- [ ] Default charset differences between JDK 17 and JDK 18+ have been accounted for.
- [ ] File, console, and pipe/process encodings are distinguished.
- [ ] Vietnamese output has been tested in the terminal on every supported platform.
- [ ] BOM is used only when required by the consumer; shell scripts have no BOM.
- [ ] Shell scripts use LF; batch files use CRLF per repository conventions.
- [ ] `.gitattributes` defines line endings for each launcher type.
- [ ] Paths are handled via `Path`/`Files` rather than string concatenation with separators.
- [ ] Paths containing spaces and Unicode characters have been tested.
- [ ] Working directory and application home are distinguished.
- [ ] UNC paths, reserved filenames, and Windows length limits have been checked.
- [ ] Input paths are validated; path traversal and symlinks are handled where needed.
- [ ] Shell launchers have a valid shebang and appropriate executable bit.
- [ ] Git index records mode `100755` for POSIX launchers executed directly.
- [ ] Windows has an appropriate `.cmd`/`.bat` or `.ps1` launcher.
- [ ] PowerShell Execution Policy is handled according to environment policies.
- [ ] Launchers forward arguments and exit statuses accurately.
- [ ] The artifact has been extracted and tested from a clean directory.
- [ ] CI tests Windows, Linux, and macOS within the supported scope.

## 26. Self-Check

**Question 1.** Why might JDK 18+ read a UTF-8 file properly yet the application still print corrupted Vietnamese text in the terminal?

**Answer Hint:** The Java SE API default charset is not identical to the encoding of the console, pipes, and terminal. Inspect each output layer and the display font.

**Question 2.** When should `StandardCharsets.UTF_8` be specified explicitly in Java?

**Answer Hint:** Whenever reading or writing files with a UTF-8 contract, especially configuration, import/export data, and files exchanged across platforms.

**Question 3.** Why should shell scripts avoid BOM and CRLF?

**Answer Hint:** A BOM prevents `#!` from being at the very first byte; CRLF can cause the CR character to be interpreted as part of the interpreter name on Unix environments.

**Question 4.** Why use `Path.resolve` instead of concatenating strings with backslashes?

**Answer Hint:** `Path` uses the platform's filesystem provider, handles separators automatically, and keeps code independent of Windows or Unix path conventions.

**Question 5.** How does `ProcessBuilder` handle arguments containing spaces?

**Answer Hint:** Pass the executable and each argument as separate list elements; an argument with spaces remains one element with no manual quoting needed.

**Question 6.** Under which mode does Git store executable permissions for regular files?

**Answer Hint:** `100644` for non-executable files and `100755` for executable files. Git primarily tracks the executable bit rather than full POSIX permissions.

**Question 7.** Why does running a JAR via `java -jar` not require the execute bit?

**Answer Hint:** The Java launcher opens and executes the JAR as application data. The execute bit is only needed for shell wrappers invoked directly on POSIX.

**Question 8.** Why is it necessary to test an artifact after extraction?

**Answer Hint:** Packaging and extraction can alter line endings, permissions, or layout. Running inside the build directory does not verify that the distributed artifact behaves properly.

## Conclusion

Cross-platform CLI packaging requires simultaneously controlling encoding, paths, line endings, and execution permissions. Standardize on UTF-8 for data files, specify charsets explicitly in Java, inspect console encoding separately, and account for differences between Windows PowerShell 5.1 and PowerShell 7+. Use `Path` to handle paths, quote arguments per shell, and pass separate arguments via `ProcessBuilder`.

For launchers, use LF, a shebang, and the executable bit on Linux/macOS; provide `.cmd`/`.bat` or `.ps1` on Windows per environment policies. To have Git preserve modes and line endings, configure `.gitattributes` and verify mode `100755`. Finally, extract the artifact into a clean directory, run from a different working directory, and test paths with spaces, Unicode characters, output, and exit status. These practices help ensure the same Spring Shell application distributes with predictable behavior across supported platforms.

## References

- [Oracle JDK 18 Release Notes — JEP 400: UTF-8 by Default](https://www.oracle.com/java/technologies/javase/18-relnote-issues.html)
- [Oracle — Supported Encodings](https://docs.oracle.com/en/java/javase/18/intl/supported-encodings.html)
- [Java SE — Files API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html)
- [Java SE — ProcessBuilder API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html)
- [Microsoft — PowerShell 5.1 Character Encoding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding?view=powershell-5.1)
- [Microsoft — PowerShell 7 Character Encoding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding?view=powershell-7)
- [Microsoft — PowerShell Execution Policies](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies)
- [Microsoft — Naming Files, Paths, and Namespaces](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file)
- [Microsoft — Maximum Path Length Limitation](https://learn.microsoft.com/en-us/windows/win32/fileio/maximum-file-path-limitation)
- [Git — gitattributes](https://git-scm.com/docs/gitattributes.html)
- [Git — core.fileMode](https://git-scm.com/docs/git-config#Documentation/git-config.txt-corefileMode)
- [OpenBSD — Interpreter Scripts and Shebang](https://man.openbsd.org/man7/script.7)
