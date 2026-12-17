# Variables for Finding Modules, Libraries, and Helper Programs

A program runs when typing `python`, yet `import mypackage` reports the module cannot be found. `gcc` compiles a program, yet running it reports `libexample.so` is missing. In PowerShell, `Get-Command git` finds Git, while `Import-Module CompanyTools` fails. Or a script works in a personal terminal yet fails when invoked by a CI runner, Windows Service, or cron.

These errors all relate to **tool environments**, yet none can all be fixed simply by adding directories to `PATH`: executables, language modules, linked libraries, and helper programs are resolved by **different mechanisms** at **different times**.

This lesson belongs to the **Tool Environments** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The goal is to master paths, environment variables, quoting, shells, and processes for safe, verifiable tool configuration; distinguish Bash, CMD, and PowerShell; and understand why a terminal change does not necessarily apply to other processes.

> **Safety principle:** examples by default only read information or modify variables in a **subshell or test process**. Never alter machine-wide `PATH`, Registry/User/Machine environments, download and run unfamiliar modules, or prepend directories writable by others to any search path.

## 1. Four Very Different Search Layers

Before modifying environment variables, identify **what object is being searched for** and **which component performs the search**.

| Layer | Input example | Who typically searches? | Related variables/mechanisms |
| --- | --- | --- | --- |
| **Executable** | `python`, `git`, `node`, `mytool` | Shell and OS/launcher command lookup. | `PATH`/`Path`, `PATHEXT` on Windows CMD; aliases/functions/builtins may take precedence. |
| **Language module** | Python `import pkg`, PowerShell `Import-Module`, Java classes, Node `import` | Each language's runtime, interpreter, or module resolver. | `PYTHONPATH`, `PSModulePath`, `CLASSPATH`, `NODE_PATH` in applicable scopes, virtual environments, package layouts. |
| **Build-time library** | `.h` headers, `.a`/`.so`/`.lib` libraries, `.pc` packages | Compiler, linker, build tool. | `CPATH`, `LIBRARY_PATH` in GCC, `PKG_CONFIG_PATH`, `CMAKE_PREFIX_PATH`, `-I`, `-L` flags, and build config. |
| **Runtime library** | `.so`, `.dylib`, `.dll` needed by an executable | OS/runtime dynamic loader. | `LD_LIBRARY_PATH` on many Linux systems, restricted `DYLD_*` on macOS, Windows DLL search order, embedded rpath/runpath, install dir. |
| **Helper program** | Editor, pager, SSH client, browser, credential helper | The application itself invoking helpers per its config. | `EDITOR`, `VISUAL`, `PAGER`, `GIT_EDITOR`, `GIT_PAGER`, `GIT_SSH`, `GIT_SSH_COMMAND`, tool-specific config. |

The table lists **five groups** to clarify helper programs alongside the four technical search layers. These five sets of variables are not interchangeable.

```mermaid
flowchart TD
    A["You invoke: mytool"] --> B["Shell / command lookup"]
    B -->|"PATH + shell rules"| C["Executable"]
    C --> D["OS dynamic loader"]
    D -->|"loader rules, rpath, libraries"| E["Native libraries"]
    C --> F["Language runtime"]
    F -->|"module resolver, package env"| G["Modules"]
    C --> H["Application invokes helper"]
    H -->|"EDITOR / tool-specific config"| I["Helper program"]
    J["Compiler and build tool"] -->|"separate header/lib/pkg search"| K["Build dependencies"]
```

**Diagnosing the wrong layer leads to fixing the wrong place.** A failing `import` is not solved by adding the Python executable to `PATH`; a runtime missing a `.so` is not solved by `PYTHONPATH`.

## 2. Environment Variables Are Inherited per Process, Not a Shared Database

An environment variable is a **string name–value pair** within a process's context, passed to child processes according to OS and launcher mechanisms. A shell can typically change the environment of **the shell process itself** and children spawned afterward.

```mermaid
flowchart TB
    A["Terminal / launcher"] --> B["Shell process A"]
    B --> C["Child: python"]
    B --> D["Child: git"]
    A --> E["Service / CI shell B"]
    B -.->|"cannot modify automatically"| E
```

If you change `PATH` in shell A, an already-running service, terminal B, or previously spawned child **is not automatically updated**.

### 2.1. Bash: Shell Variables and Exported Variables

```bash
DEMO_MODE=test
printf '%s\n' "$DEMO_MODE"

export DEMO_MODE
```

`DEMO_MODE=test` defines a variable in the shell; `export` marks it so children receive it via environment. You can also set an environment variable for a single invocation:

```bash
DEMO_MODE=test env | grep '^DEMO_MODE='
```

This illustrates syntax assuming `env` and `grep` are available. Never print all of `env` into public logs: it may contain tokens and secrets. In practice, print only known test variable names and values.

### 2.2. PowerShell: Process Environment

```powershell
$env:DEMO_MODE = 'test'
$env:DEMO_MODE
```

`$env:` accesses **environment variables** of the PowerShell process, not ordinary PowerShell variables like `$DEMO_MODE`. Child processes opened afterward typically inherit appropriately assigned values.

On Windows, there are also Process/User/Machine targets via .NET, the registry, and system policies. Editing User/Machine is a **persistent change** under Windows mechanics, not a small session experiment. On Linux/macOS, persistent storage does not work via a Windows-style registry model.

### 2.3. CMD: `set` and `setlocal`

```bat
@echo off
setlocal
set "DEMO_MODE=test"
echo %DEMO_MODE%
endlocal
```

`setlocal` confines changes to the batch scope. On Windows, `setx` writes configuration for future processes in supported scopes; it **does not** immediately change the current CMD environment and carries risks around `PATH`, variable expansion, and length limits. Do not run `setx PATH ...` for this lesson.

### 2.4. Each Child Can Receive a Different Environment

A CI launcher, container, IDE, or service can omit certain variables, alter `PATH`, set a different `HOME`, or run under a different account. Therefore, when diagnosing, inspect the **exact failing process**, not an unrelated terminal.

## 3. `PATH`: Finding Executables, Not Everything Else

`PATH` is a list of directories normally searched when a shell or program resolves an **executable name without a path**.

Bash example:

```bash
printf '%s\n' "$PATH"
command -v python3
type -a python3
```

PowerShell:

```powershell
$env:PATH
Get-Command python -All -ErrorAction SilentlyContinue
```

CMD:

```bat
echo %PATH%
where python
```

Results depend on actual installations. `command -v` or `Get-Command` can match an **alias, function, or builtin**, not solely an application. In CMD, `where` primarily searches for files under Windows rules and does not simulate all CMD builtins.

### 3.1. `PATH` Is Not a Single Directory

On Unix-like systems, `PATH` entries are typically separated by `:`:

```text
/usr/local/bin:/usr/bin:/bin
```

On Windows, entries are typically separated by `;`:

```text
C:\Tools\bin;C:\Windows\System32;C:\Windows
```

These strings are examples only. Entry **order** determines which executable wins when multiple matching names exist.

In cross-platform PowerShell:

```powershell
[IO.Path]::PathSeparator
[IO.Path]::DirectorySeparatorChar
```

The **`PATH` entry separator** and the **path component separator** are two distinct concepts.

### 3.2. Is the Current Directory Searched?

Bash/POSIX shells do not search the working directory unless `.` appears in `PATH`. PowerShell also generally requires explicit paths like `.\tool.exe` or `./script.ps1`, rather than executing files in CWD by bare name.

In CMD/Windows, executable lookup follows its own rules with interactions involving the current directory, file extensions, and configuration. **Never apply the same assumption to all three shells.**

When you want a specific file:

```bash
./tools/mytool
```

or PowerShell:

```powershell
& '.\tools\mytool.exe'
```

These paths are examples and do not imply the file exists. Explicit paths reduce the risk of **running the wrong version**; still verify trusted contents and provenance.

### 3.3. `PATHEXT` and Windows CMD

CMD uses `PATHEXT` to decide which executable/script extensions to search when the user omits an extension:

```bat
echo %PATHEXT%
where tool
where tool.exe
```

A bare name `tool` can resolve to `.COM`, `.EXE`, `.BAT`, `.CMD`, or another matching extension depending on environment and order. PowerShell has its own **command precedence** (aliases, functions, cmdlets, external commands) evaluated even before external executables.

Do not conclude `Get-Command tool` and `where tool` always pick the same target.

### 3.4. Adding to `PATH` Temporarily for a Test

Bash, inside a **subshell** to leave the parent shell unchanged:

```bash
(
  tool_dir="$HOME/.local/bin"
  if [ -d "$tool_dir" ]; then
    PATH="$tool_dir:$PATH"
    export PATH
    command -v mytool || printf 'mytool not found\n'
  fi
)
```

In PowerShell, save and restore the process value:

```powershell
$originalPath = $env:PATH

try {
    $toolDir = Join-Path $HOME 'tools'
    if (Test-Path -LiteralPath $toolDir -PathType Container) {
        $env:PATH = $toolDir + [IO.Path]::PathSeparator + $env:PATH
        Get-Command mytool -All -ErrorAction SilentlyContinue
    }
}
finally {
    $env:PATH = $originalPath
}
```

The PowerShell pattern **modifies only the process environment** and restores it, leaving User/Machine registry untouched. If `toolDir` is untrusted, **never prepend it to `PATH`**; this example assumes a directory you control.

## 4. Inspecting the Selected Executable and Version

Common problem: `python` is on `PATH`, yet the program actually invokes a different version than expected.

Bash:

```bash
type -a python3
command -v python3
```

PowerShell:

```powershell
Get-Command python -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source, Definition
```

CMD:

```bat
where python
```

Some tools use **shims, wrappers, or launchers**, so the resolved path is not necessarily the final runtime binary. For example, a `python` shim executable may dispatch to a different runtime.

### 4.1. `which` Is Insufficient in Many Cases

On Unix, `which` is often an external binary or shell-specific utility that cannot see aliases or functions in your current shell. In Bash, `type -a name` and `command -v name` track shell command resolution much more closely.

Still, even `type -a` does not prove an executable **is allowed to run**: permissions, ACLs, symlinks, `noexec` mounts, interpreters, and security policies can block execution. Check permissions and final resolved paths as needed.

### 4.2. Shell Command Lookup Cache

Some shells cache located executable paths for performance. In Bash:

```bash
hash
```

shows cached entries; when you **intentionally change `PATH`** and verify a lookup is stale, you can run:

```bash
hash -r
```

This clears the current Bash session's command lookup cache without modifying files or installations. **Do not apply `hash -r` literally to CMD or PowerShell.**

### 4.3. Programs Found in `PATH` Can Still Fail Due to Libraries

If the right executable is found yet prints:

```text
error while loading shared libraries: libexample.so: cannot open shared object file
```

that is usually a **dynamic library loader** issue, not a shell `PATH` lookup issue. Do not try to fix it by putting the `.so` directory in `PATH` and ignoring the loader.

## 5. Module Search Variables Must Match the Language

A program may find the right executable yet fail to find a **package or module**.

Examples:

```text
python executable ---> Python sys.path ---> Python module
pwsh executable   ---> PSModulePath      ---> PowerShell module
java executable   ---> classpath/module path ---> Java classes/modules
node executable   ---> Node resolver     ---> JavaScript package
```

**Each runtime has its own resolver.** `PATH` normally gets you to the interpreter, while the interpreter locates source/assemblies/modules by different rules.

| Technology | Common lookup mechanism | Key point to remember |
| --- | --- | --- |
| Python | `sys.path`, `PYTHONPATH`, `site-packages`, virtual environments. | `PYTHONPATH` adds import locations; does not install packages. |
| PowerShell | `PSModulePath`, `Import-Module`, module autoloading. | Not the executable `PATH`. |
| Java | Classpath via `-cp`/`-classpath` or `CLASSPATH`; module path for Java modules. | Classpath differs from the `java` executable `PATH` and native library path. |
| Node.js | Resolver from importer location, `node_modules`, `package.json`, ESM/CommonJS rules. | `NODE_PATH` only affects some legacy CommonJS paths; not a general fix. |
| Ruby | `$LOAD_PATH`, `RUBYLIB`, RubyGems/Bundler. | Gem environment/version is a separate layer. |
| Perl | `@INC`, `PERL5LIB`. | Does not change executable `PATH`. |
| Go | Go modules/workspaces and toolchain caches; `GOPATH`, `GOMODCACHE` where applicable. | Go modules are not solved simply by adding a source dir to a `PATH`-like variable. |
| Rust | Cargo registry/workspaces, `CARGO_HOME`, `RUSTUP_HOME`. | These variables do not put a crate executable into `PATH`. |

## 6. Python: `PYTHONPATH`, `sys.path`, and Virtual Environments

Python has a **module search path** exposed as `sys.path`. When the interpreter starts, `sys.path` is built from multiple sources, including:

- Script directory or current directory depending on invocation mode.
- `PYTHONPATH` when permitted by the environment and execution flags.
- Standard library directories.
- `site-packages` and environment/virtual-environment configuration.
- Other rules depending on version, `-I`, `-S`, `.pth` files, `pyvenv.cfg`, and specific mechanisms.

### 6.1. Inspecting the Interpreter and Search Path Together

Run only if Python is already installed and trusted:

```bash
python3 -c 'import sys; print(sys.executable); print(*sys.path, sep="\n")'
```

In PowerShell:

```powershell
python -c "import sys; print(sys.executable); print(*sys.path, sep='\n')"
```

Both are read-only examples. If `python`/`python3` is missing, do not edit `PATH` or install Python just to run this lesson.

**Combining both pieces of info is essential:** the exact same `import package` can succeed on Python A yet fail on Python B because `sys.executable` and `site-packages` differ.

### 6.2. `PYTHONPATH` Is an Import Search List, Not the Python Install Location

Bash:

```bash
printf 'PYTHONPATH=%s\n' "${PYTHONPATH-}"
```

PowerShell:

```powershell
$env:PYTHONPATH
```

On Unix-like systems entries typically use `:`; on Windows they typically use `;` per runtime/OS rules. Using the wrong separator makes Python treat the entire string as one entry or miss the intended directories.

**Never set `PYTHONPATH` system-wide just to import a package in one project.** Global values easily cause unrelated projects to import wrong versions or untrusted code.

### 6.3. Virtual Environments Solve Project-Level Dependencies

A Python virtual environment typically contains:

- An interpreter/launcher or platform link to the base interpreter.
- An isolated set of managed packages.
- Appropriate scripts and entry points.
- A `sys.prefix` configuration distinct from the base environment.

Inspect inside an appropriate Python environment:

```bash
python3 -c 'import sys; print("prefix:",sys.prefix); print("base:",sys.base_prefix)'
```

When `sys.prefix` differs from `sys.base_prefix`, that is a common sign of running inside a virtual environment. Do not treat it as exhaustive proof of which dependency manager (venv, conda, pyenv, uv, etc.) is active.

**Activating a venv** usually updates the current shell's `PATH` so `python`/`pip` point to that interpreter; **it does not guarantee** CI, an IDE, cron, or another service uses that interpreter.

### 6.4. `python -m pip` Reduces Interpreter Mismatch

In an environment where Python and pip are installed:

```bash
python3 -m pip --version
```

This usually confirms which Python installation `pip` belongs to for that invocation—much clearer than invoking bare `pip` when multiple Python environments exist.

**Never install packages with `pip` during a read-only inspection step.** When a project needs dependencies, use lockfiles, virtual environments, and an authorized workflow.

### 6.5. Risk of Python Import Shadowing

A directory on `sys.path` containing `json.py` or `requests.py` can **shadow the standard library or real package** depending on import mechanics.

In particular, `PYTHONPATH` pointing to a directory writable by others can allow untrusted Python code to be imported and executed. **Module import executes code**, not passive data reading.

## 7. PowerShell: `PSModulePath` and `Import-Module`

PowerShell locates modules using directories listed in `PSModulePath` and command discovery/autoloading rules.

```powershell
$env:PSModulePath
Get-Module
Get-Module -ListAvailable |
    Select-Object -First 15 Name, Version, Path
```

- `Get-Module` with no parameters generally lists already-imported modules.
- `Get-Module -ListAvailable` discovers available modules along search paths.
- `Import-Module` loads code into the session or uses the appropriate mechanism for the module type/version.
- Modules can export cmdlets, functions, and aliases.

### 7.1. `PATH` Differs from `PSModulePath`

| Action | Primary variable involved |
| --- | --- |
| Invoke `pwsh` by name | `PATH` and shell executable lookup. |
| Import module `Company.Tools` | `PSModulePath` and PowerShell module resolver. |
| Run `.ps1` via `& .\file.ps1` | Script path, permissions, and execution policy. |
| Find shadowed cmdlet | Command precedence, modules, aliases/functions, `Get-Command -All`. |

Adding `C:\Modules\Company.Tools` to `PATH` **does not** make `Import-Module Company.Tools` find it. Conversely, placing an `.exe` binary in `PSModulePath` does not make it a native command.

### 7.2. A Module Can Be Importable Yet Unusable

A module may depend on:

- Windows PowerShell 5.1/.NET Framework versus PowerShell 7+/modern .NET.
- Operating system or Windows-only APIs.
- Native DLL dependencies and CPU architecture.
- Account permissions, execution policy, or code signing.
- Specific versions of another module.

Therefore, appearing in `Get-Module -ListAvailable` **does not prove every command in the module works**.

### 7.3. Keep It Session-Scoped Without Editing User/Machine

To test a custom module location, scope it to the **PowerShell process** and restore afterward:

```powershell
$before = $env:PSModulePath

try {
    $moduleDir = Join-Path $HOME 'PrivateModules'

    if (Test-Path -LiteralPath $moduleDir -PathType Container) {
        $env:PSModulePath = $moduleDir +
            [IO.Path]::PathSeparator + $env:PSModulePath

        Get-Module -ListAvailable |
            Select-Object -First 5 Name, Path
    }
}
finally {
    $env:PSModulePath = $before
}
```

This example does not import any module; it only adjusts the search path in the current process and restores it. If the directory holds malicious modules, an actual **autoload or import** could execute code from it. Never test with untrusted directories.

## 8. Java: `CLASSPATH`, `-cp`, and Module Path

Java has at least three distinct layers:

1. The `java` executable located via shell/`PATH`.
2. Class loaders locating **classes/JARs** via classpath or module path and runtime mechanisms.
3. JNI native libraries located via `java.library.path` and OS dynamic loader rules.

### 8.1. Classpath Is Not `PATH`

Example (syntax only; does not assume files exist):

```bash
java -cp 'lib/example.jar:classes' com.example.Main
```

`:` is the **classpath separator on many Unix-like OSes**. On Windows, `;` is typically used:

```bat
java -cp "lib\example.jar;classes" com.example.Main
```

**Never use the same separator across all platforms.** Java can inspect the `CLASSPATH` environment variable, yet in automation it is usually better to pass **`-cp`/`--class-path` explicitly** per invocation so a global variable never steers the classloader to the wrong class/JAR.

### 8.2. Java Modules Differ from Classic Classpath

The Java Module System (JPMS) uses a **module path** via options such as:

```text
--module-path
```

It is not simply `CLASSPATH` under another name. Maven/Gradle projects generate classpaths/module paths from build metadata; you usually **do not need a global `CLASSPATH` variable**.

### 8.3. `JAVA_HOME` Guides Tools, Not Class Resolution

`JAVA_HOME` is typically used by build tools to find a JDK/JRE; `PATH` helps the shell find the `java` executable. You can end up with:

- `java` on `PATH` from JDK A.
- `JAVA_HOME` pointing to JDK B.
- Build tool configured to use JDK C.

Diagnosis requires inspecting the **running tool and its own configuration**, not treating `JAVA_HOME` as the single source of truth.

### 8.4. JNI and Native Library Path

If Java throws `UnsatisfiedLinkError`, the cause may be a **native library** or ABI/architecture issue—completely different from `ClassNotFoundException`.

`java.library.path` and OS loader rules form a separate layer; adding a JAR to `CLASSPATH` **does not automatically supply the matching `.so`/`.dll`**.

## 9. Node.js: Resolver, `node_modules`, and `NODE_PATH`

Node.js typically resolves modules/packages based on:

- The importer file's path.
- `node_modules` directory lookup traversal.
- `package.json` fields (such as `exports`, `type`).
- Different rules for **CommonJS** vs. **ES modules**.
- Specific conditions, versions, or custom loaders.

**Do not treat `NODE_PATH` as a universal fix for `ERR_MODULE_NOT_FOUND`.** In modern Node.js, `NODE_PATH` is a legacy mechanism tied to **CommonJS** and is **not** how the ESM resolver locates imports the way CommonJS does.

### 9.1. Diagnose the Right Interpreter and Package

If Node is installed:

```bash
node --version
```

For CommonJS, APIs such as `require.resolve` can be tested inside the project environment. However, resolving packages with untrusted dependencies or custom loaders should follow project security policy.

Read-only version and executable path check:

```bash
command -v node
```

Or PowerShell:

```powershell
Get-Command node -All -ErrorAction SilentlyContinue
```

### 9.2. Do Not Fix Module Resolution by Scattering Global `NODE_PATH`

An unmanaged global module directory can shadow project packages or produce different results between dev machines and CI. For Node.js projects, rely on the **package manager**, lockfiles, and supported `node_modules`/workspace layouts rather than arbitrary global paths.

### 9.3. npm Scripts and Child-Only `PATH`

When running scripts via `npm`, the package manager typically prepends paths such as `node_modules/.bin` to the **script process's `PATH`**. Hence a command can succeed inside `npm run` yet fail when typed directly in a terminal.

This is a classic example of a **per-child process environment**, not proof the executable is installed globally.

## 10. Ruby, Perl, Go, and Rust: Do Not Dump Every Path into `PATH`

### 10.1. Ruby

Ruby uses `$LOAD_PATH` and may consult `RUBYLIB`; RubyGems/Bundler add their own package and version management layers.

```bash
# Only when Ruby is already available.
ruby -e 'puts $LOAD_PATH'
```

A `require` error may relate to the gem environment rather than the `ruby` executable's `PATH`.

### 10.2. Perl

Perl uses `@INC` and can consult `PERL5LIB` per interpreter rules:

```bash
# Only when Perl is already available.
perl -e 'print join("\n", @INC), "\n"'
```

`PERL5LIB` does not install Perl modules; it only influences where the interpreter looks under applicable conditions.

### 10.3. Go

`GOPATH`, `GOMODCACHE`, `GOBIN`, `GOTOOLCHAIN`, and Go workspaces each serve distinct roles depending on Go version. Modern Go module projects do not solve imports simply by changing `GOPATH`.

```bash
# Only when Go is installed.
go env GOPATH GOMODCACHE GOBIN
```

Do not confuse **executable install locations** (`GOBIN`, `$GOPATH/bin` per rules) with **dependency module caches**.

### 10.4. Rust

`CARGO_HOME`, `RUSTUP_HOME`, and `PATH` entries for Cargo binaries/toolchain shims are distinct:

- `CARGO_HOME`: Cargo data, cache, config, and Cargo-installed binaries under applicable rules.
- `RUSTUP_HOME`: `rustup` toolchain data and management.
- `PATH`: helps the shell locate `cargo`, `rustc`, or shims.

Do not assume setting `CARGO_HOME` puts `cargo` on `PATH`, or that Cargo's registry directory is used by the OS loader to find native libraries.

## 11. Build-Time Search: Headers, Libraries, and Package Metadata

In C/C++ and native build toolchains, there are at least three stages:

```mermaid
flowchart LR
    A["Source code"] -->|"compiler finds headers"| B["Object files"]
    B -->|"linker finds libs"| C["Executable"]
    C -->|"runtime loader finds .so/.dylib/.dll"| D["Running process"]
    E["CPATH / -I"] -.-> A
    F["LIBRARY_PATH / -L"] -.-> B
    G["LD_LIBRARY_PATH / rpath / loader rules"] -.-> C
```

This diagram simplifies the toolchain; **header search paths**, **link-time library search paths**, and **runtime library search paths** do not synchronize automatically.

### 11.1. `CPATH` and `-I`

In GCC, `CPATH` is one of the variables affecting header lookup (alongside `C_INCLUDE_PATH`, `CPLUS_INCLUDE_PATH`, etc., where applicable). Compiler flags like `-I` specify include directories for that invocation.

Inspect if a compiler setup uses it:

```bash
printf 'CPATH=%s\n' "${CPATH-}"
```

Avoid exporting a global `CPATH` to build a project when the build system provides formal include-directory declarations.

### 11.2. `LIBRARY_PATH` and `-L` at Link Time

In GCC, `LIBRARY_PATH` can affect library lookup during linking; `-L` passes directories to the linker via command options. This is **not** Linux runtime loader's `LD_LIBRARY_PATH`.

A build error like:

```text
ld: cannot find -lexample
```

generally calls for inspecting **linker search paths, library filenames, and compatible library builds/architectures**, not merely changing runtime loader variables.

### 11.3. `PKG_CONFIG_PATH` Finds `.pc` Metadata

`pkg-config` uses `.pc` metadata files to emit compiler/linker flags per package. `PKG_CONFIG_PATH` adds `.pc` search locations in many environments.

```bash
printf 'PKG_CONFIG_PATH=%s\n' "${PKG_CONFIG_PATH-}"
```

A `.pc` directory is **not** the `.so` directory the runtime loader searches automatically. A `.pc` file may list include/lib paths, dependencies, and versions without proving they are valid at runtime.

### 11.4. `CMAKE_PREFIX_PATH` Serves CMake Discovery

CMake commands like `find_package` and `find_library` consult various hints and prefixes per configuration. `CMAKE_PREFIX_PATH` is one way to supply **installation prefixes** for discovery.

```bash
printf 'CMAKE_PREFIX_PATH=%s\n' "${CMAKE_PREFIX_PATH-}"
```

Setting it does not mean "any DLL path added here will be found by the runtime loader." CMake also involves caches, toolchain files, sysroots, and policies that affect resolution.

### 11.5. Identifying Errors at the Right Stage

| Error | Suspected stage | What to inspect |
| --- | --- | --- |
| `fatal error: foo.h: No such file or directory` | Compiler/preprocessor. | Include dirs, `-I`, `CPATH`, dev dependency package. |
| `cannot find -lfoo` | Linker. | `-L`, `LIBRARY_PATH`, exact library filename, architecture. |
| `undefined reference to ...` | Linker, symbols/dependencies. | ABI, flags, library link order, versions. |
| `libfoo.so: cannot open shared object file` | Runtime dynamic loader. | Loader rules, rpath/runpath, actual library file, architecture. |
| `ImportError`/`ModuleNotFoundError` | Interpreter/module resolver. | Python executable, `sys.path`, venv, dependencies. |
| `ModuleNotFound` in PowerShell | PS module resolver or import path. | `PSModulePath`, module version, OS/.NET compatibility. |

Read the **full error message and identify which step failed** before choosing an environment variable to adjust.

## 12. Linux Runtime Loader: `LD_LIBRARY_PATH` and rpath/runpath

On Linux using ELF dynamic linking, an executable can depend on shared libraries (`.so`). The **dynamic loader** must locate the right library, version, and architecture under system rules.

Typical inputs include:

- `DT_NEEDED`, `DT_RPATH`, and `DT_RUNPATH` entries embedded in executables and shared objects.
- The loader cache and trusted/system library directories.
- `LD_LIBRARY_PATH` when permitted.
- Rules depending on libc, loader, OS, and secure-execution mode.

**Exact lookup order is not simply "`PATH` then `LD_LIBRARY_PATH` then `/usr/lib`."** Under glibc ELF, `DT_RPATH` vs. `DT_RUNPATH`, dependency scope, and secure mode all change lookup behavior. Check the specific loader/platform when debugging.

### 12.1. `LD_LIBRARY_PATH` Is Not `LIBRARY_PATH`

| Variable | Timing | Who inspects it? |
| --- | --- | --- |
| `LIBRARY_PATH` | **Build/link time** in compatible GCC toolchains. | Compiler/linker driver. |
| `LD_LIBRARY_PATH` | **Runtime dynamic loading** on many Linux/ELF systems. | Dynamic loader, when allowed. |

A program linked successfully using `-L`/`LIBRARY_PATH` can still fail to locate its `.so` at runtime. Conversely, editing `LD_LIBRARY_PATH` will not help the compiler locate headers.

### 12.2. Testing a Runtime Path for One Invocation Only

Bash:

```bash
# Illustrative only; never invoke unverified executables.
# LD_LIBRARY_PATH="$HOME/private-libs${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
#   ./my-program
```

If libraries in `$HOME/private-libs` are **untrusted**, placing them ahead of standard libraries can cause the process to load malicious code. Use only with binaries and library directories you control, verify, and match in architecture/version.

### 12.3. Inspecting Dependencies Without Modifying the System

Many Linux systems provide `readelf` and `ldd`:

```bash
# Only on trusted binaries you are authorized to inspect.
# readelf -d -- ./my-program
# ldd -- ./my-program
```

`readelf -d` inspects the dynamic section where supported. `ldd` displays dependencies in the loader environment, yet **should never be run on untrusted executables**: in some environments/versions, it carries execution risks or loader side effects during inspection. For untrusted binaries, use static metadata inspection tools that do not execute the binary, following proper security procedures.

Neither `readelf` nor `ldd` is guaranteed to be installed on every system, especially minimal containers.

### 12.4. `rpath` and `runpath`

At link time, an application can embed **runtime search paths** in ELF metadata—such as `RPATH`/`RUNPATH` under loader-supported rules. Special tokens like `$ORIGIN` can represent the containing object's directory in the ELF loader; quoting must prevent the shell from **expanding `$ORIGIN` prematurely**.

A self-contained package can use paths relative to the binary's location to avoid relying on global `LD_LIBRARY_PATH`. However, portability, security, and priority between `RUNPATH` and `RPATH` must be tested on the target OS and loader.

### 12.5. Secure-Execution and Loader Variables

Privileged or security-sensitive execution contexts—such as setuid/setgid programs—can **ignore or neutralize** `LD_LIBRARY_PATH` and other loader variables. This is a security boundary preventing libraries from being loaded from untrusted locations.

**Never attempt to bypass secure-execution restrictions** while debugging dependencies. Fix packaging, install libraries via sanctioned mechanisms, or consult an administrator.

## 13. macOS: `DYLD_*` and System Protection Limits

On macOS, the dynamic loader is typically **dyld**. Some contexts involve variables such as:

- `DYLD_LIBRARY_PATH`
- `DYLD_FALLBACK_LIBRARY_PATH`
- `DYLD_FRAMEWORK_PATH`

However, **do not treat them as direct equivalents to Linux `LD_LIBRARY_PATH`**. macOS relies on install names, `@rpath`, `@loader_path`, `@executable_path`, framework search rules, and security restrictions.

### 13.1. System Integrity Protection (SIP) and Protected Processes

macOS enforces System Integrity Protection and process protection rules. `DYLD_*` variables may be **stripped**, **ignored**, or restricted when running through protected or system binaries depending on context.

Hence setting `DYLD_LIBRARY_PATH` in a shell does not guarantee dyld loads your library as intended. Disabling SIP just to test libraries is never recommended.

### 13.2. Inspecting Library Metadata with Appropriate Tools

Where the macOS toolchain is available:

```bash
# For trusted binaries only.
# otool -L ./my-program
```

Output lists library references, which **does not guarantee** every path can be read/loaded at runtime. Check architectures, code signing, sandboxing, install names, and runtime policy as needed.

### 13.3. Prefer Proper Packaging Over Global Loader Variables

Well-packaged macOS applications bundle frameworks/dylibs with proper rpath/install names and code signing. Setting `DYLD_*` broadly across all processes is both unreliable and often stripped by the OS itself.

## 14. Windows DLLs: `PATH` Is Only Part of Loader Rules

On Windows, `.exe` executables may depend on DLLs. The Windows DLL loader follows its **own search order**, involving factors such as:

- Already-loaded DLLs, `KnownDLLs`, and special mechanisms.
- The application directory, system directories, and current directory depending on search mode.
- DLL loading APIs, `LoadLibraryEx`, `SetDefaultDllDirectories`, `AddDllDirectory`, and flags.
- **Safe DLL search mode**, packaged applications, activation contexts/manifests, and policy.
- `PATH` at **specific stages** of the DLL search order.

**Never assert that every DLL is always searched on `PATH` first**, nor that the Windows loader finds DLLs the same way `where.exe` finds files.

### 14.1. `where app.exe` Does Not Check DLL Dependencies

CMD:

```bat
where app.exe
```

locates only the **executable file per the tool's lookup rules**; it does not verify DLLs, architecture, or application policy.

Even when `app.exe` is found, it can still fail at library load time; inspect error messages, event logs, or policy-approved diagnostic tools.

### 14.2. Risk of DLL Search-Order Hijacking

If an application searches for DLLs in a directory writable by others, a malicious DLL **of the same name** can be loaded depending on search order and conditions. Elevating the executable or putting untrusted directories into `PATH` amplifies this risk.

Sound design practices typically include:

- Installing DLLs into application-controlled directories with proper ACLs.
- Using **absolute paths or directory-restricted loading APIs** where appropriate.
- Setting ACLs on install directories to prevent writes by untrusted accounts.
- Never adding arbitrary writable directories to machine-wide `PATH`.
- Verifying DLL architecture, signatures, provenance, and versions per policy.

### 14.3. PowerShell and Native DLLs

A PowerShell module may import its script layer successfully yet fail when calling a compiled cmdlet due to a missing native DLL. **`PSModulePath` does not directly resolve native DLL loader paths.** Separate module discovery from dependency loading even within the same error.

## 15. `EDITOR`, `VISUAL`, `PAGER`: Choosing Helper Programs

Some CLI tools open an editor or pager. On Unix, common variables include:

| Variable | Common purpose | Notes |
| --- | --- | --- |
| `EDITOR` | Default text editor for tools that support it. | Tools differ in precedence and command-string parsing. |
| `VISUAL` | Visual/interactive editor in some tools. | Not every program reads it. |
| `PAGER` | Program to paginate multi-page output. | Some tools prioritize their own dedicated variables. |
| `BROWSER` | May be used by tools to pick a browser/launcher. | Not a universal standard across all apps. |
| `GIT_EDITOR` | Editor Git may invoke per precedence rules. | Git config and specific commands can override precedence. |
| `GIT_PAGER` | Pager Git may use. | `core.pager`, flags, and environment can alter selection. |

### 15.1. Helper Variables Can Contain Command Strings, Not Just Paths

One app expects `EDITOR` to be a bare executable name; another parses an entire string with options or invokes a shell. **There is no uniform quoting semantics** across all helper variables.

Descriptive syntax example:

```bash
# Do not open real files until you know which tool reads the variable.
# EDITOR=vi some-tool edit
```

If a helper variable comes from untrusted input and the application passes it to a shell parser, **command injection** can result. Keep helper configuration controlled; prefer trusted executable paths and explicit argument mechanisms supported by the application.

### 15.2. `PAGER` Can Cause Surprises in CI

An interactive command can wait on a pager for user input, making a CI job appear hung. In automation, use **non-interactive/no-pager flags supported by the tool itself** (for example, `--no-pager` on relevant Git commands) rather than assuming `PAGER=cat` is understood by every tool.

Never send secrets through pagers or terminal logs. Avoid unexpected editor/pager settings leaking from personal profiles into CI.

## 16. Git and SSH Helpers: Sensitive Executable-Selection Variables

Git can invoke external programs such as SSH, text editors, pagers, diff/merge tools, and credential helpers. Related variables include:

- `GIT_SSH`
- `GIT_SSH_COMMAND`
- `GIT_EDITOR`
- `GIT_PAGER`
- `GIT_ASKPASS`
- `SSH_ASKPASS`
- `GIT_CONFIG_*` in supported versions and contexts.

### 16.1. `GIT_SSH` Differs from `GIT_SSH_COMMAND`

Under Git's supported behavior:

- `GIT_SSH` typically specifies an alternate SSH executable invoked per Git's calling rules.
- `GIT_SSH_COMMAND` allows a **command string** that can contain arguments; its shell-parsing behavior carries security implications and differs from a plain executable path.

**Never populate `GIT_SSH_COMMAND` from untrusted user input**, because its data may be interpreted as commands to execute.

### 16.2. Inspecting Helper Variables Without Network Calls

You can check **whether variable names are set** without printing secrets:

Bash:

```bash
for name in EDITOR VISUAL PAGER GIT_EDITOR GIT_PAGER GIT_SSH GIT_SSH_COMMAND; do
  if [ "${!name+x}" = x ]; then
    printf '%s is set\n' "$name"
  else
    printf '%s is unset\n' "$name"
  fi
done
```

This uses **Bash indirect expansion**, not portable POSIX `sh`. It avoids printing variable values, which is safer when values hold internal paths or sensitive arguments.

PowerShell:

```powershell
'EDITOR','VISUAL','PAGER','GIT_EDITOR','GIT_SSH_COMMAND' |
    ForEach-Object {
        $entry = Get-Item -LiteralPath ("Env:" + $_) `
            -ErrorAction SilentlyContinue

        [pscustomobject]@{
            Name = $_
            Set  = ($null -ne $entry)
        }
    }
```

This reads current environment metadata. In PowerShell, avoid printing full `Get-ChildItem Env:` to logs where tokens might exist.

### 16.3. Credential Helpers Are Not Generic `PATH` Variables

A Git credential helper is configured through Git configuration and may access credentials per policy. Never "fix" authentication by arbitrarily changing `PATH`, `GIT_ASKPASS`, or running a helper downloaded from an unfamiliar source.

When authentication fails, separate: **program lookup**, **network/SSH connectivity**, **credential availability**, and **authorization**. Each layer has distinct diagnostics.

## 17. Dependency Configuration Should Be Project-Scoped

A quick fix like:

```bash
export PYTHONPATH="/some/global/folder:$PYTHONPATH"
```

may work in one terminal while causing side effects for every Python program launched from that shell. If that directory holds untrusted code, it also introduces unintended import risks.

A sound order of preference is typically:

1. **Official project/tool configuration**: lockfiles, manifests, virtual environments, workspaces, project files.
2. **Invocation-specific options**: `java -cp`, `gcc -I/-L`, Python interpreter inside a venv.
3. **Job/process-scoped environment variables**: when the tool explicitly defines that contract.
4. **Persistent User/Machine configuration**: only with clear operational need, ownership, and rollout/rollback procedures.

### 17.1. Specify Compiler/Runtime Versions Explicitly

If a project requires Python 3.x or a specific JDK version, checking that `python`/`java` exists on `PATH` is not enough. Verify:

- Actual executable invoked.
- Runtime version.
- Loaded package/module dependencies.
- Native architecture/ABI.
- Host OS and working directory.
- Environment variables and tool configs.

**Version managers** can place shims on `PATH`; that does not remove the need to verify the selected binary in CI/production.

### 17.2. Environment Variables Do Not Replace Lockfiles

`PYTHONPATH`, `NODE_PATH`, and `PSModulePath` only influence **where things are searched**, without recording exact dependency versions, checksums, sources, and build compatibility.

For reproducibility, use official dependency managers, verified lockfiles/artifacts, pinned engines, and clean-environment testing.

## 18. Bash Example: Investigating Three Layers Without Modifying the System

The following snippet only reads environment and command availability without installing packages:

```bash
#!/usr/bin/env bash
set -u

printf 'Shell: %s\n' "${SHELL-unknown}"
printf 'PATH entries:\n'

IFS=':' read -r -a path_entries <<< "${PATH-}"
for directory in "${path_entries[@]}"; do
  printf '  %s\n' "$directory"
done

for executable in python3 git node; do
  if command -v "$executable" >/dev/null 2>&1; then
    printf '%s: found\n' "$executable"
  else
    printf '%s: missing\n' "$executable"
  fi
done

for name in PYTHONPATH LD_LIBRARY_PATH LIBRARY_PATH PKG_CONFIG_PATH; do
  if [ "${!name+x}" = x ]; then
    printf '%s: set\n' "$name"
  else
    printf '%s: unset\n' "$name"
  fi
done
```

### 18.1. Notable Details

- `command -v` checks command resolution in the shell; **it does not execute** the binary.
- `PATH` is split on `:` because this snippet targets Unix-like systems.
- `IFS=:` is set **only for that `read` call** to split `PATH` into an array without altering the shell's `IFS`.
- `SHELL` is an environment variable typically describing the login shell, **not definitive proof** of the interpreter executing the script.
- Iterating over `"${path_entries[@]}"` prevents re-splitting or glob expansion on each entry. Still, line-based `read` and array splitting are **not lossless parsers** for arbitrary `PATH` values (such as trailing empty entries or directory names with newlines). When exactness matters, inspect raw values with a dedicated parser.

### 18.2. Viewing `PATH` Without Mis-Parsing

To observe the raw value:

```bash
printf 'PATH=%s\n' "$PATH"
```

For complex path inputs, analyze semantics accurately: on Unix, an **empty entry** in `PATH` can signify searching the current directory in supporting shells/contexts, creating a risk if an executable in CWD replaces a standard tool.

Never dismiss an empty `PATH` entry as harmless; verify directory permissions and policy.

## 19. PowerShell Example: Reporting Tool Environment as an Object

A read-only function compatible with PowerShell 5.1/7+ syntax:

```powershell
function Get-ToolEnvironmentSummary {
    [CmdletBinding()]
    param()

    $python = Get-Command python -CommandType Application `
        -ErrorAction SilentlyContinue

    $git = Get-Command git -CommandType Application `
        -ErrorAction SilentlyContinue

    $psModulePathPresent = ($null -ne (
        Get-Item -LiteralPath Env:PSModulePath `
            -ErrorAction SilentlyContinue
    ))

    [pscustomobject]@{
        PowerShellVersion    = $PSVersionTable.PSVersion.ToString()
        Edition              = [string]$PSVersionTable.PSEdition
        PathSeparator        = [string][IO.Path]::PathSeparator
        HasPythonExecutable  = ($null -ne $python)
        HasGitExecutable     = ($null -ne $git)
        HasPSModulePath      = $psModulePathPresent
    }
}

Get-ToolEnvironmentSummary
```

Output is an **object**, so callers can pipe further:

```powershell
Get-ToolEnvironmentSummary |
    Select-Object PowerShellVersion, HasPythonExecutable, HasGitExecutable
```

Full `PATH`/`PSModulePath` strings are intentionally omitted from the object by default to avoid accidentally exposing usernames, internal paths, or sensitive tool locations. The function does not import modules or run Python/Git; it checks only whether commands are discoverable.

### 19.1. `Get-Command` Does Not Guarantee the Tool Works

Python/Git may be found yet fail because:

- A launcher points to an uninstalled runtime.
- Execute permissions are missing.
- A native dependency/DLL is missing.
- The binary has the wrong architecture.
- The tool cannot reach a required service/network.
- The tool runs but is the wrong version.

Thus `HasPythonExecutable`/`HasGitExecutable` here mean only that **an executable name was found by command discovery**, not "all dependencies passed verification."

## 20. Comparison Table: Bash, PowerShell, and CMD

| Need | Bash/Linux | PowerShell | CMD |
| --- | --- | --- | --- |
| View executable search path | `printf '%s\n' "$PATH"` | `$env:PATH` | `echo %PATH%` |
| Locate a command | `type -a tool`, `command -v tool` | `Get-Command tool -All` | `where tool` |
| Edit `PATH` in current shell | `export PATH="dir:$PATH"` | `$env:PATH = 'dir' + [IO.Path]::PathSeparator + $env:PATH` | `set "PATH=dir;%PATH%"` |
| Edit `PATH` for subprocess only | `PATH="dir:$PATH" command` | Process scope + `try/finally`, or separate launcher | `setlocal` + `set PATH` in batch |
| Locate Python modules | Python `sys.path`, `PYTHONPATH`, venv | Python invoked from PowerShell still uses its own `sys.path` | Python invoked from CMD still uses its own `sys.path` |
| Locate PowerShell modules | Not a Bash feature | `PSModulePath`, `Get-Module -ListAvailable` | Not a CMD feature |
| Locate Linux shared libs | Loader/`LD_LIBRARY_PATH`, rpath | Still uses OS loader when PowerShell runs native Linux binaries | Not directly applicable to Windows CMD |
| Locate Windows DLLs | Not applicable in native Linux Bash | Windows DLL loader rules | Windows DLL loader rules |
| Select editor/pager | `EDITOR`, `VISUAL`, `PAGER` when supported | Same variables if supported by the app | Same variables if supported by the app |
| Native exit status | `$?` right after invocation, `PIPESTATUS` if needed | `$LASTEXITCODE` right after native command | `%ERRORLEVEL%`, `if errorlevel N` threshold check |
| Scope edits | Subshell `(...)` or `NAME=... command` | Process env, child processes, and restore | `setlocal`/`endlocal` |

**Note:** PowerShell on Windows and PowerShell on Linux share `$env:` syntax, yet OS loaders, `PATH` separators, filesystems, and OS-supported variables still differ.

## 21. Diagnostic Workflow When a Tool Is "Not Found"

### Step 1 — Capture the Exact Error

Record the command, stderr, exit status, and **which command ran at which step**.

| Message | First suspected layer |
| --- | --- |
| `command not found` | Shell command lookup/`PATH`/builtin/alias. |
| `ModuleNotFoundError` | Python interpreter/`sys.path`/venv/package. |
| `Import-Module ... could not be loaded` | PowerShell module search, dependencies, policy. |
| `ClassNotFoundException` | Java classpath/module path/dependency. |
| `ERR_MODULE_NOT_FOUND` | Node resolver/package exports/path. |
| `cannot find -l...` | Native build linker search. |
| `error while loading shared libraries` | Native runtime dynamic loader. |
| `DLL not found` / load failure | Windows loader/ABI/architecture/policy. |
| `permission denied` | Filesystem permissions, interpreter, loader/mount/policy. |

Do not reflexively edit `PATH` just because an error says "not found."

### Step 2 — Verify Process and Shell Context

Inspect:

- CWD of the failing process.
- User/group or Windows access token.
- Which shell is parsing the command (Bash, CMD, PowerShell).
- Environment received from the launcher.
- Container/venv/toolchain versions.
- CI agent or service account.

Never use `PATH` from a personal dev terminal to draw conclusions about a running service.

### Step 3 — Inspect the Executable

Run `Get-Command -All`, `type -a`, or `where` per shell. To check version, run only executables **whose source is verified and permitted**, using read-only options like `--version` where supported.

### Step 4 — Inspect the Appropriate Resolver

- Python: `sys.executable`, `sys.path`, venv.
- PowerShell: module name/path/edition.
- Java: `-cp`, module path, JDK.
- Node: importer/package layout/CommonJS vs. ESM.
- Compiler/linker: include dirs, `-L`, `.pc`, CMake.
- Runtime loader: library references, rpath/DLL search, and security policy.

### Step 5 — Choose the Scope of the Fix

Choose **project/invocation** config first. If machine-wide env/registry changes are strictly required, involve the owner and follow deployment, rollback, and fresh-process verification procedures.

### Step 6 — Test in a Clean Environment

Run with the exact shell, runtime, filesystem layout, account, and dependency versions used by CI/production. Also test the **missing-dependency** case to confirm it fails clearly rather than falling back to an untrusted tool.

## 22. Search-Path Hijacking Risks

Search paths are part of the **trust boundary**. An attacker or conflicting tool can exploit directories ordered ahead of legitimate locations.

### 22.1. Executable Hijacking

If `PATH` contains a directory writable by untrusted users, someone can place a binary matching the command name you intend to run. When a script runs with elevated privileges, the impact can be severe.

**Mitigation:** avoid untrusted `PATH` entries, call trusted explicit paths, and verify directory ACLs/ownership.

### 22.2. Module Import Hijacking

If `PYTHONPATH`, `PSModulePath`, or a module resolver sees sources writable by others, `import` can run **malicious code**. Importing is not a passive read operation.

**Mitigation:** use dependencies with clear provenance, versions, and lockfiles; never import from untrusted workspaces or writable folders during privileged tasks.

### 22.3. DLL / Shared Library Hijacking

`LD_LIBRARY_PATH`, Windows DLL search order, or misconfigured rpath can cause a program to load unintended libraries. Library directories must be controlled with appropriate loader/packaging policies.

### 22.4. Helper Command Hijacking

`EDITOR`, `GIT_EDITOR`, `GIT_SSH_COMMAND`, `PAGER`, or helper configs containing paths to untrusted code can make an application execute another program when you only intended to "open an editor" or "fetch Git."

**Mitigation:** control helper configs, avoid dynamic command strings from untrusted input, never log tokens, and verify helpers before granting credentials.

### 22.5. CWD and Empty Entries

An empty `PATH` entry or `.` on many Unix systems causes the current directory to be searched for executables. If a user happens to work inside an untrusted directory, command lookup can pick up a decoy program.

**Never put `.` at the front of `PATH`** for automation holding sensitive privileges.

## 23. Configurations to Avoid Changing Recklessly

| Quick suggestion | Why it is dangerous or insufficient | Use instead |
| --- | --- | --- |
| Add every dependency folder to `PATH` | Confuses executables, modules, and libraries; causes shadowing. | Use the resolver matching each dependency type. |
| `chmod -R 777` on project folder | Breaks permissions; opens executable/module tampering. | Fix exact permissions using least privilege. |
| Add untrusted folder to `PYTHONPATH` | Python may import and execute code from that folder. | Use managed venvs and packages. |
| Set `LD_LIBRARY_PATH` system-wide | Alters libraries for many apps; ABI/conflict/hijack risks. | Packaging/rpath, invocation-scoped, tested. |
| Use `DYLD_*` to bypass macOS policy | Often stripped by SIP/protected processes; unsafe. | Supported packaging and install-name config. |
| Unchecked `setx PATH ...` | Risks expansion/truncation and misses current shell. | Process-scoped edits or backed-up config changes. |
| Set `NODE_PATH` to fix all ESM imports | Wrong mechanism for ESM resolution. | Proper package layout and import maps. |
| Import any module found on `PSModulePath` | Executes code and creates shadowing. | Import only trusted modules of verified versions. |
| Read `.pc` file and assume runtime works | Metadata can be stale; runtime loader may still lack libs. | Test build, link, and runtime independently. |
| Set `JAVA_HOME` and assume `PATH` `java` matches | Launchers/build tools can pick a different JDK. | Verify the toolchain selected at each step. |
| Dump `env`/`Get-ChildItem Env:` in CI | Leaks tokens and credentials. | Log only variable names and redacted metadata. |
| Use `Invoke-Expression` with helper vars | Re-parses data as PowerShell code. | Use call operator `&` and trusted argument lists. |

## 24. Case Study: Build Succeeds, Yet Runtime Reports Missing Library

Suppose CI finishes a C/C++ build, yet running the Linux app fails with:

```text
./app: error while loading shared libraries: libwidget.so: cannot open shared object file
```

Someone tries:

```bash
export PATH="/opt/widget/lib:$PATH"
```

and is frustrated when nothing changes.

### 24.1. Why Doesn't `PATH` Solve It?

`PATH` helps the shell find the **`app` executable** (when invoked by name). The error reports that the **runtime loader** cannot find the library `libwidget.so`.

Questions to answer:

1. Does the `.so` file actually exist in the package?
2. Which **RPATH/RUNPATH** or default directories is the loader searching?
3. Does the library version/SONAME match requirements?
4. Are architecture and ABI compatible?
5. Is the library in a directory with read/traverse permissions?
6. Is this a different container image from the build stage?
7. Is the loader ignoring `LD_LIBRARY_PATH` due to secure-execution?
8. Is a transitive dependency also missing?

### 24.2. Sustainable Fix

Usually, include the right version of the shared library in the **runtime artifact** and configure loader paths via supported packaging mechanisms, instead of adding a library folder to global `PATH`.

For short-term testing, scope `LD_LIBRARY_PATH` **to a single invocation** with a verified directory, non-privileged, without system-wide changes. Then add a regression test on a clean runtime image.

## 25. Case Study: CLI Works, Yet Python `import` Fails

A machine shows:

```text
python --version          -> Python 3.x
python -c 'import tools'  -> ModuleNotFoundError
```

Do not immediately set:

```text
PATH=/source/of/tools:...
```

because `PATH` resolves executables, not Python imports.

### 25.1. Correct Workflow

1. Check `sys.executable` to confirm the interpreter.
2. Check `sys.path` to see module search paths.
3. Check the active venv and project dependencies.
4. Confirm the package is actually installed in that environment.
5. Check version, package name, and exported modules.
6. Check whether CWD or script path causes shadowing.
7. Confirm IDE, CI, and shell use the **same interpreter**.
8. Fix via reproducible venv/package configuration.

**Avoid** global `PYTHONPATH`, which can fix one project while breaking imports in another.

## 26. Case Study: PowerShell Finds Executable Yet Misses Module

On Windows:

```powershell
Get-Command git -All
Get-Module -ListAvailable | Select-Object -First 10
```

Git is found, yet a custom PowerShell module is absent from the list. Explanations include:

- `git.exe` is resolved via `PATH`.
- Modules are resolved via `PSModulePath`.
- The module is not installed or sits in the wrong folder layout.
- PowerShell is running Windows PowerShell 5.1 instead of PowerShell 7+, or vice versa.
- The module has incompatible dependencies even when discovered.

The right fix is verifying the **engine, module manifest, PowerShell search directories, version, and permissions**—not putting the module folder in `PATH` and calling it done.

## 27. Outputs, Logging, and Exit Statuses Must Be Verified Separately

A job can locate the right executable/module yet still fail because:

- The output file lacks write permission.
- The native process returns a non-zero exit code.
- A helper editor/pager hangs waiting for input from a nonexistent terminal.
- A native library has the right name yet wrong ABI.
- A module imports yet a runtime method is unsupported.
- `PATH` contains a wrapper script that exits `0` even when a child fails.
- CI has a different current directory, breaking relative paths.

### 27.1. Bash and Status

```bash
if command -v mytool >/dev/null 2>&1; then
  printf 'Name is discoverable\n'
else
  printf 'Name is unavailable\n'
fi
```

This tests **discoverability**, not whether the tool works. When running the real tool, check **exit status immediately at the call** and interpret exit code semantics per documentation.

### 27.2. PowerShell and `$LASTEXITCODE`

```powershell
# Run only verified native executables.
# & $exe @arguments
# $code = $LASTEXITCODE
```

`$LASTEXITCODE` reflects the most recent native executable's exit status under PowerShell rules; cmdlets have their own terminating/non-terminating error model and `try/catch`.

### 27.3. CMD and `ERRORLEVEL`

```bat
rem Structural illustration only.
rem call "trusted-helper.cmd"
rem set "CODE=%ERRORLEVEL%"
```

Calling one batch file from another requires `call` to return control to the caller. `if errorlevel N` checks a **threshold `>= N`**, not equality to `N`; capture and classify statuses per contract.

## 28. Controlled Process for Deploying Tool Environment Changes

When making real changes in an enterprise environment, follow this sequence:

1. **Pinpoint the failing layer**: executable, module, build dependency, runtime library, or helper.
2. **Identify the consumer**: Bash/PowerShell/CMD process, Python/Java/Node runtime, compiler, dynamic loader, or Git/SSH.
3. **Read the consumer's variable docs**: separator syntax, quoting, versions, path precedence.
4. **Verify source directories**: ownership, ACLs/permissions, provenance of executables/modules/libraries.
5. **Choose the smallest scope**: single invocation/job first; project config next; persistent User/Machine only when required.
6. **Back up initial values** before mutating persistent environments.
7. **Check against shadowing**: compare resolved path and version before and after.
8. **Verify security**: never place CWD, temp, or writable folders ahead of sensitive search paths.
9. **Test from a fresh process** and under the real service/CI identity.
10. **Test import/build/link/runtime separately**, since earlier steps passing does not guarantee later ones.
11. **Inspect exit codes, stdout/stderr, encoding**; avoid logging secrets.
12. **Roll back** on dependency conflicts; do not merely delete one variable while leaving launcher/toolchain edits behind.
13. **Document and lock dependency versions** for the team.

**Good configuration is reproducible configuration**, not a stray `export` typed by a developer a month ago.

## 29. Quick Diagnostic Checklist

- [ ] Looking for a **command**, **module**, **build lib**, **runtime lib**, or **helper**?
- [ ] Which exact process, CI runner, or service is actually failing?
- [ ] Is the command name shadowed by an alias, function, or shim?
- [ ] Which path did the executable resolve to, and which version is it?
- [ ] Does `PATH` contain empty entries, `.`, or untrusted writable folders?
- [ ] Is the OS `PATH` separator correct?
- [ ] Are the interpreter (`sys.executable`) or PowerShell edition correct?
- [ ] Do virtualenv, `site-packages`, and package lockfiles align?
- [ ] Have `PSModulePath` or language resolvers been inspected?
- [ ] Is `NODE_PATH` being misused for ESM?
- [ ] Have Java `CLASSPATH` and native library search been separated?
- [ ] Have compiler/linker `-I`/`-L` been separated from runtime loader paths?
- [ ] Are loader rpath/runpath, cache, and ABI/architecture aligned?
- [ ] Are `noexec`, ACLs, SIP, secure-execution, or DLL search policies involved?
- [ ] Are helpers like `EDITOR`/`GIT_SSH_COMMAND` sourced from trusted values?
- [ ] Did an already-running process miss the new environment?
- [ ] Tested in job-scoped env before editing persistent config?
- [ ] Confirmed no credentials leaked in environment/trace logs?
- [ ] Checked exit codes, output objects, and native stderr?
- [ ] Prepared rollback and tested on a clean environment?

## 30. Practice Exercises

### Exercise A — Classifying Lookup Paths

Given five errors:

1. `git: command not found`.
2. `ModuleNotFoundError: No module named 'teamutils'`.
3. `ld: cannot find -lwidget`.
4. `libwidget.so: cannot open shared object file`.
5. A tool opens the wrong text editor.

Classify each error under executable, Python module, linker, runtime loader, or helper; name the relevant variable/mechanism and explain why `PATH` alone cannot fix all five.

### Exercise B — `PATH` Across Three Shells

In Bash, PowerShell, and CMD, write **read-only** commands to inspect `PATH` and locate an existing executable. Compare `:` with `;` and how each shell handles aliases, functions, and builtins.

### Exercise C — Testing a Non-Persistent `PATH` Change

In Bash, use a subshell to prepend `$HOME/.local/bin` to `PATH` if the directory exists, run `command -v` on a test tool, and exit. Why wasn't the parent shell's `PATH` modified? When is `export` needed?

### Exercise D — Windows `PATHEXT`

In CMD on a test machine:

```bat
echo %PATHEXT%
where python
where python.exe
```

Why can `python` and `python.exe` resolve differently? Why doesn't `where` report PowerShell aliases or functions?

### Exercise E — Python Interpreter and `PYTHONPATH`

In an installed Python environment, inspect `sys.executable` and `sys.path`. Explain why `python` being in `PATH` can still result in `ModuleNotFoundError`. When should you use a virtual environment instead of global `PYTHONPATH`?

### Exercise F — Python Module Shadowing

A project contains a user-created `json.py` file. Why can `import json` pick unexpected code? Describe the risk if a directory placed in `PYTHONPATH` is writable by an untrusted user.

### Exercise G — `PSModulePath` vs. `PATH`

In PowerShell, inspect `$env:PSModulePath`, `Get-Module -ListAvailable`, and `Get-Command git -All` if Git is installed. Explain why adding a module directory to `PATH` is not enough for `Import-Module`.

### Exercise H — Module Present Yet Unusable

A PowerShell module appears in `Get-Module -ListAvailable`, yet calling a compiled cmdlet fails with a DLL error. List the layers to inspect: edition, .NET runtime, OS, native DLL loader, permissions, and architecture.

### Exercise I — Java `CLASSPATH` and `JAVA_HOME`

Given `PATH`, `CLASSPATH`, `JAVA_HOME`, and `java.library.path`, identify which selects executables, classes/JARs, JDK for tools, and JNI native libs. Why does `ClassNotFoundException` differ from `UnsatisfiedLinkError`?

### Exercise J — Node CommonJS vs. ESM

An ESM application import fails. A colleague suggests `export NODE_PATH=...`. Why is that not the standard fix for the ESM resolver? List what to check in project package layout and `package.json`.

### Exercise K — Build-Time vs. Runtime

Explain the distinct roles of:

```text
CPATH
LIBRARY_PATH
PKG_CONFIG_PATH
CMAKE_PREFIX_PATH
LD_LIBRARY_PATH
```

For a program that compiles and links yet reports a missing `.so` at runtime, which diagnostic layer comes first?

### Exercise L — Linux Dynamic Loader

A trusted executable has rpath/runpath and depends on `libfoo.so`. Why can't lookup order be summed up as "`LD_LIBRARY_PATH` always wins"? Conceptually explain the influence of `DT_RPATH`/`DT_RUNPATH`, loader cache, and secure-execution.

### Exercise M — macOS dyld

Why does `DYLD_LIBRARY_PATH` sometimes have no effect across protected system processes on macOS? Which package/install-name/rpath mechanisms are generally appropriate instead, and why shouldn't SIP be disabled?

### Exercise N — Windows DLL Search

An `.exe` is located via `where`, yet fails reporting a missing `.dll`. Why does `where.exe` check only command lookup rather than the DLL loader? Explain the search-order hijacking risk of adding writable directories to `PATH`.

### Exercise O — Editor, Pager, and SSH Helpers

Compare `EDITOR`, `VISUAL`, `PAGER`, `GIT_EDITOR`, `GIT_SSH`, and `GIT_SSH_COMMAND`. Why can a variable holding a **command string** be more dangerous than a single executable path? Describe how to manage helpers safely in CI.

### Exercise P — npm Script Finds Tool While Terminal Does Not

A command runs inside `npm run test` yet fails when typed directly in a terminal. Explain the role of `node_modules/.bin` and the child process `PATH`. Why shouldn't you simply add every project's `.bin` to global `PATH`?

### Exercise Q — Same Tool, Different Environments

A dev terminal runs a Python project, while CI reports missing modules. Build a checklist covering process environment, working directory, `sys.executable`, venv, `sys.path`, dependency lockfiles, package installation, interpreter version, and runner identity.

### Exercise R — Risks of Modifying Search Paths

Evaluate four proposals:

```text
1. PATH=.:/usr/bin:/bin
2. PYTHONPATH=/tmp/shared
3. LD_LIBRARY_PATH=/tmp/shared-libs
4. GIT_SSH_COMMAND=<user-supplied-input>
```

Assuming those directories and inputs are **untrusted**, show how executables, modules, shared libraries, or helpers can be hijacked, and state the prevention principles.

### Exercise S — Designing a Verifiable CI Job

A CI job needs Java, Python, and a native executable. Design steps to:

1. Pin runtime/toolchain versions.
2. Verify executable paths/versions.
3. Use the project's Python environment.
4. Pass Java classpath/module path explicitly.
5. Build with explicit include/lib metadata.
6. Verify runtime native libraries and exit codes.
7. Keep sensitive variables out of logs.
8. Test in a container/runner matching the deployment environment.
9. Roll back if dependencies change.

Why does simply printing `PATH` or `"Build succeeded"` fail to prove the job used the intended dependencies?

### Exercise T — Comprehensive Case Study

A team receives three incidents on the same day:

- PowerShell 7 fails to import a module, while `git` still works.
- A Linux binary resolves properly in `PATH`, yet lacks a `.so`.
- Git opens the wrong helper/editor in CI.

Create **three separate diagnostic branches**, specifying the consumer, corresponding variable/mechanism, safe observation method, trust boundary, and **minimal-scope** fix. Conclude why "just add the directory to `PATH`" cannot be a unified solution.

**Expected learning outcome:** learners clearly distinguish **`PATH` for executable lookup** from **`PYTHONPATH`/`PSModulePath`/`CLASSPATH` and module resolvers**, **`CPATH`/`LIBRARY_PATH`/`PKG_CONFIG_PATH`/`CMAKE_PREFIX_PATH` at build time**, **`LD_LIBRARY_PATH`/dyld/Windows DLL search order at runtime**, and **`EDITOR`/`PAGER`/Git SSH helpers** when applications invoke helpers; and know how to inspect the exact process's environment, differentiate Windows/Bash/PowerShell, scope changes to projects/jobs, protect search paths, and handle errors at the right stage.
