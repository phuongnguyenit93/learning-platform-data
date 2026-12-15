# Checking jpackage --version, --help, and Options of the Active JDK

`jpackage` evolves and gains options across JDK releases. In addition, certain options exist only on Windows, macOS, or Linux. Therefore, before writing packaging commands or updating a release pipeline, check **the version and path of the exact tool being executed**, and then read `jpackage --help` on the target operating system.

Two commands to remember:

- `jpackage --version` prints the version of the packaging tool.
- `jpackage --help` prints usage instructions and the list of valid options for the current tool version and platform.

This is a direct, fast, and repeatable check. Do not copy an option from documentation for a newer JDK and assume the installed JDK also supports it. This lesson belongs to the **jpackage Basics** chapter of the **JAVA_VERSION_JAVA16** module, focusing on how to inspect the official tool from Java 16 onward and select documentation matching the active JDK in modern Java.

Since JDK 16, `jpackage` has been an official packaging tool belonging to the `jdk.jpackage` module. When using JDK 16 or later, invoke the `jpackage` executable directly; do not use the incubator module name `jdk.incubator.jpackage` from earlier experimental releases.

## 1. Distinguishing JDK Version, jpackage Version, and Application Version

The three pieces of information below have different meanings:

| Information | How to Check or Declare | Meaning |
| --- | --- | --- |
| Java runtime/JDK version | `java --version` | Version of the `java` command currently resolved by the shell |
| Packaging tool version | `jpackage --version` | Version of the `jpackage` tool currently running |
| Packaged application version | `jpackage --app-version 1.2.0` | Version metadata of the output application/package |

For example, a machine might use JDK 25 to run `jpackage` while setting the application's version metadata to `1.2.0`. The `--app-version` value does not change the JDK version, does not alter bytecode, and does not choose the Java runtime for the application.

`jpackage --version` only confirms the product version of the tool. To determine which JDK installation on the machine the tool belongs to, also check the executable path and compare it against `JAVA_HOME`.

## 2. Checking on Windows with PowerShell

Open PowerShell and run:

```powershell
java --version
javac --version
jpackage --version
```

These three commands show the versions of the tools resolved by the shell. Next, determine the exact paths:

```powershell
Get-Command java, javac, jpackage -All |
    Select-Object Name, Source

where.exe java
where.exe javac
where.exe jpackage
```

`Get-Command -All` and `where.exe` help detect situations where a machine has multiple JDKs on `PATH`. For instance, `java` might come from JDK 25 while `jpackage` is found in the `bin` directory of JDK 21 if the environment configuration is inconsistent.

Check `JAVA_HOME`:

```powershell
$env:JAVA_HOME
Test-Path "$env:JAVA_HOME\bin\java.exe"
Test-Path "$env:JAVA_HOME\bin\javac.exe"
Test-Path "$env:JAVA_HOME\bin\jpackage.exe"
```

If `JAVA_HOME` points to the desired JDK, you can invoke tools directly from that directory to avoid depending on `PATH` ordering:

```powershell
& "$env:JAVA_HOME\bin\java.exe" --version
& "$env:JAVA_HOME\bin\javac.exe" --version
& "$env:JAVA_HOME\bin\jpackage.exe" --version
& "$env:JAVA_HOME\bin\jpackage.exe" --help
```

If `JAVA_HOME` is not set, obtain the path from `Get-Command` or `where.exe`, locate the corresponding JDK directory, and invoke the executable by its full path.

## 3. Checking on Linux and macOS

On Linux or macOS, use the shell to identify how the commands are resolved:

```bash
java --version
javac --version
jpackage --version

type -a java javac jpackage
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
```

`type -a` lists all locations the shell can find. If `JAVA_HOME` already points to the target JDK, invoke directly:

```bash
"$JAVA_HOME/bin/java" --version
"$JAVA_HOME/bin/javac" --version
"$JAVA_HOME/bin/jpackage" --version
"$JAVA_HOME/bin/jpackage" --help
```

On some systems, multiple JDKs are installed side by side and the default `java` command may be selected by a package manager or the `alternatives` mechanism. Therefore, confirm the actual `jpackage` path rather than looking only at the `java` version.

## 4. Reading Help with --help

Run:

```bash
jpackage --help
```

This command prints usage and the list of valid options for **the running `jpackage` version on the current platform**, then exits. It does not build an application, create an application image, or install a package.

`--help` is useful when you:

- Need to see the syntax and arguments of an option.
- Are unsure whether the current JDK supports a new option.
- Want to know which options appear only on the current operating system.
- Need to verify packaging scripts after switching JDKs or upgrading runners.
- Want to confirm the package format names accepted by the current tool.

Key point to remember: `jpackage --help` on Windows displays only Windows-specific options along with generic options. Running it on macOS or Linux displays the corresponding platform-specific option group. A single `--help` call on Windows cannot verify options intended for macOS or Linux.

## 5. Saving Help Output for Reference and Comparison

In Windows PowerShell:

```powershell
jpackage --help | Out-File -FilePath .\jpackage-help.txt -Encoding utf8
```

Search for a specific option:

```powershell
Select-String -Path .\jpackage-help.txt -Pattern '--app-content'
Select-String -Path .\jpackage-help.txt -Pattern '--win-shortcut'
Select-String -Path .\jpackage-help.txt -Pattern '--jlink-options'
```

On Linux or macOS:

```bash
jpackage --help > jpackage-help.txt 2>&1
grep -n -- '--app-content' jpackage-help.txt
grep -n -- '--jlink-options' jpackage-help.txt
```

If the search command returns no matches, that option does not appear in the current tool's help output. Check documentation for the exact JDK version, operating system, and package type before deciding on an alternative.

Saving help output per runner or per JDK in the release process helps the team spot changes during JDK upgrades. Do not use an old help file as proof that the tool on the current machine still has the same options.

## 6. Common Option Groups in --help

`jpackage` options are grouped by task. Exact names and scopes may vary across JDK releases:

| Group | Representative Options | Purpose |
| --- | --- | --- |
| General info and output | `--version`, `--help`, `--verbose`, `--name`, `--type`, `--dest` | View version, help, name, and package output location |
| Runtime image | `--module-path`, `--add-modules`, `--jlink-options`, `--runtime-image` | Select modules or bundled runtime |
| Application payload | `--input`, `--app-content` | Select application files and additional content |
| Launcher | `--main-jar`, `--main-class`, `--module`, `--java-options`, `--arguments`, `--add-launcher` | Specify entry point and launcher configuration |
| Installer | `--app-image`, `--license-file`, `--install-dir`, `--file-associations` | Create package from image and customize installation |
| Platform-specific | `--win-*`, `--mac-*`, `--linux-*` | Customize installer or launcher per OS |

Not every option is present in every JDK. This table helps identify functional groups; the `--help` output of the active JDK is the authoritative source for options available in that environment.

## 7. Identifying Generic and OS-Specific Options

`jpackage` has a group of generic options and groups dedicated to specific operating systems:

| Platform | Example Options | Meaning |
| --- | --- | --- |
| Windows | `--win-console`, `--win-menu`, `--win-shortcut` | Console launcher, Start Menu, and shortcuts |
| macOS | `--mac-package-identifier`, `--mac-sign`, `--mac-entitlements` | Bundle identifier and application signing |
| Linux | `--linux-package-name`, `--linux-deb-maintainer`, `--linux-shortcut` | Package metadata and shortcuts |

These examples are option names found in the corresponding JDK documentation; the exact list should be checked against `--help` for the active JDK and build OS. Do not add `--win-*` options to a command running on Linux expecting them to work, or use macOS signing options on Windows.

Beyond options, native package formats are also platform-dependent. For example, Windows produces `msi` or `exe`; macOS produces `pkg` or `dmg`; Linux produces `deb` or `rpm`. `jpackage` is not a cross-platform tool for building an installer for another OS from the current machine.

## 8. Options Can Change Between JDK Versions

When upgrading JDKs, re-check packaging commands instead of assuming the option list stays unchanged. There are three kinds of changes to watch for:

1. **New options:** a modern JDK may add capabilities not present in older JDKs.
2. **Changed or removed options:** names, syntax, or behavior may change across versions.
3. **Changed default behavior:** the same command may produce a runtime or package with different contents when the JDK is upgraded.

For example, `--app-content` appears in modern `jpackage` documentation to add files or directories to the application payload. Do not assume any older JDK accepts this option; check the help output of the exact tool being run.

One notable behavioral change: starting in JDK 25, runtime images created by `jpackage` no longer automatically include service bindings as in previous releases. Applications needing providers discovered via service binding may need to pass `--bind-services` through `--jlink-options`. When upgrading JDKs, retest `ServiceLoader` functionality on the packaged runtime, even if the old command still runs without syntax errors.

Therefore, read both `--help` usage and the release-matched documentation. `--help` tells you which options are accepted; the versioned documentation explains full semantics, defaults, and behavioral changes.

## 9. Consulting Version-Matched Documentation

Prefer Oracle/OpenJDK documentation matching the JDK used by the pipeline:

| Version to Reference | Documentation |
| --- | --- |
| JDK 16 | Java SE 16 `jpackage` man page and Packaging Tool User's Guide |
| JDK 17 | Java SE 17 `jpackage` man page |
| JDK 25 | Java SE 25 `jpackage` man page and Packaging Overview |
| JDK 26 | Java SE 26 `jpackage` man page and Packaging Overview |

If the active JDK is another release not listed in the table, substitute the version number in the documentation URL with the corresponding release. Avoid using early-access documentation as the reference for an installed production JDK.

When reading the man page, focus on:

- Synopsis and tool description.
- Generic options list.
- Options for creating the runtime image.
- Options for creating the application image and launcher.
- Options for creating the installer.
- Windows-, macOS-, and Linux-specific option groups.
- Examples and notes on defaults.

## 10. Verification Workflow Before Modifying Packaging Scripts

When inheriting an old pipeline or preparing a JDK upgrade, follow this sequence:

1. Record the runner's operating system, architecture, and shell.
2. Run `java --version`, `javac --version`, and `jpackage --version`.
3. Determine executable paths with `Get-Command`/`where.exe` on Windows or `type -a` on Linux/macOS.
4. Confirm `JAVA_HOME` points to the desired JDK and invoke `jpackage` directly from that JDK.
5. Save the environment's `jpackage --help` output.
6. Cross-check every option used by the script against the output and version-matched documentation.
7. Check default behavior changes that might affect the runtime or installer.
8. Test creating an `app-image`, launch the launcher, and verify the package on the target OS.

Do not start by rewriting all options based on a random internet article. First, know for certain which version of the tool the pipeline actually invokes and what it supports.

## 11. Example: Checking an Option Before Using It

Suppose a script wants to use `--app-content` to add a templates directory to the application payload. In PowerShell:

```powershell
$jpackageHelp = jpackage --help 2>&1 | Out-String

if ($jpackageHelp -match '--app-content') {
    Write-Host 'The current jpackage lists --app-content.'
} else {
    Write-Host 'The current jpackage does not list --app-content.'
}
```

The result confirms whether the option appears in the current tool's usage output. Afterward, you still need to read the corresponding documentation to verify syntax, path types, whether multiple uses are allowed, and platform restrictions.

Check runtime options similarly:

```powershell
$jpackageHelp | Select-String -Pattern '--runtime-image'
$jpackageHelp | Select-String -Pattern '--jlink-options'
$jpackageHelp | Select-String -Pattern '--add-modules'
```

Do not infer that an option works simply because its name string appears in the output: usage may list an option while a specific command still requires valid values, the right mode, and the right OS.

## 12. Notes When Using Option Files

`jpackage` supports reading options from a file using the `@filename` syntax. This helps separate long commands from scripts:

```text
jpackage-options.txt
  --type
  app-image
  --name
  Demo
  --input
  build/input
  --main-jar
  demo.jar
```

Then invoke:

```bash
jpackage @jpackage-options.txt
```

When using an option file, check the syntax and value-splitting rules in the documentation for the running JDK. Do not assume quoting rules in PowerShell, Bash, and option files are all identical. Put option files under version control and test them on the exact target OS/runner.

## 13. Common Errors When Reading --version and --help

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `jpackage` is not recognized | JDK is not on `PATH` or using a runtime without the tool | Check `JAVA_HOME` and `bin` directory paths |
| `jpackage --version` differs from `java --version` | The two executables come from different JDKs | Check `Get-Command`/`where.exe` or `type -a` |
| Option missing from `--help` | Current JDK does not support it yet, or option is for another OS | Use a supported option or intentionally upgrade the JDK |
| Option is in docs but missing on machine | Reading docs for a different JDK version | Open the man page for the exact release and check executable path |
| `--win-*` not visible on Linux | `--help` only shows options for the current platform | Run the check on a Windows runner |
| Old command runs but runtime changes after upgrade | Default behavior changed between JDKs | Read release notes, test runtime and service providers |
| `--help` shows option but packaging command fails | Wrong value, wrong mode, or missing system prerequisites | Check the full option description and `--verbose` logs |

## 14. Self-Check Exercise

A Windows pipeline is upgraded from JDK 17 to JDK 25. The old script uses `--win-shortcut` and `--jlink-options`. After upgrading, the team wants to add `--app-content`.

Answer the following:

1. Which command confirms the actual packaging tool version?
2. Which command lists the options supported on the current Windows runner?
3. Why is running `java --version` alone not enough to confirm that `jpackage` comes from the same JDK?
4. If `--app-content` does not appear in `--help` output, what should the next step be?
5. Why should the runtime be retested when upgrading from JDK 17 to JDK 25 even if the old script still accepts the old syntax?
6. Can `jpackage --help` output on Windows be used to verify that `--mac-sign` is supported on macOS?

**Answers:**

1. `jpackage --version`.
2. `jpackage --help` run with the exact executable on the Windows runner.
3. Because `java` and `jpackage` could be resolved from different JDK directories in `PATH`; each executable's path must be checked.
4. Consult the man page of the exact JDK and confirm the tool version. If the JDK does not support it, do not use that option in the current environment.
5. Because starting in JDK 25, runtime images created by `jpackage` changed service binding behavior; applications using `ServiceLoader` may need `--bind-services`.
6. No. Help displays options for the running platform; you must check on a macOS runner or platform-appropriate documentation.

## Key Takeaways

**Always check `jpackage --version` and `jpackage --help` from the exact JDK, exact executable, and target operating system before writing or upgrading packaging scripts.** `--version` confirms the tool version; `--help` shows usage and options accepted by the current tool on the current platform. Compare `java`, `javac`, and `jpackage` paths against `JAVA_HOME`, read documentation for the same release, and then test the application image and installer. Do not take a newer JDK's option list as a guarantee for an older JDK.

## References

- [Oracle Java SE 16 — The jpackage Command](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jpackage.html)
- [Oracle Java SE 17 — The jpackage Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jpackage.html)
- [Oracle Java SE 25 — The jpackage Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html)
- [Oracle Java SE 26 — The jpackage Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html)
- [Oracle Java SE 26 — Packaging Overview](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html)
- [JEP 392 — Packaging Tool](https://openjdk.org/jeps/392)
