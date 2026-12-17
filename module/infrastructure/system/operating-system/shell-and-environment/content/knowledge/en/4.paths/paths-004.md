# Logical Paths and Physical Paths

Suppose you are standing in `/srv/app/current`. The `pwd` command displays that exact path, yet `pwd -P` outputs `/srv/app/releases/v3`. The two results are not necessarily contradictory: `current` may be a **symbolic link (symlink)** pointing to the actual deployment directory. In Bash, the shell can remember the **logical path** the user traversed, while the filesystem resolves link components to find the **physical path**.

In the **Paths** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module, understanding these two perspectives helps you navigate directories accurately, configure `PATH`, handle paths in scripts, diagnose errors during application version switches, and avoid false assumptions when automating with Bash or PowerShell.

> **Terminology scope:** In this lesson, "physical" primarily refers to **the path after resolving symlinks within the filesystem namespace**, as described by utilities such as `pwd -P`. It is **not** necessarily a physical disk location or a unique name for the object: mounts, bind mounts, containers, network drives, and other mapping mechanisms can still create multiple paths to the same data.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain **logical paths** and **physical paths**, and distinguish them from **absolute/relative** paths.
- Describe the role of **symbolic links** during path resolution and when handling `.` and `..`.
- Use `pwd -L`, `pwd -P`, `cd -L`, and `cd -P` in Bash in the right context.
- Recognize the difference between the `PWD` variable managed by the shell and the process's actual working directory.
- Know when to use `realpath` or `readlink`, and when string normalization should not be treated as symlink resolution.
- Distinguish how Bash handles paths from related concepts in PowerShell/Windows.
- Write scripts with explicit path validation, quoting, and error handling when working with symlinks.

## 2. Three Easily Confused Pairs of Concepts

### Absolute vs. Relative: Where Does Lookup Start?

- An **absolute path** specifies a location from a root defined by the OS or namespace. Unix example: `/var/log/app.log`.
- A **relative path** is interpreted from a base directory, usually the process's **current working directory (cwd)**. Examples: `logs/app.log` or `../config.yml`.

On Windows, paths take several forms such as `C:\Work\app`, UNC paths `\\server\share\folder`, drive-relative paths, or current-directory-relative paths. Therefore, do not mechanically apply Unix's leading `/` rule to all Windows paths.

### Logical vs. Physical: Which View Are We Following?

- A **logical path** preserves the directory representation tracked by the shell, which may include symlink names, e.g., `/srv/app/current/logs`.
- A **physical path** in Bash context is the path after resolving appropriate symlinks, e.g., `/srv/app/releases/v3/logs`.

Both **can be absolute paths**. A relative path like `../logs` can also be interpreted logically or physically. Hence, "logical" **does not mean** "relative", and "physical" **does not mean** "absolute".

| Classification axis | Question | Example |
| --- | --- | --- |
| Absolute / relative | Does interpretation start from root or from a base directory? | `/srv/app/current` vs. `./current` |
| Logical / physical | Represented via link name or via resolved target? | `/srv/app/current` vs. `/srv/app/releases/v3` |
| Existing / non-existing | Does the path resolve to a valid object at check time? | Valid symlink vs. broken symlink |

These three axes are related but do not replace one another.

## 3. Symlinks Create Multiple Routes to the Same Directory

A **symbolic link** is a filesystem object that stores a **path to a target object**. The filesystem can resolve the symlink when a program accesses a path. If the target is a directory, users can traverse the link just like a regular directory.

Application deployment example:

~~~text
/srv/app/
├── current -> releases/v3
└── releases/
    ├── v2/
    └── v3/
        ├── config/
        └── logs/
~~~

When in `/srv/app/current/logs`, you can observe:

~~~text
Logical path:   /srv/app/current/logs
Physical path:  /srv/app/releases/v3/logs
~~~

Two name strings can lead to the same directory. The logical name `current` is useful because deployment scripts can switch the link to a new version without altering public-facing paths; the physical name helps identify which release the link currently points to.

~~~mermaid
flowchart LR
    A["/srv/app/current/logs"] --> B["Component current is a symlink"]
    B --> C["Target releases/v3"]
    C --> D["/srv/app/releases/v3/logs"]
    E["pwd -L: keeps logical path"] -.-> A
    F["pwd -P: resolves symlinks"] -.-> D
~~~

A symlink can store a **relative path** or an **absolute path**. For a symlink with a relative target, the system interprets the target path **relative to the directory containing the symlink**, not relative to the calling program's cwd.

In the tree above, `current -> releases/v3` works because `releases/v3` is interpreted relative to `/srv/app`, where the `current` link resides.

### Symlinks, Hard Links, and Mounts Are Not the Same

- A **symlink** is an object containing a path-name reference; it can point to a non-existent target (*dangling/broken symlink*) or to another symlink.
- A **hard link** is a directory entry referencing the same underlying file object via filesystem mechanisms. It is not a target path stored as link content. Hard links to directories are generally not created via common user operations.
- A **mount/bind mount** can make the same data appear at multiple locations in the namespace. `pwd -P` only resolves symlinks, so it **does not guarantee unifying** distinct paths created by mounts.

When you need to verify whether two paths truly point to the same object, you may need to compare file/filesystem identifiers or use appropriate APIs rather than just comparing normalized path strings.

## 4. Bash: `pwd -L` and `pwd -P`

In Bash, `pwd` is typically a shell **builtin**. Two key options:

~~~bash
pwd -L  # Show the logical path according to PWD managed by Bash.
pwd -P  # Show the physical path, resolving symbolic links.
~~~

| Command | Purpose | Illustrative output |
| --- | --- | --- |
| `pwd -L` | Keep logical path of cwd | `/srv/app/current/logs` |
| `pwd -P` | Resolve symlinks in cwd path | `/srv/app/releases/v3/logs` |
| `printf '%s\n' "$PWD"` | Print stored shell variable `PWD` | Usually matches `pwd -L` when managed properly by shell |
| `pwd` | Follows shell default/setting | Bash typically defaults to logical mode |

**Do not assume `$PWD` is always the physical path.** Bash updates this variable during `cd`, but the variable can reflect logical traversal through symlinks. If a script manually misassigns `PWD`, or other code alters the environment outside normal flow, its value can become unreliable. When you need the physical path of cwd as supported by Bash, use `pwd -P` and check the result instead of just reading `$PWD`.

Distinguish the **`pwd` builtin** from external utilities of the same name, such as `/bin/pwd` on many Unix systems. The external utility does not necessarily use the shell's `PWD` tracking; output and defaults may differ. Check which command is invoked with:

~~~bash
type -a pwd
help pwd
~~~

`help pwd` describes the Bash builtin. If using Zsh, Dash, or another shell, consult that specific shell's documentation.

## 5. Bash: `cd -L` and `cd -P`

These two `cd` options determine how the shell interprets target directories when symlinks and `..` components are involved:

~~~bash
cd -L /srv/app/current/logs
cd -P /srv/app/current/logs
~~~

- **`cd -L`** tells Bash to treat the path logically: `..` components are processed on the logical path in eligible contexts; after a successful `cd`, Bash can retain link names in `PWD`.
- **`cd -P`** tells Bash to use the physical directory structure, resolving symlinks and using the physical location when computing paths, especially for `..`.
- In Bash, `cd` defaults to **logical** mode; the `-L` flag makes the intent explicit.
- When observing the outcome, run `pwd -L` or `pwd -P` **after** `cd`.

Example:

~~~bash
cd -L /srv/app/current/logs
pwd -L
# /srv/app/current/logs

pwd -P
# /srv/app/releases/v3/logs

cd -P /srv/app/current/logs
pwd -L
# Typically: /srv/app/releases/v3/logs
~~~

These paths are **illustrative data**, not a requirement that `/srv/app` exists on your machine.

### `.` and `..` Are Especially Important Around Symlinks

`.` represents the current directory; `..` represents the parent directory. However, "parent directory" can be interpreted differently when the logical path contains a symlink.

Example symlink:

~~~text
/tmp/lab/
├── links/
│   └── current -> ../releases/v1
└── releases/
    └── v1/
        └── src/
~~~

If Bash records the logical cwd as `/tmp/lab/links/current/src`:

- Going up twice along the **logical path string** (`../..`) takes you to `/tmp/lab/links`.
- Going up twice in the **physical directory structure** takes you to `/tmp/lab/releases`.

This is why `cd -L ../..` and `cd -P ../..` can take you to two different places. It is not a filesystem bug: the two commands select **two resolution methods**.

## 6. Hands-On: Reproducing the Difference in a Temporary Directory

This lab is for **Bash on a Unix-like system with `mktemp`, `mkdir`, and `ln`**. The commands create **a new test directory**; they do not modify the system or user profile.

~~~bash
# Create a test tree with a symlink.
demo_root=$(mktemp -d) || exit 1

mkdir -p "$demo_root/releases/v1/src" "$demo_root/links" || exit 1
ln -s "$demo_root/releases/v1" "$demo_root/links/current" || exit 1

printf 'Demo directory: %s\n' "$demo_root"
~~~

As a result, `$demo_root/links/current` points to `$demo_root/releases/v1`.

### Step 1: Observe Two Paths for the Same CWD

~~~bash
(
  cd -L "$demo_root/links/current/src" || exit 1
  printf 'pwd -L: '
  pwd -L
  printf 'pwd -P: '
  pwd -P
)
~~~

**Expected** (`/tmp/tmp.XXXX` is illustrative):

~~~text
pwd -L: /tmp/tmp.XXXX/links/current/src
pwd -P: /tmp/tmp.XXXX/releases/v1/src
~~~

Parentheses `( ... )` run commands in a Bash **subshell environment**, so `cd` inside does not change the working directory of your outer shell.

### Step 2: Compare Both Ways of Handling `../..`

~~~bash
(
  cd -L "$demo_root/links/current/src" || exit 1
  cd -L ../.. || exit 1
  printf 'cd -L ../.. => '
  pwd -L
)

(
  cd -L "$demo_root/links/current/src" || exit 1
  cd -P ../.. || exit 1
  printf 'cd -P ../.. => '
  pwd -P
)
~~~

**Expected:**

~~~text
cd -L ../.. => /tmp/tmp.XXXX/links
cd -P ../.. => /tmp/tmp.XXXX/releases
~~~

Actual paths will use the random directory name created by `mktemp -d`. You can inspect the file tree yourself afterward, then remove the demo directory once you verify the value of `demo_root`.

### Step 3: Inspect Info of the Symlink Itself

On systems with common Unix utilities:

~~~bash
ls -ld "$demo_root/links/current"
readlink "$demo_root/links/current"
~~~

`ls -ld` displays info about **the link itself**. `readlink` with a single path argument usually shows **the target string stored in the link**, without guaranteeing the target exists or following further links.

**Do not treat ordinary `readlink` output as if it were always a fully resolved absolute path.** If the symlink stores a relative target name, the output may just be a relative string.

## 7. `realpath`, `readlink`, and Path Normalization

The word "normalization" can refer to different operations:

1. **Lexical normalization:** collapsing separators, removing `.`, and resolving `..` components on strings. Does not necessarily access the filesystem.
2. **Symbolic-link resolution:** querying the filesystem to follow links to the target.
3. **Existence check:** confirming components and the target object exist and are readable/traversable at call time.

These three operations are **not equivalent**. In particular, you cannot safely simplify `a/link/..` to `a` by string manipulation if `link` points to a directory in another branch and the real operation will follow the symlink.

On **GNU/Linux with GNU coreutils**, several useful checks exist:

~~~bash
# Resolve path and require all components to exist.
realpath -e -- "$demo_root/links/current/src"

# Similar in intent, using another GNU coreutils utility.
readlink -e -- "$demo_root/links/current/src"

# Read the link's direct target string without following the full chain.
readlink -- "$demo_root/links/current"

# Show physical path of the directory you are standing in within Bash.
pwd -P
~~~

GNU's `realpath -e` and `readlink -e` require **every component** in the path to exist. Other tool modes may allow the final component not to exist yet; choose the right mode for your intent.

**Portability limits:** flags like `-e`, `-f`, and `readlink`/`realpath` behavior are not completely uniform across GNU/Linux, macOS, and other Unix systems. Do not copy GNU-specific flags across machines without checking the available utility's documentation. `pwd -P` and `cd -P` are relatively consistent ways to inspect **the current directory** in Bash, but they do not replace resolving paths to **arbitrary files**.

### Resolution Does Not Turn a Path into a Permanent Identity

Suppose `/srv/app/current` points to `releases/v3`, and then a deployment tool updates it to `releases/v4`. Two `realpath` calls at different times can return different results.

Therefore:

- A logical path is often suitable as a **stable name by usage intent**, such as `current`.
- A physical path is often useful when you need to **inspect the current version or identify the resolved location at check time**.
- Neither replaces concurrency control or operating via handles/file descriptors when the filesystem can change between check and use.

Especially with paths controlled by untrusted users, "checking the path with `realpath` before opening the file" **does not automatically eliminate** symlink swaps between the two steps (*time-of-check to time-of-use*, TOCTOU).

## 8. Rules for Resolving Relative Paths Inside Processes

The shell may remember a logical path in `PWD`, but external processes use the **OS-managed current working directory** when resolving relative paths.

For example, after Bash enters `/tmp/lab/links/current/src` through a symlink:

~~~bash
pwd -L
# /tmp/lab/links/current/src

pwd -P
# /tmp/lab/releases/v1/src
~~~

When running an external program such as:

~~~bash
ls ../..
~~~

the path `../..` is normally interpreted by the filesystem **from the process's actual cwd**, so it can lead to `/tmp/lab/releases` rather than `/tmp/lab/links`. Conversely, when running:

~~~bash
cd -L ../..
pwd -L
~~~

Bash can calculate the parent directory using **logical PWD**, then update cwd accordingly. This is one reason `cd -L ../..` and `ls ../..` appear not to traverse the same directory names when a symlink is in the current path.

Hence, do not assume every program reads `$PWD` to resolve relative arguments. For scripts requiring stable results, you should:

- Identify an explicit **base directory** and convert it to an appropriate path before use.
- Use quotes to preserve paths containing spaces as **one argument**.
- Avoid mixing logical-parent and physical-parent calculations in the same path computation unintentionally.

## 9. Paths in Bash Scripts: Choosing a Clear Target

A script often must decide whether to rely on the **running directory** or the **directory containing the script itself**.

### Process CWD

~~~bash
#!/usr/bin/env bash
set -euo pipefail

printf 'Logical directory: %s\n' "$PWD"
printf 'Physical directory: %s\n' "$(pwd -P)"
~~~

CWD can be determined by the user, CI job, cron, service manager, or parent script. If using a relative file like `./config.json`, the result depends on the process's cwd at access time, **not automatically** on where the script is located.

### Directory Containing the Script

In some cases where you need the directory containing a Bash script invoked **via a path with a directory component**, you can use:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

script_dir=$(
  cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" &&
  pwd -P
)

config_path="$script_dir/config/settings.yml"
printf 'Config path: %s\n' "$config_path"
~~~

`BASH_SOURCE[0]` is a Bash-specific mechanism providing the script source name in normal contexts; `dirname` extracts the directory portion; `cd -P` followed by `pwd -P` determines the directory after symlink resolution.

**Limitation to understand:** The pattern above resolves **symlinks in the directory path**, but **does not automatically guarantee** resolving a symlink on **the script file itself**. When invoked solely by name via `PATH`, or with wrappers and multi-layer symlinks, `dirname` may also not point to the source directory you expect. If the application needs to follow the script file's target, determine and test a complete resolution mechanism suited to your OS.

Not every workflow needs a physical path: a deployment tool might **intentionally** use the logical path `/srv/app/current/config.yml` so version switching follows the symlink automatically. Choosing logical vs. physical must be based on business requirements.

### Quoting and Filenames Starting with `-`

~~~bash
base="/srv/app/current"
file="$base/data/input file.txt"

# Keep a path containing spaces as one argument.
cat -- "$file"

# Check a target directory before entering it.
if [[ -d "$base" ]]; then
  cd -P -- "$base" || exit 1
else
  printf 'Directory does not exist: %s\n' "$base" >&2
  exit 1
fi
~~~

`--` is supported by many tools to end the option list, though **not every CLI** supports it. `cd -P --` syntax here is for Bash. Keeping path data as separate arguments and avoiding concatenating command strings for `eval` helps limit quoting bugs and the risk of interpreting data as shell code.

## 10. PowerShell and Windows: Equivalent Concepts, Different Tools

In PowerShell, common commands for inspecting and handling paths include:

~~~powershell
# Current location tracked by PowerShell.
Get-Location

# Keep a path as literal data without expanding wildcards.
Get-Item -LiteralPath 'C:\Work\current'

# Resolve an existing path via PowerShell provider mechanisms.
Resolve-Path -LiteralPath 'C:\Work\current'

# Join paths according to provider rules.
Join-Path -Path 'C:\Work' -ChildPath 'current\logs'
~~~

**Do not treat `Resolve-Path` as a clone of `realpath -e`.** `Resolve-Path` resolves path names through the PowerShell provider and requires the target object to exist; it is **not a general guarantee** that every symlink/junction along the entire path chain has been followed to its final target under the same rules as `pwd -P` or GNU `realpath`.

Windows supports **symbolic links** and **junctions** (forms of reparse points) for directories. On PowerShell/FileSystem provider versions that expose link metadata, you can inspect:

~~~powershell
$item = Get-Item -LiteralPath 'C:\Work\current'
$item | Format-List FullName, LinkType, Target
~~~

`LinkType` and `Target` help identify an object as a link and inspect target information where supported. The `Target` value **should not be assumed** to be a fully canonical absolute path of every component. Deeper inspection depends on OS, PowerShell version, and the file API in use.

### Do Not Confuse PowerShell Provider Paths with Filesystem Paths

PowerShell can change location to other **providers**, such as the Windows registry `HKLM:\`. A path like `HKLM:\Software` is a provider path, **not a physical directory on disk**.

Additionally, Windows has UNC paths, drive letters, and resolution rules distinct from Unix. .NET functions like `System.IO.Path.GetFullPath` primarily normalize paths syntactically and contextually, **not automatically** following all symlinks. For cross-platform scripts, separate:

1. **Path joining:** `Join-Path`, or an appropriate path API.
2. **Existence check:** `Test-Path -LiteralPath` with expected type.
3. **Symlink/junction inspection:** read FileSystem provider metadata or OS API.
4. **Resolving actual target:** only when truly needed, use an API with an explicit link-resolution contract.

### Validated PowerShell Operation Example

~~~powershell
$projectPath = 'C:\Work\current'

if (-not (Test-Path -LiteralPath $projectPath -PathType Container)) {
    throw "Directory not found: $projectPath"
}

Set-Location -LiteralPath $projectPath
Write-Output ("Working location: " + (Get-Location).Path)

$config = Join-Path -Path (Get-Location).Path -ChildPath 'config\settings.json'
Write-Output "Config: $config"
~~~

This example focuses on **working location and path joining**, not claiming PowerShell produced a physical result equivalent to Bash `pwd -P`. Check symlinks/junctions separately if your application needs target resolution.

## 11. Applying to Deployment and Automation

### Scenario A: `current` Path Switches Versions

A service reads config from `/srv/app/current/config/settings.yml`. During deployment, the `current` symlink switches from `releases/v3` to `releases/v4`.

If a script **intentionally** wants to read the configuration of whichever version is active at runtime, the **logical** path `/srv/app/current/...` can be a stable interface. If the script needs to audit or verify the contents of the **actual running version**, recording the physical path at check time is more useful.

However, a program that has already opened a file or holds its cwd inside the old version's directory may continue referencing the old object even after the link switches to the new release. A path and a file handle are not the same concept. Do not assume updating a symlink automatically relocates the cwd of running processes.

### Scenario B: Command Works in Terminal but Fails in CI

A script runs:

~~~bash
cat config/app.env
~~~

In the terminal, cwd is the project directory; in CI, cwd may be another directory so the file is not found. This error relates first to **relative paths and cwd**, not sufficient evidence that symlinks or `PATH` are broken.

The fix is to specify an explicit base path, such as a `PROJECT_ROOT` variable supplied by the job:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

: "${PROJECT_ROOT:?PROJECT_ROOT must be provided}"

if [[ ! -d "$PROJECT_ROOT" ]]; then
  printf 'PROJECT_ROOT is not a directory: %s\n' "$PROJECT_ROOT" >&2
  exit 2
fi

project_root_physical=$(cd -P -- "$PROJECT_ROOT" && pwd -P)
config_file="$project_root_physical/config/app.env"

if [[ ! -f "$config_file" ]]; then
  printf 'Config not found: %s\n' "$config_file" >&2
  exit 2
fi

printf 'Config: %s\n' "$config_file"
~~~

In this example, the script **intentionally selects** the physical path of the project directory at runtime. If the workflow needs to always follow the `current` symlink at file-open time, a logical path may be better. Do not pick `-P` mechanically.

### Scenario C: Verifying a Directory Actually Exists

Do not just check whether a string looks "well-formed":

~~~bash
target="/srv/app/current/logs"

if [[ -d "$target" ]]; then
  physical=$(cd -P -- "$target" && pwd -P) || exit 1
  printf 'Working with: %s\n' "$physical"
else
  printf 'No valid target directory: %s\n' "$target" >&2
  exit 1
fi
~~~

This check suits many ordinary deployment scenarios, but its result is only true **at check time**. If another actor can modify the directory or symlink right afterward, you need synchronization or handle-based APIs rather than trusting the recorded `physical` string absolutely.

## 12. Common Misconceptions and Errors

| Misconception / symptom | Correct explanation | How to check |
| --- | --- | --- |
| "If `pwd` and `pwd -P` differ, one command is broken." | The two commands can display distinct logical and physical representations. | Compare `pwd -L`, `pwd -P`, symlink metadata. |
| "An absolute path is always physical." | An absolute path can still contain symlinks. | Inspect link components and targets. |
| "`$PWD` is always the result of `realpath`." | `PWD` is usually the logical path kept by the shell. | Use `pwd -P` if you need the resolved location. |
| "`cd ..` and an external program using `../..` always match." | `cd -L` can use logical parent resolution; external programs resolve via actual cwd. | Practice Sections 6 and 8. |
| "`readlink link` always returns an absolute path." | A symlink target can be a relative string; `readlink` usually reads only one hop. | Inspect how the link was created and its containing directory. |
| "`realpath` only cleans up `.` and `..`." | Many `realpath` modes also resolve symlinks through the filesystem. | Read documentation for your utility version. |
| "`Resolve-Path` is the `pwd -P` of Windows." | PowerShell providers have different contracts and path types; it does not resolve all reparse points by default. | Inspect link metadata and the actual API used. |
| "Having a canonical path makes you safe from any change." | A symlink can change between check time and use time. | Consider synchronization and handle-based operations when needed. |

## 13. Self-Check Exercises

### Exercise 1 — Classifying Paths

Given symlink `/opt/app/current -> releases/v5` and directory `/opt/app/releases/v5/logs`.

1. Is `/opt/app/current/logs` an absolute or relative path?
2. Is it a logical or physical path in this example?
3. When entering that directory via `cd -L`, what can `pwd -P` print?

**Reference answer:** (1) absolute; (2) logical because it contains the symlink name `current`; (3) `/opt/app/releases/v5/logs`, assuming all components exist and no other links affect it.

### Exercise 2 — Computing the Parent Directory

Using the test tree in Section 6, suppose `pwd -L` prints `$demo_root/links/current/src`, and `pwd -P` prints `$demo_root/releases/v1/src`.

Predict `pwd -L` after `cd -L ../..`, and `pwd -P` after `cd -P ../..` starting from the same position.

**Answer:** logical mode gives `$demo_root/links`; physical mode gives `$demo_root/releases`.

### Exercise 3 — Reading a Symlink Target

A symlink at `/home/lan/project/current` stores the target string `../releases/v2`. Relative to which directory is it resolved?

**Answer:** relative to **the directory containing the symlink**, `/home/lan/project`. Thus the link can point to `/home/lan/releases/v2` if those components exist; it does not use the current cwd as the base for `../releases/v2`.

### Exercise 4 — Choosing Paths for Scripts

A backup tool needs to snapshot data from whichever application version **is selected by the `current` link at start time**. Another monitoring tool always needs to follow `current` to see new versions after deployment. Which tool should record the physical path once, and which can keep the logical path?

**Suggested answer:** the backup tool can resolve and record the specific target at start time, combined with mechanisms to keep state consistent while reading; the monitoring tool tracking the active release can keep the logical path. The exact design also depends on how tools open files, hold file descriptors, synchronize with deployments, and satisfy data consistency requirements.

## 14. Takeaways

A **logical path** describes how the shell and user traversed directory names, including symlinks. A **physical path** in Bash describes cwd after resolving symlinks via `pwd -P`. Both can be absolute paths; the difference becomes critical when `cd -L` or `cd -P` processes `..` in a path containing symlinks.

In scripts, choose paths according to intent: use logical names when you want to follow a stable link like `current`; resolve physically when you need to identify the exact target at a given moment. Always preserve argument boundaries with quoting, verify object existence/type, establish cwd explicitly, and do not blindly apply Bash mechanisms to PowerShell/Windows.
