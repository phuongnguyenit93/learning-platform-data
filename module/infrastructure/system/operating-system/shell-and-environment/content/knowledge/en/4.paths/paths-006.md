# Drives, Rooted Paths, and UNC on Windows

On Windows, a path does not necessarily start with `/` as on many Unix systems. It can contain a **drive letter** (`C:`, `D:`), start from a **drive root** (`C:\`), refer to the **current directory**, or point to a **network shared folder** using UNC syntax (`\\server\share`). Missing or adding a single backslash can cause a program to operate on a completely different location.

In the **Paths** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson helps you identify and use Windows path forms when running commands in **Command Prompt** (`cmd.exe`) and **PowerShell**, writing scripts, handling `PATH`, and automating on personal machines, servers, or CI/CD. The focus is on distinguishing absolute paths, relative paths, drive-relative paths, and UNC paths, and knowing clearly where a command will read or write files before running it.

## 1. The Big Picture: One System, Many Path Forms

| Form | Example | Meaning |
| --- | --- | --- |
| Drive-absolute (drive letter and root directory) | `C:\Projects\App\readme.md` | Full path starting from the root of drive `C:` |
| Drive root | `D:\` | Root directory of drive `D:` |
| Relative to current directory | `.\logs\app.log` or `logs\app.log` | Resolved from the current working directory |
| Relative to parent directory | `..\data\input.csv` | From the parent directory of the current directory |
| Drive-relative | `C:logs\app.log` | Resolved from **drive C:'s own current directory** in Windows context; does not default to `C:\logs` |
| Root-relative (rooted without drive letter) | `\logs\app.log` | From the root of **the current drive** in Windows file context |
| UNC (*Universal Naming Convention*) | `\\fileserver\team\reports\q4.xlsx` | From the root of the `team` share on `fileserver` |
| Win32 device / extended-length path | `\\?\C:\very\long\path` | Syntax for certain Windows APIs/tools; requires understanding its specific limits |

These examples assume the **Windows filesystem** context. PowerShell also has non-filesystem *providers* such as the Registry, so the same path syntax may be interpreted by PowerShell according to the current provider. Not every PowerShell path can be treated as a pure file path.

Illustrative diagram:

```text
WINDOWS
│
├── Drive C:
│   └── C:\
│       ├── Windows\
│       ├── Users\
│       └── Projects\
│           └── App\
│               └── readme.md
│
├── Drive D:
│   └── D:\
│       ├── Data\
│       └── Backups\
│
└── Network resources via UNC
    └── \\fileserver\team\
        ├── reports\
        └── shared\
```

Note: `C:` and `D:` are **drive/volume designators in the Windows namespace**; they are not necessarily two separate physical devices. A volume can be assigned a drive letter, mounted into a directory, or have no drive letter at all.

## 2. Drive Letters and Absolute Paths

A full path on a drive typically looks like:

```text
C:\Users\Lan\Documents\report.docx
│ │    │   │         └── filename
│ │    │   └──────────── directory
│ │    └──────────────── user directory (example)
│ └───────────────────── first \: starts from the drive root
└─────────────────────── C: is the drive designator
```

`C:\` is the **root of drive C**, whereas `C:\Users` is a subdirectory under that root. `D:\Backups\2026` is an absolute path on drive D and does not depend on the shell session's current directory when used.

In PowerShell, you can check the current location:

```powershell
Get-Location
# Or the familiar alias:
pwd
```

To inspect drives managed by PowerShell's **FileSystem provider**:

```powershell
Get-PSDrive -PSProvider FileSystem
```

In Command Prompt:

```bat
cd
echo %CD%
```

These two location-checking approaches differ in syntax but answer the same question: **which directory am I in?** Results can differ across windows, tabs, or processes because each session maintains its own state.

### 2.1. Drive Root Is Not the Same as Drive Designator

Compare:

```text
C:                 drive designator (may refer to the current location on drive C:)
C:\                root of drive C
C:\Temp            Temp directory at the root of drive C
C:Temp             drive-relative path on drive C
\Temp              Temp directory from the root of the current drive
.\Temp             Temp directory under the current directory
```

**Easy rule to remember:** If your goal is "always at the root of drive C", write out `C:\...` in full. Never use `C:...` and assume it is equivalent.

## 3. Relative Paths: `.`, `..`, and Working Directory

A single dot `.` denotes the **current directory**. A double dot `..` denotes the **parent directory**.

Suppose the current location is:

```text
C:\Projects\Demo
```

Then:

| Entered path | Interpreted location in example |
| --- | --- |
| `.\README.md` | `C:\Projects\Demo\README.md` |
| `logs\app.log` | `C:\Projects\Demo\logs\app.log` |
| `..\shared\config.json` | `C:\Projects\shared\config.json` |
| `..\..\notes.txt` | `C:\notes.txt` |
| `C:\Projects\Demo\README.md` | Independent of current location |

The table entries show **path interpretation**, which does not mean the files or directories necessarily exist yet.

In PowerShell:

```powershell
# Check current location
Get-Location

# Change to a specific directory (if it exists)
Set-Location -LiteralPath 'C:\Projects\Demo'

# Move up to parent directory
Set-Location ..

# Return to root of current drive
Set-Location \
```

In `cmd.exe`:

```bat
cd C:\Projects\Demo
cd ..
cd \
```

When automating, use **explicitly controlled paths** (from parameters, config, or script location) instead of relying on where the caller happened to `cd`.

## 4. The `C:folder` Trap: Drive-Relative Paths

This is a very important Windows distinction:

```text
C:\Logs\app.log    differs from    C:Logs\app.log
```

The `\` **immediately after `C:`** changes the meaning:

- `C:\Logs\app.log`: absolute path, starting from the **root of drive C**.
- `C:Logs\app.log`: **drive-relative** path on drive C, meaning from the current location saved for drive C in the Windows context—not from the root by default.

On Windows, `cmd.exe` can maintain a **separate current directory per drive**. Suppose the current location on C is `C:\Work`; then `C:notes.txt` can resolve to `C:\Work\notes.txt`, not `C:\notes.txt`.

Visualize it:

```text
Current location on drive C = C:\Work

C:notes.txt     --> C:\Work\notes.txt
C:\notes.txt    --> C:\notes.txt

Current location changes:
C:\Work\Archive

C:notes.txt     --> C:\Work\Archive\notes.txt
C:\notes.txt    --> C:\notes.txt
```

**Consequence in scripts:** the exact same string `C:notes.txt` can point to two different files depending on process context. For configuration inputs, log files, backups, or operations that may overwrite data, use absolute paths `C:\...` to reduce session dependency.

PowerShell also has drive/provider path syntax, but **PowerShell provider location state** should not be casually equated with Win32 API or `cmd.exe` current directories in all cases. When you need deterministic actual file paths, specify both the drive name and root clearly; avoid `C:relative` forms in multi-tool scripts.

## 5. The `\folder` Form: Rooted Paths Missing a Drive Letter

Compare three strings:

```text
D:\reports\q4.csv
\reports\q4.csv
reports\q4.csv
```

Suppose you are at `D:\Work` in the Windows filesystem context:

- `D:\reports\q4.csv` points directly to drive D's root and the `reports` directory.
- `\reports\q4.csv` points to the `reports` directory at the **root of the current drive D**.
- `reports\q4.csv` points to `D:\Work\reports\q4.csv`.

If you switch to drive C, `\reports\q4.csv` can point to `C:\reports\q4.csv`. In `cmd.exe`, that is a characteristic of a **root-relative path**. In PowerShell, the meaning of `\` is also influenced by the active PSDrive/provider; use full `D:\...` paths when calling external tools or passing paths between shells.

To avoid confusion in multi-drive environments, **rooted paths without a drive letter** are usually not explicit enough for critical automation.

## 6. What Is UNC and the Structure of a Network Path?

**UNC** (*Universal Naming Convention*) is a way of naming network resources in the form:

```text
\\server\share\folder\file.ext
  │      │     │      └── filename
  │      │     └──────── directory inside share
  │      └────────────── shared resource name (share)
  └───────────────────── server / host name
```

Examples:

```text
\\filesrv01\team\docs\guide.pdf
\\nas01\backups\weekly\report.zip
\\192.0.2.10\public\readme.txt
```

These addresses are **illustrative only**; a corresponding server, share, and access permissions are required to use them.

A filesystem UNC path typically has two mandatory root parts:

1. **`server`**: name or address of the machine providing the service.
2. **`share`**: name of the exposed shared folder.

The `\\server\share` part is the **root of the share**. `\\server` alone does not fully specify a path to a file inside a share. Everything after `share` describes directories and files relative to the share root, not the root of a physical disk on the server.

### 6.1. How Does UNC Differ from Drive Paths?

| Characteristic | `C:\Data\file.txt` | `\\filesrv\team\file.txt` |
| --- | --- | --- |
| Addressing | Named drive/volume in Windows | Server and share name |
| Needs drive letter? | Yes (in this form) | No |
| Depends on current directory? | No | No, because UNC is fully qualified |
| Always works offline? | Depends on drive and device | Usually needs connectivity/route to server |
| May need separate permissions? | Yes: NTFS / other permissions | Yes: share permissions, file permissions, and credentials |
| Works in scripts and CI? | Yes, if the runner machine has that drive | Yes, if the runner can reach the server/share |

In practice, Windows file UNC paths are commonly backed by **SMB** shares, though UNC syntax itself is a **naming convention**; it does not by itself prove the server uses a specific protocol or grants access.

### 6.2. Using UNC in PowerShell

PowerShell can work directly with UNC paths through the FileSystem provider if the share exists and the account has permission:

```powershell
# Example network paths; replace with an actual share
$share = '\\filesrv01\team'
$report = '\\filesrv01\team\reports\q4.csv'

# Verify before accessing
Test-Path -LiteralPath $share
Test-Path -LiteralPath $report

# If the share exists and access is permitted:
Get-ChildItem -LiteralPath $share
```

Wrapping paths in **single quotes** tells PowerShell to preserve `\` and spaces literally while not expanding variables. `-LiteralPath` instructs the cmdlet to treat the path string literally rather than interpreting wildcards like `*` or `?`. However, not every tool outside PowerShell has a `-LiteralPath` option; check the documentation of each specific command.

You can save and restore location in PowerShell:

```powershell
Push-Location
try {
    Set-Location -LiteralPath '\\filesrv01\team'
    Get-Location
}
finally {
    Pop-Location
}
```

This example only works when the UNC path is accessible. `Push-Location` and `Pop-Location` here are **PowerShell's location stack**, distinct from Command Prompt's temporary drive-mapping `pushd` mechanism.

### 6.3. Limitations of `cmd.exe` When Working with UNC

In Command Prompt, `cd` **does not support using a UNC path as the current directory** directly the way drive paths do. For example:

```bat
cd \\filesrv01\team
```

This may display a message stating that CMD does not support UNC paths as current directories. That **does not mean no CMD command can open UNC files**. Many utilities accept a full UNC path as an argument:

```bat
dir "\\filesrv01\team"
type "\\filesrv01\team\readme.txt"
```

These commands are examples and may fail if the share does not exist or permissions are insufficient.

If you need to work temporarily inside a shared folder from CMD, with **command extensions** enabled, `pushd` can create a temporary drive letter mapping and switch to it; `popd` restores the location and deletes the temporary mapping created by `pushd`:

```bat
pushd "\\filesrv01\team"
dir
popd
```

**Conditions:** Run this example only when the share exists, you have permission, and you understand the outcome; `pushd` can fail if the share is unreachable or no drive letters remain available. Do not treat successful mapping in a user session as proof that a CI task or Windows service can use the same drive.

## 7. Mapped Network Drives Differ from UNC

A path like `Z:\reports\q4.csv` is sometimes just a **mapped drive letter Z** pointing to `\\filesrv01\team`. In that case:

```text
User session has mapping:
Z:\reports\q4.csv

Corresponding network resource:
\\filesrv01\team\reports\q4.csv
```

This is an example of **the same target** in a specific configuration—not every `Z:` drive corresponds to this share.

Key points to watch:

- Drive mappings can depend on **login account**, user session, or security context. A process running under a different account may not see `Z:`.
- Scheduled tasks, Windows services, CI runners, and elevated/different-privilege sessions may not inherit mapped network drives from an interactive window.
- If your goal is accessing a known share, **full UNC** is usually clearer in automation configs; you still need to manage connectivity, DNS, authentication, and permissions.
- `Get-PSDrive -PSProvider FileSystem` lists filesystem drives in the PowerShell session, though a PSDrive is not necessarily a physical drive, and mapping state can vary by process.

Windows's `net use` command can inspect mappings in a context, though creating/deleting mappings modifies the environment. When diagnosing a live system, **inspect existing mappings first**:

```bat
net use
```

This command is purely observational. Do not create or delete drive mappings used by other applications without determining the impact first.

## 8. UNC Paths and PowerShell: `-Path` vs. `-LiteralPath`

Many PowerShell cmdlets accept two related parameters:

- `-Path`: many cmdlets process **wildcards** (`*`, `?`, `[...]`) according to provider rules.
- `-LiteralPath`: uses the **exact character string** provided, without expanding wildcards.

Example of a filename containing wildcard-meaningful characters:

```powershell
$target = 'C:\Reports\plan[final].txt'

# To check the exact literal name:
Test-Path -LiteralPath $target

# With a valid UNC path:
Test-Path -LiteralPath '\\filesrv01\team\plan[final].txt'
```

Why care? A script receiving paths from config or user input might accidentally treat `[` / `]` as a filter pattern if passed via `-Path`. Whenever handling **one specific path**, prefer `-LiteralPath` on cmdlets that support it.

`\` inside PowerShell single quotes is preserved literally; **PowerShell does not use `\` as a string escape character as many other languages do**. PowerShell's special escape character is the backtick, and inside single quotes, to include a literal single quote, double it.

Example:

```powershell
$folder = 'C:\Work Files\Project A'
Test-Path -LiteralPath $folder
```

In Command Prompt:

```bat
dir "C:\Work Files\Project A"
```

Double quotes preserve spaces in CMD arguments. Never transfer Bash quoting rules automatically to PowerShell or CMD; the three shells have different parsing mechanisms.

## 9. Joining, Splitting, Normalizing, and Validating Paths

### 9.1. Joining Paths with `Join-Path`

When constructing paths in PowerShell, using `Join-Path` is generally more readable and less error-prone than manual string concatenation:

```powershell
$base = 'C:\Projects\Demo'
$child = 'logs\app.log'

Join-Path -Path $base -ChildPath $child
# Expected output: C:\Projects\Demo\logs\app.log
```

With UNC:

```powershell
$share = '\\filesrv01\team'
$child = 'reports\q4.csv'

Join-Path -Path $share -ChildPath $child
# Expected output: \\filesrv01\team\reports\q4.csv
```

Both examples **only build path strings**; they do not prove the directory/file exists or the network share is reachable.

### 9.2. Splitting Paths with `Split-Path`

```powershell
$path = 'C:\Projects\Demo\readme.md'

Split-Path -Path $path -Parent
Split-Path -Path $path -Leaf
```

The outputs are typically the parent directory `C:\Projects\Demo` and filename `readme.md`. Splitting strings does not require the file to exist.

### 9.3. Resolving with `Resolve-Path` and Checking with `Test-Path`

```powershell
# Example typically existing on a Windows machine with a normal PowerShell session
Test-Path -LiteralPath $env:TEMP
Resolve-Path -LiteralPath $env:TEMP
```

`Test-Path` returns a Boolean for the tested path. `Resolve-Path` finds an **already existing** path via the provider and returns path info; when the path does not exist, it normally throws an error. Do not use `Resolve-Path` as a reliable normalizer for paths of files **not yet created**.

To build paths that do not exist yet, use `Join-Path` or an appropriate path API. .NET APIs like `[System.IO.Path]::GetFullPath(...)` follow their own rules about the process's current directory; when PowerShell is in a non-FileSystem provider or uses drive-relative paths like `C:foo`, results may diverge from PowerShell provider rules. Therefore, prefer **paths with explicit drive names and roots** in portable configurations.

### 9.4. `Get-PSDrive` and `Get-Volume` Do Not Ask the Same Question

- `Get-PSDrive -PSProvider FileSystem`: views **PowerShell drives** using the FileSystem provider in the session.
- `Get-Volume`: when the corresponding Windows module/command is present, provides Windows **volume** information, though it is not available on every PowerShell version or environment.
- `Get-Location`: PowerShell's current location (which may belong to a non-FileSystem provider).
- `Get-ChildItem -LiteralPath ...`: lists file/directory contents at a literal path if permissions allow.

Do not assume `Get-PSDrive` lists all physical devices, nor assume every volume must have a drive letter.

## 10. `\`, `/`, and Differences Across Windows, Bash, and WSL

In typical Windows paths, the familiar directory separator is the **backslash** (`\`). Many Windows APIs accept `/` in some contexts, but you cannot assume **every shell and program** treats `/` identically.

| Environment | Path example | Notes |
| --- | --- | --- |
| PowerShell on Windows | `C:\Projects\Demo` | Standard FileSystem provider syntax |
| CMD on Windows | `C:\Projects\Demo` | Use double quotes if containing spaces |
| Bash on Linux | `/home/lan/projects/demo` | `/` is directory separator; `\` is normally shell escape |
| Bash in WSL | `/mnt/c/Projects/Demo` | Example Windows drive mount in WSL; depends on mount config |
| UNC on Windows | `\\filesrv01\team\docs` | Not interpreted as an ordinary Linux path |

A Bash line like:

```bash
cd /mnt/c/Projects/Demo
```

is not identical to:

```powershell
Set-Location -LiteralPath 'C:\Projects\Demo'
```

The two commands **can** reach the same data when WSL mounts drive C at `/mnt/c`, yet the paths are interpreted by two different environments. Passing `C:\...` straight to Bash will usually be affected by Bash's escaping/quoting rules. When invoking tools across Windows and WSL, convert paths through the tool's interface instead of arbitrary string concatenation.

## 11. Extended-Length Paths `\\?\`: When Do You Need to Know?

Windows has several **path syntaxes reserved for special APIs/namespaces**. Two frequently mentioned forms are:

```text
\\?\C:\very\long\path\file.txt
\\?\UNC\filesrv01\team\very\long\path\file.txt
```

Concept: the `\\?\` prefix is supported by certain Win32 APIs to handle paths in a special processing mode, commonly related to long-path support and bypassing certain Win32 path normalization steps. For UNC, the extended form uses **`\\?\UNC\server\share\...`**, not merely prepending `\\?\` directly onto a normal UNC path.

**This is not a drop-in replacement syntax for every command:**

- Not all applications, PowerShell builds, external tools, or APIs accept extended-length paths.
- Handling of `.`, `..`, and slashes can differ from standard Win32 paths; you must supply an exact, full path as required by the target API.
- Long-path support also depends on configuration and whether **the application actually supports it**; adding the prefix does not automatically cure every error.
- Do not confuse `\\?\...` with `\\.\...`, which is used for certain device names in Windows; that is not an ordinary file path syntax.

If a task has no special API requirement or path-length limit issue, stick to standard `C:\...` or `\\server\share\...` so scripts remain readable, maintainable, and compatible.

## 12. Real-World Scenario: Path Works on Personal Machine but Fails in CI

A manually run script:

```powershell
Get-ChildItem -LiteralPath 'Z:\reports'
```

works fine, yet a Windows service/CI runner reports "path not found". The user may have mapped `Z:` to a network share, whereas the service account **does not have the same drive mapping**. The path `Z:\reports` may not exist for the service even while the share itself is healthy.

A sound diagnostic workflow:

1. **Confirm context:** which account is the process running under, is it PowerShell or CMD, and what are the current directory and drive?
2. **Test literal paths:** `Test-Path -LiteralPath 'Z:\reports'` or `Test-Path -LiteralPath '\\filesrv01\team\reports'` (in the exact failing environment).
3. **Check network and share:** DNS, connectivity, authentication account, share permissions, and file permissions.
4. **Inspect runtime environment:** is `Z:` actually mapped in the service/runner session?
5. **Fix source configuration:** use controlled UNC paths and configure proper authentication/permissions for the task's execution account rather than relying on manually mapped drives.

A PowerShell script example with clear error reporting:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [string] $SourceDir
)

if (-not (Test-Path -LiteralPath $SourceDir -PathType Container)) {
    [Console]::Error.WriteLine("ERROR: Cannot access directory: $SourceDir")
    exit 3
}

$items = Get-ChildItem -LiteralPath $SourceDir -File -ErrorAction Stop
Write-Output ("File count: {0}" -f @($items).Count)
exit 0
```

Here `-LiteralPath` ensures exact input-string handling and `-PathType Container` verifies the path points to a directory. However, `Test-Path` can return `False` for both **non-existent paths** and **inaccessible paths in certain scenarios**; the "Cannot access" message intentionally avoids misstating the cause. For detailed diagnosis, inspect access errors/logs and test within the process's actual security context.

## 13. Common Errors and Resolutions

| Symptom | Possible cause to check | Appropriate check |
| --- | --- | --- |
| `C:logs` points to unexpected place | Missing `\` after drive designator | Use `C:\logs` if intending from root |
| `\logs` changes meaning when switching drives | Root-relative path to current drive | Write full `D:\logs` or `C:\logs` |
| CMD reports UNC cannot be current directory | CMD `cd` limitation | Pass UNC as argument, or use `pushd`/`popd` if appropriate |
| PowerShell misreads filenames with `[`, `]` | `-Path` treats them as wildcards | Use `-LiteralPath` |
| `Z:\...` does not exist in a service | Mapped drive belongs to another session/account | Check UNC and permissions of the service account |
| Path with spaces split into multiple arguments | Missing quoting | Use the proper quote style for the shell |
| UNC shows names but cannot read files | Share/NTFS permissions, auth, or network | Check errors and permissions at both layers |
| Too-long path throws error | API/app limit or configuration | Verify long-paths support before using special prefixes |
| File "not found" despite typing it correctly | Different current directory, relative path, or permissions | `Get-Location`, `Test-Path -LiteralPath`, drive name |
| Windows path fails in WSL Bash | Different namespace and separators | Use WSL environment paths and proper conversion |

## 14. Safe Verification Exercises

### Exercise A — Identifying Paths

Suppose the current location is `D:\Work\Demo`. Without running commands, state which strings are fully qualified paths:

```text
D:\Work\Demo\notes.txt
D:notes.txt
\notes.txt
.\notes.txt
..\notes.txt
\\filesrv01\team\notes.txt
```

**Answer:** `D:\Work\Demo\notes.txt` is drive-absolute; `\\filesrv01\team\notes.txt` is full UNC. `D:notes.txt` is drive-relative; `\notes.txt` is root-relative; `.\notes.txt` and `..\notes.txt` are relative. You cannot assume all six point to the same file.

### Exercise B — Joining Paths in PowerShell Without Creating Files

```powershell
$base = Join-Path -Path $env:TEMP -ChildPath 'shell-lesson'
$target = Join-Path -Path $base -ChildPath 'report.txt'

Write-Output $target
Test-Path -LiteralPath $target
```

**Observation:** `Join-Path` produces a valid provider path string. `Test-Path` may return `False` because the example **creates neither** the directory nor the file. This exercise is safe because it writes no data.

### Exercise C — Splitting Filename and Parent Directory

```powershell
$example = 'C:\Work Files\Team A\report.txt'
Split-Path -Path $example -Parent
Split-Path -Path $example -Leaf
```

**Expected answer:** `C:\Work Files\Team A` and `report.txt`. The file does not need to exist to split the path string.

### Exercise D — Identifying UNC Components Before Access

Consider the path:

```text
\\filesrv01\finance\year-end\summary.xlsx
```

Identify: server, share, path inside the share, and filename.

**Answer:** server is `filesrv01`; share is `finance`; subdirectory is `year-end`; file is `summary.xlsx`. A complete UNC address does not prove the data exists or the account has read permission.

### Exercise E — Checking Location and Drives in Your PowerShell Session

```powershell
Get-Location
Get-PSDrive -PSProvider FileSystem
Test-Path -LiteralPath $env:TEMP
```

**Observation:** location may be drive C, D, or elsewhere; `Get-PSDrive` output depends on the session; the Windows temp directory usually exists, though you should not assume the exact same path on every machine.

## 15. Knowledge Self-Check

1. **Is `C:report.txt` the same as `C:\report.txt`?** No. The first is drive-relative on drive C, while the second starts at drive C's root.
2. **Is `\logs` always `C:\logs`?** No. In a Windows FileSystem context, it is relative to the current drive's root.
3. **What is the minimal UNC path structure to a share root?** `\\server\share`.
4. **Is a network share folder part of drive C on the server?** Cannot be inferred from UNC: a share name is a sharing endpoint whose physical location is configured by the server.
5. **Why does `cd \\server\share` fail in CMD while `Get-ChildItem '\\server\share'` can work in PowerShell?** CMD does not directly support UNC as a working directory; PowerShell's FileSystem provider can operate on valid UNC paths.
6. **Why can't CI see a user's `Z:` drive?** Drive mappings can be tied to a different user/security session.
7. **When should `-LiteralPath` be used in PowerShell?** When you want the path name interpreted literally, especially when it contains wildcard characters.
8. **Does `Resolve-Path` always work for files that do not exist yet?** No. It normally requires an existing path per the provider.
9. **Should you use `\\?\` for every path to avoid errors?** No. It serves specific APIs/contexts and carries compatibility constraints.
10. **When passing paths containing spaces in CMD or PowerShell, what matters?** Shell-appropriate quoting so the path is passed as a single argument.

**Takeaway:** `C:\folder` is a path from the drive root, `C:folder` is drive-relative, `\folder` is relative to the current drive root, `.\folder` is relative to the current directory, and `\\server\share\folder` locates a resource via UNC. Identifying path types accurately, using proper quoting and literal parameters, and verifying access permissions before operating make Windows scripts far more predictable across PowerShell, CMD, CI, and network environments.
