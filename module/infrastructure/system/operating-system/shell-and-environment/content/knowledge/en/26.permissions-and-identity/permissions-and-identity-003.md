# Directory Access Permissions and File Read or Execute Permissions

A script has valid contents, yet `./deploy.sh` reports **Permission denied**. You can see the filename in the directory, yet `cat` cannot read it. A read-only file can still run when invoked as `bash script.sh`, yet fails when run as `./script.sh`. On Windows, a user sees an `.exe` file in Explorer, yet opening it produces **Access is denied**; or an application runs from a personal machine, while a Windows Service or CI agent fails.

These cases illustrate an important principle: **access permissions are checked for the process actually performing the operation, on the exact object and the exact type of operation**. Seeing a filename, reading contents, traversing a path, writing a file, deleting a filename, and executing a program **are not the same permission**.

This lesson is in the **Permissions and Identity** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, where learners master shells, paths, environment variables, pipelines, exit codes, scripts, and processes. The focus here is on file **read and execute permissions**, **directory access permissions**, user/group identities, POSIX and Windows NTFS ACL models, and safe troubleshooting using Bash, PowerShell, and CMD.

> **Safety scope:** default examples only **read permissions** or create an isolated test directory and clean up only the data created. Do not run `chmod -R 777`, do not change owners or ACLs of system directories, and do not elevate privileges or alter service configurations just to test the lesson.

## 1. Four Questions to Ask When Seeing "Permission denied"

Before changing permissions, answer:

1. **Who is running?** Which **process's** account, groups, and effective privileges?
2. **What is it doing?** Listing a directory, traversing a path, reading, writing, creating, deleting, or executing?
3. **Which object is being checked?** The file, each parent directory, the directory containing the file, the executable interpreter, or another resource?
4. **Which mechanism decides?** POSIX mode bits, ACLs, mount options, sandboxing, MAC policy, Windows access token, NTFS/share permissions, or application execution policy?

```mermaid
flowchart TD
    A["Command fails"] --> B["Identity of executing process"]
    B --> C["Operation type: list / traverse / read / write / execute"]
    C --> D["All path components"]
    D --> E["File mode/ACL or NTFS DACL"]
    E --> F["Mount / policy / interpreter / launcher"]
    F --> G{"Has the root cause been verified?"}
    G -->|"No"| H["Read-only diagnostics, do not change permissions"]
    G -->|"Yes"| I["Apply smallest-scope change, test, and rollback"]
```

**Access permissions** are part of a decision chain. No single `chmod +x` or "Run as administrator" fixes every cause.

## 2. User, Group, and Process Identity on Unix-like Systems

On Linux/Unix, every process operates within an identity context comprising relevant IDs and groups. Core concepts:

| Component | General role |
| --- | --- |
| UID | User identifier. |
| GID | Primary group identifier or an associated group. |
| Supplementary groups | Additional groups that can affect access permissions. |
| Real UID/GID | Usually reflects the original identity of the process. |
| Effective UID/GID | Usually participates in permission decisions and allowed operations. |
| Saved IDs, filesystem IDs | Additional details depending on the OS and kernel mechanisms. |
| Root / capabilities | Can hold special capabilities bypassing normal DAC checks, per system policy. |

### 2.1. Checking Current Identity (Read-Only)

On Linux or macOS, common utilities are available:

```bash
id
id -u
id -g
id -nG
```

`id -nG` shows the names of groups recorded for the current session according to the tool's implementation. **Do not assume** adding a user to a group at the system level immediately changes the effective groups of all running processes; existing login sessions or services may retain the previous group set.

When a CI job is run by a runner or a service uses a dedicated account, **that identity** is the one to inspect, not the account you are logged into on your personal terminal.

### 2.2. Permissions Depend on the Process, Not the Terminal Icon

A terminal window is only an interface. If the terminal launches a command under another account, permission checks occur according to the **launched process** and its effective IDs/permissions.

For example, a script may run when you log in interactively, yet fail in cron, a container, or a systemd unit because UID, GID, groups, or filesystem mounts differ.

**Do not default to fixing it by running as root.** Running with higher privileges can mask configuration errors, widen the script's impact, and leave generated files with the wrong owner.

## 3. POSIX Mode: `r`, `w`, `x` for Owner, Group, and Others

Unix-like systems use the traditional **mode bits** model to represent permissions:

- `r`: read.
- `w`: write.
- `x`: execute/search, though its meaning depends on whether the object is a **file** or a **directory**.

Permissions are divided into three classes:

| Class | Symbol | Who belongs to this class? |
| --- | --- | --- |
| Owner / user | `u` | The user recorded as owner of the inode. |
| Group | `g` | The owning group of the object and corresponding members during access checks. |
| Others | `o` | Users not matched by the two classes above in the traditional mode algorithm. |

Example `ls -l` output:

```text
-rwxr-x--- 1 alice developers 1024 Jan 10 10:00 run.sh
```

Reading the first ten characters:

```text
-  rwx  r-x  ---
|   |    |    |
|   |    |    +-- Others: no permissions
|   |    +------- Group: read and execute
|   +------------ Owner: read, write, and execute
+---------------- Object type: "-" is a regular file
```

For a directory, the first character is usually `d`; for a symbolic link, usually `l`. Do not infer the meaning of `x` from the three letters while **ignoring the object type**.

### 3.1. Octal Representation

Each three-bit group has weights:

- `r = 4`.
- `w = 2`.
- `x = 1`.

Examples:

| Octal | Symbolic form | General meaning for a file |
| --- | --- | --- |
| `600` | `rw-------` | Owner read and write. |
| `640` | `rw-r-----` | Owner read/write, group read. |
| `644` | `rw-r--r--` | Owner read/write; other classes read-only. |
| `700` | `rwx------` | Only owner has r/w/x. |
| `750` | `rwxr-x---` | Owner full, group read/execute. |
| `755` | `rwxr-xr-x` | Owner full, group/others read/execute. |

**These are traditional mode permissions, not a guarantee of final access.** Extended ACLs, mount options, policies, effective IDs, and other constraints can make the real outcome differ.

### 3.2. Reading `ls -l` Carefully

```bash
ls -l -- ./run.sh
ls -ld -- ./project
```

- `ls -l` displays metadata of a file or each entry inside a directory.
- `ls -ld` displays the **directory itself**, without trying to list its contents.
- `--` marks end of options in many GNU/BSD implementations, preventing pathnames starting with `-` from being parsed as options.

The column after mode indicates the hard-link count (and other columns are owner/group/size/time/name). A `+`, `@`, or extra character next to the mode can indicate **ACLs or extended metadata**, varying by system.

## 4. File Permissions: Read, Write, Execute

For a **regular file** on POSIX:

| Permission | Primary meaning | What does it not guarantee? |
| --- | --- | --- |
| `r` | Open and read file contents via appropriate access mechanisms. | Does not automatically permit direct execution. |
| `w` | Write/modify file contents if other conditions allow. | Does not automatically permit deleting the filename from the directory. |
| `x` | Permit requesting file execution via appropriate OS mechanisms. | Does not guarantee the file has a valid executable format or available interpreter. |

For example, `-rw-r-----` means:

- Owner can read/write.
- Group can read.
- Others are granted no permissions by traditional mode bits.

This file **lacks the execute bit**, even if its contents are a valid shell script.

### 4.1. Reading a File Is Not the Same as Running a File

```bash
cat -- ./script.sh
```

requests reading contents. Whereas:

```bash
./script.sh
```

asks the shell/kernel to **directly execute** the file at that path. For a normal script, execution also depends on the **interpreter** specified by the shebang and the interpreter's ability to read the script contents.

A file with only `r` is not enough to invoke `./script.sh`. A file with `x` but an invalid format is likewise not guaranteed to run.

### 4.2. Writing a File Is Not the Same as Changing Permissions

A file with `w` allows writing contents under appropriate conditions. Changing mode with `chmod` depends on **ownership/metadata-management rights** or corresponding privileges, not simply having `w`.

A user permitted to write to a shared file is not necessarily allowed to grant themselves the execute bit or change the file's group.

## 5. Directory Permissions: `r` Lists, `x` Traverses, `w` Modifies Entries

This is the most important distinction to remember.

A **directory** holds a mapping from entry names to filesystem objects. Permissions on a **directory** determine whether a process can look up a name, pass through the path, and modify the entry list.

| Directory bit | Primary meaning | Must work together with |
| --- | --- | --- |
| `r` | Read the list of entry names in the directory. | Usually needs `x` to stat metadata/access individual entries. |
| `x` | **Search/traverse**: allows looking up a specific name and passing through the directory in a path. | Permissions on the target object and every parent directory. |
| `w` | Allows modifying the entry list: create, delete, rename per filesystem rules. | Usually requires **`x`** to perform concrete operations. |

### 5.1. Four Easily Confused Cases

| Applicable mode on directory (simplified) | What can be done? |
| --- | --- |
| `r-x` | Can list names and traverse to access entries **if the entry has suitable permissions**. |
| `--x` | Can access a **known name** inside the directory without listing all names. |
| `r--` | Can list names at the directory level, but difficult/unable to stat or open individual entries due to missing lookup. |
| `-wx` | Can create/delete/rename entries under applicable conditions, even without listing all names. |

This table describes **mode bits** in a typical POSIX context; ACLs, the sticky bit, policies, and mounts can add restrictions. Practical `ls` operations may require both `r` and `x` when stat'ing individual entries.

### 5.2. Why Is `x` Needed on **Every Parent Directory**?

To access:

```text
/srv/app/config/settings.json
```

the process must be able to **lookup/traverse** every directory in the path:

```text
/
└── srv
    └── app
        └── config
            └── settings.json
```

Even if `settings.json` allows `r`, missing `x` on `/srv/app` or `/srv/app/config` can cause opening the file to fail.

**The error does not necessarily lie on the final file in the path.** That is why `chmod +r settings.json` may fail to fix "Permission denied".

### 5.3. Listing Differs from Traversing

Suppose a directory allows search (`x`) but not listing (`r`). A process can access a file whose **name is already known** if permissions on the file and other layers allow it, yet cannot list every name in the directory.

This is not "security by hiding filenames": if a filename is guessable, lookup permission can still allow reading. Security design must rely on permissions of **both the directory and the file**, not merely whether names show up in a listing.

## 6. Reading a File Inside a Directory: Simultaneous Conditions

In the typical POSIX DAC model, to read a file:

1. The process must **traverse** all parent directories in the path.
2. The target file must grant **read** permission matching the process identity.
3. Access must not be blocked by ACLs, policies, mounts, sandboxes, or other additional mechanisms.
4. The file must still exist and the open operation must succeed at execution time.

Model:

```text
Directory A (x)  -> Directory B (x) -> File (r)
               all require the right process context
```

Lacking `r` on the final directory **does not necessarily** block reading a file with a **known name** inside, if `x` is present and the file grants `r`. Conversely, having only `r` on the directory without `x` may allow seeing names while failing to open that file.

### 6.1. Inspecting Each Component

On Linux, the `namei` tool is available (not present on every Unix/macOS):

```bash
namei -l -- /srv/app/config/settings.json
```

It can display the chain of directories, owner/group, and mode per component. This is a **path diagnostics** helper; it does not prove final effective access when ACLs/MAC/mounts apply.

When `namei` is unavailable, use `ls -ld` **on directories you are permitted to observe**; do not probe sensitive paths outside your work scope.

## 7. Creating, Deleting, and Renaming: Permissions on the **Directory**, Not Just the File

A common mistake is thinking "to delete a file you must have `w` on the file itself".

In traditional POSIX, the **unlink** operation removes a name from a directory. The permissions typically governing this operation are **`w+x` on the directory containing the entry**, not necessarily `w` on the file's contents.

Example:

```text
drwxrwx---   project/
-r--r-----   project/report.txt
```

If a process has permission to **modify entries of `project/`** and is not blocked by sticky bit/ACL/policy, it can delete the name `report.txt` even though the file itself lacks the write bit. Similarly, rename permission depends on the source/target directories and filesystem conditions.

### 7.1. Can a Read-Only File Be Deleted?

**Yes, possibly**, in cases where the parent directory permits unlinking and no other constraint applies. Therefore:

- `chmod 444 file` is **not** full protection against file deletion.
- Looking only at the file's mode does not explain every `rm Permission denied`.
- Inspect the mode/ACL of the **parent directory**, the sticky bit, and process permissions.

**Do not try deleting real files to test this.** If practicing is needed, use only a temporary directory you created yourself, with an explicit file list and scoped cleanup.

### 7.2. What Permissions Are Needed to Create a File?

Typically, a process needs **`w+x` on the target directory**, along with filesystem/mount permissions and policies. The permissions of the resulting file then depend on **requested mode, `umask`, default ACL**, and other rules.

Do not confuse "allowed to create a file in a directory" with "allowed to write to every other file in the directory".

## 8. `chmod`: Changing Mode Within Permitted Scope

`chmod` changes the POSIX permission mode of a file/directory when the process has corresponding **metadata modification rights**.

Clear symbolic form:

```bash
chmod u+x -- ./script.sh
```

This means **add execute for the owner** of `script.sh` if permitted. It does not add `r`, does not guarantee the script has a valid shebang, and does not alter parent directory modes.

Some forms:

| Command (illustrative only) | Meaning |
| --- | --- |
| `chmod u+x file` | Add execute for owner. |
| `chmod g+r file` | Add read for group. |
| `chmod o-r file` | Remove read for others. |
| `chmod u=rw,g=r,o= file` | Explicitly set all three permission classes on a file. |
| `chmod u=rwx,g=rx,o= dir` | Owner full; group read/search; others no permission. |
| `chmod 600 file` | Owner read/write; other classes have no mode permissions. |
| `chmod 700 dir` | Owner read/write/traverse; other classes have no mode permissions. |

**Do not run this table on important files/directories as a test.** Use a temporary file you own and check before/after.

### 8.1. Why Is `chmod 777` a Dangerous "Fix"?

`777` grants `rwx` to owner, group, and **others** in mode bits. On a directory, that means other users may gain permission to **create, rename, and delete entries**, subject to other control layers. On an executable, it can allow untrusted users to **modify contents and let someone else run it**.

Overly broad grants can turn a small configuration issue into a risk of data tampering/deletion or executing modified code.

**Do not use `chmod -R 777` to resolve Permission denied.** Recursive chmod can also:

- Change modes of files that should not be executable.
- Expose configs/secrets.
- Change the semantics of shared directories.
- Affect unintended symlinks/paths or metadata.
- Break contracts of services, build tools, repositories, and deployments.

### 8.2. `chmod 755` Is Not the Default for Every File

`755` is often suitable for **directories or intentionally public executables** on some systems. For data files containing configs/secrets, granting execute to group/others makes no sense and granting read to others can be dangerous.

Use the **minimum permission required for the operation**, rather than copying one number across an entire directory tree.

## 9. Safe POSIX Experiment: Two Object Types in a Temporary Directory

This example is for Bash on Linux/macOS with `mktemp`, `chmod`, `ls`, `rm`, `rmdir`, and `/bin/sh`. It runs **inside a subshell**, creates its own private directory, writes only two files inside it, and removes only those two created files.

```bash
(
  set -eu
  umask 077

  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -f -- "$demo_dir/data.txt" "$demo_dir/run.sh"; rmdir -- "$demo_dir"' EXIT

  printf 'sample data\n' > "$demo_dir/data.txt"
  printf '#!/bin/sh\nprintf "script ran\\n"\n' > "$demo_dir/run.sh"

  printf 'Directory metadata:\n'
  ls -ld -- "$demo_dir"

  printf 'Initial file modes:\n'
  ls -l -- "$demo_dir/data.txt" "$demo_dir/run.sh"

  printf 'Run as a script passed to interpreter:\n'
  /bin/sh "$demo_dir/run.sh"

  chmod u+x -- "$demo_dir/run.sh"

  printf 'After granting owner execute:\n'
  ls -l -- "$demo_dir/run.sh"

  printf 'Direct execution:\n'
  "$demo_dir/run.sh"
)
```

Expected observations:

- `mktemp -d` creates a private directory, typically not opening permissions to others.
- `umask 077` makes newly created files stricter, typically `600`, and directories typically `700` in the standard mode model.
- `run.sh` is initially **readable** by owner but **lacks the execute bit**.
- `/bin/sh "$demo_dir/run.sh"` can run because the interpreter **reads the file contents**; it does not require the file itself to have the `x` bit as a directly executed binary.
- After `chmod u+x`, `"${demo_dir}/run.sh"` is requested for direct execution via shebang.
- `trap EXIT` attempts to clean up the exact two files and test directory.

**Limitations:** the script sets `umask` inside a **subshell**, leaving the parent shell's umask unchanged. Cleanup is not guaranteed if the process is forcibly killed or power fails. Specialized tools or filesystems can alter behavior. Never replace `demo_dir` with a user-supplied path or a directory containing real data.

### 9.1. Read Tests vs. Execute Tests

After creating the two files in the example, you can add **read-only** tests inside the same subshell:

```bash
test -r "$demo_dir/run.sh" && printf 'Readable\n'
test -x "$demo_dir/run.sh" && printf 'Executable\n'
test -d "$demo_dir" && printf 'Directory exists\n'
```

`test` reflects conditions per shell/OS rules, yet **does not guarantee** subsequent file opens or executions will succeed. Files and permissions can change between check and use, or another control layer can intervene.

## 10. Running a Script by Path vs. Passing the File to an Interpreter

Consider three Bash commands:

```bash
./job.sh
bash ./job.sh
sh ./job.sh
```

They are **not completely equivalent**.

### 10.1. `./job.sh`: Requests Direct File Execution

The shell asks the OS to execute the path `./job.sh`. Succeeding requires checking:

- Traverse permission on directories containing the file.
- Relevant execute bit/ACL on the file.
- Valid executable format or supported shebang.
- The interpreter specified by the shebang **exists and is accessible**.
- The interpreter can read the script contents under applicable execution mechanisms.
- Mount options and policies do not block the operation.
- Script syntax matches the actual interpreter.

On many Linux systems, if the file lacks `x`, direct execution returns **Permission denied**, even if the file is readable.

### 10.2. `bash ./job.sh`: Bash Reads Contents as Data

This command **executes the `bash` program**, then passes the script's pathname for Bash to open/read. Typically, the script file needs **read permission** and parent directories need traverse; the file itself **does not necessarily need the execute bit**.

This does not mean read permissions, sandboxes, or directory permissions can be bypassed. Nor does it make an untrusted file safe: the interpreter still **runs the commands inside the file** with current privileges.

### 10.3. `sh` and `bash` Are Not Synonymous

On many systems, `/bin/sh` may point to `dash` or another shell; `bash script.sh` and `sh script.sh` may parse syntax differently.

If a script uses arrays, `[[ ... ]]`, or Bash-only features, `sh script.sh` can fail even when the file is readable. **Do not treat every script execution error as a permission error.**

### 10.4. Missing Shebang Interpreter or CRLF

The top of a file often looks like:

```bash
#!/usr/bin/env bash
```

If the interpreter path does not exist, or the shebang contains `\r` from mishandled CRLF line endings, the script may report **interpreter not found**, **bad interpreter**, or **No such file or directory**, even when the file has `x`.

How to check: inspect bytes/line endings, the interpreter path, and the mode **of the interpreter itself**, rather than blindly elevating permissions on the script.

## 11. `PATH`, Command Lookup, and Access Permissions

When typing:

```bash
mytool
```

the shell searches using its command resolution rules (alias/function/builtin/PATH) and may inspect entries in `PATH` to locate an executable.

However, to run a program found in a directory, the process needs **traverse** permission on the path and appropriate **execute** permission on the file, along with other conditions.

### 11.1. "In `PATH`" Does Not Guarantee Callable

Suppose a directory is added to `PATH`:

```text
/home/alice/bin
```

If the process cannot traverse `/home/alice` or `/home/alice/bin`, having the executable at that exact path may still not allow invoking it. Some lookup tools display the pathname, while execution later hits ACL/mount/policy denials.

**Read-only** diagnostics:

```bash
printf 'PATH=%s\n' "$PATH"
command -v mytool
type -a mytool
```

`type -a` is a Bash feature; `command -v` can return aliases/functions/builtins, not only native executables. If `mytool` is absent on the machine, the example simply prints not-found status.

### 11.2. Do Not Put Directories Writable by Others at the Front of `PATH`

If untrusted users can **write an executable file into a directory at the front of `PATH`**, they can plant a similarly named program that your process unintentionally runs.

For sensitive tasks:

- Use a **specific, verified executable path**.
- Check owner/permissions of directories in the path.
- Avoid `PATH` entries containing untrusted directories.
- Do not run commands with high privileges based solely on an unqualified name.
- Do not assume shell quoting prevents an executable from being substituted.

## 12. File and Directory Diagnostic Commands on Linux

The following tools are primarily for **observation**.

| Command | What to inspect | Notes |
| --- | --- | --- |
| `id` | UID/GID/groups of the running process. | Process account may differ from interactive user in CI. |
| `ls -l -- file` | Mode, owner/group, and file metadata. | Does not automatically evaluate ACLs/MAC. |
| `ls -ld -- dir` | Mode **of the directory**. | Does not list child files. |
| `stat -c '%A %a %U %G %n' file` | Symbolic/octal mode, owner, group on **GNU/Linux**. | BSD/macOS use different `stat` options. |
| `namei -l -- /a/b/file` | Path components on systems with `namei`. | Not always available on macOS. |
| `getfacl -p -- file` | POSIX ACL when tool/filesystem supports it. | May not be installed, and output depends on permissions. |
| `findmnt` / `mount` | Mount options when diagnosing `noexec`, `ro` on Linux. | Does not alter mounts. |
| `test -r`, `test -w`, `test -x` | Read/write/execute status per test at that instant. | Does not eliminate races/policies. |

### 12.1. GNU `stat` and BSD `stat` Have Different Syntax

On Linux with GNU coreutils:

```bash
stat -c '%A %a %U %G %n' -- ./job.sh
```

On many macOS/BSD systems:

```bash
stat -f '%Sp %OLp %Su %Sg %N' ./job.sh
```

Format specifiers differ across `stat` implementations, so check `stat --help` or `man stat` on the actual system rather than copying `-c` from Linux to macOS and assuming the file lacks permissions.

### 12.2. Looking for ACL Indicators Next to Mode

Some `ls` implementations show a `+` sign after the mode group when extended ACLs exist, or `@` for extended attributes depending on the system. This is a **hint**, not a full explanation of effective access.

If a path has ACLs or special mounts, use dedicated tools rather than relying solely on the string `rwxr-x---`.

## 13. `umask`: Creation-Time Mode, Not Permissions of Existing Files

`umask` is a **permission mask** affecting modes at **new file/directory creation**, per syscall and filesystem mechanisms.

On typical POSIX systems:

- New files are usually requested by programs with a maximum mode of `0666`, so they **do not receive the execute bit automatically**.
- New directories are usually requested with a maximum mode of `0777`.
- `umask` strips specified bits from the requested mode.
- Default ACLs or custom program/filesystem logic can affect the final result.

Examples:

| `umask` | Typical new file when requesting `0666` | Typical new directory when requesting `0777` |
| --- | --- | --- |
| `022` | `0644` | `0755` |
| `027` | `0640` | `0750` |
| `077` | `0600` | `0700` |

These are **traditional mode examples**, not guarantees for every program or default ACL.

### 13.1. Viewing `umask`

```bash
umask
umask -S
```

`umask -S` displays symbolic form in supporting shells.

### 13.2. Change `umask` Only in a Test Subshell

```bash
(
  umask 077
  printf 'Umask in this subshell: '
  umask
)
```

Once the subshell exits, the parent shell's `umask` is unaffected by the change inside.

### 13.3. Why Is `umask 000` Not a "Fix for Permission Denied"?

`umask 000` can cause **newly created files/directories to receive broader permissions**, yet it does not change old files' permissions and can expose new data to other users. Do not weaken protection for the entire session to avoid granting proper permissions to a file.

## 14. Extended ACLs: Mode Bits Are Only the Beginning

An **Access Control List (ACL)** describes permissions more granularly than owner/group/others. On Linux, POSIX ACLs typically add entries for named users/groups and a mask.

Example reading ACLs on systems with `getfacl`:

```bash
getfacl -p -- ./project
```

ACL output may contain lines such as:

```text
user::rwx
user:bob:r-x
group::r-x
mask::r-x
other::---
```

General meaning:

- `user::`: permissions for owner.
- `user:bob:...`: entry for a specific user.
- `group::`: owning group permissions, subject to ACL mask.
- `mask::`: caps effective permissions of multiple named user/group entries and owning group.
- `other::`: permissions for the others class.

**Do not read `ls -l` and assert there are no ACLs.** With extended ACLs, the displayed group characters in the mode can reflect the **ACL mask** rather than directly the owning group permissions as beginners expect.

### 14.1. Default ACLs for New Entries

On filesystems supporting POSIX ACLs, a directory can have a **default ACL** so new files and subdirectories **inherit ACLs upon creation**. Thus two processes with identical `umask` can still create files with different effective permissions if the target directory has a default ACL.

When debugging a new file "created with unexpected permissions", check all of:

- Mode requested by the program at creation.
- `umask` of the process.
- Default ACL of the parent directory.
- Group ownership rules and mount/filesystem behavior.

### 14.2. Do Not Modify ACLs Yourself for a "Quick Test"

Commands like `setfacl -m` or `setfacl -b` actually **modify access policies**. They can accidentally grant permissions to others or delete organization-managed entries.

This lesson uses `getfacl` for **observation**. Modifying real ACLs requires identifying the system owner, least privilege, ACL backup, and rollback.

## 15. Sticky Bit, Setgid Directories, and Special Bits

Beyond `rwx`, POSIX has special bits to recognize when reading modes.

### 15.1. Sticky Bit on Shared Directories

Directories like `/tmp` on many systems have a mode close to:

```text
drwxrwxrwt
```

The `t` represents the sticky bit together with execute under corresponding display rules.

In a directory with the sticky bit, a user with `w+x` **cannot by default delete or rename another user's entries**, because file/directory ownership and system conditions are also checked.

Therefore, the rule "having `w+x` on a directory lets you delete any file" has **important exceptions**: the sticky bit and ACL/policy.

### 15.2. Setgid on Directories

A directory with the **setgid bit** typically causes new items created inside it to receive their group according to directory inheritance rules rather than solely the process's primary group. This is useful for team working directories.

Part of the mode may look like:

```text
drwxrws---
```

The `s` in the group execute position relates to setgid and execute accordingly. Designing a shared directory requires considering **group membership, setgid, `umask`, default ACL, and sticky bit**; a single `chmod g+w` command is rarely sufficient.

### 15.3. Setuid/Setgid on Executables Is Not a "Permission Fix"

Setuid or setgid bits on an executable can affect effective identity during execution under OS conditions. This is a sensitive feature and can be restricted by filesystem/mount/security policy.

**Do not set setuid/setgid on scripts or executables to fix file read/execute errors.** Doing so can introduce privilege escalation risks and is not supported for scripts in the way beginners often assume.

## 16. Mount Options and Other Policies Can Block Operations

POSIX mode bits are not the only control layer. Other factors include:

- **`noexec`**: mount option that can prevent direct execution of files on that filesystem per system rules.
- **`ro` (read-only)**: blocks write operations at the mount level.
- **POSIX ACLs**: finer-grained permissions than traditional mode bits.
- **SELinux, AppArmor, or other MAC**: security policies can deny access even when mode bits allow it.
- **Container sandboxes/namespaces**: processes can see different paths, identities, or mounts than the host.
- **NFS/SMB**: server permissions, user/group mapping, and network authentication can additionally govern access.
- **Filesystem attributes**: specialized attributes like immutable can block modification/deletion.

### 16.1. `noexec`: Has `x` Yet Still Cannot Run

For example, a file has mode `755` and a traversable path, yet sits on a `noexec` mount. Direct execution can be blocked even though `ls -l` shows `x`.

**Do not change mount options yourself to fix errors on shared machines.** Ask why that mount was configured `noexec` and whether the tool/script belongs in a location where execution is permitted.

For scripts **read by an interpreter** (`bash /path/script.sh`), behavior can differ from direct execution because the OS executes **the interpreter elsewhere** and the interpreter reads the script file. Thus `noexec` is **not a sandbox blocking all script code**; security policies must rely on multiple layers.

### 16.2. "File Has `x`" Does Not Guarantee Valid Format

Even if the filesystem allows it, the OS can report an executable format error if the file is not a valid binary or is a script without a handled interpreter/shebang. Shells may have contextual fallbacks, so **read the exact error message and exit code**, rather than concluding it is a permission error.

## 17. Windows Uses Access Tokens and ACLs, Not the Same Three `rwx` Sets

On Windows, NTFS file/directory permissions are typically expressed via a **security descriptor** and **DACL** (*Discretionary Access Control List*). Access checks use information from the process's **access token**: user SID, group SIDs, privileges, and applicable restriction states.

Key concepts:

| Windows component | Role |
| --- | --- |
| **User SID** | Security identifier of the account. |
| **Group SIDs** | Groups and associated attributes in the token. |
| **Access token** | Process/thread security context used in access checks. |
| **DACL** | List of ACEs controlling allow/deny for an object. |
| **ACE** | Entry for a principal and a specific set of rights. |
| **Inheritance** | Permissions from a parent directory can be inherited per ACL rules. |
| **UAC/elevation** | Can affect tokens and how administrative account privileges are used. |
| **Share permissions** | An additional permission layer when accessing over SMB network shares. |

**Do not mechanically translate** `chmod 755` into an `icacls` command expecting identical effects in every respect. The Windows model has its own rights and combination rules.

### 17.1. Viewing Windows Identity of a Process

In CMD or PowerShell on Windows:

```bat
whoami /user
whoami /groups
```

These are **read-only** commands for observing the SID and groups of the running context. Output can expose domain names, internal groups, or SIDs; do not post raw tables into public issues without redacting data.

Note that processes running as a Windows Service, Scheduled Task, or CI runner can use a different account/token than the user opening the terminal.

### 17.2. Being File Owner Does Not Mean "Immediate Full Permissions"

Ownership and the right to modify DACLs have a special relationship in the Windows model, yet **you should not infer that the owner always has read/write/execute rights on every file regardless of ACLs and policies**. Effective access depends on DACL, token, active privileges, share permissions, and other restrictions.

Similarly, a user belonging to the Administrators group does not mean **every normal process** of that user runs with a full token or has the same effective access as an elevated process.

## 18. Windows: Read, Read & Execute, List Folder, Traverse, Modify, Delete

In Windows **Properties → Security** or ACL tools, you commonly see high-level permission names:

| Permission / permission group | General meaning | Things to note |
| --- | --- | --- |
| **Read** | Read data/attributes per specific rights. | Does not guarantee executing the file. |
| **Read & execute** | Combines read and execute/traverse rights per object type. | Does not permit writing or editing ACLs just because RX is present. |
| **List folder contents** | List entries in a directory per corresponding rights. | Does not mean reading target file contents. |
| **Traverse folder / execute file** | Right with different meanings for directory vs. file objects. | Windows has **bypass traverse checking** via a privilege in many accounts/tokens. |
| **Write** | Write operations per granted rights set. | Not necessarily equivalent to Modify. |
| **Modify** | Read/write/execute and certain modify/delete operations per specific rights. | Subject to deny ACEs, inheritance, and other conditions. |
| **Delete** | Right to delete the object; can also involve delete child rights on the parent. | Do not reduce to "file is writable". |
| **Full control** | Very broad rights set, including editing ACLs/ownership conditionally. | Should not be granted if only read/execute is needed. |

UI labels are **permission groups**; effective access must evaluate specific ACEs. Directories also have lookup/list/traverse rights, though typical Windows tokens hold **SeChangeNotifyPrivilege** for *bypass traverse checking*: therefore you cannot apply the POSIX rule "missing `x` on one parent directory definitely blocks access" verbatim to all NTFS traversal.

### 18.1. Seeing a File in Explorer Does Not Guarantee Reading It

A user may be able to list filenames via the directory yet lack permission to read file data, or be denied when accessing via a share. Windows also has application/security policies outside NTFS ACLs.

If Explorer can view a file while another program reports Access denied, compare the **process identity, token, path, and actual access method** of both programs.

### 18.2. Read-Only Attribute Differs from NTFS ACL

Windows has a file **Read-only** attribute, which is not the full NTFS permission table. Clearing the read-only attribute does not grant **Write** permission when the DACL denies it, and granting a Modify ACE does not ensure every application ignores the attribute.

**Do not treat unchecking Read-only in Properties as a standard fix for Access denied.**

## 19. Reading ACLs on Windows with PowerShell and `icacls`

The commands below are **read-only** on metadata; they do not grant/revoke permissions.

### 19.1. PowerShell `Get-Acl`

On Windows, for a path you are permitted to inspect:

```powershell
$path = 'C:\Example Folder\report.txt'

if (Test-Path -LiteralPath $path) {
    $acl = Get-Acl -LiteralPath $path

    $acl | Select-Object Owner, AccessToString
}
```

The path is illustrative and not guaranteed to exist. `Get-Acl` can fail when the account lacks permission to read the security descriptor or the actual path differs. `Test-Path` returns path-check status, **does not prove permission to read contents**, and does not eliminate changes to the path afterward.

### 19.2. CMD or PowerShell with `icacls.exe`

In Windows CMD:

```bat
icacls "C:\Example Folder\report.txt"
```

In PowerShell:

```powershell
& icacls.exe 'C:\Example Folder\report.txt'
```

`icacls` typically displays symbols such as:

| Common symbol | General meaning |
| --- | --- |
| `(F)` | Full control. |
| `(M)` | Modify. |
| `(RX)` | Read & execute. |
| `(R)` | Read. |
| `(W)` | Write. |
| `(I)` | Inherited ACE. |
| `(OI)` | Object inherit: can inherit to files. |
| `(CI)` | Container inherit: can inherit to directories. |

**Reading an ACL does not mean you can deduce effective rights from a single line.** Allow/deny, inheritance, ACE ordering, group SIDs, and tokens all participate in access checks.

### 19.3. `icacls /grant`, `/deny`, `/remove` Are Write Operations

This lesson does not require running them. A wrong command can:

- Grant overly broad permissions on directories containing code.
- Remove permissions from service accounts.
- Alter inheritance and child file permissions.
- Lock out the very administrative account in use.
- Break permissions on shared data.

When real ACL edits are required, identify the principal, minimum rights, file/folder scope, inheritance, and recovery plan per administrative procedures.

## 20. Safe Windows Experiment: Creating a Private File and Reading ACL Only

This example is for Windows PowerShell without altering User/Machine rights or organizational ACLs. It creates a random directory inside the temporary folder, creates a text file, inspects metadata, and cleans up only the created directory.

```powershell
$demoDir = Join-Path ([IO.Path]::GetTempPath()) `
    ('permission-demo-' + [Guid]::NewGuid().ToString('N'))

New-Item -ItemType Directory -Path $demoDir -ErrorAction Stop |
    Out-Null

try {
    $demoFile = Join-Path $demoDir 'note.txt'
    $utf8 = New-Object System.Text.UTF8Encoding($false)

    [IO.File]::WriteAllText($demoFile, 'Hello', $utf8)

    Get-Item -LiteralPath $demoFile |
        Select-Object FullName, Length, Attributes

    Get-Acl -LiteralPath $demoDir |
        Select-Object Owner, AccessToString

    & icacls.exe $demoFile
}
finally {
    Remove-Item -LiteralPath $demoDir -Recurse -Force `
        -ErrorAction SilentlyContinue
}
```

**Limitations and conditions:**

- Run only on **Windows** where `icacls.exe`, `Get-Acl`, and write access to the temp directory are available.
- The directory name is randomly generated by code; do not replace `$demoDir` with another directory.
- The script **does not grant/deny ACLs**; it only reads the ACL applied by the system to the new file.
- `Remove-Item -Recurse` should only be used when certain this is the demo-owned directory; `finally` does not guarantee cleanup on every form of process termination.
- If the path is replaced by another actor during execution, stop and inspect rather than continuing to delete blindly.
- Do not post ACL outputs containing internal account/group names publicly.

### 20.1. Why Does the Script Not Use `Set-Acl`?

The learning goal is **observing permissions**, not modifying security descriptors. In enterprise environments, `Set-Acl` is not a "harmless" command; it can affect many accounts and inherited permissions.

Before modifying real ACLs, always determine the **desired state** and **owner**, rather than assuming an `(RX)` line is missing rights and needs `/grant F`.

## 21. Running `.exe`, `.cmd`, and `.ps1` on Windows Does Not Use the Same Check Set

### 21.1. Executable `.exe`

An `.exe` running on Windows is subject to Windows access checks and applicable security policy layers, such as AppLocker/Windows Defender Application Control (WDAC), antivirus, or organizational policies. Being able to list/read the file does not guarantee creating an executable process is allowed.

If an `.exe` has an ACL permitting execution yet is blocked by policy, **modifying the NTFS ACL is not the right fix**.

### 21.2. Batch `.bat` / `.cmd`

When running batch files via CMD, `cmd.exe` is the interpreter reading/processing the batch contents. File read permission, path traversal rights, policy, and how CMD is launched all matter. **Do not model a batch file as a POSIX ELF binary needing only an `x` bit**; Windows does not use a `chmod rwx` triad for `.cmd` the way Linux does.

Example from CMD:

```bat
call ".\trusted-task.cmd"
```

Use only when the file **actually exists and is trusted**. `call` handles batch-to-batch control flow; it **does not elevate privileges** and does not bypass ACLs.

### 21.3. PowerShell `.ps1`

In PowerShell:

```powershell
& '.\trusted-task.ps1'
```

requires PowerShell to be able to read the file and scripts to be permitted under applicable policy, along with filesystem permissions and other restrictions. Windows PowerShell and PowerShell 7+ may differ in modules/runtime, yet `&` is **not an elevation request**.

Windows also has **PowerShell execution policy**, which can be viewed:

```powershell
Get-ExecutionPolicy -List
```

Execution policy **differs from ACLs** and is **not a comprehensive security boundary**. Do not run `Set-ExecutionPolicy Bypass` yourself just because a script errors; verify the source, signature, and organizational policy.

### 21.4. `Run as administrator` Is Not a Substitute for Permission Analysis

Elevation can change the token and access capability, yet also causes commands to operate with broader privileges. If a script has a path bug or wildcard bug, the impact can increase sharply.

Principle: **read the error → identify process identity → inspect the exact ACL/policy → apply the smallest-scope fix**, instead of defaulting to running elevated.

## 22. NTFS ACLs, Network Share Permissions, and Effective Access

A file on a UNC path such as:

```text
\\server\share\folder\report.csv
```

can be subject to **at least two check layers**:

1. **Share permissions** at the SMB share level.
2. **Filesystem permissions/NTFS ACL** on the server.

Effective access over a share depends on **both**, along with identity/trust/network authentication and relevant policies. A file ACL showing `(M)` does not guarantee writing over the share if the share only grants Read.

### 22.1. Why Does Local Access Work While UNC Access Is Blocked?

Possibilities:

- Share permissions differ from NTFS DACL.
- The token or credentials used to access the server differ from the local account.
- Domain groups are not present in the token/session.
- The file is locked or application policy intervenes.
- Host/network/share unavailability, not necessarily an ACL issue.

**Do not modify Machine permissions or client-side file ACLs** to fix a server-side share issue before pinpointing where the check actually occurs.

### 22.2. Services and CI Runners Have Different Identities

A Windows Service running under LocalSystem, NetworkService, or a domain service account will have a different access token from an interactive user. A CI runner may also run as a service and lack a user session's mapped drives.

When a job fails:

- Check the **actual account of the service/agent**.
- Identify whether the path is local, UNC, or a mapped drive.
- Verify effective access for the exact account and share.
- Grant least privilege via the owner's workflow.
- Do not use "Everyone: Full control" just to make the job pass.

## 23. WSL, Containers, and Combined Filesystems

In WSL, on the same Windows machine, Linux processes have UIDs/GIDs and POSIX mechanisms. However, filesystems mounted from Windows (such as `/mnt/c/...` paths in typical configurations) also involve **permission mapping and NTFS ACL behavior**.

### 23.1. Do Not Treat `chmod` Inside WSL as Full Control Over NTFS

Depending on DrvFS mount options and metadata, `chmod` in WSL can:

- Present inferred POSIX modes.
- Store mode metadata when configuration allows.
- Still remain constrained by ACLs and permissions of the corresponding Windows account.

Therefore, a file appearing as `rwxrwxrwx` inside WSL **does not mean** another process's Windows access token has full control on NTFS.

### 23.2. Containers Have Separate Identities and Mounts

A process inside a container can run with its own UID/GID, user namespace, or bind mount with owner/mode different from the host. `ro`/`noexec` mounts, host policies, and host ACLs can still govern the outcome.

If a container reports Permission denied, do not `chmod -R` the host volume. First determine the process identity **inside the container**, mount options, UID mapping, and data ownership.

## 24. Diagnosing "Permission denied" on Linux in Order

Suppose:

```bash
./tools/report.sh
```

cannot run.

### Step 1 — Identify the Real Error

Record stderr and the exit status. Bash typically returns status **126** for a command found but not executable, and **127** when a command is not found in common cases.

**126/127 are only shell hints**, not absolute kernel classifications: a missing interpreter, invalid file format, different shell, or launcher can yield different messages/codes. Do not deduce solely from exit code.

### Step 2 — Check Identity

```bash
id
```

If a service/CI runs as a different user, check **in the exact failing environment**.

### Step 3 — Check If the File Exists and Its Mode

```bash
ls -l -- ./tools/report.sh
```

If the file lacks `x`, that can be the cause when using `./tools/report.sh`. Yet it is **not enough to conclude**.

### Step 4 — Check Parent Directories

```bash
ls -ld -- . ./tools
```

On Linux with `namei`:

```bash
namei -l -- ./tools/report.sh
```

Missing traverse on a parent directory can prevent opening the file even with permissions on the file.

### Step 5 — Check ACLs, Mounts, Shebang

```bash
getfacl -p -- ./tools/report.sh
```

only when `getfacl` is available and you are permitted to inspect. If mode and ACL look right, inspect `noexec` mounts, symlink targets, the interpreter in the shebang, line endings, and MAC policies.

### Step 6 — Limited Behavioral Test

If the file is a **trusted script**, you can compare direct execution against passing it to an interpreter in a test environment; do not run unverified scripts just to "see if it works".

```bash
# Descriptive only; do not run on untrusted scripts.
# ./tools/report.sh
# bash ./tools/report.sh
```

If `bash script.sh` runs while `./script.sh` does not, that is a **clue** pointing toward execute bit, mount/shebang, or direct execution mechanisms. Verify further rather than running `chmod 777`.

### Step 7 — Minimal Fix and Re-verify

If you own the file, have inspected its contents, and **truly need** direct execution:

```bash
# ONLY RUN ON A FILE YOU OWN AND HAVE VERIFIED.
# chmod u+x -- ./tools/report.sh
```

If the issue stems from a parent directory or job ACL, the owner/admin must fix the **exact object** and re-verify. Do not run recursively, do not grant permissions to everyone, and do not alter intentionally enforced security layers.

## 25. Diagnosing File Read Errors: File, Directory, or Application?

Suppose:

```bash
cat ./data/input.txt
```

reports **Permission denied**.

Check:

1. `id`: process identity.
2. `ls -ld . ./data`: do parent directories allow traverse?
3. `ls -l ./data/input.txt`: does the file grant `r` to the applicable class?
4. `getfacl` ACL if supported.
5. Mounts, NFS/SMB server permissions, and relevant policies.
6. Symlink/reparse target if the path is a link.
7. Does the file exist and remain unchanged between check and open?

**A data file does not need the execute bit** to be read. Running `chmod +x input.txt` does not fix a missing `r` and unnecessarily marks the file as executable.

### 25.1. `test -r` Does Not Replace Actually Trying to Open

```bash
if [ -r "$file" ]; then
  printf 'Appears readable\n'
fi
```

is a quick check, yet afterward the file can change permissions, disappear, or be swapped via symlink. In production programs, **attempt the actual open/read and handle errors** rather than pre-checking and assuming subsequent use is safe.

This is also known as a **TOCTOU** (*time of check to time of use*) risk.

## 26. Diagnosing Windows "Access is denied" at the Right Layer

When an `.exe`, `.cmd`, or `.ps1` file fails to run, suggested order:

1. **Which process failed?** Windows Terminal, PowerShell 5.1/7+, CMD, scheduled task, or service?
2. **Which account/token?** `whoami /user`, `whoami /groups` in the exact context.
3. **What is the real path?** Local NTFS, UNC share, mapped drive, OneDrive/sync folder, or mounted filesystem?
4. **What does the ACL read show?** `Get-Acl` or `icacls` on permitted paths.
5. **What allow/deny/inheritance is in the DACL?** Which groups in the token are involved?
6. **Are share permissions involved?** If using UNC, check permissions on the server.
7. **What file type is it?** `.exe` directly, `.cmd` via CMD, `.ps1` via PowerShell?
8. **Is execution policy or application control active?** AppLocker/WDAC/antivirus/signatures if applicable.
9. **Was the file locked, replaced, or moved?** Do not blame every error on ACLs.
10. **What is the smallest fix?** Exact principal, exact right, exact scope, with rollback.

If an application runs when **elevated** yet fails when non-elevated, that is evidence of a token/permission/policy difference—**it does not mean all of production should run as admin**.

### 26.1. `Test-Path` Is Not Enough to Conclude Access

PowerShell:

```powershell
Test-Path -LiteralPath '.\report.txt'
```

can report path observation status in the current context. Yet the result **does not prove** you can open the file to read, execute contents, write, or delete; the path can also change right after the check.

For an actual read operation:

```powershell
try {
    $data = Get-Content -LiteralPath '.\report.txt' `
        -ErrorAction Stop

    'Read operation completed'
}
catch {
    "Read failed: $($_.Exception.Message)"
}
```

Use only with **files you are permitted to read**. Do not print `$data` if it may contain secrets; the sample only tests the operation without modifying permissions.

## 27. Comparing POSIX and Windows for the Same Goal

| Goal | Linux/Bash/POSIX | Windows/PowerShell/CMD |
| --- | --- | --- |
| View process identity | `id`, `id -nG`. | `whoami /user`, `whoami /groups`. |
| View file permissions | `ls -l`, `stat`, `getfacl`. | `Get-Acl`, `icacls`. |
| View directory permissions | `ls -ld`, `getfacl`. | Folder ACL, inheritance, security descriptor. |
| Read a file | File `r` + path traverse, considering ACL/policy. | DACL granting Read, token, share/policy. |
| Enter a directory | Search/traverse `x` on the directory. | Traverse/lookup, with Windows-specific privilege and ACL semantics. |
| List a directory | Directory `r`, usually paired with `x` to stat entries. | List folder rights and ACL. |
| Create/delete entries | Usually directory `w+x`, considering sticky/ACL/policy. | Write/Modify/Delete/Delete child and DACL/share. |
| Run a binary | Executable file + path traverse + loader/mount/policy. | Execute file rights + token/DACL + application control/policy. |
| Run a script | Direct `./script` differs from `bash script`. | `cmd.exe` reads `.cmd`, PowerShell processes `.ps1`, with corresponding policy/ACL. |
| Change permissions | `chmod`, `setfacl` when permitted. | `icacls`, `Set-Acl`, GUI with appropriate rights. |
| High privileges | Root/capabilities/`sudo` per policy. | Elevated token/privileges/ACL per UAC/policy. |
| Environment-related errors | UID/GID/ACL/`umask`/mount/SELinux/container. | Token/NTFS/share inheritance/UAC/AppLocker/WDAC/service account. |

**The two systems share the goal of protecting resources, not the same permission model.** Do not look for a one-to-one `chmod`-to-`icacls` mapping table.

## 28. Operational Scenarios Requiring Multi-Layer Reasoning

### 28.1. Script Is Visible but Does Not Run

```text
-rw-r--r-- 1 alice team 450 report.sh
```

- Owner can read the file.
- Lacks the execute bit.
- `./report.sh` usually cannot run directly.
- `bash report.sh` can run **if Bash can read the file and contents are valid**.
- If direct execution is truly desired, the owner may need to grant **`u+x`** after verifying code and policy.

No need for `chmod 777`.

### 28.2. File Mode Allows Read, Yet Cannot Be Opened

```text
/srv/private/data.txt
```

Suppose the file is `644`, yet `/srv/private` does not grant `x` to the process. Having `r` for others on the file **does not fix** missing traverse on the parent directory.

Check each path component and ACL, instead of only the file mode.

### 28.3. Read-Only File, Yet Name Gets Deleted

Suppose a `0444` file sits in a shared directory with `w+x` and no blocking sticky bit/ACL. A user can delete the directory entry even without modifying file contents.

To prevent deletion, address **directory permissions/policy**, not only `chmod 444 file`.

### 28.4. CI Runner Creates Files Developers Cannot Edit

The runner may run with a different UID/GID, create files with `umask 077`, a different default ACL, or write onto a bind mount. Developers may be able to read the directory yet lack write permission on the file.

Approach: verify the runner's identity, ownership, ACLs, directory policies, and artifact workflow. **Do not run `sudo chmod -R 777` on the workspace.**

### 28.5. Windows Reads Locally, Cannot Read via Share

NTFS DACL may grant Read, while SMB share permissions or remote credentials block access. Determine how the process connects to UNC and permissions on the **server**, rather than blindly changing local ACLs.

### 28.6. PowerShell Script Blocked Even Though Readable

A `.ps1` may be readable with no deny in the ACL, yet execution policy, signature requirements, or application control blocks execution. Do not weaken ACLs or use execution-policy bypass before identifying the policy and script source.

## 29. Common Errors and Misconceptions

| Misconception | Why it is wrong | Correct direction |
| --- | --- | --- |
| "Having `r` on a directory lets you open every file." | Traverse `x` and file permissions are still needed. | Check each parent directory and the file. |
| "Not seeing the filename means you cannot open it." | Directory `x` can allow looking up a known name without `r`. | Distinguish listing from traversing. |
| "Having `w` on a file lets you delete it." | Unlink mainly relies on directory entries and policies. | Check parent directory, sticky bit, ACL. |
| "`444` files cannot be deleted." | Directory permissions may allow unlink. | Protect the directory and apply appropriate policy. |
| "Missing permissions? Run `chmod 777`." | Overly broad, potentially dangerous grants. | Grant minimum permissions on the exact object. |
| "`chmod +x` makes any script run." | Shebang, interpreter, parent traverse, `noexec`, and format also matter. | Diagnose layer by layer. |
| "Having the file in `PATH` means it is callable." | Lookup, execute, ACL, owner/path can block it. | Check the executable and directories. |
| "`umask` changes existing files." | `umask` affects newly created files. | Manage mode/ACL with proper scope. |
| "`ls -l` shows absolute effective rights." | ACLs, masks, mounts, MAC, and user/group still apply. | Inspect ACLs, identity, and policies. |
| "Being owner on Windows always lets you read." | DACL/token/policy can restrict access. | Check actual effective access. |
| "Administrator always has every permission immediately." | UAC token/elevation and ACL/policy differ. | Choose the appropriate account/token. |
| "Share Read still lets NTFS Write write via UNC." | Both permission layers restrict access together. | Check both share and NTFS on the server. |
| "PowerShell script not running is an NTFS ACL issue." | Execution policy/WDAC/modules/engine can also block it. | Identify the actual error and policy. |
| "`Test-Path` true means you already have access." | Only a single-instant existence check. | Attempt the real operation and handle errors. |
| "WSL `chmod` solves all NTFS permissions." | DrvFS mapping and Windows ACLs can still apply. | Check both WSL mount and Windows ACL. |
| "File runs in my terminal, so CI will run it too." | Identity, groups, mounts, `PATH`/launcher differ. | Test in the actual CI environment. |
| "Having execute bit means the file is trustworthy." | The `x` bit does not verify contents, source, or signature. | Review code and trust executables properly. |
| "Permission denied is always exit code 126." | Shells/OSes/tools have many cases. | Read stderr, exit status, and context. |

## 30. Checklist Before Modifying Real Permissions

1. **Identified the exact process and identity?** Do not infer from another terminal's identity.
2. **Reading, executing, creating, deleting, or renaming?** Required permissions differ.
3. **Which object is actually blocked?** File, parent directory, interpreter, share, or policy?
4. **Checked the full path?** Path, symlink target, CWD, mount?
5. **Checked owner/group and ACLs?** Not just `ls -l` mode bits.
6. **Is there a shared file or directory risk?** Identify the operational owner.
7. **Can you test with read-only operations?** Prefer `id`, `ls`, `getfacl`, `Get-Acl`, `icacls`.
8. **Are default ACLs, sticky/setgid, or `umask` involved?** Especially for newly created files.
9. **Are `noexec`/`ro` mounts, MAC, or container policies present?**
10. **On Windows, are UAC/share permissions/application control involved?**
11. **Can it be fixed by configuring the right account/launcher?** Avoid granting broad permissions to all users.
12. **If permissions must be edited, is the operation scoped to one object?** Avoid recursive changes.
13. **Backed up permissions before changing?** Especially DACLs, groups, and shared directories.
14. **Have a rollback plan and post-change verification?**
15. **Do tests verify both that the valid operation succeeds and unrelated users remain blocked?**
16. **Are diagnostic logs leaking secrets or internal paths?**
17. **If a script needs to be executable, have its code and interpreter been reviewed?** The `x` bit is not a safety certificate.

## 31. Practice Exercises

### Exercise A — Reading Mode Bits on a File

Suppose:

```text
-rwxr-x--- 1 alice dev 250 tool.sh
```

State the permissions for owner, group, and others. Can a user outside the `dev` group read the contents under traditional mode bits? Does that conclusion change if an ACL has a dedicated entry?

### Exercise B — How Directory `rwx` Differs from File `rwx`

One directory has `r-x` and another has `--x`. Compare the ability to **list names**, **traverse a known name**, and **read a file inside** when the file has appropriate permissions. Why does `x` on a directory not mean "execute the directory"?

### Exercise C — Multi-Level Path Access

Given:

```text
/srv          drwxr-xr-x
/srv/private  drwx------
/srv/private/report.txt  -rw-r--r--
```

Can a user in the others class (non-owner/non-privileged) read `report.txt` by full path? Identify which directory blocks access and why increasing read permission on the file **is not enough**.

### Exercise D — Reading vs. Executing

A valid script has mode `-rw-r-----`. Assume the owner can traverse its containing directory and Bash is installed. Compare:

```bash
cat script.sh
bash script.sh
./script.sh
```

Which permissions are typically needed for each command? Why does `bash script.sh` not prove direct execution is permitted?

### Exercise E — Shebang Bytes and Permissions

A script has mode `755`, yet its shebang points to a missing interpreter or the file has unexpected CRLF endings. Can `./script.sh` still fail? List three cause categories other than **missing execute bit**.

### Exercise F — Safe Observation in a Temporary Directory

Run or walk through the `mktemp -d` example in Section 9 in an allowed test environment. Record the directory mode, file modes, invoking `/bin/sh` before `chmod`, and direct execution after `chmod u+x`.

Why does the example use a **subshell**, `umask 077`, and cleanup limited to two files?

### Exercise G — `umask` and File Creation Modes

Suppose a program requests mode `0666` for files and `0777` for directories. Predict typical results for `umask` `022`, `027`, `077`. How can a default ACL make the result differ from traditional mode predictions?

### Exercise H — Read-Only File Still Gets Deleted

A file has mode `0444` inside a `0777` directory without the sticky bit. Under traditional mode bits, why can another user unlink the filename? What changes if the directory has the sticky bit or a deny ACL?

No need to actually delete a file to complete this exercise.

### Exercise I — ACL and Mask

Given hypothetical output:

```text
user::rwx
user:bob:rwx
group::r-x
mask::r-x
other::---
```

Why does `user:bob:rwx` **not necessarily** yield effective write permission when `mask::r-x`? Why is `ls -l` insufficient to conclude all permissions of a named user?

### Exercise J — `noexec` and Script Interpreters

A mode `755` script sits on a `noexec` mount. Why can direct execution be blocked? If it can still be read by a Bash interpreter located elsewhere, what security limitation of `noexec` does that demonstrate?

### Exercise K — Checking Identity in CI

An output file created by a CI runner cannot be edited by developers. Investigate hypotheses around UID/GID, groups, `umask`, default ACLs, mounts, and ownership. Propose a fix **on the exact artifact-creating process** instead of `chmod -R 777` on the workspace.

### Exercise L — Distinguishing NTFS ACLs from `chmod`

On Windows, a file has an ACL of `Read & execute` for a group. Why can it not simply be translated to an equally effective `chmod 550`? State the roles of tokens, ACEs, inheritance, and application control.

### Exercise M — Reading Windows ACLs

In a Windows directory you are allowed to inspect, run `whoami /user`, `whoami /groups`, `Get-Acl`, or `icacls` with an explicit path. Identify the owner and at least two ACL symbols such as `(RX)`, `(I)`, `(M)`.

Do not use `icacls /grant`, `Set-Acl`, or edit real ACLs.

### Exercise N — File Visible Yet Unrunnable on Windows

An `.exe` is present on disk and readable, yet running it reports Access denied. List the cause groups to investigate: NTFS execute rights, process token/UAC, AppLocker/WDAC, antivirus, share path, and file state. Why is "Run as administrator" not the default fix?

### Exercise O — `.cmd`, `.ps1`, and `.exe`

Compare how CMD runs `.cmd`, PowerShell executes `.ps1`, Windows launches an `.exe` process, and Bash runs `./script.sh`. How do interpreter permissions/policies, execution policies, and native executables differ?

### Exercise P — UNC Shares and Effective Permissions

A user is granted Modify in the NTFS DACL, yet the share only grants Read. When accessing `\\server\share\file.txt`, can the user write the file? Why might a local path on the server behave differently? Which account must be checked if the application runs under a service account?

### Exercise Q — WSL and NTFS

A file under `/mnt/c/...` in WSL displays a mode with `x`, yet a Windows process still cannot run it. Explain why DrvFS mount options, NTFS ACLs, and the Windows process identity must be examined instead of assuming `chmod +x` solved it.

### Exercise R — Command Lookup and `PATH`

You invoke `tool` from Bash and receive Permission denied. Design a diagnostic sequence using `type -a`, `command -v`, executable permissions, parent directory `x`, ACLs, `noexec` mounts, and the interpreter if applicable. Why is a `PATH` directory writable by untrusted users dangerous?

### Exercise S — Risk Assessment Before `chmod -R`

A colleague suggests:

```bash
# DO NOT RUN
chmod -R 777 /srv/project
```

Identify at least five risks and propose an alternative procedure: identify process identity, required operation, exact object, owner/group, ACLs, minimal mode, backup, test, and rollback.

### Exercise T — Combined Linux and Windows Case Study

A newly deployed application has two errors:

- Linux CI: `./scripts/generate.sh` reports Permission denied.
- Windows service: cannot read `\\server\share\config.json`.

Write two separate diagnostic checklists. In both cases, identify **process identity**, **blocked object and operation**, **exact permission mechanism**, **layers beyond file permissions**, and **least-privilege fix**. Why does the same "permission denied" message not imply the same permission-fix command?

**Expected outcomes:** learners can distinguish file **read, write, and execute** permissions from directory **list, traverse, and entry-modification** permissions; understand UID/GID, owner/group/others, POSIX modes, `umask`, ACLs, sticky/setgid, and mounts/policies; know why `./script.sh` differs from `bash script.sh`; know how to inspect via `id`, `ls`, `stat`, `namei`, and `getfacl`, while understanding NTFS DACLs, tokens, inheritance, share permissions, and `icacls`/`Get-Acl` on Windows. When encountering permission errors, learners identify **process–operation–object–mechanism**, avoid `chmod 777`/blanket Full control grants, and verify changes with least privilege.
