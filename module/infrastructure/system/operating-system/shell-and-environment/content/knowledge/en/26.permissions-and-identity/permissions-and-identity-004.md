# umask and Default Permissions When Creating Data

A script creates a configuration file containing private information. On machine A, the new file gets permissions `-rw-------` (`0600`), while on machine B it becomes `-rw-r--r--` (`0644`). You never called `chmod`. Or a team works in a shared directory, yet the second person cannot edit a newly created file even though both belong to the same Unix group. One cause to check is **umask**: the mask that strips permission bits when a process creates a file or directory.

In the **Permissions and Identity** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson explains `umask` from bit arithmetic, process lifecycles, shared directories, and safe script design. This is essential when mastering Bash, shell startup, paths, environments, pipelines, exit codes, service configuration, and distinguishing Bash from PowerShell.

**Safety note:** examples containing `umask`, `touch`, `mkdir`, `chmod`, `install`, or file creation are for learning the mechanism. Do not test by changing `umask` on an active administrative session or modifying permissions on real files. Hands-on exercises that modify files must run inside an authorized private test directory; read-only commands such as `umask`, `id`, and `stat` can observe without altering objects.

## 1. Learning Objectives

After this lesson, you will be able to:

- Read Unix-style `rwx` permissions for **owner, group, others** and convert between symbolic and octal notation.
- Explain that **`umask` is a permission-stripping mask**, not a "default permission" assigned directly.
- Calculate typical resulting permissions with `requested_mode & ~umask`, distinguishing common base modes **`0666` for regular files** and **`0777` for directories**.
- Analyze `0022`, `0002`, `0027`, `0077`, `0000` and understand why `umask 077` is commonly used for private data.
- Inspect and modify `umask` **within an appropriate scope**; understand inheritance when a shell spawns child processes.
- Distinguish **`umask`, `chmod`, owner, group, setgid directories, ACLs, and default ACLs**; recognize when the simple formula is not enough.
- Describe the effects of shell startup, login sessions, `sudo`, service managers, containers, and tools that write files with their own modes.
- Design scripts that create files/directories safely, avoiding a window of exposed permissions when creating first and running `chmod` later.
- Explain why Windows ACLs and NTFS have no exact POSIX `umask` equivalent.
- Self-diagnose newly created files having unexpected permissions, practice with temporary data, and verify using platform-appropriate `stat`/`ls`.

## 2. Unix Permissions Recap: Owner, Group, Others

A regular file on a POSIX system can be displayed as:

```text
-rw-r-----  1 alice dev  ... config.ini
│└─┘└─┘└─┘
│ u  g  o
│
└── Object type: "-" is a regular file, "d" is a directory
```

Three permission bit groups:

| Group | Abbreviation | Meaning |
| --- | --- | --- |
| **User/Owner** | `u` | Owner of the file or directory |
| **Group** | `g` | Owning group of the object |
| **Others** | `o` | Users not matching owner or applicable group |

Each group has basic permissions:

| Bit | Octal value | Regular file | Directory |
| --- | --- | --- | --- |
| `r` (read) | `4` | Read file contents | List entry names, given appropriate access conditions |
| `w` (write) | `2` | Modify file contents | Add/delete/rename entries, typically also requiring `x` |
| `x` (execute/search) | `1` | Execute permission per file/OS mechanism | **Traverse/search**: pass through directory, access entry by name |

Examples:

```text
rw- = 4 + 2     = 6
r-x = 4 + 1     = 5
r-- = 4         = 4
--- = 0         = 0

0644 → u=rw-, g=r--, o=r--
0755 → u=rwx, g=r-x, o=r-x
0600 → u=rw-, g=---, o=---
0700 → u=rwx, g=---, o=---
```

The number `0644` is written in **octal**: `6` is `rw-`, and the two `4` digits are read-only. The leading `0` is often written to indicate base-8 mode notation; do not confuse it with decimal numbers in currency calculations.

### 2.1. Directory Permissions Differ from File Permissions

A directory needs the **`x` bit to traverse the path** and look up a specific entry name; having `r` alone does not mean you can access every file inside. To create/delete entries inside a directory, you typically need `w` **and** `x` on the directory itself, while remaining subject to other constraints such as sticky bit, ACLs, and filesystem policies.

Therefore, creating `0644` files and `0755` directories under the same `umask 0022` makes complete sense: directories need search/traverse, whereas ordinary data files do not need to be granted execute permission.

### 2.2. Mode Permissions Are Not the Entire Access Decision

At execution time, the OS also checks **effective UID/GID, supplementary groups, ACLs, capabilities, mount options, MAC frameworks** (such as SELinux/AppArmor), filesystem rules, and process context. `umask` only participates in **object creation permissions** where supported; it does not replace full access control.

## 3. What Is `umask`?

**umask** is the *file mode creation mask*: a process-associated value indicating which permission bits will be **cleared** from the mode requested by a program when creating an object.

```text
                  Program requests file creation
                             mode
                               │
                         Strip bits set
                         in umask
                               │
                               ▼
                Initial permissions evaluated by system
                     (unless ACLs/special models
                      adjust further)
```

Two **incorrect** ways of thinking:

- "`umask 022` means create files with mode `0022`." **Wrong:** `022` represents the permissions to remove.
- "`umask 000` makes every new file have mode `0777`." **Wrong:** `umask` does not **add** execute bits that the program did not request. A regular file requested with mode `0666` will not become executable because of `umask 000`.

### 3.1. Basic Bitwise Calculation

When creating files/directories under standard POSIX mode rules without default ACLs or overriding mechanisms, the model is:

```text
final_permission_bits = requested_mode & (~umask)
```

Where:

- `requested_mode`: the permissions requested by the program when calling `open(..., mode)`, `creat`, `mkdir(..., mode)`, or equivalent APIs.
- `umask`: the bits stripped from `requested_mode`.
- `~`: bitwise NOT.
- `&`: bitwise AND.

For easy calculation in the three `rwx` permission digits:

```text
Requested file permissions:   0666  rw-rw-rw-
Mask to strip:                0022  ----w--w-
Result after stripping:       0644  rw-r--r--
```

**Do not subtract octal numbers with ordinary arithmetic** as a general rule. Because only overlapping bits are removed, the exact calculation is **AND with the complement of the mask**, not `mode - umask` for all combinations.

### 3.2. What Do Four Digits Mean?

Many shells display:

```bash
umask
```

in a form such as:

```text
0022
```

The last three digits correspond to owner/group/others respectively. The first digit can represent special bits in mode notation. In practice, basic creation-permission exercises focus on **`u/g/o` permission bits**. **Setuid, setgid, and sticky** bits and their semantics must be evaluated by object type and API, not inferred solely from the `0666`/`0777` table.

### 3.3. `umask` Is a Process Attribute, Not an Environment Variable

Many shells provide `umask` as a **shell builtin** because changing the mask must affect the **shell process itself**, thereby affecting child processes spawned later.

```text
Parent shell (umask 0022)
        |
        +-- Child A spawned, inherits 0022
        |
        | [Parent changes umask to 0077]
        |
        +-- Child B spawned, inherits 0077
```

A child process **cannot use the ordinary `umask` command to change an already-running parent process's umask**. Nor is `umask` an environment variable where you simply run `export UMASK=...` and expect all programs to obey it.

## 4. Why Are Calculations Usually Based on File `0666` and Directory `0777`?

Many Unix APIs and programs, when creating ordinary objects, **request**:

```text
Regular file:  0666  → rw-rw-rw- (does not request x)
Directory:     0777  → rwxrwxrwx (allows traverse/search)
```

These are **common requested base modes**, not a promise that **every** program calls creation with those exact modes. A tool may request `0600` for a private temp file, `0700` for a private temp directory, or select a specific mode via API/flag.

### 4.1. With `umask 0022`

```text
File:
   0666 & ~0022 = 0644
   rw-rw-rw-  →  rw-r--r--

Directory:
   0777 & ~0022 = 0755
   rwxrwxrwx  →  rwxr-xr-x
```

This mode typically supports **individual write access**, while others can read/traverse if parent paths permit and no extra restriction layer applies.

### 4.2. With `umask 0077`

```text
File:       0666 & ~0077 = 0600
Directory:  0777 & ~0077 = 0700
```

This suits many **private config files, keys, or sensitive data**, though it is insufficient if contents are written to logs, exposed in arguments, sent over the network, or created before the mask was set.

### 4.3. With `umask 0002`

```text
File:       0666 & ~0002 = 0664
Directory:  0777 & ~0002 = 0775
```

This option can support **group collaboration**: the group also gets write permission. However, group write is only helpful when **group ownership and membership** are right; it can be risky in directories whose group includes accounts that should not modify data.

### 4.4. With `umask 0027`

```text
File:       0666 & ~0027 = 0640
Directory:  0777 & ~0027 = 0750
```

Owner gets full base-mode permissions, group typically gets read/traverse without write, and others get no permissions. A `0640` file **cannot automatically be read** by group users if a parent directory denies traverse.

### 4.5. With `umask 0000`

```text
File:       0666 & ~0000 = 0666
Directory:  0777 & ~0000 = 0777
```

This is a **very permissive** setting, potentially creating files/dirs writable by others depending on parent directory and filesystem permissions. It **does not grant `x` to regular files** when the base mode is `0666`; however, a `0777` directory can allow many users to create/delete entries. Avoid using `0000` to "fix permission errors" without analyzing ownership, groups, and data protection.


## 5. Quick Calculation Table for Common Umasks

Assuming a program requests mode `0666` for files and `0777` for directories, with no default ACL or special mode-creation mechanism:

| umask | New file | File permissions | New directory | Directory permissions | Scenario |
| --- | --- | --- | --- | --- | --- |
| `0000` | `0666` | `rw-rw-rw-` | `0777` | `rwxrwxrwx` | Overly permissive, unsuitable for important data |
| `0002` | `0664` | `rw-rw-r--` | `0775` | `rwxrwxr-x` | Well-organized group collaboration |
| `0022` | `0644` | `rw-r--r--` | `0755` | `rwxr-xr-x` | Owner writes, others read/traverse |
| `0027` | `0640` | `rw-r-----` | `0750` | `rwxr-x---` | Owner and trusted group |
| `0077` | `0600` | `rw-------` | `0700` | `rwx------` | Private data |

### 5.1. `umask 077` Differs from `chmod 077`

`chmod` modifies permissions **of an existing object**; `umask` specifies which bits to strip when creating **future objects**:

```text
chmod 600 secret.txt    → change permissions of an existing file
umask 077               → strip group/others bits
                          when creating new objects
```

Both commands take octal numbers yet have **different semantics**.

### 5.2. `umask` Does Not Automatically Change Old Files

Suppose `old.txt` already has mode `0644`. After `umask 0077`, the mode of the **old file** does not automatically become `0600`. Inspect mode read-only when permitted:

```bash
ls -l old.txt
```

To change the mode of an existing file, you need `chmod` or another ACL/permission mechanism with appropriate rights. Do not modify real files just to test.

### 5.3. `umask` Only Filters Bits Requested by the Program

If a program requests file mode `0600`, with `umask 0022` the bitwise result remains `0600`:

```text
0600 & ~0022 = 0600
```

`umask` **never adds permissions** for group/others. If an app requests `0640`, `umask 0077` can narrow it down to `0600`.
## 6. Reading and Changing `umask` in Bash

In interactive Bash, `umask` is a **shell builtin**. To observe without changing settings:

```bash
umask
```

Example output:

```text
0022
```

Depending on the shell, it may print three or four digits; they are normally interpreted in **octal**. Human-readable symbolic form:

```bash
umask -S
```

With mask `0022`, some shells print:

```text
u=rwx,g=rx,o=rx
```

**Common point of confusion:** `umask -S` usually describes the permissions that remain allowed in symbolic notation, not the blocked bits of `0022`. The `g=rx` output also **does not guarantee** regular files get the execute bit, because files may only be requested with mode `0666`.

### 6.1. Changing `umask` in the Current Session

```bash
# AFFECTS files/dirs created afterward in this shell and children:
umask 077

# Read-only check of the mask just set:
umask
```

`umask 077` changes the mask of the **current shell** when used as a builtin. It does not require Administrator privileges to change your own process's mask, yet it can affect subsequent commands in the same terminal. Avoid changing the `umask` of an active operations session and forgetting to restore it.

### 6.2. Scoping with a Subshell

```bash
(
    umask 077
    # Run work that needs to create private data here.
    # Example: my_secure_job
)

# Parent shell's mask remains unchanged:
umask
```

In Bash, the `(...)` command group creates a **subshell environment**. Changing `umask` inside does not modify the parent shell. Objects created inside the subshell persist after the subshell exits; only **process state** is temporary.

### 6.3. Saving and Restoring the Value

```bash
old_umask=$(umask)

umask 077
# ... verified work ...

umask "$old_umask"
```

This demonstrates snapshot/restore, yet if the script exits abnormally before the last line, cleanup may not run. In operational scripts, prefer a subshell, or design error/signal handling and `trap` if you genuinely must change the current shell's umask. Even a handler only runs if the process **still has a chance to execute it**.

### 6.4. `umask -p` and Symbolic Form

In Bash, you can view a reusable form:

```bash
umask -p
```

Example:

```text
umask 0022
```

Bash and some shells support setting a symbolic mask via **the permissions to allow**; however, shell syntax varies, especially outside Unix. Do not assume Windows CMD or PowerShell has `umask -p`/`umask -S` like Bash.

### 6.5. `umask` Is Not an Environment Variable

```bash
export UMASK=077
```

This only creates or exports an **environment variable named `UMASK`**; it does not force the kernel to set the corresponding umask for every process. A specific application might read a variable it defines, yet this is **not the standard POSIX umask mechanism**. You must call the builtin/API that sets umask in the right process.

## 7. Safe Scripts: Choose the Mask Before Creating Data

A script can set umask at the start before data-creating commands:

```bash
#!/usr/bin/env bash
set -e

# Creation permissions are restricted for the script process and children:
umask 077

# Sensitive data-writing operations go below.
# Do not put real access tokens into examples or stdout.
```

This pattern does not create files when merely read as documentation. If used in a real script, still verify whether the file-writing tool applies its own mode/ACL/`chmod` logic.

### 7.1. Why Does "Create First, `chmod` Later" Leave a Gap?

Unsafe design for secrets:

```bash
# ANTI-PATTERN: do not run with sensitive data:
generate_secret > secret.txt
chmod 600 secret.txt
```

If the file is created with broad permissions, in the window between **create and `chmod`** another user could read the data. If the script fails or is interrupted before `chmod`, the broad permissions may persist. Better to **set umask before creating** or use an API that creates private files with strict mode such as `0600` while controlling paths/races.

```bash
# CONCEPTUAL PATTERN in a test environment:
(
    umask 077
    # generate_secret > secret.txt
)
```

`umask 077` is insufficient if the program widens the mode after creation, writes secrets to logs, or uses a path controlled by someone else.

### 7.2. Shell Redirection and Created File Modes

```bash
# PATTERN THAT CAN OVERWRITE A FILE; do not run on real data:
printf '%s\n' 'demo' > output.txt
```

In Bash, the **shell** normally opens the target file when processing `>` before running the command. If the file **does not exist yet**, initial mode depends on requested permissions and umask. If the file **already exists**, `>` normally truncates its contents **without recreating the file to apply a new umask**.

Therefore, do not use `>` on an important file just to inspect permissions. If practicing, pick a new filename in an isolated test directory and verify the path first.

### 7.3. `touch` on New Files vs. Existing Files

```bash
touch note.txt
```

If `note.txt` does not exist yet, `touch` can create it. If it already exists, `touch` primarily updates timestamps without reapplying umask to change permissions. A `umask` practice test must ensure the object is truly **newly created**.

### 7.4. `mkdir` and the `-m` Option

```bash
mkdir new-data
```

For a new directory, the requested mode is typically `0777` filtered through umask. Many `mkdir` implementations support `-m` to request another mode and may **adjust the mode after creation** to honor the option. When `mkdir -m`, ACLs/default ACLs, or custom tool rules are involved, the `0777 & ~umask` table is **not enough to guarantee the final mode**. Check the actual mode.
## 8. `umask` Inheritance Across Processes

`umask` is a **process** attribute, typically inherited when creating child processes under `fork`/`exec` or equivalent mechanisms:

```text
Login manager
    |
    +--> Bash A (umask 0022)
    |        |
    |        +--> Script A (inherits 0022)
    |        |      |
    |        |      +--> Native tool (may change its own umask)
    |        |
    |        +--> Shell B (inherits 0022)
    |
    +--> Another session/launcher (may be 0077 or 0002)
```

**The same account does not guarantee the same umask** when two sessions are started by different launchers, login managers, or services. At the same time, a child program **cannot modify the parent process's umask with ordinary commands**.

### 8.1. Running a Script as a Child Process Does Not Change the Calling Shell

Suppose a trusted script contains `umask 077`:

```bash
# EXAMPLE when script.sh actually exists and code has been reviewed:
umask
./script.sh
umask
```

If `./script.sh` runs as a child process, the parent shell's mask usually remains unchanged. However, if invoked as:

```bash
# CAN MODIFY parent shell's umask if the script contains umask:
. ./script.sh
```

the dot `.` is **sourcing/dot-sourcing in the shell**, executing commands inside the current shell. Never source an uninspected file.

### 8.2. Do Not Set `umask` in a Pipeline Expecting to Affect the Parent

```bash
# ANTI-PATTERN:
umask 077 | cat
```

Pipeline elements in Bash usually run in subprocesses/subshells, with configuration-dependent exceptions like `lastpipe`. The command above is **not a reliable way** to set the parent shell's umask; nor is `umask` data meant to be piped to `cat`.

To limit scope, use an **explicit subshell**; to set it for the current shell, invoke the builtin directly.

### 8.3. Each Creation Can Have a Different State

Two files in the same directory can have different modes because they:

- Were created at **different times** with different umasks.
- Had the program request initial mode `0666`, `0600`, or another value.
- Already existed so the command only overwrote/touched them, **not creating new files**.
- Were subject to a default ACL, mount mode, policy, or post-create `chmod`.
- Arrived via **copy/move/extract** with metadata-preserving mechanisms.

Reading `umask` in your current shell **does not tell you for sure** what umask was active when an older file was created.

## 9. Observing Actual Permissions: `ls`, `stat`, `id`

Reading information in Unix/Bash:

```bash
umask
id
ls -ld .
ls -l example.txt
```

- `umask`: mask **of the current shell**.
- `id`: UID, primary group, and supplementary groups of the process per utility.
- `ls -l`: displayed permission, owner, and group info.
- `ls -ld dir`: view **the directory's mode**, without listing items inside.

On Linux with GNU coreutils, you can read permissions in octal:

```bash
stat -c '%a %A %U %G %n' example.txt
```

On macOS/BSD, `stat` options **differ**:

```bash
# On macOS/BSD when options are supported:
stat -f '%Sp %Su %Sg %N' example.txt
```

Do not merge both examples as a single portable command. In cross-platform scripts, verify the OS/tool and output contract; avoid parsing `ls -l` columns when a more stable API exists.

### 9.1. Visible Mode Does Not Mean Everyone Can Access

A file with mode `0644` can still be **inaccessible** to others if its parent directory is `0700`:

```text
/home/alice/private/              0700
/home/alice/private/report.txt    0644
```

Others lacking `x` on `private` cannot pass through the path merely because the file has `o+r`.

Conversely, a directory mode of `0777` does not guarantee all delete/rename operations are allowed if there is a **sticky bit**, ACL, or other protection.

### 9.2. `id` and File Owner/Group

The system evaluates owner/group and supplementary groups of the acting subject. A new file normally gets the UID of the creating process; its group may be based on effective GID, parent directory SGID, or filesystem policy.

**`umask` does not choose group ownership.** If a new file gets `0664` yet its group is not the collaboration group, intended group members may still be unable to write to it.

### 9.3. `ls -l` Shows an ACL Marker

On some Unix/Linux systems, `ls -l` may display a symbol such as `+` after the mode when a file has an extended ACL. This is a sign to inspect with an appropriate ACL tool rather than assuming three mode digits describe the full permissions.

Tools like `getfacl`/`setfacl` **are not installed by default on every Unix system**. Use `getfacl` to **read** when available and permitted; do not edit ACLs yourself just to make results match the umask table.

## 10. Default ACLs: When the `umask` Formula Is No Longer Enough

In a file-creation model **without default ACLs**, permissions are filtered via `requested_mode & ~umask`. However, a parent directory can be configured with a **default ACL** to pass permissions down to new files and directories.

On **Linux with POSIX ACLs**, when a parent directory has a default ACL, file creation typically derives from the **ACL inherited from the parent directory** rather than simply applying umask; permissions are still capped by the requested mode passed by the program. Mode-bit representation and ACL masks can make the final mode differ from `umask`-table predictions.

```text
Parent directory
  access ACL: permissions to access the parent
  default ACL: rules inherited by new children
                         |
                         v
     New file/dir inherits applicable ACL
                         |
          Requested mode still acts as upper bound
                         |
                         v
       Mode + access ACL of the new object
```

### 10.1. Access ACL Differs from Default ACL

- **Access ACL:** applies when checking access to the **object itself**.
- **Default ACL:** on a directory, defines the ACL inherited when creating children underneath; it does not directly grant current users extra access to that directory itself.

If you set only a default ACL without an access ACL allowing traversal of the parent directory, other users may still be unable to reach child files by path.

### 10.2. Viewing ACLs When Tools Support Them

```bash
# Read-only; requires getfacl on the system:
getfacl shared-dir
```

Output may contain entries such as `default:user::`, `default:group::`, `default:mask::`, and named user/group entries. Looking only at `umask 0022` is not enough to assert every file under `shared-dir` must be `0644`.

### 10.3. ACL Mask Differs from Process `umask`

In POSIX ACLs, the **`mask::`** entry limits the effective permissions of corresponding group/named user/named group ACL entries. Its name contains "mask", yet **it is not** process `umask`:

| Concept | Where stored/applied | Role |
| --- | --- | --- |
| Process `umask` | Process attribute | Filters permission bits upon object creation where supported |
| ACL `mask::` | Object ACL attribute | Caps effective permissions of applicable ACL entries |
| Default ACL | Directory attribute | Source of permissions/ACL for children created inside |

A `chmod` command can change permission bits and affect the ACL mask on filesystems supporting POSIX ACLs. Therefore, when combining `umask`, default ACLs, and `chmod`, verify **both `stat` and `getfacl`** in the real environment.

### 10.4. Avoid Overbroad Claims

Not every filesystem supports POSIX ACLs identically: ext4, XFS, NFS, SMB, CIFS, and special mounts can have different ACL/permission mechanisms. Do not state "default ACL always beats `umask`" for **all OSes and filesystems**. The `0666/0777` table is only a **baseline model when no special policy applies**.
## 11. Team Collaboration: `umask`, Group Ownership, and Setgid Directories

A team needs to co-edit files in `shared-project/`. `umask 0002` can create `0664` files and `0775` directories, yet **does not guarantee** new files belong to the right collaboration group or that every user can traverse parent directories.

```text
Team goal:
  Alice creates report.txt
  Bob in the same group can edit report.txt

Need to check:
  Alice process umask  → 0002?
  Parent group         → project-team?
  New file group       → project-team?
  Parent path          → do members have traverse?
  ACLs and mounts      → allow write?
```

### 11.1. Setgid on Directories Helps Preserve Group Ownership

On many Unix/Linux systems, setting the **setgid bit** on a directory causes new child files/dirs to **inherit group ownership** from the parent directory per filesystem mechanisms:

```text
Directory mode: 2775
  "2"   → setgid directory
  "775" → u=rwx,g=rwx,o=rx
```

A collaboration path commonly combines:

- Parent directory owned by the **trusted collaboration group**.
- **Setgid bit** properly enabled per filesystem behavior.
- Data-creating processes running with **`umask 0002`**, if group write access is desired.
- Members granted appropriate group membership/ACLs.
- Parent directories allowing traversal.

This is a **model to be configured and verified by an administrator**, not an instruction to run `chmod 2775` on arbitrary directories.

### 11.2. Setgid Does Not Automatically Grant Group Write

A directory with setgid mainly helps **keep owning group**. If a process creates a file with `umask 0022`, the new file can still be `0644`, meaning the group **cannot write**. Thus, setgid directories and `umask` solve **two separate questions**:

| Question | Commonly used mechanism |
| --- | --- |
| Which group does a new file belong to? | setgid directory / group ownership policy |
| Can the group write to the new file? | initial mode, `umask`, ACL |
| Can users enter the parent directory? | Directory execute/search permissions and ACL |
| Who can delete/rename files in a shared folder? | Directory permissions, sticky bit, ACL, and other constraints |

### 11.3. Sticky Bit Is Not `umask`

On shared directories like `/tmp` on many Linux systems, you may see mode `1777`:

```text
drwxrwxrwt ...
```

The leading `1` is the **sticky bit**. In common Unix semantics, it restricts who can delete/rename entries in a world-writable directory, beyond applicable owner/directory-owner/privileged-user permissions.

**The sticky bit does not make new files private.** A `0666` file inside a sticky directory can still be read/written according to the file's own mode/ACL; the sticky bit primarily affects deleting/renaming entries.

### 11.4. When to Choose Default ACLs Instead of `umask`

If multiple users, groups, or service accounts need different permission levels, **default ACLs** can express collaboration policies better than a single `umask`. However, ACLs must be designed, tested, and managed on the **exact directory**; having a default ACL also makes basic `umask` arithmetic harder to predict.

Do not add ACLs across an entire production directory tree without a plan to preserve existing rights and roll back.

## 12. Temporary Files, Secrets, and Creation-Time Permissions

**Sensitive data must be protected right from creation time.** A restrictive `umask` helps, yet does not replace using safe temporary-file APIs/utilities.

### 12.1. `mktemp` Typically Creates Private Files and Directories

On many Unix systems with `mktemp`:

```bash
# PATTERN THAT CREATES A TEMP FILE when executed:
mktemp

# PATTERN THAT CREATES A TEMP DIRECTORY:
mktemp -d
```

Many implementations create files with mode `0600` and directories with `0700` safely, regardless of a permissive `umask`. Still, templates, default locations, options, and policies can vary across OSes. Before using in portable scripts, verify the target system's **`mktemp` implementation**.

Do not pick predictable names like `/tmp/mysecret-123` and redirect into them: the name might already exist or be controlled by someone else, posing symlink/race risks.

### 12.2. Be Careful Testing `umask` Inside a `mktemp -d` Directory

If a temp directory is created with mode `0700`, a `0644` file inside **still cannot be accessed by other users through that directory**. This is a good protection layer, yet can mislead learners into thinking file mode `0644` became secret on its own.

To verify `umask`, read the **file mode** with `stat` and check **parent directory permissions**. Do not loosen permissions on real temp directories just so others can view test files.

### 12.3. `umask 077` Does Not Replace Secret Protection

A `0600` file still risks exposing information through:

- Overly permissive backups/snapshots.
- Logs, stdout/stderr, or console recordings.
- Process arguments or child process environment variables.
- Programs reading the file and transmitting it over the network.
- A compromised account or too many processes running under the same UID.
- An app actively changing mode/ACL or copying data to another directory.

For credentials, prefer a credential manager/vault or official secret-management API; `umask 077` is only **one layer reducing filesystem exposure**.

### 12.4. Setting Permissions at Creation Is Safer Than Fixing Afterward

APIs like `open(path, O_CREAT, mode)` or `mkdir(path, mode)` let a program request initial mode. For sensitive files, picking a mode like `0600` and opening **with race/symlink protections when needed** is better than creating overly broad permissions and running `chmod` afterward.

However, applications, parent directories with default ACLs, and filesystems can apply further rules. **Do not claim `umask 077` protects every resource on every mount.**

## 13. `cp`, `mv`, Archives, and Modes of Existing Objects

Not every data-outputting command **creates a new file with mode `0666`**. A tool may copy metadata or move an existing object.

### 13.1. `cp` Has Multiple Behaviors Depending on Options

- `cp source dest` when **dest does not exist** usually creates the object per tool, filesystem, and umask rules; exact permissions can depend on source mode and implementation.
- `cp -p` usually requests **preserving metadata** such as mode/owner/timestamps subject to privileges and implementation.
- `cp -a` in GNU coreutils preserves many attributes and should not be treated as "creating a default file through umask".
- If **dest already exists**, the operation may write into the existing file without creating a new inode, or replace the object depending on options.

Therefore, before concluding `umask 077` makes copies always `0600`, examine **copy method, options, destination state, and ACLs**.

### 13.2. `mv` Within the Same Filesystem Usually Keeps Inode and Mode

If `mv` performs a **rename** on the same filesystem, it can move the entry to a new name/directory **without recreating the file**. The `umask` of the process running `mv` does not automatically change the existing mode.

If moving across filesystems, the tool may have to **copy then delete the source**, with varying mode-preservation strategies. Do not treat `mv` as always applying a new umask.

### 13.3. Archive Extraction Can Preserve Permissions from the Archive

Programs like `tar`, `unzip`, and `rsync` have many permission/ownership options. Depending on the tool, user privileges, flags, and filesystem, extracted/copied content may carry **modes stored in the archive**, be filtered by umask, or be `chmod`ded post-create.

**Do not rely on `umask` as the sole barrier when extracting untrusted archives.** Check path traversal/symlink risks, permissions, ownership, and destination in an isolated environment.

### 13.4. A File Mode Can Be Changed After Creation

During creation, an application can:

1. Create the file with a mode filtered by umask.
2. Write data.
3. Call `chmod`, `fchmod`, `setfacl`, or a custom API.
4. Change owner/group or move the file.

The final mode shown by `ls -l` may reflect **step 3**, not just umask at step 1. When diagnosing, find the **actual command/API creating and modifying permissions**.

## 14. Umask of Login Shells, Scripts, Services, and Containers

A common question: "Why do I run `umask` and see `0022`, yet files created by the service are `0600`?"

Because your interactive shell **is not the direct parent process** of that service. Umask can be configured by:

- Login process, PAM/session policy, or account configuration.
- Shell startup files corresponding to session type (`login`, `interactive`, `non-interactive`).
- Service initialization scripts or process supervisors.
- Service manager, such as **systemd's** `UMask=` option in appropriate service units.
- Container runtime, entrypoint, image, or daemon.
- The file-creating program itself.

### 14.1. systemd Can Manage Umask for Services

On Linux systems using systemd, the **`UMask=`** property in a service configuration can determine the mask for processes executed by that unit, per systemd version documentation. Conceptual example:

```ini
[Service]
UMask=0077
```

**This is an example configuration**, not a request to modify a real unit. Editing services requires administrative authorization and change control. After changes, verify the unit has been reloaded/restarted per runbook without disrupting workloads.

An administrator's `~/.bashrc` **does not automatically apply** to daemons started by systemd.

### 14.2. `sudo` Can Change Context

When invoking:

```bash
# ILLUSTRATIVE ONLY; does not require running a high-privilege command:
sudo some_command
```

The executed command's umask may be governed by `sudoers`, PAM, administrative environment, or the target program. **Do not assume** it matches a regular shell's umask, and do not rely on `sudo` just to "be allowed to create files with the right mode".

Inspect umask under the **exact security identity and launcher** of the workload while respecting granted execution/investigation rights.

### 14.3. Cron, CI, and Job Runners

`cron`, CI runners, or scheduled jobs may not read the same shell startup files as a terminal. They start with different environments, working directories, users, and umasks.

A serious script should:

- Set umask explicitly at the start when fixed creation permissions are needed.
- Verify owner/group/path and target default ACLs.
- Not rely on personal profiles.
- Emit clear errors when lacking permissions or when the output directory is invalid.
- Not alter Machine/production permissions via shortcuts running with overly broad privileges.

### 14.4. Process Umask and Container Security Context

New files created inside a container may reside on a bind mount, NFS, or SMB volume. Effective permissions also depend on UID/GID mapping, mount options, ACLs, and host policies. Container umask **does not grant permission** to write into directories the container user cannot access.

A `Permission denied` error on a volume requires checking **UID/GID, group ownership, ACLs, mounts**, not simply changing umask to `0000`.
## 15. An Isolated Practice Lab on `umask`

The following exercise demonstrates how to **measure modes of newly created objects** without `sudo`. It creates a temporary file and directory, so run it only when permitted to use the target filesystem and after verifying `mktemp`/`stat`/`ls`.

### 15.1. Bash Pattern Using a Private Directory

```bash
#!/usr/bin/env bash
set -eu

# mktemp creates a private temporary directory; verify options per OS.
tmp_dir=$(mktemp -d "${TMPDIR:-/tmp}/umask-demo.XXXXXX")
printf 'Test directory: %s\n' "$tmp_dir"

(
    umask 027

    # Create a new empty file; Bash uses redirection.
    : > "$tmp_dir/example.txt"

    # Create a new directory.
    mkdir "$tmp_dir/example-dir"
)

# Read-only inspection of modes of newly created objects.
ls -l "$tmp_dir/example.txt"
ls -ld "$tmp_dir/example-dir"

# Do not auto-delete with a hardcoded command in the example.
# Only clean up the directory after verifying the exact test path.
```

On a standard POSIX system with no relevant default ACLs, the **expected** result is:

```text
example.txt  → 0640 (rw-r-----)
example-dir  → 0750 (rwxr-x---)
```

Do not rely on `ls`'s **`-`/`d` prefix** to infer ACL attributes beyond the basic model. Note that **`tmp_dir` created by `mktemp -d` usually has mode `0700`**, so outsiders cannot enter to view files inside even if the file is `0640`.

### 15.2. Why Not Run `rm -rf` Automatically?

The example intentionally omits copy-paste cleanup like `rm -rf "$tmp_dir"`, because a wrong variable, overwritten path, or reused path can cause data loss outside the test scope. Once you have read and verified that `tmp_dir` is the **private directory of this test run**, you can clean it up as permitted in that environment.

In production scripts, cleanup needs **path constraints, symlink/path-traversal protection**, error handling, and proper procedures—not merely plugging an unchecked variable into a dangerous delete command.

### 15.3. Testing Another Mask

Inside the **verified test directory** and using **different new filenames**, change `umask 027` to `umask 077` in the subshell:

```text
File expected:      0600
Directory expected: 0700
```

Do not reuse an existing file expecting `: > file` to change its mode, because redirecting onto an existing file **does not create a new inode**.

### 15.4. Where Should You Not Run This Lab?

- Do not test in `/etc`, `/usr`, system installation directories, or directories containing real secrets.
- Do not run with root/`sudo` just to observe umask arithmetic.
- Do not create test files in a shared directory with poorly understood permissions/default ACLs and analyze them as the basic model.
- Do not run `chmod -R` or `chown -R` on an active tree to "reset everything to defaults".
- Do not overwrite real logs/scripts with `>` just to see the file mode after changing umask.

## 16. PowerShell, CMD, and Windows: `umask` Cannot Be Ported Verbatim

**POSIX umask** is a Unix-like process mechanism. In PowerShell on **Windows**, there is no built-in standard `umask` cmdlet with the same contract as Bash. Windows NTFS permissions use **security descriptors, DACL/ACL inheritance, access tokens**, and different APIs.

### 16.1. Quick Comparison

| Aspect | Bash/Unix | PowerShell on Windows |
| --- | --- | --- |
| Common permission mechanism name | POSIX permission bits + `umask`, ACL | NTFS DACL/ACL, access token, inheritance |
| Checking process mask | `umask` shell builtin | No universal POSIX `umask` in console |
| Reading file permissions | `ls -l`, `stat`, `getfacl` when available | `Get-Acl`, Windows Properties/Security, `icacls` as appropriate |
| New creation permissions | Requested mode filtered by umask, with ACL exceptions | Parent ACL inheritance, explicit security descriptors, and policy |
| Identity | UID/GID, supplementary groups | SID, token, groups, and privileges |
| Privileges | UID/root/`sudo`/capabilities | ACL, UAC/elevation, security privileges |
| `chmod`/`umask` | POSIX tools/mechanisms | Should not be treated as standard Windows NTFS ACL management |

A file created from CMD or PowerShell on NTFS normally follows **parent folder ACL inheritance rules**; you cannot compute it precisely via `0666 & ~0022` just because a Unix shell is running in another terminal.

### 16.2. PowerShell on Linux Is a Different Story

PowerShell 7+ running on Linux/macOS spawns processes **in a POSIX environment**, so native child processes obey the OS process umask, even though PowerShell lacks a built-in `umask` command like Bash on Windows.

How a **.NET or PowerShell cmdlet creates a file** also depends on runtime, API, filesystem/default ACL, and the mode it requests. Do not assert that every `New-Item`/`Set-Content` across all OSes always creates with base `0666`.

When consistent umask is needed in PowerShell workflows on Unix, check the **launcher/service/container** mechanism setting the process mask and how the runtime actually creates objects.

### 16.3. WSL, Git Bash, and NTFS Mounts

Bash inside WSL has Linux-style umask for processes in that environment. However, when accessing Windows drives via mounts like `/mnt/c`, modes and permission mappings can depend on **mount options, DrvFS metadata, NTFS ACLs, and WSL configuration**.

Git Bash/MSYS2 on Windows can **emulate** part of POSIX semantics over Windows filesystems; output of `ls -l`, `chmod`, or `umask` may not fully reflect NTFS DACLs the way Linux ext4 does.

Therefore, do not apply the POSIX mode table to an NTFS file without verifying the specific file-creation environment.

### 16.4. Equivalent Windows Security Goal, Different Tools

If the goal is allowing only the account owner to read a Windows file:

- Choose an appropriate location inside the user profile or a folder with restricted ACLs.
- Verify actual NTFS permissions using administrator-permitted Windows tools.
- Where the application supports it, request an **appropriate security descriptor at creation time**.
- Do not install a fake `umask` thinking it acts as a general ACL policy for every process.

**The goal can be the same (least privilege)**, while the implementation techniques differ.

## 17. Common Misconceptions About `umask`

### 17.1. "I Set `umask 077`, So My Script Won't Create Executable Files"

**Flawed reasoning.** `umask 077` strips group/others permissions, **not** owner execute (`u+x`). If a program creates a file with a requested mode allowing `u+x`, the final file can still be executable by the owner. Regular files at `0666` lack `x` under common base modes because **programs do not request it**, not because `077` forbids all execution.

### 17.2. "`umask 0022` Means Files Are Always `0644`"

**Not guaranteed.** True only for new files created with requested mode `0666` in a model with no default ACLs or other adjustments. A `0600` file created by an app remains `0600`; a file created by `cp -p` can keep source mode; a truncated existing file keeps its old mode.

### 17.3. "`umask 0000` Lets Everyone Access Every File"

**False.** Regular files may be created `0666`, yet ACLs, directory path permissions, ownership, mount policies, or programs can still block access. `umask` does not grant permissions to existing files.

### 17.4. "`chmod 600` After Creation Is Just as Safe as `umask 077` Before Creation"

**Not guaranteed.** There can be a **data exposure window** between the two operations, and the file might be created at a path controlled by someone else. Set an appropriate mode/`umask` before creation and control the path from the start.

### 17.5. "Putting `umask` in `.bashrc` Means Every Service Uses It"

**False.** Service managers, cron, containers, and non-interactive shells do not necessarily read `.bashrc`. Set umask in the **exact execution context**, via service configuration or deliberate startup scripts.

### 17.6. "I See a `0664` File, So the Process Must Have Used `umask 0002`"

**Insufficient evidence.** The program could have requested mode `0664` with mask `0000`, run `chmod` after creation, or inherited a default ACL. Looking only at the **final mode** does not uniquely determine the creation-time mask.

### 17.7. "`umask` Is an Account Permission"

**Inaccurate.** `umask` is **process** state. Login policy can establish a default value for many processes of an account, yet each process can change its own and child processes can inherit different values.

### 17.8. "The Group Can Write Because the File Mode Is `0664`"

**Not enough.** You also need the right group owner, effective membership, traversal permission through parent directories, and no blocking ACL/mount policy. `umask 0002` **does not assign the right group**.

## 18. Procedure for Diagnosing Permission Errors on Newly Created Data

When a newly created file has overly broad or overly narrow permissions, follow this sequence:

1. **Identify the actual object.** File or directory? Was it newly created, or just overwriting/modifying an existing file's contents?
2. **Identify the creating process.** Which shell, native tool, script, service, job, or container called create? Which account/UID/GID?
3. **Identify the requested mode.** Did the creating tool choose `0666`, `0600`, `-m`, or metadata-preservation mode?
4. **Find `umask` in the exact context.** Inspect the creating process's mask or launcher settings, rather than substituting another shell as evidence.
5. **Check the parent directory.** Mode, owner, group, SGID bit, default ACL, sticky bit, and traversal permission.
6. **Check filesystem/mount.** ext4, XFS, NFS, SMB, WSL mounts, or filesystem emulation can behave differently.
7. **Look for post-creation operations.** `chmod`, `setfacl`, extract, copy-preserve, rename, or a program changing its own umask.
8. **Fix at the source and verify.** Make the smallest configuration change, create a **new test object**, read mode/ACL, and test with the exact principal.
9. **Record rollback.** Do not run `chmod -R` or bulk ACL changes to "reset to defaults" without knowing the impact.

### 18.1. Quick Troubleshooting Table

| Symptom | Possible cause | What to inspect |
| --- | --- | --- |
| New file is `0644`, wanted `0600` | Mask `0022` and requested `0666` | Set mask in creating process or strict API mode |
| Existing file unchanged after `umask 077` | `umask` only applies on **new creation** | `stat` the old file; change permissions safely if needed |
| New directory is `0755`, new file is `0644` | Base mode directory `0777`, file `0666` | Compare bit formula and object type |
| File `0664`, yet Bob cannot write | Wrong group owner or missing ACL/traverse | `id`, `ls -l`, `ls -ld`, `getfacl` if available |
| File in SGID directory still `0644` | SGID affects group, does not add group write | Check `umask`/default ACL |
| `umask 0022` table does not match | Default ACL, custom mode, post-create `chmod` | Check parent ACL and creating tool |
| Script works in terminal, fails in CI | Launcher/job uses a different umask | Set mask explicitly for the applicable job |
| `sudo` creates files differently than expected | Different token, sudoers/PAM/target program | Inspect context within granted permissions |
| `mv` does not apply new mask | Rename keeps the existing object | Check filesystem and move mechanism |
| Extracting archive yields broad permissions | Archive/extractor preserves modes | Inspect flags and destination, handle safely |
| Unix umask differs on WSL `C:` | DrvFS/NTFS mount mapping | Check mount options, ACLs, and WSL metadata |
| `touch` keeps old mode on existing file | No new file creation occurred | Test with a new name in an allowed temp area |
| `mktemp` creates `0600` despite `umask 0022` | Tool requests strict mode for safety | Do not assume all tools request `0666` |
| Right mode, yet app still errors `Permission denied` | ACL, UID/GID, SELinux/AppArmor, mount | Inspect multiple permission layers instead of loosening mask |

### 18.2. Observation Tools by Layer

| What you need to know | Common tools | Notes |
| --- | --- | --- |
| Shell umask | `umask`, `umask -S` | Reflects only the **running shell** |
| User and groups | `id` | Appropriate for Unix/Linux |
| Mode and owner | `ls -l`, `stat` | `stat` options differ between GNU/BSD |
| Parent directory permissions | `ls -ld path` | Must examine the entire path |
| Access/default ACL | `getfacl path` | When filesystem/tools support it |
| Service config | systemd unit `UMask=` | Only when using systemd and permitted to inspect |
| MAC layers | System SELinux/AppArmor tools | OS/policy dependent, no single API |
| NTFS rights on Windows | ACL/security properties/`icacls` | Do not treat as POSIX `umask` |
## 19. Worked Practice Exercises

### Exercise 1 — Calculate Mode from `umask 0022`

A program creates a file with mode `0666` and a directory with mode `0777`, with no default ACL.

**Answer:** The file is `0644` (`rw-r--r--`), and the directory is `0755` (`rwxr-xr-x`), because the write bit (`2`) is stripped for group/others.

### Exercise 2 — Calculate Mode from `umask 0077`

**Answer:** From base `0666` and `0777`, new files are typically `0600` and new directories typically `0700`. This suits many private datasets, though you must check ACLs/paths and whether the app actually requests those base modes.

### Exercise 3 — Creation Permissions with `umask 0002`

**Answer:** File `0664` (`rw-rw-r--`), directory `0775` (`rwxrwxr-x`) in the basic model. The group can write, but only if **group ownership, membership, and other permissions** allow it.

### Exercise 4 — What Does `umask 0027` Produce?

**Answer:**

```text
file      0666 & ~0027 → 0640   rw-r-----
directory 0777 & ~0027 → 0750   rwxr-x---
```

Owner can write, group gets read/traverse; others get no permissions from these mode bits.

### Exercise 5 — Why Does `umask 0000` Not Create Executable Files?

A tool creates a regular file with mode `0666`.

**Answer:** The resulting file is `0666`, with no `x` bit. `umask` only **strips** bits; it does not add execute when the program does not request it.

### Exercise 6 — Can Mode `0600` Appear Under `umask 0022`?

**Answer:** Yes. If a tool requests **`0600` at creation**, the result stays `0600` because the mask never adds bits. `mktemp` is an example that commonly selects a strict mode for safe temporary creation.

### Exercise 7 — Is `chmod 600` the Same as `umask 077`?

**Answer:** No. `chmod 600` changes permissions of an **existing object**; `umask 077` sets the mask for **future creations** of the process and children within context. On existing files, changing `umask` does not alter their modes.

### Exercise 8 — Read-Only Check of Current Mask in Bash

**Answer:**

```bash
umask
umask -S
```

Numeric form shows stripped bits. Symbolic form typically shows permitted permissions per class; do not assume regular files automatically get `x`.

### Exercise 9 — Restricting `umask` for a Child Job

**Requirement:** Only the child job should create data with mask `0077`, without changing the calling shell's mask.

**Suggested answer:**

```bash
(
    umask 077
    # my_job
)
```

The subshell gets its own mask; the parent shell keeps its previous mask. The pattern does not run the job if only illustrating the mechanism.

### Exercise 10 — Does `export UMASK=077` Change the Kernel Umask?

**Answer:** No. It creates an environment variable `UMASK`, not the POSIX umask API. Only software written to read that variable could self-adjust; to set process umask in the shell, use the `umask` builtin in the exact process.

### Exercise 11 — Why Does `touch` Not Turn an Old File into `0600`?

**Answer:** If the file already exists, `touch` normally only updates timestamps. Without **new file creation**, `umask` is not reapplied. To observe the mask, create a **new object** in a permitted test area.

### Exercise 12 — Risk of `generate_secret > file; chmod 600 file`

**Answer:** The file may be created with a broad mode, exposing secrets between the two steps or if the script stops before `chmod`. Set a strict mask **before creation**, or use a private-mode/race-resistant file API; never create files at paths controlled by untrusted parties.

### Exercise 13 — `ls -l` Shows `0664`, Yet Teammates Cannot Edit

**Answer:** Check the **file's group owner**, whether the user belongs to that group (`id`), traversal permissions on parent directories, ACL mask/default ACL, and filesystem restrictions. Mode `0664` is only one data point; `umask` does not set group owner.

### Exercise 14 — Does a `2775` Directory Add Group Write to New Files?

**Answer:** Not automatically. `2` is setgid directory, typically affecting **group inheritance**; `umask`/initial mode/ACL still determine group write. A file created with mask `0022` can still be `0644`.

### Exercise 15 — What Is Sticky Bit `1777`?

**Answer:** The `1` in the special digit represents the **sticky bit** on a directory in the Unix model. It restricts deleting/renaming entries inside shared world-writable directories per ownership/permission rules, and **does not automatically make new files secret**.

### Exercise 16 — Parent Directory Has a Default ACL

You compute `0666 & ~0022 = 0644`, yet the newly created file has an ACL and mode different from expected.

**Answer:** On filesystems with POSIX default ACLs (e.g., Linux), children can **inherit ACLs from the parent**; requested mode still caps permissions, yet the simple umask model may not apply directly. Use `getfacl`/`stat` in the real environment rather than assuming the kernel miscalculated.

### Exercise 17 — Why Does `mv` Not Change a File's Mode?

**Answer:** When `mv` performs a rename on the same filesystem, the object can keep its old inode/mode, **bypassing new file creation**. Moving across filesystems can involve copy/delete with different behaviors; check the implementation.

### Exercise 18 — Why Does a Service Create Different Modes Than a User Terminal?

**Answer:** A service has its own launcher and process; systemd can support `UMask=` or the process sets its own mask. A user's `.bashrc` does not govern the service. Identify the **process actually creating the file**, UID/GID, unit config, and parent directory ACL.

### Exercise 19 — Does Windows PowerShell Run `umask 077` to Change NTFS ACLs?

**Answer:** Not under the same contract. Native Windows PowerShell lacks a default built-in POSIX `umask`; NTFS uses DACL/inheritance and Windows security tokens. WSL/Git Bash have separate POSIX/emulation layers, so check filesystem and mount options before applying Unix math.

### Exercise 20 — Designing Sensitive Data Creation in CI

A job running on Linux creates a report file with sensitive contents. It must work reliably even if the runner's `umask` differs from a laptop.

**Suggested answer:**

1. Use a **low-privilege security identity** and an output directory with the right owner/ACL.
2. Set mask `0077` **at the start of the script process** or in a dedicated subprocess, before any creation step.
3. Check which requested mode the file-creating tool uses, and whether post-create `chmod`/ACL runs.
4. Create files at paths not controlled by others; avoid races/symlinks and unexpected existing files.
5. Verify mode `0600` and directory `0700` when appropriate; if using default ACLs, inspect ACLs instead of `ls` alone.
6. Do not print secrets to stdout/stderr, artifacts, or broadly visible logs.
7. Test on the **actual runner/filesystem**, verify unauthorized users are denied, and do not add `sudo` to hide errors.
8. Include clear cleanup/retention and rollback mechanisms, avoiding deletion commands on unverified paths.

## 20. Takeaways

- **`umask` is a mask that strips permissions at creation time**, not a mode assigned directly. Baseline model: `requested_mode & ~umask`.
- **Regular files are typically requested with `0666`, directories typically `0777`**; those are common requested base modes, not guarantees for every API/tool.
- **`0022` → file `0644`, directory `0755`; `0002` → `0664`, `0775`; `0027` → `0640`, `0750`; `0077` → `0600`, `0700`**, in a model without default ACLs/exceptions.
- **`umask` does not add execute bits**, does not alter existing file permissions, and does not fix group ownership. `chmod`, owner/group, setgid directories, and sticky bits each have distinct roles.
- **`umask` is process state**, normally inherited by children; it is not an `export` environment variable. Changing it inside a subshell limits scope; sourcing a script can alter the current shell's mask.
- **Creating with a safe mode from the start** is better than creating broad permissions and running `chmod` afterward due to the exposure window between steps.
- **`mktemp`, `cp -p`, `mv`, archives, and tools with `-m` do not necessarily use `0666`/`0777` base modes.** Never deduce all new files from a single `umask` value.
- **Default ACLs, mount rules, and service identity** can make the final mode differ from simple math. Inspect `id`, `stat`, `ls -ld`, `getfacl`, and the exact creating context.
- **systemd, cron, CI, containers, and `sudo` can set/receive different umasks than a terminal.** One shell startup file does not configure every service on the machine.
- **Windows NTFS ACLs differ from POSIX `umask`**; Windows PowerShell does not have a built-in `umask` like Bash. WSL/Git Bash require checking filesystems and compatibility layers.
- **Low-privilege, verifiable practice:** test in an authorized temporary directory, create new objects, compare actual mode/ACL; avoid bulk permission loosening or deleting unchecked paths.

## References

- [POSIX `umask` utility — The Open Group](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/umask.html): builtin/symbolic mode syntax and process file-creation mask model.
- [Linux `umask(2)` — man-pages](https://man7.org/linux/man-pages/man2/umask.2.html): syscall, inheritance across fork/exec, mode calculation, and default ACL notes.
- [GNU Coreutils manual — File permissions](https://www.gnu.org/software/coreutils/manual/html_node/File-permissions.html): distinguishing mode, `chmod`, and file creation/copy attributes.
- [systemd.exec — `UMask=`](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): umask for service processes managed by systemd.
- [Microsoft Learn — File security and access rights](https://learn.microsoft.com/en-us/windows/win32/fileio/file-security-and-access-rights): how file permissions work on Windows/NTFS.

**Note:** POSIX/Linux, BSD/macOS, WSL, and Windows documentation describe **different models and implementations**. Always verify the shell, filesystem, tools, and existing permissions before turning guidance into real system changes.
