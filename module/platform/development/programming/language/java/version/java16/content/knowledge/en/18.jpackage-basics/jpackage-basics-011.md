# Choosing the Output Directory with --dest and Handling Paths with Spaces

**jpackage** is a tool for packaging Java applications into an application image or native installation package. During a build, the **--dest** option (abbreviated **-d**) specifies the directory that receives the output. If this option is omitted, jpackage writes the output into the process's current working directory.

The output path can be absolute or relative. If the path contains spaces, the entire value must be passed as a single shell argument. This rule applies to both **--dest** and other options that accept paths, such as **--input**, **--icon**, **--runtime-image**, **--resource-dir**, and **--temp**.

This lesson covers choosing an explicit output directory, handling paths with spaces in PowerShell, Command Prompt, and Bash, distinguishing the directories used by jpackage, and inspecting artifacts after packaging.

## 1. Role of --dest

Syntax:

~~~text
jpackage --dest <output-path> [other options]
~~~

Or using the short form:

~~~text
jpackage -d <output-path> [other options]
~~~

**--dest** specifies where jpackage places the generated output. This value is a directory path, not an installer filename.

Example:

~~~bash
jpackage --type app-image --name OrderDesk --dest build-output
~~~

In this example, **build-output** is the directory receiving the application image. jpackage creates the application image inside the destination directory.

If creating a native installation package, the package file is placed inside the destination directory. The file type depends on **--type** and the build platform, such as EXE or MSI on Windows, DEB or RPM on Linux, and PKG or DMG on macOS.

### When --dest Is Omitted

If **--dest** is omitted, jpackage uses the current working directory:

~~~bash
jpackage --type app-image --name OrderDesk --input input --main-jar OrderDesk.jar
~~~

The output is placed in the directory where the process is running at the time the command is invoked. This directory may differ from the folder containing the JAR, script file, or project.

This often causes confusion in IDEs, CI pipelines, or build scripts invoked from another directory. Therefore, for repeatable builds, always specify **--dest** explicitly.

## 2. Absolute and Relative Paths

jpackage documentation states that the path for **--dest** can be:

- An absolute path.
- A path relative to the current working directory.

Example relative path:

~~~bash
jpackage --type app-image --name OrderDesk --dest "release output"
~~~

If the command is run from the project directory:

~~~text
D:\projects\order-service
~~~

then the output directory resolves to:

~~~text
D:\projects\order-service\release output
~~~

Example absolute path on Windows:

~~~text
D:\build artifacts\order-service
~~~

Example absolute path on Linux:

~~~text
/opt/build artifacts/order-service
~~~

Absolute paths keep the command independent of where a script is invoked from. If using relative paths, ensure the working directory is set properly before calling jpackage.

### Controlling the Working Directory in Scripts

In PowerShell:

~~~powershell
Set-Location "D:\projects\order-service"
~~~

In Bash:

~~~bash
cd "/opt/projects/order-service"
~~~

If a script can be called from multiple locations, a more reliable approach is to compute an absolute path from the project root directory and pass it to **--dest**.

## 3. What Do Spaces in Paths Mean?

Shells typically use whitespace to split command-line arguments. Without quotes, a path value like:

~~~text
D:\Build Output\Order App
~~~

may be split into multiple parts:

~~~text
D:\Build
Output\Order
App
~~~

jpackage will receive the wrong number of arguments or misinterpret the trailing words as other options.

The correct approach is to wrap the entire path value in quotes suitable for the shell:

~~~powershell
--dest "D:\Build Output\Order App"
~~~

or:

~~~bash
--dest "/opt/Build Output/Order App"
~~~

The shell strips the syntactic quotes and passes the path value as a single argument to the Java program.

Note the distinction:

- Surrounding quotes are shell syntax.
- Spaces inside the quotes are part of the path.
- Do not add literal quotes to the actual directory name.
- Each option and its value remain separate arguments.

Example:

~~~bash
jpackage --dest "release output"
~~~

Here jpackage receives two related arguments: the **--dest** option and a single value **release output**.

## 4. Quoting in PowerShell

PowerShell supports both single quotes and double quotes. For fixed paths, single quotes are often easier to read because they do not interpolate variables:

~~~powershell
jpackage --dest 'D:\Build Output\Order App'
~~~

Double quotes are useful when variable interpolation is needed:

~~~powershell
$destination = "D:\Build Output\Order App"
jpackage --dest $destination
~~~

You can construct paths with **Join-Path** to avoid concatenating separators manually:

~~~powershell
$projectRoot = "D:\projects\order-service"
$destination = Join-Path $projectRoot "release output"

jpackage --dest $destination
~~~

When invoking the jpackage executable directly inside a JDK path containing spaces, use the **&** call operator and wrap the executable path in quotes:

~~~powershell
& "C:\Program Files\Java\jdk-16\bin\jpackage.exe" --dest "D:\Build Output\Order App"
~~~

The call operator tells PowerShell to execute the specified executable file. If you omit quotes around an executable path containing spaces, PowerShell may fail to find the program.

### Full PowerShell Example

Suppose the input structure is:

~~~text
order-service/
  build/
    input files/
      Order Desk.jar
~~~

Create an application image into a directory with spaces:

~~~powershell
$javaHome = $env:JAVA_HOME
$jpackage = Join-Path $javaHome "bin\jpackage.exe"
$inputDir = Join-Path (Get-Location) "build\input files"
$destination = Join-Path (Get-Location) "release packages"

New-Item -ItemType Directory -Force -Path $destination | Out-Null

& $jpackage --type app-image --name "Order Desk" --input $inputDir --main-jar "Order Desk.jar" --dest $destination --verbose

if ($LASTEXITCODE -ne 0) {
    throw "jpackage failed with exit code $LASTEXITCODE"
}
~~~

The **$inputDir** and **$destination** variables are each passed as single arguments. There is no need to embed extra quotes inside the variable contents.

**--main-jar** in this example is the JAR filename relative to the **--input** directory. Because the JAR filename contains a space, it must also be kept as a single argument.

## 5. Quoting in Command Prompt (cmd.exe)

In Command Prompt, use double quotes to keep a path as a single argument:

~~~bat
"%JAVA_HOME%\bin\jpackage.exe" --dest "D:\Build Output\Order App"
~~~

When writing multi-line commands, use the caret **^** at the end of each line:

~~~bat
if not exist "D:\Build Output\Order App" mkdir "D:\Build Output\Order App"

"%JAVA_HOME%\bin\jpackage.exe" ^
  --type app-image ^
  --name "Order Desk" ^
  --input "D:\projects\order-service\build\input files" ^
  --main-jar "Order Desk.jar" ^
  --dest "D:\Build Output\Order App" ^
  --verbose

if errorlevel 1 exit /b %ERRORLEVEL%
~~~

In Command Prompt:

- Double quotes wrap paths containing spaces.
- Environment variables expand using **%JAVA_HOME%** syntax.
- Caret **^** continues commands across lines.
- Do not use PowerShell variable interpolation syntax like **$env:JAVA_HOME**.

If the path to jpackage inside **JAVA_HOME** contains spaces, you must still wrap the entire executable path in double quotes.

## 6. Quoting in Bash

On Linux and macOS, wrap paths containing spaces in double or single quotes:

~~~bash
"$JAVA_HOME/bin/jpackage" --dest "/opt/Build Output/Order App"
~~~

Full example:

~~~bash
project_root="/opt/projects/order-service"
input_dir="$project_root/build/input files"
destination="$project_root/release packages"

mkdir -p "$destination"

"$JAVA_HOME/bin/jpackage" \
  --type app-image \
  --name "Order Desk" \
  --input "$input_dir" \
  --main-jar "Order Desk.jar" \
  --dest "$destination" \
  --verbose
~~~

In Bash:

- Double quotes allow variable expansion such as **$JAVA_HOME** and **$destination**.
- Single quotes preserve contents literally without variable expansion.
- A backslash at the end of a line continues the command onto the next line.
- Always quote variables containing paths when passing them to programs.

Do not write:

~~~bash
jpackage --dest $destination
~~~

if the variable might contain spaces. The shell may split the variable value into multiple arguments. Write:

~~~bash
jpackage --dest "$destination"
~~~

## 7. Do Not Confuse --dest with --input, --temp, and --install-dir

jpackage has several options that accept paths. Each option serves a different purpose.

| Option | Role | Example |
| --- | --- | --- |
| **--input** | Directory containing input application files to package | **build/input files** |
| **--dest** | Directory receiving the output application image or package | **release packages** |
| **--temp** | New or empty directory used for temporary files during packaging | **build/temp work** |
| **--runtime-image** | Pre-built runtime image included in the application image/package | **runtime image** |
| **--resource-dir** | Directory containing custom resources overriding defaults | **package resources** |
| **--icon** | Path to an icon file | **assets/Order Desk.ico** |
| **--install-dir** | Installation location on the target machine, per platform rules | **Program Files/Order Desk** |

**--dest** is where build outputs are saved. **--install-dir** is the location the installer will use on the user's machine. Changing one option does not alter the meaning of the other.

**--temp** is not an output directory either. If specified, this directory must be new or empty; jpackage does not delete it automatically upon completion, so the builder must manage it. If omitted, jpackage creates and removes its own temporary directory as part of the task lifecycle.

## 8. Spaces in Other Path Options

The same quoting rules apply to every path value containing spaces.

Example:

~~~powershell
jpackage --input "D:\Build Input\Order Service" --dest "D:\Release Packages" --icon "D:\Brand Assets\Order Desk.ico" --runtime-image "D:\Runtime Images\order runtime"
~~~

Bash example:

~~~bash
jpackage \
  --input "/opt/build input/order service" \
  --dest "/opt/release packages" \
  --icon "/opt/brand assets/order desk.png" \
  --runtime-image "/opt/runtime images/order runtime"
~~~

Each value is quoted independently. Do not wrap the entire option chain into a single argument:

~~~bash
# Wrong: shell passes the whole string as one argument
jpackage "--dest release packages --type app-image"
~~~

Do not quote each word separately either:

~~~bash
# Wrong: --dest value is split into multiple arguments
jpackage --dest "release" "packages"
~~~

Correct usage:

~~~bash
jpackage --type app-image --dest "release packages"
~~~

### Multi-Component Module Paths

If **--module-path** contains multiple directories, the separator depends on the operating system:

- Windows uses a semicolon (**;**).
- Linux and macOS use a colon (**:**).

When the module path contains spaces, quote the entire value:

~~~powershell
jpackage --module-path "D:\Java Modules;D:\Third Party Modules"
~~~

~~~bash
jpackage --module-path "/opt/java modules:/opt/third party modules"
~~~

Do not replace one OS's module path separator with another OS's separator.

## 9. Using Absolute Paths in CI and Build Scripts

CI agents, IDEs, and build services may start with different working directories. A command using **--dest "release output"** could write outputs to an unexpected location if invoked from another directory.

For reliable builds:

1. Determine the project root.
2. Construct absolute paths to input and destination.
3. Create the destination directory before packaging.
4. Pass each path as a single argument.
5. Log the working directory and build command.
6. Check jpackage's exit code.
7. Verify the artifact exists in the expected destination.

Bash example:

~~~bash
project_root="$(pwd)"
destination="$project_root/dist packages"
input_dir="$project_root/build/input"

mkdir -p "$destination"

"$JAVA_HOME/bin/jpackage" \
  --type app-image \
  --name "Order Desk" \
  --input "$input_dir" \
  --main-jar "order-desk.jar" \
  --dest "$destination"

status=$?
if [ "$status" -ne 0 ]; then
  echo "jpackage failed: $status" >&2
  exit "$status"
fi

find "$destination" -maxdepth 2 -print
~~~

PowerShell example:

~~~powershell
$projectRoot = (Get-Location).Path
$destination = Join-Path $projectRoot "dist packages"
$inputDir = Join-Path $projectRoot "build\input"

New-Item -ItemType Directory -Force -Path $destination | Out-Null

& "$env:JAVA_HOME\bin\jpackage.exe" --type app-image --name "Order Desk" --input $inputDir --main-jar "order-desk.jar" --dest $destination

if ($LASTEXITCODE -ne 0) {
    throw "Packaging failed: $LASTEXITCODE"
}

Get-ChildItem -LiteralPath $destination -Force
~~~

These examples inspect artifacts after the packaging command to confirm outputs appeared in the right directory.

## 10. Choosing an Easy-to-Manage Output Directory

Use a dedicated build output directory named to reflect its purpose:

~~~text
order-service/
  build/
    input/
    temp/
  release packages/
~~~

For example:

- **build/input** contains JARs and runtime resource files to package.
- **build/temp** holds temporary files if **--temp** is explicitly configured.
- **release packages** contains the application image or installer generated by jpackage.

Do not reuse the same directory for both input and destination. Keeping them separate makes it clear which files are inputs and which are build products.

For automated builds, you can organize directories by version or build number:

~~~text
release/
  1.4.0/
  1.4.1/
~~~

Separating directories prevents mixing artifacts across builds and simplifies archiving, testing, or releasing.

## 11. Troubleshooting Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| jpackage reports extra arguments or unrecognized option | Path with spaces was split into multiple arguments by the shell | Quote the entire path value |
| jpackage not found | Path to executable contains spaces and is unquoted | Quote executable path; use call operator in PowerShell |
| Output appears in unexpected directory | Omitted --dest or used relative path against unexpected working directory | Use an absolute --dest and record project root |
| JAR file not found | --main-jar does not point to the right file inside --input | Check input directory and relative path of main JAR |
| Icon or runtime image not found | Path for --icon or --runtime-image was split or wrong | Quote the path and verify file exists |
| Build fails due to temp directory | --temp points to a directory that is not new or empty | Choose a dedicated, new or empty temp directory |
| Cannot create artifact | Destination or parent directory is not writable, or output artifact already exists in a disallowed state | Check permissions, directory contents, and verbose logs; pick an appropriate destination |
| Works in terminal but fails in CI | Working directory, environment variables, or permissions in CI differ from local | Use absolute paths and inspect job environment |

When more detail is needed, enable **--verbose** to observe the packaging progress. Check both the exit code and destination directory contents; merely seeing command startup messages is not enough to confirm the package succeeded.

## 12. --dest Does Not Determine Package Platform

**--dest** only selects where to save output. It does not determine the package format and does not turn jpackage into a cross-platform tool.

Use **--type** to select the appropriate output format:

| Type | Meaning |
| --- | --- |
| **app-image** | Application image with required launcher and runtime |
| **exe**, **msi** | Windows installation packages |
| **deb**, **rpm** | Linux installation packages |
| **pkg**, **dmg** | macOS installation or distribution packages |

Native formats must be created on the corresponding platform. For instance, to create a Windows MSI, run jpackage on Windows with the required packaging tools; setting **--dest** to a Windows-style path while running on Linux cannot produce an MSI.

To avoid relying on platform defaults, always specify **--type** explicitly in build scripts.

## 13. Complete Practical Workflow

Suppose a non-modular application has the layout:

~~~text
order-service/
  build/
    input files/
      Order Desk.jar
  release packages/
~~~

In Windows PowerShell:

~~~powershell
$projectRoot = (Get-Location).Path
$inputDir = Join-Path $projectRoot "build\input files"
$destination = Join-Path $projectRoot "release packages"

New-Item -ItemType Directory -Force -Path $destination | Out-Null

& "$env:JAVA_HOME\bin\jpackage.exe" --type app-image --name "Order Desk" --input $inputDir --main-jar "Order Desk.jar" --dest $destination --verbose

if ($LASTEXITCODE -ne 0) {
    throw "jpackage failed with exit code $LASTEXITCODE"
}

Get-ChildItem -LiteralPath $destination -Force
~~~

In Linux Bash:

~~~bash
project_root="$(pwd)"
input_dir="$project_root/build/input files"
destination="$project_root/release packages"

mkdir -p "$destination"

"$JAVA_HOME/bin/jpackage" \
  --type app-image \
  --name "Order Desk" \
  --input "$input_dir" \
  --main-jar "Order Desk.jar" \
  --dest "$destination" \
  --verbose

find "$destination" -maxdepth 2 -print
~~~

The result is an application image inside the chosen destination. If **--type app-image** is replaced with a native format suited to the build OS, jpackage places the corresponding package in the same destination.

## 14. Pre-Run Checklist for jpackage

| Check | Purpose |
| --- | --- |
| Is the working directory known? | Understand how relative paths resolve |
| Is --dest specified explicitly? | Control where artifacts are written |
| Are paths with spaces quoted? | Ensure each path is a single argument |
| Does the jpackage executable path have spaces? | Quote the program path properly |
| Do --input and --main-jar match? | Ensure the input JAR can be found |
| Is --temp confused with --dest? | Keep temporary directory separate from artifacts |
| Is --install-dir confused with --dest? | Keep build location separate from install location |
| Is --type specified? | Avoid relying on platform default formats |
| Is destination writable and suitable for this build? | Avoid artifact creation errors |
| Were exit code and output checked? | Confirm packaging succeeded |

## 15. Conclusion

**--dest** or **-d** specifies the directory where jpackage places the application image or installation package. If omitted, output goes into the current working directory. Paths can be absolute or relative, so build scripts should use absolute paths when consistent results across IDEs, terminals, and CI are required.

When paths contain spaces, quote the entire value using your shell's syntax: single or double quotes in PowerShell, double quotes in Command Prompt, and quotes in Bash. The same rule applies to **--input**, **--icon**, **--runtime-image**, **--resource-dir**, and other path options.

Distinguish **--dest** from **--temp** and **--install-dir**: one stores build output, one chooses a temporary directory, and the other specifies where the app is installed on the target machine. Specifying **--type** explicitly, checking exit codes, and verifying artifacts in the destination will make your packaging workflow repeatable and resilient to path errors.

## References

- [The jpackage Command — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jpackage.html)
- [Packaging Tool User's Guide — Java SE 16](https://docs.oracle.com/javase/jp/16/jpackage/packaging-tool-user-guide.pdf)
- [Support Application Features — Java SE 16](https://docs.oracle.com/en/java/javase/16/jpackage/support-application-features.html)
- [The jpackage Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html)
- [Packaging Tool User's Guide — Java SE 26](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-tool-user-guide.pdf)
