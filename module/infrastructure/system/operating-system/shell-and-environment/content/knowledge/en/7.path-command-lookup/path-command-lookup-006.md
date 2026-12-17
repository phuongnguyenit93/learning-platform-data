# Distinguishing PATH from Module or Library Paths

## 1. Why does a command succeed yet still report missing libraries?

You enter the command:

```bash
python3 -c 'import example_package'
```

The shell finds the `python3` program, yet Python may report `ModuleNotFoundError`. Or you launch `java` successfully, yet the JVM reports it cannot find the application class. On another machine, the executable is located, yet the program fails to load `libexample.so` or a required DLL.

Those errors refer to **different lookup stages**. The search path for executable programs, the search path for language modules, and the search path for native libraries are not a single unified list.

This lesson belongs to the **PATH and Command Lookup** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. When mastering shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripts, and Bash/PowerShell processes, understanding this boundary helps you configure applications in the right place, diagnose failures quickly, and automate safely.

After this lesson, you can:

- Explain accurately that `PATH` is used to find executables by name and when the shell does not need to consult `PATH`.
- Distinguish **executable search path**, **module/package search path**, **classpath/module path**, and **dynamic-link library search path**.
- Inspect command lookup in Bash, PowerShell, and Windows without equating aliases, functions, and cmdlets with external programs.
- Recognize the roles of `sys.path`/`PYTHONPATH`, `PSModulePath`, Node.js package resolution, Java classpath/module path, and native library loaders.
- Diagnose a program that runs yet fails to import a module or load a shared library.
- Avoid adding untrusted directories to search paths merely as a temporary workaround.

## 2. Three different questions, three systems that answer them

When saying “not found”, first clarify **which component** is being searched for:

| Question | Component that usually answers | Example |
|---|---|---|
| **Where is the `python` command?** | Shell or executable lookup API, using `PATH` and platform rules | Bash `command -v python3`, PowerShell `Get-Command python` |
| **Where is the `requests` package for Python to import?** | Python interpreter, using `sys.path` and the import system | `python -c 'import requests'` |
| **Where is `libexample.so`/`example.dll` to load?** | OS dynamic-link loader or corresponding runtime | ELF loader, macOS dyld, Windows DLL loader |

Never call all three “`PATH`” and apply the same fix to all of them. Each kind of path has its own **configuration source**, **name resolution mechanism**, **timing of application**, and **security boundaries**.

A complex application system may traverse all three layers:

```mermaid
flowchart TD
    A["User types python -m app"] --> B["Bash / PowerShell resolves python"]
    B --> C["Python executable selected"]
    C --> D["Python searches for module app in import paths"]
    D --> E["Import another Python package"]
    E --> F{"Has native extension / external library?"}
    F -->|"No"| G["Application continues running"]
    F -->|"Yes"| H["Runtime and native loader locate .so / .dylib / .dll"]
    H --> G
    B -. "PATH: locates executable" .-> C
    D -. "sys.path: locates Python module" .-> E
```

The example in the diagram does not assume every application uses native libraries. Python's import path and the native loader's path may interact when using extensions, yet they **do not replace each other**.

## 3. What does PATH actually contain?

`PATH` is an environment variable listing the **directories** that a shell or executable lookup mechanism can check when a user requests a command by **name**, such as `git`, `python`, or `node`.

On Linux/macOS, directories in `PATH` are normally separated by a colon `:`:

```bash
printf '%s\n' "$PATH"
printf '%s\n' "$PATH" | tr ':' '\n'
```

Illustrative example, not a fixed value across all machines:

```text
/usr/local/bin:/usr/bin:/bin:/home/user/.local/bin
```

On Windows, `Path` entries are usually separated by a semicolon `;`. PowerShell can display entries using the platform's separator:

```powershell
$env:Path -split [IO.Path]::PathSeparator
```

`[IO.Path]::PathSeparator` is more portable than assuming `;` across all PowerShell platforms, since PowerShell also runs on Linux/macOS.

### PATH contains directories, not a package list

Suppose there is an executable at `/opt/tools/bin/mytool`. If `/opt/tools/bin` is in `PATH`, the shell can find `mytool` when typing the command name. That **does not mean** Python will find a library `my_package` inside `/opt/tools/bin`, or that the JVM will automatically add JAR files in that directory to its classpath.

Conversely, adding a directory containing Python packages to `PYTHONPATH` does not guarantee finding an executable `mytool`. The two mechanisms accept different kinds of objects.

### Not every command name needs PATH

In a shell, a command name may point to:

- An **alias** or **function** defined in the session.
- A **builtin/cmdlet** provided by the shell.
- An **executable/script** found per shell and OS rules.

In Bash, when invoked via a path containing `/` such as `./bin/mytool` or `/usr/bin/git`, Bash normally executes the specified path rather than searching for the executable name in `PATH`. In PowerShell, you can use paths like `./tool` or `.\tool.exe`, depending on the OS.

Do not confuse “command name resolved” with “program ran successfully” or “all program dependencies were resolved”.

## 4. Bash: inspecting executables and command-name shadowing

Common inspection commands in Bash:

```bash
type -a python3
command -v python3
type -a git
```

- `type -a` shows multiple ways Bash knows to resolve a name: aliases, functions, builtins, and executables found.
- `command -v` prints how the shell recognizes a command name; **it is not always an executable file path**, as the name could be a builtin or function.
- If an executable path is required, verify the result is an external program rather than assuming `command -v` output is always an absolute path.

Bash remembers previously located external command paths in its `hash` table. When an executable is moved or the command list changes, inspecting this table helps diagnose issues:

```bash
hash                 # list remembered paths (if any)
hash -r              # clear the remembered external command path table
```

`hash -r` clears lookup info only for the **current Bash session**; it does not uninstall programs, clear `PATH`, or affect Python's import cache. Bash usually invalidates hash entries when `PATH` is reassigned, yet checking the hash table remains helpful when you suspect stale resolution.

### Role of quoting

```bash
tool_dir='/opt/My Tools/bin'
export PATH="$tool_dir:$PATH"
```

Double quotes preserve spaces inside the directory name during string assignment. However, this changes only the **contents of `PATH`**; it does not make packages or libraries there importable.

To run an executable at a known location, specifying the path avoids name ambiguity:

```bash
"/opt/My Tools/bin/mytool" --version
```

The command only runs if the executable actually exists and has appropriate permissions. `PATH` does not grant execute permission; it only affects command name lookup. If a path names an untrusted directory, putting it at the front of `PATH` can cause the shell to pick a spoofed same-named program.

## 5. PowerShell: command lookup is not only executables

PowerShell has a command system comprising aliases, functions, cmdlets, and native applications.

```powershell
Get-Command python -All -ErrorAction SilentlyContinue
Get-Command Get-ChildItem -All
Get-Command ls -All
```

`CommandType` and `Source` help distinguish what a name points to:

| Common CommandType | Nature | Does PATH solely determine it? |
|---|---|---|
| `Alias` | Alternate name for another command | No |
| `Function` | PowerShell function | No |
| `Cmdlet` | Command provided by a PowerShell module or built-in | No; modules have their own discovery mechanism |
| `Application` | Native executable located | Can involve `Path` and OS rules |
| `ExternalScript` | PowerShell script by path | Follows PowerShell script resolution rules |

For example, `ls` in a PowerShell session may be an alias for `Get-ChildItem` rather than a native `ls`. On Windows, `where` can also be interpreted as `Where-Object` in PowerShell; when you need the Windows `where.exe` utility, call `where.exe` explicitly:

```powershell
where.exe python
```

The command above is appropriate only on Windows and searches for executables per `where.exe` rules; for cross-platform PowerShell, `Get-Command` is usually clearer.

PowerShell does not run an executable in the current directory by default just because you type a bare name. When specifying a program there, use a path like `./tool` or `.\tool.exe`. This reduces the chance of accidentally running a duplicate-named program in an untrusted directory.

## 6. Why does “Python runs” not mean “packages can be imported”?

Python is a classic example of the difference between executable search and module search.

Suppose Bash locates `python3`:

```bash
command -v python3
python3 -c 'import sys; print(sys.executable)'
```

The first line asks **Bash** how it resolves the name `python3`. The second line runs Python and asks **the Python interpreter** which executable is running. The two outputs can differ in representation, especially with symlinks, wrappers, or version managers.

To inspect where Python looks for modules:

```bash
python3 -c 'import sys; print("\n".join(sys.path))'
```

`sys.path` is the module search path list for Python's import system, built from multiple sources such as program/script location, `PYTHONPATH`, the standard library, site-packages, and Python environment configuration. It is **not simply a copy of `PATH`**.

### Finding a specific module without executing it

If a module name is valid and you want to see where it can be found, you can use `importlib.util.find_spec`:

```bash
python3 -c 'import importlib.util; print(importlib.util.find_spec("json"))'
```

`json` is a Python standard library module. The output may be a `ModuleSpec` object describing its location/loader, or `None` if the module is not found. For submodule names, `find_spec` may need to import parent packages; therefore, do not run module probing on untrusted code as a security measure.

A package installed for **Python interpreter A** is not automatically present in `sys.path` of **Python interpreter B**. This is very common when a machine has multiple Python installations or virtual environments.

## 7. PYTHONPATH, sys.path, and virtual environments

`PYTHONPATH` is a Python environment variable used to add directories to the import search path when Python initializes under normal conditions. It is not the shell's `PATH`.

| Configuration | Primary effect | What does it NOT do automatically? |
|---|---|---|
| `PATH=/.../bin:...` | Helps the shell locate executables, potentially picking another Python | Does not automatically add arbitrary packages to the running Python's `sys.path` |
| `PYTHONPATH=/.../modules` | Appends/prepends paths for Python module lookup | Does not help the shell find new executables |
| `sys.path.insert(...)` | Modifies import paths inside the current Python process | Does not persist config or alter shell `PATH` |
| Python virtual environment | Provides an isolated interpreter and package set; activation typically edits `PATH` | Does not mean every program on the machine uses the same packages |
| `python -m pip` | Runs `pip` using the exact Python invoked | Does not guarantee `python` points to the interpreter you assume if `PATH` differs |

Bash example, assuming you have a directory holding custom modules:

```bash
export PYTHONPATH="/home/user/project/shared_python:${PYTHONPATH-}"
python3 -c 'import sys; print("\n".join(sys.path))'
```

This way of adding is an illustrative example, not a universal recipe: if `PYTHONPATH` was previously empty, a trailing `:` on Unix can represent an empty component affecting import paths. In code that needs to be safe and reproducible, avoid unintended empty path entries and prefer virtual environments or explicit package installation.

**Do not use `PYTHONPATH` as a default solution to “fix every import error”.** Arbitrary import paths can shadow the real package, causing the application to import code from an unexpected directory.

### Virtual environments affect both mechanisms differently

Example of creating a virtual environment, if Python 3 is installed:

```bash
python3 -m venv .venv
source .venv/bin/activate

command -v python
python -c 'import sys; print(sys.executable); print(sys.prefix)'
python -m pip --version
```

- `activate` typically prepends the virtual environment's executable directory to the **current shell's** `PATH`, so `python` points to the interpreter inside the virtual environment.
- The interpreter inside the virtual environment has its own import path configuration, typically including that environment's site-packages.
- The two effects are related but not a single variable: `PATH` helps **select Python**, while Python's configuration governs **finding packages**.
- You **do not have to activate** a venv to use it: you can directly invoke `.venv/bin/python` on Unix or `.venv\Scripts\python.exe` on Windows.

Never treat a successful `pip install ...` command as proof that the `python` invoked afterward sees the package. Using `python -m pip` with the **exact target interpreter** generally avoids installing into the wrong environment.

## 8. Diagnosing “python runs, module does not exist”

A diagnostic workflow without immediately editing config files:

1. Check which interpreter the shell selects: Bash `type -a python3`, PowerShell `Get-Command python -All`.
2. Check which interpreter is running: `python -c 'import sys; print(sys.executable)'`.
3. Check where the interpreter looks for modules: `python -c 'import sys; print(sys.path)'`.
4. Check packages installed via that exact interpreter: `python -m pip show package-name` if pip is present; the distribution name when installing can differ from the **module name used to import**.
5. Check the active virtual environment: `sys.prefix` and `sys.base_prefix`, plus the executable path.
6. Only after understanding the cause should you decide to install the package in the right environment, fix project structure, or adjust import paths.

A confusing example output:

```text
PATH selects /usr/bin/python3
Package was installed in /home/user/project/.venv/...
=> /usr/bin/python3 may fail to find that package.
```

Adding `.venv/bin` to `PYTHONPATH` misses the target: that directory mainly holds executables/scripts, not Python's default package storage. Use the right venv interpreter or intentionally configure the application's import paths.

In PowerShell, when Python is available:

```powershell
Get-Command python -All
python -c 'import sys; print(sys.executable); print(sys.path)'
python -m pip --version
```

These commands are read-only and require no changes to `PATH` or your profile.

## 9. PowerShell module path: PSModulePath is not PATH

PowerShell has a **module** system providing cmdlets, functions, providers, or other PowerShell components. The `PSModulePath` environment variable holds directories PowerShell uses when **searching for modules**.

```powershell
$env:PSModulePath -split [IO.Path]::PathSeparator
Get-Module -ListAvailable | Select-Object -First 10 Name, Version, Path
```

Meanwhile:

```powershell
$env:Path -split [IO.Path]::PathSeparator
Get-Command pwsh -All -ErrorAction SilentlyContinue
```

The two lists serve two different purposes:

| Value | Effect | Related error example |
|---|---|---|
| `$env:Path` | Locates native executables, e.g., `pwsh`, `git` | `pwsh` cannot be found from terminal |
| `$env:PSModulePath` | Supports locating PowerShell modules during import/autoload | `Import-Module MyModule` fails to find module |
| Path passed to `Import-Module` | Targets a specific module or manifest | Module exists but is not in default search directories |

Module check example, when that module is present:

```powershell
Get-Module -ListAvailable Microsoft.PowerShell.Management
Import-Module Microsoft.PowerShell.Management -ErrorAction Stop
Get-Command Get-ChildItem -All
```

PowerShell has **module autoloading**: calling a cmdlet/function exported by a module can trigger PowerShell to locate and load the matching module. Thus, `Get-Command -All` must be understood within PowerShell's command resolution system, not merely as probing for an executable file in `PATH`.

### Do not confuse module names with executable names

A directory containing `MyModule.psm1` does not automatically let Bash find a `MyModule` command; conversely, an executable `mytool.exe` in `PATH` does not automatically become a PowerShell module loadable by `Import-Module` by name.

To import a module from a specific path when appropriate:

```powershell
# Example; run only when the module actually exists and has been inspected.
# Import-Module -Name '/path/to/MyModule.psm1'
```

Only import trusted modules. PowerShell modules can execute code during import; do not add uncontrolled directories to `PSModulePath` just to “make it work”.

## 10. Node.js: PATH finds node, module resolver finds packages

In a Node.js project, the shell needs to locate the `node` or `npm` executable. Yet when JavaScript contains:

```javascript
const path = require('node:path');
const packageName = require('some-package');
```

Node.js performs **module resolution** according to runtime rules rather than simply looking up `some-package` in the `PATH` environment variable.

For regular packages, resolution depends on the importing file, `node_modules` layout, `package.json` fields, package exports configuration, and CommonJS/ESM rules. Node.js makes an important distinction between:

- **CLI tool executables**, such as `node`, `npm`.
- **Packages/modules** loaded via `require(...)` or `import`.
- **Package executables** exposed in `node_modules/.bin` when a package declares `bin`.

Example checking the runtime location:

```bash
command -v node
node -p 'process.execPath'
```

When a package is installed in a project, you can check where CommonJS resolves it:

```bash
node -p 'require.resolve("some-package")'
```

If the package is not installed or the name is not exported per package rules, Node.js may report an error. This example is meaningful only when replacing `some-package` with an actual project package. Do not treat `require.resolve` as identical to every ESM `import` case; export conditions and resolution algorithms can differ.

### Why do npm scripts run CLIs that fail when typed directly?

When running `npm run <script>`, npm typically augments `PATH` with appropriate `node_modules/.bin` directories **for the script execution environment**. As a result, a CLI command from a package can run inside an npm script yet fail to be found when typed directly in a normal terminal.

This **does not mean** npm added all of `node_modules` to the parent shell's `PATH`, nor that Node.js imports packages via `PATH`. Two independent features are being used together.

Node.js also has the `NODE_PATH` variable for certain legacy **CommonJS** lookup behaviors; it does not replace standard package-based resolution and is not applied identically by ESM. Avoid presenting `NODE_PATH` as a universal package lookup mechanism in modern Node.js.

## 11. Java: PATH, classpath, and module path are three separate layers

For Java, `PATH` helps the shell find `java` and `javac`. Meanwhile, the JVM needs to locate **application classes and resources** via the classpath or corresponding module mechanism.

| Mechanism | Components looked up | Example |
|---|---|---|
| `PATH` | `java`, `javac` executables | `java -version` |
| **Classpath** (`-cp`/`-classpath`, sometimes `CLASSPATH` var) | Classes and resources, including directories and JARs | `java -cp build/classes:lib/example.jar com.example.Main` on Unix |
| **Module path** (`--module-path`/`-p`) | Java named modules per JPMS | `java --module-path mods -m com.example.app/com.example.Main` |
| **Native library lookup** | Native libraries for JNI or other dependencies | Can involve `java.library.path` and the OS loader |

Here is a classpath example on Unix (assuming classes/JARs already exist):

```bash
java -cp 'build/classes:lib/example.jar' com.example.Main
```

On Windows, the classpath entry separator is typically `;`, so the syntax differs. The pattern above does not create `com.example.Main`; it requires that class to already be built and actually present on the classpath.

For the Java module system:

```bash
java --module-path mods -m com.example.app/com.example.Main
```

The command is a structural example requiring module `com.example.app` and an appropriate main class. It cannot be “fixed” merely by adding the `mods` directory to `PATH`.

### Notes on JARs and native libraries

Running `java -jar app.jar` involves the JAR's manifest and packaging configuration; when using `-jar`, user classpath settings passed via `-cp` do not have the same effect as in a normal class invocation. Having `java` run does not mean the JVM sees every dependency JAR.

With JNI and native libraries, Java may need to look up an OS library. `java.library.path` relates to the JVM's native library search, while dependencies of that native library may continue to be resolved by the **OS loader**. Again, this is a separate layer from the Java classpath.

## 12. Native libraries: Linux, macOS, and Windows do not share one loader path

A “library” can be a language package, JAR, PowerShell module, or a **dynamically linked native library** such as `.so`, `.dylib`, or `.dll`. The last category is typically resolved by the OS/runtime loader.

### Linux and ELF shared libraries

A Linux executable may be found by the shell in `PATH` yet still fail to start if the dynamic linker cannot find `libexample.so`. Search sources typically involve names/paths embedded in the binary, `RPATH`/`RUNPATH` as applicable, `LD_LIBRARY_PATH` when permitted, loader caches, and system directories.

```bash
# Inspect dependency metadata on a trusted binary (if tools are available):
# readelf -d /path/to/program
# ldd /path/to/trusted-program
```

Never run `ldd` on an untrusted executable just to “check” it, because some implementations and scenarios carry code-execution risks. When inspecting untrusted files, choose appropriate static analysis tools.

`LD_LIBRARY_PATH` **is not the same as `PATH`**. It can affect ELF library lookups in certain contexts yet is ignored or restricted in secure execution modes such as set-user-ID programs. Setting it globally to fix one error can inadvertently load a different library version, trigger ABI errors, or open security risks.

### macOS and the dynamic loader

macOS uses `dyld`; library resolution involves linked paths, `@rpath`, `@loader_path`, `@executable_path`, and related settings. Certain `DYLD_*` variables can affect loading when permitted, though **System Integrity Protection** and other mechanisms can restrict or strip their influence for protected executables.

Therefore, do not assume adjusting `PATH` or `DYLD_LIBRARY_PATH` on macOS will fix every library loading error.

### Windows and DLL loading

On Windows, an executable may be found via `Path` or invoked by full path, yet the Windows DLL loader still uses its **own DLL search rules**. Those rules depend on factors such as how the app loads DLLs, KnownDLLs, the application directory, system directories, Safe DLL Search Mode, and loader configuration. `PATH` can participate in certain DLL lookup scenarios on Windows, yet it is **neither the sole mechanism nor prioritized identically to every executable lookup**.

Thus, saying “PATH has nothing at all to do with DLLs on Windows” is also inaccurate. What is true is that **executable lookup and DLL lookup follow different rules** and cannot be substituted for one another via a single variable assignment.

**Operational principle:** for native libraries, prefer platform-supported packaging, linked paths, and library-loading APIs rather than appending arbitrary directories to global loader path variables.

## 13. Shell scripts, `source`, and modules are not the same mechanism

In Bash, a script or shell snippet loaded with `source`/`.` is not like a Python package or PowerShell module.

```bash
# Run a script file in a child Bash:
bash ./scripts/task.sh

# Execute a file that has appropriate permissions/shebang:
./scripts/task.sh

# Load file contents into the current shell:
source ./scripts/helpers.sh
```

`source` executes the file's contents in the current shell and can alter variables, aliases, functions, options, and working directory. It is not a pure or inherently safe “library import”; only source files you have inspected and trust.

When using a path containing `/` such as `./scripts/helpers.sh`, the file location is explicitly relative to the working directory. Do not assume Bash will search for sourced files along the same list as Python's import path.

A Bash function defined by sourcing a file belongs to the running shell session; when opening a new shell or calling an external program, that function does not automatically become an executable findable via `PATH`.

PowerShell `Import-Module`, Python `import`, and Node.js `import` carry semantics specific to their respective runtimes; do not treat them as synonyms of `source` merely because all facilitate code reuse.

## 14. Temporary vs. persistent configuration: do not confuse scopes

When you run:

```bash
export PATH="/opt/tools/bin:$PATH"
```

you are modifying the **current Bash** environment, and child processes created afterward can inherit that value. You have **not** written a persistent configuration for new Bash sessions or the system.

Similarly, in PowerShell:

```powershell
$env:PSModulePath = '/some/modules' + [IO.Path]::PathSeparator + $env:PSModulePath
```

this changes the **current PowerShell process** environment. It does not set User/Machine policy on Windows, does not guarantee already-running apps see the new value, and does not turn modules in that folder into native commands findable via `PATH`.

### Each execution environment can have different sources

| Where it runs | Typical configuration sources | Pitfalls |
|---|---|---|
| Interactive Bash | Inherited `PATH` and applicable Bash startup files | `~/.bashrc` is not automatically read by every service |
| Interactive PowerShell | Process environment, PowerShell profile when loaded | `$PROFILE` is not configuration for every Windows program |
| CI job | Workflow/runner environment variables, image, individual steps | Another step may have a different scope or shell |
| Container | Image, runtime config, container creation env vars | Editing the outer shell does not update a running container |
| Systemd service | Service manager config and service environment | Does not read user profiles by default |
| Python virtual environment | Dedicated interpreter and site-packages; activation typically edits `PATH` | `python -m pip` from another interpreter installs into the wrong place |
| Java application | JVM executable, classpath/module path, and package dependencies | Having `java` in `PATH` does not mean app JARs have all dependencies |

Before “fixing the environment”, determine which component is actually missing and **which process** needs that configuration.

## 15. Security: search paths are also trust boundaries

A search path list does not only govern convenience; it affects **which code can be executed or imported**.

### PATH and executable shadowing risks

If a directory writable by others precedes trusted directories in `PATH`, the shell can pick a spoofed same-named executable. On Unix, leaving `.` or an empty entry in `PATH` can cause the current directory to participate in executable lookup depending on the shell/execution mechanism, increasing risk when working in directories holding untrusted content.

Prefer:

- Invoking verified executable paths in sensitive tasks.
- Never adding temporary directories or other users' working directories to the front of `PATH`.
- Checking the actual resolution via `type -a` or `Get-Command -All` before trusting a program name.
- Not assuming `PATH` itself guarantees an executable's signature, origin, or permissions.

### Module paths and accidental code import risks

Likewise, `PYTHONPATH`, `PSModulePath`, or `node_modules` resolution can cause a runtime to **load unintended code**. Duplicate package names coming from different directories can trigger bugs or *module shadowing/dependency confusion* risks.

- Never add untrusted directories to import paths.
- Never automatically import modules from downloaded data without verifying provenance.
- Pin/provision dependencies per project and verify the interpreter/runtime.
- Do not use `LD_LIBRARY_PATH` or global DLL paths to “try every directory” while diagnosing.
- Avoid printing all environment variables to logs; they may contain sensitive paths or secrets.

Quoting and passing separate arguments preserve paths with spaces, yet **never turn an untrusted directory into a safe code source**.

## 16. Diagnostic matrix: which path type does an error message point to?

| Error / symptom | Likely failing layer | Check first |
|---|---|---|
| Bash: `command not found: python3` | Executable lookup via shell/`PATH` | `type -a python3`; inspect Python install directory |
| PowerShell: `The term 'git' is not recognized` | PowerShell command name resolution | `Get-Command git -All`; inspect `Path` |
| Python: `ModuleNotFoundError: No module named 'x'` | Python import path / package | `sys.executable`, `sys.path`, right Python environment |
| Python: package shows in pip yet cannot be imported | Installed in another interpreter or different import name | `python -m pip show ...`; check Python instance |
| PowerShell: `Import-Module: ... was not loaded` | Module location, compatibility, or module error | `Get-Module -ListAvailable`, `PSModulePath`, actual error details |
| Node.js: `Cannot find module 'x'` | Node module resolution | Project structure, `node_modules`, `package.json` |
| Java: `ClassNotFoundException` or `NoClassDefFoundError` | Classpath / module / dependency | `-cp`, `--module-path`, JARs and dependencies |
| Linux: `error while loading shared libraries` | Native ELF loader | `.so` name, RUNPATH/RPATH, loader config; not just `PATH` |
| macOS: `Library not loaded: ...` | dyld / native linking | `@rpath` and applicable linked paths |
| Windows: “DLL not found” or native DLL load failure | DLL loader / runtime | Correct architecture, dependencies, DLL search mechanism |
| Can invoke `python` yet runs wrong installation | Executable lookup / venv | `Get-Command -All` or `type -a`, `sys.executable` |
| Runs inside npm script, fails when typed in CLI | `PATH` augmented specifically for npm script | `node_modules/.bin`, script environment |

**One error message can have multiple causes.** For example, `NoClassDefFoundError` can result from a missing class during initialization or a dependency error, not only an incorrect classpath entry. Use this table as an investigation starting point, not an absolute conclusion rule.

## 17. Step-by-step diagnostic workflow before editing configuration

1. **Record the exact error and missing component name.** Is it a command, module, class, or native library file?
2. **Identify the launching process and shell.** Bash terminal, PowerShell, IDE, CI job, or service have different environments.
3. **If a command is missing:** ask how the shell resolves the name using `type -a`/`command -v` in Bash or `Get-Command -All` in PowerShell.
4. **If a package/module is missing:** query the runtime itself using runtime tools (`sys.path`, `Get-Module -ListAvailable`, `require.resolve`, `-cp`/`--module-path`).
5. **If a native library is missing:** inspect the binary's name and architecture, native dependencies, and loader settings on the target platform.
6. **Compare configuration between the working and failing environments:** same tool version, interpreter, virtual environment, working directory, and search paths?
7. **Fix at the right layer:** add the executable directory to `PATH`, install the package for the right Python, install/import the PowerShell module in the right place, declare Java classpath, or fix native dependency packaging.
8. **Verify in a new session / actual task** if configuration was saved persistently. Changing variables in your terminal does not automatically update an already-running service.
9. **Do not mask errors by over-broadening scope.** Never add entire projects, temporary folders, or untrusted directories to every search variable.

For errors occurring in automation, log the **selected executable/interpreter path**, runtime version, and path types used, instead of exposing the entire environment containing secrets.

## 18. Lab A: same Python, changing module path without changing PATH

This exercise uses Python's standard library and a temporary directory. It demonstrates that Python can locate an additional module via `PYTHONPATH` of a **child process**, even though the parent process's `PATH` does not change.

```python
import os
import sys
import tempfile
import subprocess
from pathlib import Path

with tempfile.TemporaryDirectory(prefix="path-vs-module-") as tmp:
    module_dir = Path(tmp) / "modules"
    module_dir.mkdir()
    (module_dir / "lesson_module.py").write_text(
        "VALUE = 42\n", encoding="utf-8"
    )

    env = os.environ.copy()
    env["PYTHONPATH"] = str(module_dir)

    code = "import lesson_module; print(lesson_module.VALUE)"
    result = subprocess.run(
        [sys.executable, "-c", code],
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )

    print("Executable:", sys.executable)
    print("Value from module:", result.stdout.strip())
print("Parent PATH unchanged:", os.environ.get("PATH") == env.get("PATH"))
```

Expected output: `Value from module: 42`. `sys.executable` remains the lab's Python executable, while the child Python receives its own `PYTHONPATH` to import `lesson_module`. The temporary directory and file are cleaned up upon exiting the `with` block.

The check uses `get` so it still works even if neither environment defines `PATH`. No modification to `PATH` is needed for this lab to run. If Python is specially configured to ignore environment variables (for example, running in isolated mode), the result may differ; check the interpreter mode in that case.

## 19. Lab B: inspecting the two lists separately in PowerShell

In PowerShell, the following commands are **read-only** and do not alter profiles or environment settings:

```powershell
Write-Output '--- Executable search directories ---'
$env:Path -split [IO.Path]::PathSeparator |
    Select-Object -First 8

Write-Output '--- PowerShell module search directories ---'
$env:PSModulePath -split [IO.Path]::PathSeparator |
    Select-Object -First 8

Write-Output '--- Cmdlet/module example ---'
Get-Command Get-ChildItem -All |
    Select-Object -First 3 Name, CommandType, Source

Get-Module -ListAvailable |
    Select-Object -First 5 Name, Version, Path
```

**Observation:** directories containing executables and directories containing modules are not necessarily the same. Cmdlets have `Source` showing their module/command source rather than necessarily a path to an executable.

Next, try `Get-Command python -All -ErrorAction SilentlyContinue` if Python is installed to see a native application. The difference lies in the **kind of object being searched for**, not merely the path-list delimiter character.

## 20. Self-check questions

1. Why can `python` be in `PATH` yet `import requests` still fail?
2. How do `PATH` and Python's `sys.path` differ in what they search for and who performs the search?
3. Why is running `python -m pip` with the exact interpreter usually better than typing an arbitrary `pip` command?
4. When activating a Python virtual environment, in what two steps do executable lookup and Python import behavior change?
5. What is `PSModulePath` used to find? Can it replace `Path` for finding the `pwsh` executable?
6. In PowerShell, why might `Get-Command ls` not point to a native executable?
7. What need does `node_modules/.bin` serve, and why can an npm script run a CLI that a normal terminal cannot find?
8. For Java, is adding a JAR to `PATH` equivalent to `java -cp ...`? How does `--module-path` differ from classpath?
9. Why should a missing `libexample.so` error on Linux not be fixed by default by adding the library directory to `PATH`?
10. On Windows, is it true that `PATH` has absolutely nothing to do with DLL lookup?
11. When a script runs in a terminal yet fails in a service, what should you check before editing a profile?
12. Why can adding an untrusted directory to the front of `PATH`, `PYTHONPATH`, or `PSModulePath` be dangerous?

**Suggested answers:** (1) `PATH` locates executables, whereas Python imports via the running interpreter's `sys.path`; (2) the two lists serve two different resolvers; (3) avoids installing packages into the wrong interpreter; (4) activation usually selects the venv executable via `PATH`, while the venv interpreter has its own site-packages; (5) locates PowerShell modules, does not replace executable search; (6) the name can be an alias/function/cmdlet; (7) holds package-provided executables and npm augments `PATH` specifically inside scripts; (8) no, classpath is for classes/JARs and module path is for named modules; (9) the ELF loader does not search for libraries via executable `PATH`; (10) no, `PATH` can participate in some DLL search modes yet is not the sole mechanism; (11) actual executable, runtime version, parent environment, working directory, module path, and dependencies; (12) risks executing/importing shadowed or spoofed code.

**Remember:** `PATH` answers **“which program to run?”**, while each runtime and library loader answers **“which code/dependencies to load?”**. A shell finding an executable is only the **first step**. Diagnosing the exact missing component and lookup mechanism before editing configurations keeps Bash, PowerShell, and automation environments consistent, safe, and verifiable.
