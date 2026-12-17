# Environment Variables Affecting Loaders or Runtimes

A program launches the right binary yet loads a library from an unexpected path; a Python job imports an unexpected module even though source code is unchanged; a Node.js service automatically picks up extra startup options; a CI Bash script executes a shell configuration file the operator never reviewed. In all of these cases, the culprit may be **environment variables controlling the loader, code search paths, or runtime initialization behavior**.

This lesson belongs to the **Security** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module's goal is mastering shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, and Bash–PowerShell differences for verifiable automation. Here the focus is understanding **when a variable merely holds config, when it changes which code gets loaded**, and how to constrain environment scope across shells, interpreters, services, containers, SSH, and CI.

> **Security principle:** An environment passed into a process is **input whose trustworthiness must be evaluated**, never trusted by default just because it does not appear in arguments. Names such as `LD_PRELOAD`, `LD_LIBRARY_PATH`, `PYTHONPATH`, `NODE_OPTIONS`, `JAVA_TOOL_OPTIONS`, `BASH_ENV`, or `PSModulePath` can make a process search, load, or execute unintended code. Manage **who sets variables, which boundaries variables cross, which paths are trusted, and how real executables/modules are verified**.

## 1. Learning Outcomes and Scope Boundaries

After this lesson, learners can:

1. Distinguish **shell variables**, **exported environment**, **command arguments**, and **runtime configuration**.
2. Describe how environment flows from parent process to child process, without automatically flowing backward.
3. Identify variable groups affecting **executable lookup**, **dynamic library loading**, **module import**, and **runtime startup**.
4. Explain why setting `PATH`/`LD_*`/`PYTHONPATH` from an untrusted source poses risks.
5. Distinguish the Linux ELF loader, macOS dynamic loader, Windows DLL lookup, and Python, Node, Java, .NET, and PowerShell runtimes.
6. Understand the limits of protections such as Linux secure-execution mode, macOS SIP, or `sudo` policies.
7. Diagnose processes cleanly without dumping the entire environment or running risky probes.
8. Design minimal environments for services, CI, containers, SSH, cron, and privileged jobs.

This lesson uses **defensive and read-only examples**. It does not ask you to build process-hooking libraries, inject hooks into others' binaries, disable security policies, run payloads, or alter production server configs. Risky configurations are mentioned for recognition and control, never as exploitation instructions.

## 2. Diagram of Environment Flow

```text
     User / CI / service manager / scheduler
                    |
             creates environment
                    |
                    v
    +---------------------------------+
    | Shell / launcher process         |
    | PATH, HOME, runtime variables... |
    +----------------+----------------+
                     |
             exec / CreateProcess
                     |
                     v
    +---------------------------------+
    | Executable + OS loader           |
    | image path, shared libraries     |
    | environment-dependent lookup     |
    +----------------+----------------+
                     |
                     v
    +---------------------------------+
    | Language runtime                 |
    | import paths, startup hooks      |
    | command options, package search  |
    +----------------+----------------+
                     |
                     v
    +---------------------------------+
    | Application                      |
    | config precedence, subprocesses  |
    | output, exit status, side effects|
    +---------------------------------+
```

Different layers have different control points. `PATH` helps the **launcher/shell** select an executable when called without an explicit path. The dynamic linker may consult `LD_LIBRARY_PATH` on standard Linux, though that alone does not make the launcher switch binary paths. An interpreter like Python has its own **import search path**.

### 2.1. One Variable Can Affect Multiple Child Processes

When a process exports `PATH` or `PYTHONPATH`, newly spawned child processes can inherit it unless the launcher filters or replaces it. If a child spawns further subprocesses and forwards the environment, the effect propagates deeper.

### 2.2. Environment Is Not Shared OS-Wide Memory

Changing `PATH` in one Bash tab does not alter the environment of `sshd`, a running systemd service, or another terminal. Conversely, a variable supplied to a CI job does not automatically reach a separate container/service unless the launcher explicitly passes it along.

### 2.3. Code-Execution Impact Depends on Which Program Consumes the Variable

An environment variable name harmless to one program may carry special power in another. `APP_MODE=readonly` is purely a string if the app ignores it; `PYTHONPATH` matters to Python; `LD_PRELOAD` is honored by compatible dynamic loaders where permitted. Always identify the **consumer**, not just the variable name.

## 3. Shell Variables, Exported Variables, and Child Environments

In Bash:

```bash
DEMO_MODE=local-only
printf 'parent shell: %s\n' "$DEMO_MODE"

# Child /bin/sh does not receive unexported variables by default:
sh -c 'printf "child: %s\n" "${DEMO_MODE-<unset>}"'

export DEMO_MODE
sh -c 'printf "exported child: %s\n" "${DEMO_MODE-<unset>}"'
```

**Note:** If `DEMO_MODE` was already exported earlier, reassigning its value does not automatically clear the export attribute. For accurate testing, use a clean authorized test shell and inspect the real environment rather than guessing from prompts.

### 3.1. Assigning a Variable for a Single Command

```sh
DEMO_MODE=readonly sh -c 'printf "%s\n" "$DEMO_MODE"'
```

In POSIX-like shells, a leading assignment supplies the variable for **that invocation**. It does not guarantee the app trusts the value or that downstream launchers will not override it.

### 3.2. `env` Without Arguments Can Leak Secrets

```sh
# Read only a NON-sensitive variable:
printf 'HOME=%s\n' "${HOME-<unset>}"
```

Never routinely run `env`/`printenv` or `set` to dump the entire environment into CI logs. Processes often hold tokens, credentials, proxy passwords, sensitive paths, or key material supplied by a secret manager.

### 3.3. Unset Variables Differ from Empty-Valued Variables

```bash
unset DEMO_MODE
printf 'unset? %s\n' "${DEMO_MODE+x}"

DEMO_MODE=''
export DEMO_MODE
printf 'present? %s\n' "${DEMO_MODE+x}"
```

Some loaders/runtimes distinguish "absent" from "empty"; others apply defaults. Clean-environment policies must specify **which names are allowed, valid values, and missing-variable behavior**.

## 4. Four Distinct Layers of "Code Search Paths"

| Mechanism | Who uses it | Examples | What can be affected |
| --- | --- | --- | --- |
| Executable lookup | Shell/launcher/OS API | `PATH`, Windows `PATHEXT` | Which `python` or `git` runs |
| Dynamic library lookup | OS loader/native runtime | `LD_LIBRARY_PATH`, platform loader config | Which shared object/DLL/dylib loads |
| Module/package lookup | Language runtime | `PYTHONPATH`, `NODE_PATH`, `PSModulePath`, `CLASSPATH` | Which module, assembly, or class is found |
| Startup options/hooks | Shell or runtime | `BASH_ENV`, `NODE_OPTIONS`, `JAVA_TOOL_OPTIONS` | Startup options and code loaded on launch |

### 4.1. `PATH` Is Not `PYTHONPATH`

Putting `/opt/app/bin` into `PATH` helps the shell find `python` or CLI tools. It does not mean Python adds `/opt/app/bin` to `sys.path` in all circumstances. Conversely, `PYTHONPATH` affects module imports, not how the shell finds the `python` executable.

### 4.2. `LD_LIBRARY_PATH` Is Not `PATH`

Where Linux dynamic linking supports it, `LD_LIBRARY_PATH` influences shared-library lookup rather than directly deciding which executable name the shell picks. Library lookup also depends on ELF metadata, `RPATH`/`RUNPATH`, the linker cache, architecture, security mode, and implementation.

### 4.3. An Existing Path Is Not Automatically Trusted

A directory may exist and contain a file with the right name yet be writable by an untrusted user, be a symlink elsewhere, or hold artifacts from an unverified build. Search-path control must be paired with **ownership, permissions, integrity, and supply-chain provenance**.

## 5. `PATH`: The Program-Selection Boundary

`PATH` is a list of directories used by shells and certain process APIs to locate executables invoked without explicit paths.

```sh
# Observe only, do not alter PATH:
printf 'PATH=%s\n' "$PATH"
command -v python3
command -v git
```

Avoid printing full `PATH` if internal directory structures are considered sensitive; in automation, log masked components or only the vetted binary path.

### 5.1. What Is PATH Hijacking?

If a process calls `tool` by name and an earlier directory in `PATH` is writable by an untrusted actor, the process can run **a different executable** than intended. Risk increases when automation runs under a service account, operates in unreviewed project directories, or holds credentials.

### 5.2. Empty Entries in `PATH`

Under some POSIX shell/API conventions, an empty `PATH` component means the current directory. Syntax like `PATH=:/usr/bin` or `PATH=/usr/bin:` can pull the current directory into lookups. Avoid empty entries and `.` in `PATH` for sensitive jobs; verify real implementation behavior.

### 5.3. Use Explicit Executable Paths for Sensitive Operations

```sh
# Safe pattern for program selection, read-only observation:
 /usr/bin/id
 /usr/bin/printf '%s\n' 'diagnostic'
```

Absolute paths reduce reliance on `PATH` lookup yet do not prove the binary is **trusted**. A file on an uncontrolled filesystem can still be replaced; verify integrity, permissions, and deployment model.

### 5.4. A Subprocess's `PATH` May Need to Differ from Its Parent's

A Python application launched via `/opt/app/.venv/bin/python` imports the right packages, yet if it spawns a subprocess named `git`, the process's `PATH` still selects that child executable. Choosing an explicit interpreter does not automatically sanitize the entire environment.

### 5.5. Command Caching and Aliases/Functions

Bash can hash executable paths; shell functions and aliases can shadow external commands. `command -v` inspects shell lookup; in Bash you can also run `type -a`. In PowerShell, `Get-Command -All` distinguishes aliases, functions, cmdlets, and executables. Never rely on a bare `which` command as universal proof across all shells.

## 6. Trust Boundaries Matter More Than Variable Syntax

An environment value flowing from a trusted source into a low-privilege process has a vastly different risk profile from an environment value introduced by an unreviewed pull request into a job carrying deployment tokens.

### 6.1. Questions to Ask Before Allowing a Variable

1. **Who controls the name and value?** Users, repositories, CI inputs, system configs, remote SSH clients, or attackers?
2. **With what privileges does the consuming process run?** Ordinary user, service account, root, or Administrator?
3. **Does the variable affect data or decide which code loads?** `APP_MODE` differs from a loader path.
4. **Where does the path point, and who can write there?** Package manager directory, build workspace, or shared temp?
5. **Does it cross a privilege boundary?** `sudo`, service managers, privileged containers, or restricted accounts?
6. **Is it logged or inherited further?** Will child processes receive tokens or startup hooks?
7. **What policies block and audit it?** Allowlists, permissions, signatures, sandboxes, or runtime flags?

### 6.2. Boundaries That Should Not Be Mistaken for Automatic Protection

- SSH encrypts transport, yet does not turn client environment variables into trusted server inputs.
- Python venv isolates packages, yet does not sandbox OS privileges of Python code.
- Containers isolate processes/filesystems, yet do not inherently block all loader/runtime manipulation inside.
- `sudo` can filter environments, yet does not replace controlling executable/file permissions.
- Running a command "at night" in cron does not automatically make `PATH` or secrets safe.

### 6.3. Practical Rule

**Minimal environment, least privilege, minimal code sources, observe the real process.** If a variable can steer where code loads from, configure and audit it as a security setting, not an operational convenience preference.

## 7. Linux ELF Dynamic Loader and `LD_*` Variables

On many Linux systems using ELF and a dynamic linker such as glibc `ld.so`, a dynamically linked executable declares needed **shared objects**. The loader resolves where to locate libraries from multiple sources:

- Metadata inside the executable/shared object, such as `DT_RPATH` or `DT_RUNPATH`.
- System-configured library directories and caches.
- Specific environment variables recognized by the loader.
- CPU architecture/ABI, namespaces, and security policies.
- **Secure execution mode** or special restrictions.

Never deduce a **single universal search order** from the name `LD_LIBRARY_PATH`. Exact order and scope depend on implementation, ELF tags, loaded objects, environment, and secure mode.

### 7.1. What Does `LD_LIBRARY_PATH` Do?

In dynamic ELF processes where permitted by the loader, `LD_LIBRARY_PATH` can add directories searched for shared libraries at runtime. It differs from the shell's `PATH`: a `libexample.so` file is normally not an executable invoked by command name.

**Risk:** If an early directory is writable by an untrusted user, an application can load an unintended library under the process's privileges. That is why privileged jobs must not accept arbitrary library search paths from untrusted clients or unreviewed projects.

### 7.2. Never Use `LD_LIBRARY_PATH` as a Blanket Fix for Library Errors

"Cannot open shared object file" errors can stem from missing packages, architecture/ABI mismatches, relocated paths, misconfigured `RUNPATH`, or unreadable files. Adding unfamiliar directories to library paths can mask root causes or introduce supply-chain risk.

Proper process: verify the **real executable, dependencies, deployment policy, and trusted package sources**; configure `rpath`/`runpath`/package manager/container images under administrative procedures, and test in the target environment.

### 7.3. What Is `LD_PRELOAD`?

In certain dynamic loaders (notably GNU/Linux glibc) under permitted conditions, `LD_PRELOAD` requests loading one or more shared objects ahead of normal dependencies. While legitimate for profiling, tracing, or compatibility, it can **alter process behavior unexpectedly**.

Because it can intercept running code, production jobs must not inherit arbitrary `LD_PRELOAD` values from shells, SSH clients, CI inputs, or users with write access to library directories.

### 7.4. `LD_AUDIT` Is Not an Ordinary Logging Variable

In supporting loaders, `LD_AUDIT` specifies audit libraries loaded by the linker to observe dynamic linking events. It is a **code-loading surface**, not merely a switch enabling diagnostic text.

### 7.5. `LD_DEBUG` and Verbose Loader Diagnostics

`LD_DEBUG` makes some loaders print diagnostics on how libraries are searched and loaded. While not equivalent to loading arbitrary code, its output can leak library layouts, paths, or metadata, pollute stdout/stderr, and interfere with log parsing.

Never enable loader debugging unconditionally on services holding secrets. When needed, use an approved test environment and scrub sensitive details before sharing.

### 7.6. Other `LD_*` Names Do Not Share the Same Meaning

`LD_BIND_NOW`, `LD_TRACE_LOADED_OBJECTS`, `LD_DYNAMIC_WEAK`, `LD_ORIGIN_PATH`, and others may be supported with distinct semantics across loaders/versions. Never write a policy assuming "stripping `LD_PRELOAD` cleans all loader variables"; use an **allowlist of permitted variable names** per process rather than a narrow blacklist.

### 7.7. A Bad Loader Path May Cause Failure Without Enabling Exploitation

Setting an invalid `LD_LIBRARY_PATH` can crash startup or load an incompatible ABI. Proving unauthorized code execution risk requires demonstrating the loader honors the variable, an actor influences the directory, which binary is targeted, and the privilege context. Do not over-conclude from the mere presence of a variable name.

## 8. Linux Secure-Execution Mode and Its Limits

On platforms with glibc-style dynamic loading, the loader can enter **secure-execution mode** when the kernel provides security indicators (for instance, certain `AT_SECURE` cases tied to privileged execution or LSM policies).

In that mode, several environment variables may be **ignored, altered, or stripped from what the program sees**. Typical examples include sensitive loader variables like `LD_PRELOAD`, `LD_LIBRARY_PATH`, or `LD_AUDIT`, depending on implementation and rules.

### 8.1. You Cannot Conclude Solely from `id -u`

A process whose effective UID differs from its real UID is a notable case, yet secure-mode triggers are not simply "running as root" or "setuid bit set". Conversely, an ordinary root process is not automatically shielded from all loader variables in the same manner.

### 8.2. Secure Mode Is Not a Reason to Skip Input Validation

Even if the loader ignores `LD_PRELOAD`, the program can still read `PATH`, subprocess `PYTHONPATH`, config files, or app-defined variables. Never treat a **dynamic linker** safeguard as a general sandbox against all environment injection.

### 8.3. Never Use Setuid as a Way to "Scrub Variables"

Setting setuid on a script or executable is not an appropriate environment-control strategy; many OSes also impose special restrictions on scripts and privileged binaries. Defense means managing identity, environment, and code paths through supported design, not elevating privileges hoping the loader scrubs variables for you.

### 8.4. No Need to Experiment with Privileged Binaries

This lesson does not require creating/running setuid binaries or changing ownership to test which variables a loader honors. In operations, consult your system/loader documentation and authorized diagnostic tools rather than touching privileged executables.

## 9. Comparing `RPATH`, `RUNPATH`, and Environment Library Search

An ELF executable can embed metadata specifying where to search for shared libraries.

| Source | When is it decided? | Security question to evaluate |
| --- | --- | --- |
| `DT_RPATH` / `DT_RUNPATH` | Usually during build/link | Do paths point to trusted directories? |
| System library directories/cache | During OS/image configuration | Are package sources managed with integrity? |
| `LD_LIBRARY_PATH` | Runtime environment when used by loader | Who controls it, and does it cross a privilege boundary? |
| `LD_PRELOAD` | Runtime loader preload request when supported | Specifies code loaded early |
| `LD_AUDIT` | Runtime audit loading when supported | Audit modules are also executable code |

### 9.1. `RPATH` and `RUNPATH` Differ in Inheritance Scope

In common ELF loaders, `RUNPATH` typically applies to **direct dependencies**, whereas `RPATH` follows different rules across the dependency graph; even precedence relative to `LD_LIBRARY_PATH` differs depending on the presence or absence of `RUNPATH`. Therefore, never state a single universal rule like "the loader always checks X before Y" for every binary.

### 9.2. Relative Paths or Dynamic Tokens Require Packaging Checks

Some ELF metadata supports tokens such as `$ORIGIN` under loader rules; this helps deploy an application alongside bundled libraries in a dedicated directory layout. Yet that application directory must still have strict permissions/ownership: if an attacker can write a shared object there, "self-contained packaging" is no longer trustworthy.

### 9.3. Inspect Metadata Without Executing the Binary When Possible

On Linux systems with ELF inspection tools, you can perform **read-only metadata inspection**:

```sh
# Illustrative only with an executable you are authorized to inspect:
# readelf -d /path/to/trusted-program
```

`readelf` may be absent in minimal images. Output must also be interpreted against the real loader/runtime; never declare a vulnerability solely because `RUNPATH` appears.

### 9.4. Be Careful Running `ldd` on Untrusted Executables

`ldd` is commonly used to list dependencies, yet running it on untrusted executables or crafted ELF interpreters can carry **execution risks** on certain implementations/scenarios. Never feed binaries from unknown sources into automated privileged `ldd` pipelines. Prefer non-executing metadata inspection tools and isolated environments.

## 10. macOS Dynamic Loader: `DYLD_*` and System Policies

On macOS, the dynamic loader `dyld` has variables that can affect library paths or image insertion in supported contexts, such as `DYLD_LIBRARY_PATH`, `DYLD_FALLBACK_LIBRARY_PATH`, and `DYLD_INSERT_LIBRARIES`.

### 10.1. Do Not Copy the Linux Model Verbatim to macOS

`LD_LIBRARY_PATH` is a GNU/Linux concept, whereas macOS has its own loader, metadata, and policies. Library-search risks still exist under certain conditions, yet variable names, `@rpath`/`@loader_path`/`@executable_path` resolution, and lookup order differ from glibc ELF.

### 10.2. System Integrity Protection (SIP) Can Restrict `DYLD_*`

macOS mechanisms such as System Integrity Protection and hardened runtime can **strip or ignore certain loader variables** in protected launch contexts/processes. Never claim `DYLD_INSERT_LIBRARIES` always works, nor that every application is protected identically by SIP.

### 10.3. Do Not Mistake System-Command Behavior for Custom-Built App Behavior

Testing a variable against a SIP-protected macOS system binary and seeing it ignored **does not prove** the same variable is ignored for third-party apps or development-environment processes. Check the policy of the specific app/runtime under review.

### 10.4. Code Signing and Library Validation Have Distinct Roles

On macOS, code signing, hardened runtime, library validation, and entitlements all influence dynamic code loading. Security depends on how the application is built, signed, and deployed—not on a single environment variable.

### 10.5. Never Disable SIP to Fix Library Errors

If a macOS app fails to load a library due to security policy, diagnose packaging, signing, and supported runtime configuration per vendor guidance; never turn off OS protections to make a loader variable work in production.

## 11. Windows DLL Loading: `PATH` Is Involved, Not the Sole Rule

Windows finds and loads DLLs based on APIs, package models, module identity, and search flags. Unlike Linux `ld.so`, there is no single default `LD_LIBRARY_PATH` equivalent across all Windows processes.

### 11.1. DLL Search Order Has Multiple Inputs

Depending on application type, API, and mode, Windows may check:

- Already-loaded DLLs or system-managed module identities.
- **Known DLLs** and package dependency graphs where applicable.
- The executable/application directory.
- System directories and the Windows directory.
- Current directory, subject to safe DLL search mode and other conditions.
- Directories added explicitly by the app via dedicated APIs.
- `PATH` in cases where `PATH` participates in search.

**Never write one fixed order for every Windows application.** Search order varies across packaged/unpackaged apps, safe search mode, API flags, and system policies.

### 11.2. `PATH` Can Widen the DLL Search Surface

An untrusted directory in a service's `PATH` can pose risks when an application or library uses search rules involving `PATH`. Yet attack/defense feasibility cannot be determined solely from "first in `PATH`" because Windows loaders use distinct search orders and mitigations.

### 11.3. Use Safe Library-Loading APIs Instead of Relying on Current Directory

Windows applications can use verified absolute paths or APIs such as `LoadLibraryEx` with appropriate search flags, plus `SetDefaultDllDirectories`/`AddDllDirectory` when properly designed. These APIs require code review and QA, not registry hacks disabling global safe search mode.

### 11.4. Signing/ACLs and Package Integrity

A DLL with the expected filename is not automatically from the expected publisher. Verify code-signing policies, ACLs/ownership, integrity, package provenance, and update mechanisms. A directory writable by an untrusted user breaks the trust boundary even if it sits under a legitimate-looking application folder.

### 11.5. Do Not Use Linux Paths When Debugging Windows

`/usr/lib`, `LD_PRELOAD`, and `readelf` are not standard Windows loader tools. For DLL issues, identify the host OS, app architecture (x64/x86/ARM), runtime dependencies, loader APIs, and authorized diagnostic logs.

## 12. Why Checking `PATH` Alone Is Not Enough to Diagnose Code Loading

Consider a sequence:

```text
Process starts
   |
   +-- launcher picks the right absolute executable
   |
   +-- dynamic loader may resolve native libraries
   |
   +-- interpreter initializes import/module search paths
   |
   +-- application imports plugins or loads dynamic code
   |
   +-- application spawns subprocesses via PATH
```

There can be **four separate code-source selections** after the command was entered. Therefore:

- `command -v python` being right does not prove `import mymodule` is right.
- `sys.executable` being right does not prove an extension module's shared library is right.
- `which git` being right does not prove Git helpers/hooks or SSH commands match intent.
- `java -version` being right does not prove `CLASSPATH` and application classes are right.
- A DLL loading successfully does not prove the library has valid integrity.

You need an end-to-end verification chain: executable path → loader/library dependencies → runtime/module search → application config → child processes.

## 13. Python: `PYTHONPATH` Controls Where Modules Are Found

Python's import system uses path lists such as `sys.path`, package metadata, and import hooks. `PYTHONPATH` can inject directories into the interpreter's module search, though exact precedence depends on how Python was invoked, script/current directory, site packages, and interpreter flags.

### 13.1. Why Is `PYTHONPATH` a Security Boundary?

When an app runs `import package_name`, it asks Python to locate matching code. If the search path includes a directory writable by an untrusted user, the application can import a different module than intended. This can happen **even when the interpreter executable itself is trusted**.

### 13.2. Never Add an Unreviewed Workspace Root to a Privileged Job's Import Path

A configuration like:

```text
PYTHONPATH=/workspace/unreviewed:/opt/company/app
```

may be fine in a dev sandbox, yet is dangerous when a production/CI job holds deploy credentials and the workspace holds unreviewed pull-request code. Never treat `.venv` as a security sandbox; Python packages/modules still run with the process's OS privileges.

### 13.3. Inspecting the Python Interpreter and Import Search Path

Inside an interpreter/venv **with verified provenance**, for example:

```sh
python3 -c 'import sys; print("executable:", sys.executable); print("prefix:", sys.prefix); print("path count:", len(sys.path))'
```

This command executes Python rather than passively reading text, so run it only once the executable and runtime search paths are in a trusted environment. Avoid printing the full `sys.path` to public logs if it discloses internal directory names.

### 13.4. `PYTHONHOME` Plays a Different Role from `PYTHONPATH`

`PYTHONHOME` overrides the directories Python treats as installation `prefix`/`exec_prefix`; a wrong value can prevent the interpreter from finding its standard library or startup modules. It does not simply "add a folder to import from", and should not be exported casually across multi-version Python shells.

### 13.5. `PYTHONSTARTUP` Is Not a Startup Hook for Every Python Program

`PYTHONSTARTUP` can specify a file executed when entering **interactive Python** under supported runtime conditions. It does not automatically run ahead of `python script.py` or `python -m app`. Never rely on it for safe service configuration or assume it always executes.

### 13.6. `PYTHONINSPECT` and Other Runtime Variables

Some Python variables toggle interactive or debugging behavior; for example `PYTHONINSPECT` can force interactive mode. Variables like `PYTHONWARNINGS`, `PYTHONIOENCODING`, or `PYTHONDONTWRITEBYTECODE` do not directly specify loaded code, yet can affect output, errors, and automation stability.

### 13.7. `sitecustomize` and `.pth` Files Are Another Startup Code Source

In standard Python setups with the `site` module, site-packages initialization looks for `sitecustomize`/`usercustomize` and processes `.pth` file lines, including mechanisms executing code under Python semantics. Thus even when `PYTHONPATH` is filtered, **site-packages installed from untrusted sources** can execute code at startup.

**Conclusion:** dependency isolation and import-path control both matter; neither replaces reviewing package sources/build hooks or controlling write permissions on package directories.

## 14. Python: `-E`, `-I`, `-s`, `-S`, and `-P` Are Not Equivalent

Python offers command-line flags controlling how strongly environment and import paths affect startup. None of them is an "absolute safety switch".

| Option | High-level goal | Limitations to understand |
| --- | --- | --- |
| `-E` | Ignore `PYTHON*` environment variables read by the interpreter | Does not disable all OS environment or app config |
| `-I` | Isolated mode: applies limits like `-E`, skips user site and unsafe paths per Python semantics | Does not sandbox Python code or exclude all site-packages |
| `-s` | Do not add user site-packages to `sys.path` | Does not ignore `PYTHONPATH` |
| `-S` | Skip automatic `import site` at startup | Can break package availability; does not clear all import paths |
| `-P` | Do not prepend potentially unsafe paths to `sys.path` depending on run mode | Does not govern all code loading |
| `-B` | Skip writing `.pyc` bytecode per Python semantics | Not a code-trust control |

### 14.1. `-I` Is Defense-in-Depth, Not a Sandbox

Illustrative command in a trusted Python environment:

```sh
python3 -I -c 'import sys; print(sys.flags.isolated)'
```

This flag reduces import exposure from environment and user site paths, yet the process can still read/write files permitted by the OS and execute application code. Never use `-I` in place of service-account isolation or dependency review.

### 14.2. `-E` Does Not Strip Variables Read by the Application

Python `-E` ignores `PYTHON*` during interpreter initialization as defined by Python. However, a script can still read `os.environ` per process permissions, and libraries can still read app-specific variables. "Ignored during interpreter bootstrap" differs from "environment wiped from the entire process".

### 14.3. `-S` Can Break Application Imports

If an application relies on site-packages and site initialization, `-S` can cause imports to fail. Never blindly add `-S` to production commands just because it sounds "more secure" without testing compatibility.

### 14.4. Options Depend on Python Version

`-P` and certain isolated-mode semantics change across versions. For pipelines pinned to Python 3.x, check the flags of that exact version; never copy flags from newer tutorials onto older Python releases assuming they will work.

### 14.5. Prefer Invoking a Managed Interpreter

```sh
# Explicit interpreter selection example, do not run blindly:
# /opt/app/.venv/bin/python -I -m app.worker
```

The path and flags are illustrative: does the venv contain the required packages? Does `-I` still allow importing from that location? Test for real instead of flipping every Python service to `-I` without verifying project imports.

## 15. Node.js: `NODE_OPTIONS` Can Change Startup Behavior

`NODE_OPTIONS` is supported by Node.js to supply certain CLI options from the environment. The runtime enforces an allowlist/restrictions on permitted options and precedence against command-line flags depending on option and version.

### 15.1. Why Is This Variable Sensitive?

Certain runtime options affect module/hook/loader loading or execution modes. A Node.js job receiving `NODE_OPTIONS` from untrusted CI input can run under a different configuration than tested, even when the `node` executable is the right version.

### 15.2. Never Treat `NODE_OPTIONS` as Accepting Any Arbitrary Flag

Not every Node CLI option is allowed via `NODE_OPTIONS`; Node can refuse to start on invalid or disallowed options, and behavior varies by version. Check the exact Node runtime docs/version instead of assembling flag strings from a workstation.

### 15.3. Check Whether the Variable Is Set Without Printing Its Value

In Bash:

```bash
if [ "${NODE_OPTIONS+x}" = x ]; then
  printf 'NODE_OPTIONS is set\n'
else
  printf 'NODE_OPTIONS is unset\n'
fi
```

In PowerShell:

```powershell
$present = Test-Path Env:NODE_OPTIONS
Write-Output "NODE_OPTIONS present: $present"
```

These are existence checks that avoid exposing contents in CI logs. When the actual value must be inspected, do so in a secured environment with restricted access.

### 15.4. `NODE_PATH` Differs from `PATH`

`NODE_PATH` is a legacy mechanism influencing Node.js module lookup where supported, separate from modern package/module resolution rules. It does not help the shell find the `node` binary. Avoid relying on workstation `NODE_PATH` when builds run in clean containers.

### 15.5. `npm` Lifecycle Scripts Are Another Code Execution Source

`npm install`, package managers, and build tools can run lifecycle scripts declared in package metadata. Cleaning `NODE_OPTIONS` does not make installing untrusted packages safe. Never run install hooks with production tokens or admin privileges unless reviewed.

### 15.6. Runtime Behavior Has Multiple Sources

Node reads package metadata, module specifiers, loader hooks, CLI flags, and app configs. `NODE_OPTIONS` is only one **input**. When hunting unexpected code execution, inspect project dependencies/build processes alongside command lines and environment.

## 16. Java/JVM: `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, and `CLASSPATH`

Java provides multiple ways to supply arguments or class search paths to the runtime; some can come from the environment.

### 16.1. `JAVA_TOOL_OPTIONS`

In supporting JVMs/JDKs, `JAVA_TOOL_OPTIONS` supplies extra options processed during VM creation. It is legitimately used for monitoring/diagnostics, yet can alter Java runtime behavior, including agent-related options if permitted by the JVM.

### 16.2. `JDK_JAVA_OPTIONS`

In supporting JDKs, `JDK_JAVA_OPTIONS` supplies options to the Java launcher under its own rules and restricts flags that alter the main class/entry point. It is **not completely identical** to `JAVA_TOOL_OPTIONS`.

### 16.3. `CLASSPATH` and `-cp`

`CLASSPATH` is one input the Java launcher may consult to locate classes/JARs per launcher rules. Command-line `-classpath`/`-cp` can override or take precedence depending on the case, while the Java module path, custom class loaders, and application servers follow their own rules.

### 16.4. Classpaths Can Hold Same-Named Libraries from Different Origins

If an untrusted directory is added to the classpath, the JVM/application can load classes from the wrong version or wrong publisher. Never assume a JAR named `api.jar` is trusted just because it sits on `CLASSPATH`. Verify artifact provenance, checksums/signatures per policy, directory ownership, and dependency resolution.

### 16.5. Avoid Putting Arbitrary JVM Options into Environment

`JAVA_TOOL_OPTIONS` is sometimes used when the command launcher cannot be edited, yet in managed automation prefer controlled, documented command/config sources. Environment variables propagate to **every Java child process** spawned by the launcher, altering behavior unexpectedly.

### 16.6. Never Assume Every Variable Works Across Every JVM

OpenJDK/HotSpot, vendor builds, different versions, and embedded JVMs vary in option support. Verify your exact runtime and documentation instead of assuming a variable from a newer JDK works on an older one.

## 17. .NET: Startup Hooks, Dependency Resolution, and `DOTNET_*`

Across supporting .NET versions, certain environment variables and runtime config files can influence startup, probing paths, host behavior, or dynamic assembly loading.

### 17.1. `DOTNET_STARTUP_HOOKS` Is an Example Requiring Control

In supporting .NET runtime versions, `DOTNET_STARTUP_HOOKS` can specify startup hook assemblies loaded by the host to execute initialization code before the application's entry point under matching rules.

This is not merely a logging variable. If the process can read libraries from an untrusted directory and the runtime honors hooks, the environment can alter **early executed code**.

### 17.2. Other `DOTNET_*` Variables Do Not Share the Same Function

`DOTNET_ROOT` normally identifies where the runtime is installed per host/architecture; variables like `DOTNET_ADDITIONAL_DEPS`, `DOTNET_SHARED_STORE`, or `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT` configure host, dependencies, or globalization per version. Never lump all `DOTNET_*` names together as "equally dangerous", nor allowlist the entire prefix just because the app legitimately uses one variable.

### 17.3. .NET Assembly Loading Also Depends on App Files

`.deps.json`, runtime configurations, NuGet dependencies, plugin assemblies, and `AssemblyLoadContext` can influence resolution. Removing `DOTNET_STARTUP_HOOKS` does not replace verifying dependency packages and directory ownership.

### 17.4. Process Privileges Still Determine Risk

A .NET process running as a low-privilege service user with admin-managed package paths has a different risk profile from a high-privilege worker loading assemblies from a writable workspace. Runtime flags are defense-in-depth, not a replacement for OS permission management.

## 18. Ruby, Perl, and Other Runtimes: Learn Principles Rather Than Memorizing Every Name

A few examples to recognize **impact categories**, not an exhaustive catalog:

| Runtime/system | Common variable | Possible purpose |
| --- | --- | --- |
| Ruby | `RUBYOPT` | Extra options for the Ruby interpreter where supported |
| Ruby | `RUBYLIB` | Additional Ruby library search paths |
| Bundler | `BUNDLE_GEMFILE` | Selects Gemfile used to resolve dependencies |
| Perl | `PERL5LIB` | Additional module include directories |
| Perl | `PERL5OPT` | Certain interpreter options |
| Go | `GOTOOLCHAIN`, `GOPROXY` | Selects toolchain/module source behavior in Go tooling |
| PHP | `PHPRC` | Path/source of PHP configuration per SAPI/platform |
| Git | `GIT_SSH_COMMAND` | Selects SSH command when Git runs matching operations |
| Shell | `BASH_ENV` | Startup file for non-interactive Bash per rules |
| PowerShell | `PSModulePath` | Module discovery paths |

### 18.1. "Influence" Does Not Mean "Always Allows Running Hooks"

Each variable has its own parser, policy, version support, and activation conditions. `GOPROXY` specifies where Go tooling fetches modules; it is not automatically equivalent to `LD_PRELOAD`. Security reviews must examine **each variable's actual consumer**, rather than treating every row in the table identically.

### 18.2. Toolchain Managers Also Alter Search Paths

Python venv, Node version managers, Java tooling, Ruby bundler, and build systems can alter `PATH` and module search paths. An activated environment does not create a security boundary if an untrusted package can execute code with user privileges.

### 18.3. Dependency Provenance Is a Separate Layer

Even if every runtime variable is admin-controlled, downloading/installing packages from untrusted registries or swapped artifacts still brings risk. Variable control must pair with lockfiles/checksums/signatures/registry policies and proper sandboxing.

## 19. Bash `BASH_ENV`: Code Can Run Before Non-Interactive Scripts

Bash supports `BASH_ENV` to specify a file read in certain **non-interactive Bash startup** modes. When applicable, the shell can execute the file's contents per Bash grammar before running the requested script or command.

### 19.1. Why Does `BASH_ENV` Need Protection?

A CI job assumes it simply runs `bash build.sh`, yet if `BASH_ENV` points to a startup file editable by an untrusted user, the shell can run commands **before `build.sh`'s own contents**. The risk does not depend on whether `build.sh` itself contains `source`.

### 19.2. `BASH_ENV` Differs from `.bashrc`

`~/.bashrc` is commonly loaded for interactive non-login Bash per convention. `BASH_ENV` has its own role in non-interactive Bash. Never assume `bash --noprofile --norc` disables every environmental startup hook; those flags target profiles/rc in specific modes, and `BASH_ENV` must be checked against your Bash version.

### 19.3. POSIX `sh` `ENV` Has Different Conditions

POSIX `ENV` typically applies to **interactive shells** under corresponding shell rules, not "every non-interactive shell automatically sources `ENV`". Bash, dash, ksh, zsh, and vendor `sh` differ. Never write a single `unset BASH_ENV ENV` line and declare every startup hook eliminated everywhere.

### 19.4. Startup Files Can Alter Both Environment and I/O Streams

Startup scripts can set `PATH`, aliases/functions, shell options, traps, redirections, and `cwd`. Even a banner printed to stdout from a startup file can corrupt JSON output in automation without changing loaded logic.

### 19.5. Designing Scripts Invoked from Untrusted Environments

Select interpreters by absolute path where appropriate, supply an **explicit environment allowlist** from a trusted launcher, keep startup files in protected directories, avoid inheriting arbitrary `BASH_ENV`, and verify in the **real process**. Never "fix" it by sourcing yet another unreviewed file.

## 20. `CDPATH`, `IFS`, and Other Behavior-Altering Shell Variables

A variable that does not directly name a library can still alter script execution:

| Name | Shell/context | General effect |
| --- | --- | --- |
| `CDPATH` | POSIX-like shells | Search directories for relative `cd` |
| `IFS` | POSIX-like shells | Word splitting in shell contexts |
| `BASH_ENV` | Non-interactive Bash under rules | Startup code |
| `ENV` | Some POSIX shell interactive modes | Startup config |
| `GLOBIGNORE` | Bash | Globbing behavior |
| `SHELLOPTS` / `BASHOPTS` | Bash | Shell options potentially tied to inherited state |
| `HISTFILE` | Common interactive shells | History storage path |
| `PAGER` / `EDITOR` | Programs invoking pagers/editors | Selects helper executable for workflows |

### 20.1. `CDPATH` Makes `cd` Go Somewhere Unexpected

A script running `cd reports` in a shell honoring `CDPATH` can resolve to a directory outside `cwd`/repo depending on its value. In sensitive automation, use absolute directories or `cd ./reports` per contract, and check status.

### 20.2. `IFS` Affects Shell Parsing

A script written as:

```sh
# Illustrative anti-pattern:
# for item in $INPUT; do ...
```

depends on word splitting and `IFS`. For data with spaces/newlines, preserve argument boundaries with quotes and use proper record structures/arrays. Never rely on pinning `IFS` once to make all untrusted inputs safe.

### 20.3. `PAGER`/`EDITOR` Can Also Lead to Command Execution

Programs like Git or admin utilities can launch a pager/editor from environment/config under their own rules. If a high-privilege job lets clients arbitrarily select executables via these variables, the risk can be **running an unintended program**, not merely changing text formatting.

### 20.4. History, Prompts, and Shell Options Are Not Full Security

Disabling history or running a non-interactive shell does not eliminate `PATH` injection, loader options, or module imports. Protect at the actual variable consumption points.

## 21. PowerShell `PSModulePath` and Module Discovery

PowerShell uses a module system and module auto-loading under version/engine rules. The `PSModulePath` environment variable lists directories searched for modules.

### 21.1. Why Does `PSModulePath` Matter?

A PowerShell script invoking a command from a module by name can trigger PowerShell to locate and load that module. If an earlier directory in `PSModulePath` is writable by an untrusted user, the job may load a module from the wrong origin.

### 21.2. Inspect Command Resolution Before Guessing Which Module Loads

```powershell
Get-Command Get-ChildItem -All
Get-Command Import-Module -All
```

`Get-Command` distinguishes functions, cmdlets, executables, and aliases; module loading also depends on autoload policies and session state. Verify module identity, version, and publisher from deployment rather than relying solely on command names in output.

### 21.3. `PSModulePath` Differs from `PATH`

`PATH` participates in selecting external executables; `PSModulePath` focuses on module discovery. A module can contain script code or compiled cmdlets, so an untrusted directory in module paths remains a code-loading risk even if `PATH` is locked down.

### 21.4. Check Presence Without Exposing Full Internal Paths

```powershell
$present = Test-Path Env:PSModulePath
Write-Output "PSModulePath present: $present"
```

If diagnostic path entries must be inspected, do so in an authorized session and mask sensitive directories. Never post a service's full environment alongside credentials.

### 21.5. Profile Scripts and Module Imports Are Two Different Sources

PowerShell profiles can execute code at shell startup per configuration. `-NoProfile` mitigates one class of profile effects, yet does not wipe module paths or protect against code invoked by the script itself. Never use `-NoProfile` in place of permissions and module integrity.

### 21.6. Execution Policy Is Not a Sandbox

PowerShell Execution Policy is intended to reduce accidental script execution in specific contexts, **not a boundary against attackers who already can run code**. Never assume an Execution Policy setting makes an untrusted `PSModulePath` safe.

## 22. Git: Environment Variables Can Select Helpers, Config, and Hooks

Git is not a language runtime per se, yet it is invoked constantly by CI and deployment workflows. Several environment variables control **helper programs, config file paths, and where Git gets its behavior**.

### 22.1. Names to Recognize

| Category | Example names | What they can affect |
| --- | --- | --- |
| SSH program selection | `GIT_SSH_COMMAND`, `GIT_SSH` | Command or executable used for SSH per Git rules |
| Credential prompts | `GIT_ASKPASS`, `SSH_ASKPASS` | Helper invoked to prompt for credentials |
| Config sources | `GIT_CONFIG_GLOBAL`, `GIT_CONFIG_SYSTEM` | Config file paths |
| Config injection | `GIT_CONFIG_COUNT` and `GIT_CONFIG_KEY_n`/`GIT_CONFIG_VALUE_n` pairs | Config entries supplied via environment per Git semantics |
| Templates | `GIT_TEMPLATE_DIR` | Template directory used when initializing repos in matching workflows |
| Repository context | `GIT_DIR`, `GIT_WORK_TREE`, `GIT_INDEX_FILE` | Target Git repository/index operated on |
| Tracing/output | `GIT_TRACE` and related variables | Debug output, potentially sensitive |

### 22.2. Having the Right `git` Binary Alone Is Not Enough

Even when `/usr/bin/git` is a trusted binary, `GIT_SSH_COMMAND` or config settings can make Git launch another helper during network operations. Hooks can also execute per repo/config/lifecycle, requiring review of repository provenance and permissions.

### 22.3. Git Configuration Has Multiple Levels and Sources

System/global/local/worktree configs, command-line `-c`, and environment-based config injection follow Git's precedence rules. Never check just one `.gitconfig` file and conclude Git behavior is fixed. In CI, set/lock permitted config sources explicitly and document the contract.

### 22.4. Never Dump All Git Variables

Git variables can carry command lines, internal paths, proxy settings, or sensitive details when debugging. Read only specific relevant names and check **helper command-execution potential** under the job's privileges.

### 22.5. Git Hooks and Repositories from Unreviewed PRs

A repository can contain automation/build scripts or hooks set via other tools. Never run Git operations capable of executing helpers/hooks with deploy tokens inside an unreviewed workspace. Environment allowlists are one control layer, not a substitute for repository trust policy.

## 23. Debug, Config, and Proxy Variables: Indirect Risks

Not every sensitive variable directly names loaded code. Some alter endpoints, config files, credentials, or logging verbosity:

- `HOME`, `XDG_CONFIG_HOME`, `APPDATA`: redirect where tools locate configs and user storage.
- `TMPDIR`, `TMP`, `TEMP`: redirect where temporary files are created.
- `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`: redirect network traffic for supporting applications.
- `SSL_CERT_FILE`, `SSL_CERT_DIR`, `REQUESTS_CA_BUNDLE`, `NODE_EXTRA_CA_CERTS`: alter certificate trust sources per library/runtime.
- `GIT_TRACE`, `LD_DEBUG`, and debug flags: emit logs containing paths or sensitive data.
- `LANG`, `LC_ALL`, `TZ`: change locale/time formatting in logs and data processing.

### 23.1. Attacks Do Not Have to Swap the Executable Directly

If a job accepts a variable selecting a config file and that config specifies plugin paths or credential sources, environment still shapes code loading **indirectly**. Audit the entire consumption chain.

### 23.2. Proxy and Certificate Variables Require Their Own Policy

An app accepting proxy or CA bundle variables from untrusted sources can route traffic through unintended endpoints or trust an invalid certificate authority under policy. Do not allowlist network variables broadly merely because they lack `PRELOAD` in their name.

### 23.3. Temp Directories and Symlink/File Races

When `TMPDIR` points to an uncontrolled shared directory, scripts creating predictable temp filenames face collisions/races or redirection elsewhere. Use atomic temp-file creation APIs with restricted permissions rather than printing a path under `/tmp`.

### 23.4. Debug Variables Can Leak Secrets Without Changing Code

`set -x`, PowerShell verbose logs, or loader traces sometimes print arguments, paths, and adjacent environment values. Security includes preventing **data exfiltration via logs**, not only blocking foreign libraries.

## 24. Categorize Variables by Impact Instead of Blocking Whole Prefixes

| Impact class | Example names | Control priority |
| --- | --- | --- |
| Executable selection | `PATH`, `PATHEXT` | Very high for privileged jobs |
| Native library selection | `LD_LIBRARY_PATH`, `DYLD_*`, DLL path settings | Very high when used by runtime |
| Preload/startup code | `LD_PRELOAD`, `BASH_ENV`, `DOTNET_STARTUP_HOOKS` | Very high where applicable |
| Import/module search | `PYTHONPATH`, `PSModulePath`, `RUBYLIB`, `CLASSPATH` | High; check path write permissions |
| Runtime options | `NODE_OPTIONS`, `JAVA_TOOL_OPTIONS`, `RUBYOPT` | High if affecting startup/code |
| Helper selection | `GIT_SSH_COMMAND`, `GIT_ASKPASS`, `PAGER`, `EDITOR` | High in automation |
| Config source/network | `HOME`, `APPDATA`, proxies, CA paths | High depending on app/secrets/threat model |
| Output/locale | `LANG`, `TZ`, `PYTHONIOENCODING` | Verify correctness/logging |
| App-defined switches | `APP_MODE`, `APP_CONFIG` | Requires app validation |

This table is an **analytical framework**, not a rule engine. No prefix works identically across every OS and runtime. A policy saying "strip all `LD_*`" can still miss other surfaces, while "strip all `PYTHON*`" can break legitimate application behavior.

**Priority strategy:** Identify process and required data → allowlist names/values → pin code paths → verify write permissions → test on the real runtime.

## 25. `sudo`, `su`, and Privilege Boundaries

On Unix-like systems, switching users/privileges via `sudo` or `su` normally builds a new process environment per tool, PAM, and OS policy.

### 25.1. `sudo env_reset` Is an Important Mechanism

Many `sudoers` configurations use `env_reset` alongside `env_keep`/`env_delete`/`env_check` lists to govern variables passed to elevated commands. Settings like `secure_path` can enforce a different `PATH` from the caller's shell.

This **reduces the risk** of loader/runtime variables crossing a privilege boundary, yet never assume every distro/config enforces the exact same policy.

### 25.2. `sudo -E` Is Not a Default Way to "Keep Everything"

`sudo -E` requests preserving the user's environment where policy allows. For high-privilege jobs, carrying over `PYTHONPATH`, `PATH`, `BASH_ENV`, or loader variables from an unverified environment widens the attack surface.

If a command only needs a few non-sensitive config variables, construct an **explicit environment at the target process** per policy instead of forwarding the whole environment. Never use `-E` to bypass organizational policy.

### 25.3. Do Not Assume `sudo` Removes Every Code-Loading Path

Even when `sudo` strips `LD_PRELOAD`, the executable may read config/plugin paths, users may choose scripts via arguments, or package managers may be configured. Environment filtering is one defense layer, not a substitute for code trust and filesystem permissions.

### 25.4. Verify Identity and `PATH` at the Right Point

```sh
# Read only the current process's environment:
id -u
command -v python3
```

These two commands do not confirm which `PATH` a process receives after `sudo`. Run authorized checks under `sudo` only as permitted, and avoid executing untrusted binaries under elevated privileges just to observe.

### 25.5. Why Is "Running as Root Fixed It" Usually the Wrong Diagnosis?

If an app cannot read a package or config, elevating privileges may mask an ACL/path misconfiguration while granting high privileges to untrusted code. Identify which permission is missing and grant proper access to the service account, instead of turning Python/Node jobs into root processes.

## 26. SSH: `SendEnv`, `AcceptEnv`, and the Client/Server Boundary

SSH supports passing select environment values from client to remote session in supporting setups, yet **does not copy the entire environment automatically**.

### 26.1. Two-Sided Policy

In OpenSSH:

- Client `SendEnv`: proposes sending variable names taken from the client's environment.
- Client `SetEnv`: proposes sending explicitly declared values.
- Server `AcceptEnv`: whitelists names allowed to be accepted per policy.
- Session shell/PAM/wrappers: may further adjust values before the app runs.

```text
local shell/CI -> ssh client SendEnv/SetEnv -> sshd AcceptEnv
                                            |
                                            v
                                       remote shell
                                            |
                                        sudo/service
                                            |
                                            v
                                       application
```

### 26.2. Why Is `AcceptEnv *` Risky?

The server can receive too many names affecting loader/runtime/helper lookups such as `PYTHONPATH` or startup variables honored by consumers. That is especially risky for forced-command/restricted workflows and accounts with sensitive privileges.

Never open `AcceptEnv *` to "fix `PATH`"; whitelist strictly what is needed and configure toolchains on the target host.

### 26.3. `TERM` with a PTY Follows a Separate Path

In OpenSSH, `TERM` is normally passed as part of the pseudo-terminal request, separate from arbitrary variables sent via env requests. Seeing `TERM` on the remote host does not prove the server accepts `LD_*` or `PYTHONPATH`.

### 26.4. Remote Shells Can Set Variables Themselves

`ssh host 'APP_MODE=readonly command'` (with a remote POSIX shell) is a **remote command assignment**, not `SendEnv`. A user can set variables inside their own shell even if the server does not `AcceptEnv APP_MODE`; `AcceptEnv` is not the whole authorization boundary of the remote account.

### 26.5. Never Send Secrets via Command-Line `SetEnv`

SSH transport is encrypted, yet command lines, configs, logs, and process inspection can expose values elsewhere. Secrets should be provisioned via approved mechanisms on the target runtime rather than broad exported variables for convenience.

## 27. systemd: Creating a Dedicated Environment for a Service

Systemd typically creates a service process environment from **unit configuration and manager environment**, without automatically loading the Bash profile of whoever ran `systemctl`.

### 27.1. Minimal Unit Template for Learning Structure Only

```ini
# Illustrative example; do not apply to production systems:
[Service]
Type=oneshot
User=appworker
Group=appworker
WorkingDirectory=/opt/example-app
Environment="APP_MODE=readonly"
Environment="PATH=/opt/example-app/.venv/bin:/usr/local/bin:/usr/bin"
UMask=0077
ExecStart=/opt/example-app/.venv/bin/python -I -m app.worker
StandardOutput=journal
StandardError=journal
```

Paths and accounts here **do not necessarily exist**. `-I` can affect the app's ability to import packages; test on your runtime. Never add `-I` blindly to production if the application is incompatible.

### 27.2. `Environment=` and `EnvironmentFile=` Are Not Bash Scripts

`EnvironmentFile` uses its own parsing syntax, not equivalent to `source`-ing a shell file. Values like `$HOME/bin` may not expand like Bash in unit configs. Never copy `.bashrc` verbatim into a unit file expecting identical semantics.

### 27.3. Keep Package and Code Directories Writable Only by Permitted Sources

Running as `appworker` is insufficient if `/opt/example-app` is writable by an untrusted group or a CI workspace holds unreviewed PR code. Verify ownership/ACLs, deployment artifact integrity, and write rights of the service user.

### 27.4. Apply Filesystem and Identity Restrictions as Needed

Options such as `NoNewPrivileges`, `ProtectSystem`, `ReadWritePaths`, `PrivateTmp`, and `StateDirectory`/`RuntimeDirectory` help sandbox services depending on systemd version. They can affect path discovery, write access, and temp files; test inside real units rather than only in a terminal.

### 27.5. Changing Variables in an SSH Shell Does Not Change a Running Service

`ssh host 'APP_MODE=x systemctl start app.service'` does not guarantee the service sees `APP_MODE=x`. Services receive their environment from the service manager under unit/manager rules. To change app settings, use authorized deployment/service configuration mechanisms rather than temporary shell variables.

### 27.6. Configuration Management May Require Approved Reload/Restart

Editing a unit file does not update already-running processes. Reloading the manager or restarting services can cause downtime and requires change control; this lesson does not ask you to run those actions.

## 28. Cron and Schedulers: Shell Profiles Are Not Auto-Loaded

Cron, Windows Task Scheduler, CI runners, and service managers give processes dedicated environments; interactive shell profiles are not part of the contract.

### 28.1. Cron `PATH` Can Be Very Minimal

A Python script run manually from a venv may hit a system interpreter under cron and get different import results. Prefer **explicit interpreter paths** or controlled toolchain setup directly inside the job.

### 28.2. Cron `SHELL` Differs from the Script's Shebang

Cron uses a shell to parse the command line, while a directly executed script has its own Bash/Python shebang. If the author writes `sh script.sh`, a Bash shebang is ignored. Startup variables like `BASH_ENV` only matter if Bash actually launches in a matching mode.

### 28.3. Cron `HOME`/`cwd`/Locale Can Differ from Developer Machines

An app may fall back to reading configs or modules from `HOME`/`cwd`, behaving differently under identical source code. Never fix by exporting a developer desktop's full `HOME` into the job; specify exact config paths and service-account permissions.

### 28.4. Windows Task Scheduler: `PATH` and PowerShell Differ from Local Shells

Scheduled tasks can launch `powershell.exe` (Windows PowerShell) or `pwsh.exe` (PowerShell 7+) in non-interactive sessions. `PSModulePath`, profile loading, user environment, and NTFS ACLs can differ from a developer's Terminal tab. Pick the exact executable, `-NoProfile` when appropriate, managed module paths, and explicit parameters/working directory.

### 28.5. "No Output Seen" Does Not Mean "Did Not Run"

Cron may send output to mail, systemd to journal, and Task Scheduler to logs/exit status per action; stdout/stderr may be redirected or discarded. Never enable `set -x` on a process holding secrets just to check whether it ran.

## 29. CI/CD: Pull-Request Code and Credentials Form a Critical Boundary

A pipeline may simultaneously check out unreviewed code and hold tokens capable of publishing or deploying. If the environment lets unreviewed code set `PATH`, interpreter search paths, or startup hooks, the job can execute code outside approved artifacts.

### 29.1. Identify Provenance of Every Environment Value

| Source | Trust properties to check | Examples |
| --- | --- | --- |
| Runner image/managed tooling | Image source, digest, admin control | `PATH`, runtime executable |
| Reviewed repository | Commit/branch protection | Build scripts, dependencies |
| Unreviewed pull request | Untrusted input/code | Config files, scripts, package files |
| CI variables/project settings | Permissions/change audit | `APP_MODE`, registry endpoints |
| Secret manager | Scope, rotation, access | Tokens, short-lived credentials |
| Third-party action/extension | Publisher, version pinning | Setup actions/tool wrappers |

### 29.2. Never Mix Untrusted Code Builds with High Publish Privileges

Workflows can isolate *untrusted test/build* in a secret-free runner from *trusted publish/deploy* after review/approval using verified artifacts. That separation is far more effective than trying to scrub a handful of environment variables.

### 29.3. `pip install`, `npm install`, and Build Hooks Are Code Execution

For many package formats/build systems, installation runs lifecycle/build hooks or imports code. A clean environment does not make untrusted packages safe. Enforce CI network/secret restrictions, artifact integrity, and isolation policies.

### 29.4. Never Use `env` Dumps as a Default Debugging Method

Many CI systems mask secrets by pattern, yet masking cannot cover every encoding or transformation. Dumping raw environment still risks leaking tokens. Use **Boolean presence** checks, redacted paths, or non-secret test sentinels.

### 29.5. Pin Images and Toolchains to Reduce Drift

Mutable image tags like `latest` point to changing environments; pin image digests, runtime versions, and dependency lockfiles for reproducibility. Still, security updates require tested upgrade workflows; "pin forever" does not replace vulnerability management.

## 30. Containers and Orchestrators: Environment Is Only One Layer

A container's environment is assembled from its image, runtime, Compose/Kubernetes definitions, and entrypoint—not automatically inherited from the host shell.

### 30.1. Image `ENV` Differs from Secret Managers

Dockerfile `ENV` sets defaults visible to anyone inspecting the image. Never embed passwords or tokens in image metadata or build args hoping layers hide them. Supply secrets via runtime secret mechanisms and explicit access policies.

### 30.2. Kubernetes `env` from ConfigMap/Secret Is Not Automatically Safe

A Kubernetes `Secret` is an API resource with its own access controls; once injected into a container's environment, values become ordinary process environment readable or loggable by programs inside the container. RBAC, encryption at rest, secret mounts, and runtime policies must match the threat model.

### 30.3. Root Inside a Container Is Not a Guaranteed Sandbox

Container namespaces/cgroups and security profiles provide partial isolation, yet do not make untrusted code harmless if it can read sensitive mounts or secrets. Run as a low-privilege user, limit writable mounts, and grant minimal capabilities and network access.

### 30.4. Entrypoints Can Make Runtime Environment Differ from Image Config

Image `ENV PATH=...` and entrypoint scripts can alter `PATH`, runtime flags, or `cwd` before launching the app. When investigating loader behavior, measure inside the **application process** rather than reading the Dockerfile alone.

### 30.5. Host Filesystem Mounts Can Shadow Packaged Libraries

Bind-mounting a workspace over a directory holding packages or executables in the image swaps the files seen by the container even when the image digest is unchanged. Control mounts and write permissions; image pinning alone does not guarantee library/module provenance.

## 31. "Minimal Environment" Pattern for a Process

The effective strategy is **explicitly supplying needed variables**, rather than inheriting everything and trying to remember which names to delete.

### 31.1. Bash/POSIX-Like: Bounding Environment for One Call

On many Unix-like systems, the `env` utility supports `-i` to start with an empty environment. Check syntax and availability for your implementation (not every POSIX environment guarantees identical options):

```sh
# Example calling only a read-only trusted system utility:
# /usr/bin/env -i PATH=/usr/bin:/bin LANG=C /usr/bin/id
```

Meaning: `env` constructs an explicit environment for the child command. It is **not a sandbox**: the executable still holds the user's OS permissions, can open files or network connections, and the platform may inject runtime defaults.

### 31.2. `env -i` Can Break Applications

If a process requires `HOME`, `TMPDIR`, `USER`, `SYSTEMROOT`, library/runtime variables, or valid credential delivery, stripping everything breaks behavior. Good practice is **documenting an allowlist**, testing thoroughly, and supplying required target-OS variables—never applying `env -i` reflexively to every production service.

### 31.3. Provide the Exact Executable Without Relying on `PATH`

```sh
# Hypothetical template, not a ready-to-deploy command:
# /usr/bin/env -i \
#   PATH=/usr/bin:/bin \
#   HOME=/var/lib/example-worker \
#   LANG=C \
#   APP_MODE=readonly \
#   /opt/example-app/.venv/bin/python -m app.worker
```

For a real Python application, check whether `PYTHONPATH` is actually needed, verify the venv configuration, check whether the app writes to `HOME`/cache, and verify source/config permissions. `APP_MODE` must be validated by the app against permitted values.

### 31.4. Bash Function to Check Variable Presence

```bash
is_env_set() {
  local key=$1
  case "$key" in
    PATH|PYTHONPATH|PYTHONHOME|BASH_ENV|LD_PRELOAD|LD_LIBRARY_PATH|NODE_OPTIONS)
      if [[ -v "$key" ]]; then
        printf '%s: present\n' "$key"
      else
        printf '%s: absent\n' "$key"
      fi
      ;;
    *)
      printf 'name not allowed for this diagnostic\n' >&2
      return 2
      ;;
  esac
}

is_env_set LD_PRELOAD
is_env_set PYTHONPATH
```

**Limitations:** `[[ -v ... ]]` is a Bash feature; on older Bash versions variable-name semantics require checking and avoiding variable-reference injection. The example hardcodes a whitelist rather than accepting arbitrary user input; it checks **shell variable presence** only, not whether the ELF loader or Python actually uses the value or its provenance.

### 31.5. Never Turn Environment Validation into a Code-Executing Parser

Anti-patterns like `eval "echo \$$name"` or concatenating variables into `sh -c` to read dynamic environment names turn data into code. In complex applications, use runtime map/dictionary APIs and validate **variable names** against an allowlist.

## 32. PowerShell: Spawning Processes with a Controlled Environment

PowerShell accesses environment via the `Env:` provider and .NET/OS APIs, yet **child process environments** must be controlled using version-appropriate mechanisms.

### 32.1. Inspect Specific Names Without Dumping Everything

```powershell
$names = @('PATH', 'PSModulePath', 'PYTHONPATH', 'NODE_OPTIONS', 'DOTNET_STARTUP_HOOKS')
foreach ($name in $names) {
    $present = Test-Path -LiteralPath ("Env:" + $name)
    Write-Output ("{0}: {1}" -f $name, $(if ($present) { 'present' } else { 'absent' }))
}
```

Check `Test-Path -LiteralPath` with `Env:` across your PowerShell versions/provider semantics. This snippet prints no values; if path values must be inspected, mask sensitive segments and restrict viewer access.

### 32.2. `$env:NAME = ...` Modifies Only the Current Session's Environment

```powershell
$env:APP_MODE = 'readonly'
Write-Output 'configured APP_MODE in this PowerShell process'
```

New child processes can inherit the variable, yet **already-running** services or CI agents do not update. Setting `$env:NAME` in a PowerShell tab does not alter persisted User/Machine environments.

### 32.3. `ProcessStartInfo` for Building Explicit Environments

On compatible .NET and PowerShell versions, `System.Diagnostics.ProcessStartInfo` with `UseShellExecute = $false` and its environment dictionary can control child environments; note that argument passing/quoting and required OS variables differ between Windows and POSIX. Production wrappers must test **argument boundaries, working directories, stdin/out/err, timeouts, and exit codes**.

Do not treat "clear all environment variables and launch any program" as a universal recipe: Windows programs often require specific system variables (such as runtime/system directory paths); wiping them blindly causes hard-to-debug failures.

### 32.4. `Start-Process -Environment` Has Version Limits

Newer PowerShell versions added `-Environment` to `Start-Process`, whereas Windows PowerShell 5.1 lacks the same parameter set. For reusable scripts, pick compatible APIs or pin the PowerShell edition/version; never copy PowerShell 7.x parameters onto 5.1.

### 32.5. `PSModulePath` Must Have Clear Ownership

If a module directory is per-user writable while a task runs elevated, module loading can cross a trust boundary. Select modules from trusted locations, verify publishers/versions per policy, and keep untrusted workspaces/third-party folders out of module discovery paths.

## 33. Non-Destructive Observation of Loaders and Runtimes

Diagnostics should start with **non-sensitive indicators**, without testing unknown libraries or altering production paths.

### 33.1. Layer A — Which Process Is Running?

- OS, architecture, container/VM namespace.
- Which shell or launcher created the process?
- Real UID/GID/Windows access token and privilege level?
- Exact absolute executable path and version?
- Working directory and filesystem permissions on code/package paths?

### 33.2. Layer B — Are Sensitive Variable Groups Present?

In Bash, check only an approved list of names:

```bash
for name in LD_PRELOAD LD_LIBRARY_PATH PYTHONPATH PYTHONHOME BASH_ENV NODE_OPTIONS JAVA_TOOL_OPTIONS; do
  case "$name" in
    LD_PRELOAD|LD_LIBRARY_PATH|PYTHONPATH|PYTHONHOME|BASH_ENV|NODE_OPTIONS|JAVA_TOOL_OPTIONS)
      if declare -p "$name" >/dev/null 2>&1; then
        printf '%s: set in current shell\n' "$name"
      else
        printf '%s: not set in current shell\n' "$name"
      fi
      ;;
  esac
done
```

This checks **shell variables**, including unexported ones, so do not equate it with the child environment. It suppresses values yet still does not prove which variables the runtime consumes. In real jobs, use a trusted diagnostic child to check presence after the launcher filters the environment, never running unreviewed code.

### 33.3. Layer C — Where Do Loaders/Modules Pull Code From?

- Linux: ELF metadata and loader behavior per system toolchain.
- macOS: dylib lookup, signing/SIP/hardened runtime.
- Windows: DLL search APIs, package locations, code signing/ACLs.
- Python: interpreter version, venv, import spec/path per package.
- Node: runtime version, module resolution, startup flags.
- Java: JDK version, classpath/modules/agent settings.
- .NET: host/runtime config, deps, startup hooks.
- PowerShell: module paths, command resolution, profiles.

Never run `ldd` on untrusted binaries with elevated privileges; never import suspicious modules just to ask where they load from, because **importing can execute code**. Prefer read-only metadata analysis in controlled environments.

### 33.4. Layer D — Does Any Intermediate Layer Modify Environment Further?

Wrappers, `sudo`, `systemd`, SSH, Conda/venv activation, container entrypoints, or app code can all modify variables. Measure inside the **final process**, not merely the initial terminal.

### 33.5. Layer E — Outcomes and Evidence

Cross-check exit status, redacted error logs, library/module identities, checksums/signatures where appropriate, output schemas, and business postconditions. Never rely solely on messages like "installed", "command found", or a path existing.

## 34. Incident Playbook: Application Loads Unexpected Code

**Hypothetical scenario:** a worker pins its interpreter, yet after migrating to a new CI runner loads a different package or exhibits unexpected startup behavior.

### 34.1. Step 1 — Contain Impact

If untrusted code may have executed with secrets/privileges, follow organizational incident-response policy: stop/quarantine the runner when authorized, restrict credentials, and avoid re-running repeatedly "to see if it still fails". Never destroy evidence or broadcast logs containing secrets.

### 34.2. Step 2 — Verify Executable and Binary Provenance

Prove the absolute executable path, version, image digest/package source, and user privileges. If the executable came from an untrusted `PATH`, determine affected scope before altering the system.

### 34.3. Step 3 — Inspect Variables at the Right Scope with Minimal Exposure

Check only necessary names; when actual values must be inspected, use approved investigation channels and permissions. Never publish all environment variables, as they may hold tokens or internal paths.

### 34.4. Step 4 — Pinpoint the Layer by Symptom

| Observation | Layer to investigate |
| --- | --- |
| Command name runs unexpected executable | `PATH`/alias/shim/`PATHEXT` |
| Right interpreter yet Python imports wrong module | `PYTHONPATH`, site-packages, `cwd`, venv |
| Node startup behavior differs | `NODE_OPTIONS`, package scripts/runtime version |
| JVM loads unexpected class/agent | Classpath/JVM options/artifact provenance |
| Wrong native Linux library | ELF dependencies/loader paths/build artifact |
| macOS app fails only as a service | `dyld` policy/SIP/signing/service env |
| Windows DLL not found | DLL search/API/architecture/ACL |
| Non-interactive Bash runs code before script | `BASH_ENV`/startup mode/wrapper |
| PowerShell command resolves to wrong module | `PSModulePath`, alias/function/module import |
| Git invokes unexpected helper | `GIT_SSH_COMMAND`/config/hooks |
| Works locally, fails after `sudo` | env filtering, `secure_path`, identity |
| Works in host shell, differs in container | Entrypoint, mounts, image/env definitions |

### 34.5. Step 5 — Fix at the Configuration Owner

Fix the environment allowlist in the launcher, module paths in runtime config, library packages in build artifacts, or credentials in the secret manager per governance. Do not merely unset `LD_PRELOAD` inside the app if it came from an uncontrolled runner setup script — fix the **root source** and prevent recurrence.

### 34.6. Step 6 — Validate in a Clean Environment

Provision a clean runner/container/venv pinned to the dependency contract; verify no reliance on user profiles/aliases and no untrusted paths. Test outputs, status, code provenance, and behavior under minimal identity.

### 34.7. Step 7 — Consider Credential Rotation and Auditing

If untrusted code might have read credentials, rotate/revoke them per incident response even after "fixing `PATH`". Removing a loader variable does not revoke data a process already read earlier.

## 35. Designing an Environment Security Contract

A reviewable contract should specify:

| Item | Example decision | How to verify |
| --- | --- | --- |
| Runtime executable | Absolute interpreter path in managed directory | Path/version/integrity |
| Code/package paths | Only directories belonging to deployment artifact | Owner/ACL, checksum, version |
| Environment allowlist | `PATH`, `HOME`, `APP_MODE` with valid values | Test launcher config |
| Disallowed startup vars | Reject `LD_PRELOAD`/`BASH_ENV`/`NODE_OPTIONS` from untrusted clients | Presence tests, policy review |
| Library loading | Build metadata and system libraries pinned | ELF/app metadata, package inventory |
| Identity | Dedicated low-privilege service account | UID/token + filesystem access |
| Secrets | Secret manager, minimal scopes | Access audit, no raw env logging |
| CI trust | Untrusted PR separate from trusted deploy | Runner separation/permissions |
| Debugging | Log only names/Boolean/sentinels | Sanitized logs |
| Failure handling | Fail closed on invalid paths/options | Negative tests, explicit status |

### 35.1. Checking Code Paths Without Executing Suspicious Code

Never run "import every module to inspect paths" on an unreviewed repository. Inspect deployment manifests, package lockfiles, metadata, and file permissions using trusted tools before allowing the runtime to start.

### 35.2. Do Not Put All Configuration into Environment Variables

Managed config files, explicit CLI arguments, OS credential stores, and service manager settings are sometimes better fits than environment variables. Still, they require permissions, integrity, validation, and safe logging. Moving a secret from environment into a world-writable plaintext file is not a security improvement.

### 35.3. Distinguish Denylists from Allowlists

A denylist blocking `LD_PRELOAD` and `PYTHONPATH` can miss newer runtime variables like `DOTNET_STARTUP_HOOKS` or tool-specific helpers. For sensitive jobs, **allowlisting needed names** is easier to review, provided OS/runtime-required variables are supplied so apps do not fail or fall back unsafely.

### 35.4. Variables May Be Legitimately Needed — Control Values Instead of Banning

A legitimate application may need `NODE_OPTIONS` for memory limits or `JAVA_TOOL_OPTIONS` for telemetry. Do not ban them permanently if needed; allow only trusted deployment configs to set reviewed names/values while rejecting raw untrusted inputs.

### 35.5. Test Empty, Minimal, and Production-Like Environments

A job may pass in a minimal environment yet fail without locale or temp directories; or work in dev yet suffer env contamination in production. Test explicit allowlists, essential defaults, negative cases, and code provenance on the target runtime.

## 36. Scenario Exercises with Answers

**Safety note:** The exercises below are for **analysis and answering**, not for running untrusted code, building hooking libraries, setting preload variables, replacing system library files, editing `sudoers`/`sshd_config`, or running jobs as Administrator/root. When practicing, run read-only checks only in trusted test environments.

### Exercise A — Does `export` Modify Another Process's Environment?

Someone runs `export PYTHONPATH=/tmp/example` in Terminal A and expects an already-running Service B to see the variable.

**Answer:** No. `export` affects child processes spawned from that shell via inheritance; it does not propagate to already-running service processes. Check Service B's launcher and real process environment.

### Exercise B — Do `PATH` and `PYTHONPATH` Have the Same Role?

**Answer:** No. `PATH` primarily locates executables; `PYTHONPATH` is an input Python uses when searching for modules. The interpreter can be right while imported modules are wrong.

### Exercise C — Does an Absolute Python Path Eliminate Import Risks?

```sh
# Illustration:
# /opt/app/.venv/bin/python -m app.worker
```

**Answer:** Not completely. The interpreter path only selects the executable. `sys.path`, installed packages, hooks, and ownership of code directories still decide which code is imported.

### Exercise D — Early `PATH` Directory Writable by an Untrusted Account

A deploy CI job runs bare `git`; `PATH` prioritizes a pull request's workspace.

**Answer:** Risk of launching an unintended executable. Use explicit command paths, control ownership/permissions on `PATH` directories, and isolate untrusted PRs from deploy credentials.

### Exercise E — `PATH` Containing an Empty Entry

```text
PATH=:/usr/bin:/bin
```

**Answer:** Under some POSIX shells/search conventions, an empty entry implies the current directory. That is dangerous when `cwd` is controlled by untrusted input. Use an explicit `PATH` without empty entries for sensitive jobs.

### Exercise F — Does `LD_LIBRARY_PATH` Make the Shell Find `python`?

**Answer:** Not directly. Shell/executable lookup primarily uses `PATH`; `LD_LIBRARY_PATH` affects shared library resolution in supporting Linux loaders.

### Exercise G — Is `LD_PRELOAD` Merely "Enabling Debug"?

**Answer:** No. On supporting loaders, it can instruct loading shared code early, altering process behavior. Treat it as a code-loading input.

### Exercise H — Is `LD_AUDIT` Harmless Because It Says "Audit"?

**Answer:** No. Supporting loaders treat audit libraries as loaded executable code, unlike writing a plain log line.

### Exercise I — What Issues Can Enabling `LD_DEBUG` in CI Cause?

**Answer:** Huge logs, leaked internal paths/metadata, and polluted output; not equivalent to preload injection, yet still requires scope and retention control.

### Exercise J — Do Linux Setuid Binaries Definitely Honor All `LD_*` Variables?

**Answer:** No. Under secure-execution mode, the loader may ignore/strip sensitive variables. Exact behavior depends on OS/loader/security context.

### Exercise K — Does Secure-Execution Mode Protect All Python Imports?

**Answer:** No. It is a loader policy layer, not a replacement for app import paths, package trust, executable selection, or filesystem permissions.

### Exercise L — Do `RUNPATH` and `RPATH` Have the Same Order and Scope?

**Answer:** Not necessarily. ELF loader rules differ for direct vs. transitive dependencies and when tags coexist; inspect the real binary and loader.

### Exercise M — Is Running `ldd` Read-Only on Untrusted Binaries Always Safe?

**Answer:** Cannot be guaranteed. Certain implementations/scenarios carry execution risk. Use non-executing metadata tools and appropriate sandboxing/privileges when inspecting suspicious binaries.

### Exercise N — Do macOS `DYLD_*` Variables Always Take Effect?

**Answer:** No. SIP, code signing, hardened runtime, and launch context can filter/ignore certain variables. Never disable SIP to "fix" a project outside formal security processes.

### Exercise O — Is `LD_PRELOAD` a Standard Loader Variable on Windows?

**Answer:** No. Windows uses different DLL loading search rules/APIs; `PATH` can participate in some lookups, yet there is no universal glibc `LD_PRELOAD` model across Windows apps.

### Exercise P — If a DLL Has the Right Name and Exists, Is It Trusted?

**Answer:** Not yet. Verify DLL search paths per API, code-signing/integrity, permissions, and package provenance. "Right filename" does not prove right code origin.

### Exercise Q — Do `PYTHONHOME` and `PYTHONPATH` Mean the Same Thing?

**Answer:** No. `PYTHONHOME` overrides Python installation prefixes; `PYTHONPATH` appends import search paths under runtime rules. A wrong `PYTHONHOME` can keep Python from finding its standard library.

### Exercise R — Does `PYTHONSTARTUP` Always Run Before `python app.py`?

**Answer:** No. It primarily applies to interactive Python startup where supported, not as a universal hook for every Python invocation.

### Exercise S — Does `python -E` Remove All Variables from `os.environ`?

**Answer:** No. It aims to ignore `PYTHON*` variables used during interpreter initialization, without wiping the process environment or blocking app reads.

### Exercise T — Is `python -I` a Sandbox Against Malicious Code?

**Answer:** No. Isolated mode reduces import influence from environment/user paths, yet the process still holds OS account read/write/network privileges and runs imported app code.

### Exercise U — Is `-S` Suitable for "Blocking Foreign Code Imports" in Every Python App?

**Answer:** No. It skips automatic site initialization and can break site-packages imports without blocking all import sources. Apply only when app compatibility and threat model permit.

### Exercise V — Can `sitecustomize`/`.pth` Affect Python Startup?

**Answer:** In Python configs processing site-packages, these mechanisms can load/execute under Python rules. Controlling `PYTHONPATH` alone does not replace verifying dependencies inside site-packages.

### Exercise W — Does `NODE_OPTIONS` Permit Every Node CLI Flag?

**Answer:** No. Node restricts which options are accepted via environment and varies by version. Invalid values can abort startup; valid ones can alter startup behavior.

### Exercise X — How Do `NODE_PATH` and `PATH` Differ?

**Answer:** `NODE_PATH` relates to legacy module lookup mechanisms; `PATH` relates to executable lookup. Both affect code selection, at different layers.

### Exercise Y — If `npm install` Runs with a Clean Environment, Is the Package Safe?

**Answer:** No. Package scripts/build hooks and dependency artifacts can execute code; source review/integrity, least privilege, and CI isolation are required.

### Exercise Z — Are `JAVA_TOOL_OPTIONS` and `JDK_JAVA_OPTIONS` Synonymous?

**Answer:** No. They are processed by different JVM/launcher layers with distinct restrictions and version support. Check the real runtime.

### Exercise AA — Can `CLASSPATH` Change Which Code Loads?

**Answer:** It can steer where Java finds classes/JARs per launcher/classloader rules. A directory writable by untrusted users poses risk even when the Java binary is trusted.

### Exercise AB — Is `DOTNET_STARTUP_HOOKS` an Ordinary Config Variable?

**Answer:** It can instruct supporting .NET runtimes to load startup hook assemblies. Protect both the variable's source and assembly integrity rather than treating it like a log flag.

### Exercise AC — Task PowerShell `PSModulePath` Contains an Unreviewed Project Directory

**Answer:** Risk of module discovery/import loading untrusted code. Control module paths, write permissions, and publisher/version; enabling `-NoProfile` alone is not enough.

### Exercise AD — Does PowerShell Execution Policy Replace a Sandbox?

**Answer:** No. It aims to reduce accidental execution in specific contexts, not stop attackers who already have code-execution ability. Permissions, application control, and module integrity are needed.

### Exercise AE — Does `BASH_ENV` Matter to Non-Interactive Bash?

**Answer:** Yes; in supported invocation modes it can cause Bash to read a startup file. A CI script can be affected **before** its main lines execute.

### Exercise AF — Does `bash --noprofile --norc` Definitely Ignore `BASH_ENV`?

**Answer:** Do not draw that conclusion. Those flags govern profiles/interactive rc files per their design; check non-interactive Bash startup rules and control `BASH_ENV` in the launcher.

### Exercise AG — Can `CDPATH` and `IFS` Alter Behavior Without Loading Libraries?

**Answer:** Yes. `CDPATH` can alter directory resolution and `IFS` can alter word splitting; they can cause wrong paths/arguments or unintended script steps.

### Exercise AH — Right Git Binary Yet Unexpected SSH Helper

**Answer:** Check Git config, `GIT_SSH_COMMAND`/`GIT_SSH`, helpers, and hooks per workflow. `PATH` and binary integrity are only one of several code-selection layers.

### Exercise AI — Is `sudo -E` a Safe Fix to Keep All Python Variables?

**Answer:** Not by default. It can carry sensitive variables across a privilege boundary when policy permits; configure required variables via allowlist per the target identity's policy.

### Exercise AJ — Since `ssh` Is Encrypted, Is `AcceptEnv *` Always Safe?

**Answer:** No. Transport encryption does not validate runtime variables; the server must still restrict names that can alter loader/module searches or app behavior.

### Exercise AK — Does `systemctl start service` from SSH Pass All Shell Variables to the Service?

**Answer:** No. The service manager creates the environment from unit/manager settings; SSH session env is not the service process's default environment.

### Exercise AL — If a Container Pins an Image Digest, Can an Untrusted Bind Mount Still Impact It?

**Answer:** Yes. Mounts can shadow/replace code, package, and config directories seen by the container runtime. Image pinning must pair with volume governance, write controls, and artifact integrity.

### Exercise AM — Should You Log Raw `env` After a Process Fails?

**Answer:** Not by default. Logs can expose tokens/secret paths and debug flags produce sensitive output. Use presence/sentinel checks and secure channels when real values must be investigated.

### Exercise AN — Does One Single Control Prevent All Environment Injection?

**Answer:** There is no universal switch. Combine **per-process environment allowlists**, binary/module provenance, least OS privilege, package integrity, launcher/CI trust boundaries, validation, and runtime-specific controls.

## 37. Self-Check Questions

1. **Does a process's environment sync automatically from another terminal?** No; it is normally supplied at process creation.
2. **What does `export` in Bash affect?** The environment of child processes created afterward, per shell/OS rules.
3. **Should environment be treated as trusted just because it is not in `argv`?** No.
4. **At which layer is `PATH` primarily used?** Executable lookup by shells/launchers and certain process APIs.
5. **Is `PYTHONPATH` equivalent to `PATH`?** No; one pertains to Python import search.
6. **Does `LD_LIBRARY_PATH` select bare-named executables?** Not directly; it can influence library lookup in supporting loaders.
7. **What can `LD_PRELOAD` do on Linux when accepted by the loader?** Request loading shared code early.
8. **Is `LD_AUDIT` merely text logging?** No; audit libraries are also loaded executable code.
9. **What should be watched with `LD_DEBUG`?** Verbose diagnostics can expose paths or pollute logs.
10. **Are all `LD_*` variables supported identically across all Unix systems?** No.
11. **Are `DT_RPATH` and `DT_RUNPATH` completely identical?** No; they differ in rules and scope.
12. **What do `AT_SECURE` and secure-execution mode signify?** The loader may ignore/strip sensitive variables in certain execution contexts.
13. **Does running with UID root prove secure-exec mode is active?** No.
14. **Should setuid be used hoping the loader strips environment variables?** No.
15. **Is running `ldd` on an untrusted binary guaranteed safe read-only?** Not guaranteed.
16. **Do macOS `DYLD_*` variables always apply?** No; SIP, hardened runtime, signing, and launch context apply.
17. **Does Windows have a standard `LD_LIBRARY_PATH` like glibc?** No.
18. **Does Windows DLL search rely solely on `PATH`?** No.
19. **Does a DLL having the right name prove the right origin?** No; integrity, ACLs, and provenance are needed.
20. **How do `PYTHONHOME` and `PYTHONPATH` differ?** Installation prefixes vs. appending import search paths.
21. **Does `PYTHONSTARTUP` automatically run before every Python script?** No.
22. **Does Python `-E` wipe all variables from `os.environ`?** No.
23. **Does Python `-I` turn Python into a sandbox?** No.
24. **Do Python `-s`, `-S`, and `-P` do the same thing?** No.
25. **Can `sitecustomize` and `.pth` affect Python startup?** Yes, depending on site initialization.
26. **Can `NODE_OPTIONS` alter Node startup?** Yes, per allowlist/options/version.
27. **Does Node accept every CLI flag inside `NODE_OPTIONS`?** No.
28. **Does `NODE_PATH` help the shell locate the `node` binary?** Not directly.
29. **Can `npm install` run lifecycle scripts?** Yes, depending on packages and manager.
30. **What is `JAVA_TOOL_OPTIONS`?** A source of VM options on supporting JDKs/JVMs.
31. **Is `JDK_JAVA_OPTIONS` identical to `JAVA_TOOL_OPTIONS`?** No.
32. **Can `CLASSPATH` change which classes/JARs are found?** Yes.
33. **What risk category does `DOTNET_STARTUP_HOOKS` belong to?** Startup code loading where supported by the .NET runtime.
34. **How does `PSModulePath` differ from `PATH`?** Module discovery vs. executable lookup.
35. **Does PowerShell `-NoProfile` eliminate all module-loading risks?** No.
36. **Is PowerShell Execution Policy a comprehensive security boundary?** No.
37. **Can `BASH_ENV` apply to non-interactive Bash?** Yes, under startup rules.
38. **Does POSIX `sh` `ENV` always apply to non-interactive mode?** Never assume so.
39. **Can `CDPATH` change `cd` resolution?** Yes.
40. **Can `IFS` alter word splitting?** Yes, depending on shell context.
41. **Can `GIT_SSH_COMMAND` change which helper runs?** Yes, per Git behavior.
42. **Can `GIT_CONFIG_*` change Git config sources?** Yes.
43. **Can `HOME` affect code/config sources indirectly?** Yes, depending on the tool.
44. **Does `TMPDIR` relate to temporary-file safety?** Yes; directory and creation policies matter.
45. **Is `sudo -E` a recommended default to keep loader vars?** No.
46. **Does SSH `SendEnv` override server `AcceptEnv`?** No.
47. **Does a systemd service inherit the environment of the SSH shell calling `systemctl`?** No.
48. **Does CI image pinning eliminate all untrusted mount/dependency risks?** No.
49. **Is `env -i` equivalent to an OS sandbox?** No.
50. **Why avoid dumping the entire environment when debugging?** It can leak secrets, paths, and sensitive configurations.
51. **Can you see a loader variable "set" and conclude the loader uses it?** No; implementation, mode, and policy also govern it.
52. **Once a process loaded the wrong code, does unsetting a variable revoke secrets already read?** No.
53. **When is an allowlist better than a denylist?** Whenever you know exactly which variables the job needs and control the launcher.
54. **Why check write permissions on code directories?** A directory writable by an untrusted user lets them replace loaded code.
55. **When is an environment considered verified?** When the executable, loader, runtime/module sources, identity, and business postconditions are confirmed in the real process.

## 38. Checklist for Controlling Loader- and Runtime-Affecting Variables

### 38.1. Identify Context and Variable Origins

- [ ] Identified OS, shell, interpreter, loader, and runtime versions?
- [ ] Identified which processes are spawned by CI, cron, SSH, systemd, or Task Scheduler?
- [ ] Distinguished parent shell environment from child/application process environment?
- [ ] Identified the real UID/GID or Windows access token of the job?
- [ ] Identified whether variables originate from image, account, CI settings, SSH client, profile, or project?
- [ ] Separated reviewed source from unreviewed pull-request code?
- [ ] Checked for privilege boundaries between launcher and runtime?
- [ ] Defined which secrets the process may read, data it may write, and networks it may access?
- [ ] Identified executable path, working directory, and dependency provenance of the job?
- [ ] Defined explicit OS/runtime support scope instead of assuming "works everywhere"?
- [ ] Specified which variables are required, unset, or permitted to be empty?
- [ ] Verified the job environment does not implicitly depend on a developer terminal?

### 38.2. Executable and Native Library Loading

- [ ] Checked `PATH` in the real process, not a separate terminal?
- [ ] Prevented untrusted/broadly writable directories from sitting early in `PATH`?
- [ ] Eliminated empty/current-directory `PATH` entries in sensitive jobs?
- [ ] Selected explicit executable paths/provenance for critical steps?
- [ ] Verified binary ownership, integrity/signatures, or package provenance?
- [ ] Distinguished `PATH` lookup from LD/dyld/DLL library lookups?
- [ ] Inspected Linux ELF shared dependency metadata where warranted?
- [ ] Controlled `LD_LIBRARY_PATH` from trusted sources if used by the runtime?
- [ ] Controlled `LD_PRELOAD`, `LD_AUDIT`, and similar loader hooks?
- [ ] Accounted for `RPATH`/`RUNPATH`/library cache effects?
- [ ] Avoided running unverified `ldd` on untrusted binaries with elevated privileges?
- [ ] Avoided relying on secure-execution mode as a complete sandbox?
- [ ] On macOS, accounted for SIP/signing/hardened runtime per specific process?
- [ ] Avoided disabling SIP or security policies just to use a loader variable?
- [ ] On Windows, accounted for DLL search APIs, safe search, and architecture?
- [ ] Verified DLL publisher/integrity, ownership, and dependency versions?
- [ ] Verified shared code directories are not writable by untrusted accounts?

### 38.3. Python, Node, Java, .NET, and Other Runtimes

- [ ] Verified real Python executable, venv, and import/module sources?
- [ ] Distinguished `PYTHONPATH` from `PYTHONHOME`?
- [ ] Checked user site-packages, `sitecustomize`/`.pth` where risks exist?
- [ ] Avoided treating Python `-E`/`-I`/`-S` as an OS sandbox?
- [ ] Tested Python flags on the exact version and application dependencies?
- [ ] Controlled `NODE_OPTIONS` per runtime/version/flag allowlist?
- [ ] Checked `NODE_PATH` and package lifecycle scripts where relevant?
- [ ] Controlled `JAVA_TOOL_OPTIONS`/`JDK_JAVA_OPTIONS` in the JVM?
- [ ] Verified `CLASSPATH`/module path and JAR provenance?
- [ ] Checked .NET startup hooks and `DOTNET_*` app/runtime configurations?
- [ ] Recognized `PSModulePath` affects module discovery?
- [ ] Verified PowerShell module publisher/version/path where appropriate?
- [ ] Avoided treating PowerShell Execution Policy as a boundary against malicious code?
- [ ] Checked Ruby/Perl/toolchain-specific variables if used by the project?
- [ ] Controlled plugin managers/dependency packages per supply-chain policy?

### 38.4. Shells, Git, and Indirect Configurations

- [ ] Checked `BASH_ENV` for non-interactive Bash used by launchers?
- [ ] Distinguished target shell `ENV` from `BASH_ENV`?
- [ ] Avoided dot-sourcing/`eval`ing untrusted config files?
- [ ] Used quotes and explicit arguments to reduce word splitting?
- [ ] Checked `CDPATH`/`IFS` when scripts rely on `cwd` or parsing?
- [ ] Avoided passing arbitrary `PAGER`/`EDITOR` to privileged helpers?
- [ ] For Git, verified `GIT_SSH_COMMAND`/`GIT_ASKPASS` and config sources?
- [ ] Checked Git hooks, templates, and repository provenance where relevant?
- [ ] Distinguished `.env` files from executable shell scripts?
- [ ] Checked `HOME`/`XDG_CONFIG_HOME`/`APPDATA` and config precedence?
- [ ] Verified `TMPDIR`/`TEMP`/`TMP` point to managed directories?
- [ ] Checked proxy and CA override variables in network-using jobs?
- [ ] Avoided verbose/debug flags that print credentials into logs?

### 38.5. Deployment Boundaries

- [ ] Used `sudo`/`su` per policy rather than relying carelessly on `sudo -E`?
- [ ] Checked `secure_path`/`env_reset` policies when jobs cross `sudo`?
- [ ] Configured SSH server `AcceptEnv` to whitelist needed names instead of `*`?
- [ ] Avoided passing secrets via `SetEnv` command lines for convenience?
- [ ] Verified the environment inside the remote app, not just the SSH shell?
- [ ] Configured systemd service `User`/`WorkingDirectory`/environment explicitly?
- [ ] Checked service writable paths and sandbox options?
- [ ] Prevented untrusted PR code from running with deploy credentials?
- [ ] Pinned CI toolchains/images and checked artifact integrity per policy?
- [ ] Controlled Container/Kubernetes mounts, env, and entrypoints?
- [ ] Avoided hardcoding secrets in Dockerfiles, tasks/units, or logs?
- [ ] Bounded network/capabilities/filesystem access per job?
- [ ] Verified behavior when jobs run non-interactively in schedulers?
- [ ] Established rollback/restart procedures when changing launcher configs?

### 38.6. Observation, Testing, and Response

- [ ] Diagnostics inspect only approved variable names?
- [ ] Distinguished variable presence from whether the runtime actually uses it?
- [ ] Avoided dumping raw environment to CI output, tickets, or public screenshots?
- [ ] Used proper secure channels and permissions when real sensitive values must be read?
- [ ] Verified binary/module identities without executing suspicious code?
- [ ] Compared launcher environment against real application environment?
- [ ] Verified stdout/stderr/exit status and final business outputs?
- [ ] Tested missing, empty, invalid variables and untrusted directories?
- [ ] Tested environment allowlists on target OS/runtime/interpreter versions?
- [ ] Defined permitted startup options for Java/Node/Python/.NET?
- [ ] Implemented clear errors when code paths or configs fail policy?
- [ ] Avoided setting arbitrary loader values "to test" in production?
- [ ] Prepared an incident response plan if untrusted code may have executed?
- [ ] Planned credential revocation/rotation if secret exposure is possible?
- [ ] Documented environment-config owners and periodic review schedules?

**Key takeaway:** The environment is both **configuration data** and potentially an **input deciding which code is loaded and run**. `PATH` selects executables, `LD_*`/`DYLD_*` or Windows DLL search affects native libraries, `PYTHONPATH`/`PSModulePath`/`CLASSPATH` affects module/class lookups, and `BASH_ENV`/`NODE_OPTIONS`/`JAVA_TOOL_OPTIONS`/`DOTNET_STARTUP_HOOKS` can affect startup depending on runtime and version. There is no universal variable filter or single security flag. For trustworthy automation, govern **environment provenance, name/value allowlists, write permissions on code directories, identities and sandboxes, package provenance, accurate process observation, and secret hygiene in logs**—verifying both loaded code provenance and business postconditions.
