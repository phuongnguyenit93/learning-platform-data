# Permissions for Accessing Temporary Files or Configuration Files

A script runs fine in a terminal yet reports **Permission denied** when running under a service account. A CI job cannot read `config.yml` even though `ls -l` shows the file has read permission. A tool creates a temporary file in `/tmp` and accidentally leaves a readable token behind; a Windows batch script writes to `C:\ProgramData\...`, yet a standard-privilege process lacks access. All of these errors require distinguishing **process identity, file permissions, parent directory permissions, execution environment, and how files are created/written**.

This lesson belongs to the **Permissions and Identity** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. We focus on access permissions for **temporary files** and **configuration files** when operating shells/scripts on Unix/Linux, Windows CMD, and PowerShell; connecting to `PATH`, environment variables, quoting, I/O streams, and exit codes for safe, reproducible automation.

> **Core principle:** Asking "does the file exist?" or "which user is the script running as?" is not enough. Actual access depends on **process identity and privileges at the time of the operation**, permissions on **every path component**, ACL/mount/system policy mechanisms, and **how the file is opened/created**. For temporary or config files containing secrets, protect them **before and during creation**, not merely via `chmod` after writing finishes.

## 1. Two File Types, Two Risk Profiles

| Type | Typical data | Functional failures | Security risks |
| --- | --- | --- | --- |
| Temporary file | Intermediate output, transformed data, cache, short-lived credentials | Cannot create/read/rename/delete | Data exposure, symlink race, name collision, missed cleanup |
| Configuration file | Endpoints, options, token references, key/cert paths | Process cannot read or reads wrong file | Secret exposure, unauthorized tampering, code execution on `source` |
| Temporary directory | Multiple intermediate files, sockets, locks | Cannot create/browse contents | Others swap entries, read files, races |
| Configuration directory | Config files, credentials, certificates | File not found even though file has `r` | Wrong parent ACL, outsider replaces trusted file |
| Log/output | Diagnostic messages, artifacts | Cannot write, writes to wrong place | Secrets leak via logs, data overwritten |

### 1.1. Distinguishing Three Actions

1. **Read:** The program opens a file to retrieve data; the file and parent path must allow the operation per OS rules.
2. **Write:** The program may need to open an existing file to modify contents, or create a new file in a directory; those two requirements are not equivalent.
3. **Delete/rename:** On POSIX systems, this normally depends primarily on **permissions on the directory containing the entry**, not just write permission on the file; on Windows it depends on NTFS ACLs and delete/share modes.

A configuration file read only at startup may need `r` yet **should not** have `w` for the application's runtime identity. Conversely, a job creating temporary files needs write access to a temporary directory **dedicated to that job**, rather than opening permissions on system configuration folders.

## 2. The Checked Identity Is the Process's Identity

A shell may be opened by an interactive user, yet a script can run under **another user** when invoked via `sudo`, `su`, cron, systemd, containers, Task Scheduler, Windows Services, or CI runners.

### 2.1. Checking POSIX Identity

```sh
id
id -u
id -g
id -Gn
whoami
```

- `id -u`: numeric user ID per utility behavior.
- `id -g`: primary group ID.
- `id -Gn`: list of associated group names per implementation.
- `whoami`: username corresponding to effective identity per utility.

Some processes have differing **real/effective UID/GID** due to setuid/setgid or privilege mechanisms. Supplementary group lists also affect ACL/group checks. Therefore, logging only a username is insufficient to describe the full permission check.

### 2.2. Execute Permission Does Not Automatically Equal Data Access

A `build.sh` script having execute permission does not mean it can read `/etc/app/credentials.json`. Permissions are evaluated for the process running the **file-reading command**, according to the filesystem and active policies.

### 2.3. Windows Identity and Tokens

In CMD or PowerShell on Windows:

```powershell
whoami
whoami /user
whoami /groups
```

`whoami /groups` reveals group/state attributes of the access token. UAC elevation, service accounts, `runas`, scheduled tasks, and groups can alter the output. **The same Windows username does not guarantee two processes share the same access token and access capabilities**, especially when elevation or policies differ.

## 3. POSIX: File Permissions Must Accompany Parent Path Permissions

On common Unix filesystems, basic permissions are divided into **owner**, **group**, and **others**, with three bits:

| Bit | Regular file | Directory |
| --- | --- | --- |
| `r` | Allows reading file contents | Allows listing entry names in the directory |
| `w` | Allows modifying file contents (if opened appropriately) | Allows modifying directory entries, when other required permissions exist |
| `x` | Allows executing appropriate files | Allows **traverse/search** through the directory to access entries |

Example:

```text
-rw-------  1 alice staff  1200 app.conf
drwx------  2 alice staff  4096 private/
drwxr-xr-x  5 root  root   4096 /opt/app/
```

This is illustrative output, not the permissions on a learner's machine. For `app.conf` inside `private/`, a process must pass through parent directories in the path; **a file with `r` whose directory lacks appropriate `x` may still fail to open**.

### 3.1. Rule for Reading Files Across Multi-Level Paths

Suppose the file is `/srv/app/secrets/config.json`. A process needs search/traverse permission on:

```text
/
└── srv/
    └── app/
        └── secrets/
            └── config.json
```

It does not necessarily need `r` on every directory to open a file with an **exact known name**, yet it typically needs appropriate `x` on them. `r` on a directory is mainly for **listing entry names**. This distinction matters when `ls` fails while a specific known path still opens, or vice versa.

### 3.2. Why File Write Permission Is Not Enough to Create a New File

```text
dr-xr-xr-x  root root /srv/app/config/
-rw-rw-rw-  root root /srv/app/config/existing.conf
```

Having `w` on `existing.conf` can allow editing that file's contents, yet the process lacks permission to create a new entry inside `config/`. Creating `new.conf` requires appropriate write/search permissions **on the parent directory** without blocking policies.

### 3.3. File Deletion and Directory Permissions

On POSIX, deleting a directory entry normally requires `w+x` on the **parent directory** (plus sticky bit/policy rules), not necessarily `w` on the file itself. Thus a mode `0444` file inside a user-writable directory can still be deleted or replaced by someone with directory permissions.

**Consequence for configs:** file mode `0444` does not prevent config tampering via replacing the whole file if an untrusted user can write to the parent directory.

## 4. Reading Permissions and Ownership with Observation-Only Commands

On Linux/Unix, common utilities include:

```sh
ls -ld /path/to/config-dir
ls -l /path/to/config-dir/app.conf
stat /path/to/config-dir/app.conf
```

`ls -ld` inspects the **named directory itself** instead of listing its contents. `stat` output varies between GNU/Linux and BSD/macOS; do not write portable scripts expecting fixed formats without verifying.

### 4.1. Reading Basic Octal Modes

| Mode | Symbolic | Common meaning |
| --- | --- | --- |
| `0600` | `rw-------` | Only owner reads/writes file |
| `0640` | `rw-r-----` | Owner reads/writes, group reads |
| `0644` | `rw-r--r--` | Owner reads/writes, everyone can read |
| `0400` | `r--------` | Owner read-only |
| `0700` | `rwx------` | Directory managed/traversed by owner only |
| `0750` | `rwxr-x---` | Directory owner full, group traverses/lists |
| `1777` | `rwxrwxrwt` | Shared directory with sticky bit, e.g., many `/tmp` |

Modes show **basic POSIX bits**; they do not cover extended ACLs, capabilities, SELinux/AppArmor, mount policies, or network filesystem behaviors.

### 4.2. Using `namei` to Inspect Multi-Level Paths

On many Linux builds:

```sh
namei -l /srv/app/secrets/config.json
```

This can show permissions along each path component, helping spot directories missing `x`. `namei` is not a mandatory POSIX utility; if missing, use `ls -ld` on **properly identified paths** and observe within allowed permissions.

### 4.3. `+` or `@` Markers After Mode Can Be a Clue

Some systems show markers for POSIX ACLs/extended attributes at the end of permission strings, e.g., `-rw-r-----+`. Do not assume the 9 bits from `ls -l` describe the full access-control state; check with appropriate ACL tools and system policies.

## 5. Configuration Directories: Protecting Both Contents and Filenames

Two common configurations:

**Scenario A — configuration without secrets:**

```text
/etc/example/
  app.conf      # 0644 or 0640 per policy
```

The file may be readable by multiple processes if non-sensitive, yet the **path and containing directory must not be modifiable by untrusted users**. Setting `0644` on a secret-free file **is not inherently a security flaw**; it depends on the data and trust model.

**Scenario B — configuration containing secrets:**

```text
/home/alice/.config/example/
  credentials.json    # 0600 (illustrative)
```

Private directories commonly use `0700`; secret files commonly use `0600` or the narrowest rights sufficient for the service. Do not put secrets in `0644` files merely so tools read them more easily.

### 5.1. Least Privilege by Role

- **Deploy identity:** can create/replace configs via managed workflows.
- **Runtime identity:** usually needs **read** only, never write on configs unless necessary.
- **Backup identity:** may need read access via dedicated procedures.
- **Unrelated users:** must not access secrets or alter configs.
- **Root/Administrator:** holds special OS/policy privileges; simple mode bits cannot hide secrets from every privileged principal.

Never collapse all identities into `root` just to avoid designing owner/group/ACLs.

### 5.2. Config Files Containing Both Public Options and Secrets

If one file holds both public options and credentials, granting read access to the file grants read access to **every** field. Consider splitting:

```text
app.conf             # non-secret options
credentials.conf     # restricted read permissions
```

Or use the platform's secret manager. Separation avoids granting secret-read permissions to components that only need ordinary options.

### 5.3. Fixed Absolute Paths Are Not Automatically Trusted Paths

Even a fixed path like `/etc/app/config.yml` can point to a tampered object if a parent directory is writable by an attacker, an unexpected symlink exists, or an overlay mount is present. Verify ownership, directory permissions, file type, symlink policy, and where the process actually runs.

## 6. `umask`: Creation-Time Mode Is Not Only Decided by the Program

On Unix, when a process creates a new file, the effective mode is typically shaped by **requested mode**, **`umask`**, and possibly default ACLs or filesystem policy. For POSIX creation calls passing a mode, a foundational mental model is:

```text
initial permission bits = requested_mode & ~umask
```

This describes **ordinary permission bits** only when no extra ACL/FS rules apply. Do not treat it as complete for every system.

### 6.1. File and Directory Examples

If a program creates a file with requested mode `0666`, `umask 0022` can yield `0644`; `umask 0077` can yield `0600`.

If a program creates a directory with requested mode `0777`, `umask 0022` can yield `0755`, while `0077` can yield `0700`.

| Requested | Umask | Typical resulting baseline mode |
| --- | --- | --- |
| File `0666` | `0022` | `0644` |
| File `0666` | `0077` | `0600` |
| Directory `0777` | `0022` | `0755` |
| Directory `0777` | `0077` | `0700` |
| File `0600` | `0022` | `0600` |

`umask` only **strips bits** from the requested mode; it never grants execute permission to files where the program did not request it.

### 6.2. Inspecting and Scoping `umask` for a Script

```sh
umask
```

In a script creating sensitive files:

```sh
#!/bin/sh
umask 077

# Subsequent newly created files using normal modes
# do not grant group/other permissions per this umask.
```

`umask 077` helps, yet **does not replace** creating files with safe APIs, verifying directories, and preventing collisions. On filesystems with default ACLs or special policies, verify the final mode on the actual runtime.

### 6.3. Setting `umask` in a Subshell When Testing

```sh
(
  umask 077
  umask
)
```

`umask` changes inside a subshell do not alter the parent shell's `umask`. If a library is `source`d and invokes `umask 077`, the **caller's** `umask` can change; library designs should document side effects or restore state.

## 7. Shared Temporary Directories Do Not Mean Files Inside Are Safe

On many Unix-like OSes, `/tmp` is a shared directory, typically mode `1777`: allowing multiple users to create files while having the **sticky bit** to restrict deleting/renaming other users' entries per applicable rules.

```sh
ls -ld /tmp
```

Observe only; never `chmod` the system's `/tmp`. Some environments do not use `/tmp` or have separate mount namespaces; actual paths can come from `TMPDIR`, containers, or the application.

### 7.1. What Does the Sticky Bit Help With, and What Does It Not?

On multi-user writable directories, the sticky bit restricts certain entry delete/rename actions by non-matching users. It **does not**:

- Automatically make new files `0600`.
- Stop others from reading a file if permissions/ACLs permit.
- Stop an attacker from **pre-creating a nonexistent name** your script plans to use.
- Replace symlink/hardlink race protections.
- Prevent privileged users from acting on files.
- Guarantee files are cleaned up when a process crashes.

Therefore, `/tmp` having the sticky bit still requires every script to **create files unpredictably and enforce tight mode at creation time**.

### 7.2. Private Temporary Directories Suit Multi-File Work Better

A `0700` directory created by the job can hold multiple temporary files that other users cannot enter, provided the directory and parents are created properly.

```text
/tmp/worker.XXXXXXXX/       (mode 0700, illustrative)
    input.part
    intermediate.dat
    result.pending
```

However, a private directory does not protect against a compromised process itself, the owner, privileged users, authorized backups/monitoring, or another host accessing a shared volume. Least privilege narrows risk rather than guaranteeing absolute secrecy.

## 8. `TMPDIR`, `TEMP`, `TMP`, and Permissions for Choosing Temp Locations

On POSIX, many utilities consult `TMPDIR` as a **hint for temporary file placement**. On Windows, APIs typically supply temporary paths from environment and OS configuration, using variables like `TEMP`/`TMP` depending on tool/runtime.

### 8.1. Never Treat Environment Variables as Unconditionally Trusted

```sh
printf 'TMPDIR=%s\n' "${TMPDIR-<unset>}"
```

A process can receive a caller-set `TMPDIR`. If that path points to a directory controlled by a stranger or lacking write access, file creation can fail or introduce security risks.

For sensitive jobs, evaluate the **trust boundary** and validate the supplied directory: is it within an allowed scope, with proper owner/permissions, not an unexpected symlink, and on the intended volume?

### 8.2. Do Not Hardcode `/tmp` Across All Platforms

- Linux/Unix commonly use `/tmp`, though tmpfs, namespaces, or custom policies may apply.
- macOS uses OS-managed temp locations that should generally not be guessed by folder name.
- Windows uses user/runtime API temp directories; `C:\Windows\Temp` is not a safe general choice for all accounts.
- CI/containers may mount a separate writable temp volume.
- A system locking down writes on the root filesystem may need a declared volume or scratch path.

### 8.3. Temporary Files Can Reside on Persistent Storage

The word "temporary" does not mean **encrypted**, **stored in RAM**, or **guaranteed deleted on reboot**. It can sit on an ordinary filesystem, get snapshotted/backed up, or survive a job crash. Avoid writing tokens/secrets to temp files unless truly required and backed by explicit retention/cleanup policies.

## 9. Creating Temporary Files: Avoiding Predictable Names and Races

**Unsafe** example if used in a shared directory:

```sh
# Do not run in real workflows:
# tmp=/tmp/report.$$.txt
# echo 'secret' > "$tmp"
```

`$$` may represent the shell PID, yet the name is easily guessed; an attacker can pre-create a file/symlink with that name. A `>` redirection can open and truncate the existing target, sending data to the wrong place.

### 9.1. What Properties Does a Sound Design Need?

- **Atomic creation**: checking "does not exist" and creating the file happen as one operation with no race window between them.
- **Unpredictable, collision-free names**: using an appropriate OS/tool-managed randomness source.
- **Permissions at creation time**: private files typically `0600`, private directories `0700`.
- **Trusted parent directory path**: avoid creating inside attacker-controlled spaces wherever possible.
- **Controlled cleanup**: delete only files/directories created and still owned by the process.
- **No arbitrary symlink following**: use APIs with appropriate flags when threats require it.
- **No modifying non-job files** if a path is tampered with.

### 9.2. Why Is `test -e` Followed by `touch` Not Enough?

```sh
# UNSAFE in a shared directory:
# if [ ! -e "$tmp" ]; then
#   : > "$tmp"
# fi
```

Between "does not exist" and "open file", another process can plant a file/symlink. This is **TOCTOU — time-of-check to time-of-use**. Use a creation operation with flags rejecting existing names, such as `O_CREAT|O_EXCL` in appropriate APIs or a reliable utility like `mktemp` per the target system's contract.

### 9.3. How Does `mktemp` Help?

On many Unix systems, `mktemp` creates files/directories with safer random names and restricted modes per utility design. Still, template syntax, flags, and placement can vary between GNU/Linux and BSD/macOS. **Do not assume every implementation supports every switch**; test on the target OS.

## 10. Bash/POSIX Shell Pattern Using `mktemp` and Cleanup

Run only in an authorized test environment where `mktemp` supports this usage:

```sh
#!/bin/sh
set -eu
umask 077

tmp_file=$(mktemp) || {
    printf 'ERROR: cannot create temporary file\n' >&2
    exit 1
}

cleanup() {
    rm -f -- "$tmp_file"
}

trap 'cleanup' 0

printf '%s\n' 'sample output' > "$tmp_file"
cat "$tmp_file"
```

**Portability notes:** `mktemp` and `rm --` syntax can vary across utility/`sh` implementations. `trap ... 0` registers exit cleanup in POSIX `sh`; in Bash, `EXIT` is the familiar alias. This example illustrates workflow only and does not replace production secure temp-file libraries.

### 10.1. Safety Lies at **Creation**, Not Only in `umask`

Common `mktemp` implementations create files with mode `0600` and pick non-colliding names. `umask 077` adds a safeguard for other new files the script creates. If you replace `mktemp` with `touch /tmp/fixed-name` followed by `chmod 600`, the window while the file exists/receives data before `chmod` remains dangerous.

### 10.2. Clean Up Only the Newly Created Object

`tmp_file` must come from a **successful creation operation**; never trust input values that could point to arbitrary files. `rm -f -- "$tmp_file"` is suitable only while the path stays within an appropriate trust boundary. In environments where an attacker can manipulate the directory, prefer a **private temporary directory** and file-descriptor APIs to reduce path-substitution risks.

### 10.3. Exits, Signals, and Abnormal Termination

Traps help clean up when a shell exits normally or via handled signals. However, **`SIGKILL`**, power loss, kernel crashes, or forced process termination will bypass cleanup scripts. Never promise "trap always deletes temp files". For sensitive data, maintain retention/garbage-collection policies and avoid writing secrets to disk unnecessarily.

### 10.4. Use a Private Directory for Multiple Artifacts

Example on systems supporting `mktemp -d`:

```sh
#!/bin/sh
set -eu
umask 077

work_dir=$(mktemp -d) || exit 1
trap 'rm -rf -- "$work_dir"' EXIT

printf 'temporary result\n' > "$work_dir/result.txt"
cat "$work_dir/result.txt"
```

**Warning:** `rm -rf` is a recursive deletion. Use it only on a directory **successfully created, whose path remained intact and uncompromised by attackers**. For production data or shared directories, safer cleanup uses APIs deleting verified file lists or lifecycle-management libraries rather than feeding untrusted variables into `rm -rf`.

## 11. Symlinks, Hardlinks, and TOCTOU: Right Permissions Are Not Enough

Suppose a job believes `/tmp/job-output` belongs to it because "this name wasn't taken yet". If another process creates a symlink with that name pointing to a sensitive file before the job writes, redirection can hit an **unintended target**.

### 11.1. Why Pre-Checks Do Not Protect Later Operations

```sh
# UNSAFE EXAMPLE; do not apply to shared directories:
# if [ ! -L "$target" ] && [ ! -e "$target" ]; then
#     printf 'data\n' > "$target"
# fi
```

Testing `-L` and `-e` does not lock the path. The filesystem object can change between check and open. Programs with strict security requirements must use **directory-descriptor-based open APIs**, flags like `O_NOFOLLOW` / `O_EXCL` where supported, and OS-appropriate path-traversal controls. Plain shell scripts cannot replicate all API guarantees simply by adding more `test` checks.

### 11.2. Symlinks Also Affect Configuration Files

A config path like `/srv/app/config/current.yaml` may be a symlink pointing to a versioned release. Sometimes that is a legitimate deployment design. Yet if an attacker can alter the symlink or parent directory, they can trick the service into reading an **unwanted configuration**.

Distinguish:

- Symlinks inside a trust boundary managed by trusted deploy tools.
- Symlinks replaceable by other users inside shared directories.
- Multi-component paths where intermediate components may be symlinks.
- Hardlinks or bind mounts making one path alias another object per filesystem policy.

**Do not delete production symlinks yourself** without understanding the deploy/version-rollback design.

### 11.3. Verifying Pathnames Does Not Replace File Descriptors

For system software defending against active attackers, opening a file once with APIs verifying flags/permissions and then operating on the **opened file descriptor/handle** is far stronger than repeatedly re-resolving the filename across operations. Calling `realpath` and later reopening by path can still race if an adversary modifies a directory in between.

## 12. Writing New Configuration Files: Atomic Replacement and Least Privilege

When updating configs, writing directly:

```sh
# Avoid in critical deployments:
# printf '%s\n' "$new_config" > /srv/app/config/app.conf
```

can truncate the file immediately; if the process stops midway, consumers may read an incomplete config. A common solution is **creating a new staging file in the same directory/FS**, setting right permissions/ownership, finishing the write, validating, and renaming/replacing atomically per filesystem mechanisms.

### 12.1. Logical Steps to Achieve

1. Choose a config directory where the **updating identity can write**, while untrusted users cannot replace files.
2. Create a staging file with a collision-free name and **restrictive permissions from creation**.
3. Write contents with the right format, encoding, and newlines.
4. Validate schema, without printing secrets to logs.
5. Apply owner/group/mode/ACL per policy **before publishing**.
6. Once verified, perform rename/replace **within the same filesystem** per OS features.
7. Verify the runtime process can read and parse the new config.
8. Keep backups/rollback and distinguish replacement failures from app-reload failures.

### 12.2. Atomic Rename Does Not Equal a Complete Transaction

A `rename` within the same filesystem normally ensures the **target name points to either the old file or the new file**, preventing half-written files at the target name. However, it does not guarantee:

- Data/metadata are durably flushed across power loss; `fsync` on both file and directory may be needed.
- Consumers have **reloaded** the new config.
- Multiple related config files update together as one multi-file transaction.
- ACLs, ownership, SELinux labels, and xattrs remain right after replacement.
- On Windows, sharing locks permit replacement.
- Race safety if the directory is writable by an attacker.

Use libraries/deployment mechanisms with explicit atomic/durability contracts for mission-critical configs. Do not treat `mv` across two filesystems as an atomic rename.

### 12.3. Replaced Files Can Change Owner, ACLs, and Labels

The staging file's permissions can **carry over** to the target name upon rename, rather than preserving all metadata of the previous target file. Thus, even with valid config contents, a service can suddenly lose read access after an update. Deployment pipelines must verify **permissions, owner, ACLs, and security labels of the new file** after publishing.

## 13. Per-User Configuration Files and Path Selection

Not every config lives in `/etc`. For per-user apps, common paths may follow the **XDG Base Directory** standard on many Linux desktops or application-specific rules.

### 13.1. `HOME` and `XDG_CONFIG_HOME`

In XDG-supporting environments:

```sh
printf 'HOME=%s\n' "${HOME-<unset>}"
printf 'XDG_CONFIG_HOME=%s\n' "${XDG_CONFIG_HOME-<unset>}"
```

`XDG_CONFIG_HOME` is often used by compliant apps to select the user config directory (common fallback `$HOME/.config`). However, some apps do not follow XDG, and per the XDG spec, relative paths in this environment variable are invalid as standard config paths. Never force XDG rules onto every tool.

### 13.2. Running with `sudo` Can Change `HOME` and Configs

If a user runs:

```sh
# Read-only example:
id
printf 'HOME=%s\n' "$HOME"
```

in a normal terminal, then compares against another process run via `sudo`, `HOME`, config paths, and credentials **can differ** by policy. Do not conclude a service fails to read configs due to wrong mode bits when it is actually looking for a **different file**.

### 13.3. Config Files Specified by Environment Paths

An app may accept `APP_CONFIG=/path/app.conf`. Treat the **path value** as untrusted input requiring verification:

- Is it an absolute path per platform rules?
- Does it escape an allowed directory via `..` or symlinks?
- Is the file owned by a trusted user?
- Is the parent directory writable by an attacker?
- Can the app read the file under its actual identity?
- Is the file parsed strictly as **data** rather than executed as shell code?

A path coming from an environment variable is not automatically safe merely because it sits in a legitimately named variable.

## 14. Do Not `source` Untrusted Configuration Files

In Bash or POSIX shell:

```sh
# Use only if this is trusted shell code, not arbitrary data:
# . "/path/to/trusted-library.sh"
```

`.`/`source` **executes the contents** inside the current shell. If a "config" file contains lines like `rm`, `curl`, function overrides, or `exit`, they can execute with the job's privileges. Changing mode to `0600` does not automatically make the file's **code contents** safe; an attacker with earlier write access could have injected code.

### 14.1. Schema-Defined Configs Are Better Than Shell Code

JSON/TOML/INI/YAML data should use a **format-specific parser** validating types, keys, ranges, paths, and permissions. Never use `eval` or turn input into code to avoid writing a parser.

### 14.2. Secrets Should Not Live in Repos or Logs

A `0600` read-only file can still leak if:

- It is committed to Git or uploaded as a build artifact.
- `set -x` prints commands containing tokens to stderr.
- A script `cat`s its contents into CI logs.
- A crashing tool writes core dumps/diagnostics containing secrets.
- Backups/monitoring are authorized to capture contents per policy.
- A process with read access is compromised.

Therefore, "`chmod 600` means absolute secrecy" is a false conclusion. For credentials, consider secret managers, sockets/FDs, metadata services, or approved credential helpers.

## 15. Extended ACLs on Unix: Results Do Not Lie Only in `rwx`

On many Linux systems with POSIX ACLs, a file can grant permissions to specific users/groups beyond basic owner/group/other.

**Read-only** example commands:

```sh
getfacl /path/to/app.conf
getfacl /path/to/config-dir
```

`getfacl` is not a universal POSIX utility and may be absent from container images. Where present, it can show entries like `user:service:r--`, `group:ops:r--`, and `mask::r--`.

### 15.1. ACL Mask Can Cap Granted Permissions

A named-user ACL entry reading `rwx` does not mean effective permission is always `rwx`: the ACL mask can limit effective access for entries in the masked group. Read `mask`/`effective` as well, not only a single line.

### 15.2. Default ACLs Affect Files Created Inside Directories

A directory with a **default ACL** can influence ACLs inherited by new files/child directories. This explains why `umask 077` or `chmod` is used yet resulting ACLs differ from expectations on ACL-enabled filesystems.

**Do not solve this with `chmod -R 777`.** That opens permissions far too wide and can break policies. Determine who needs what permissions and adjust owner/group/ACL/default ACL through authorized procedures.

### 15.3. Restrictions Beyond ACLs

- **SELinux/AppArmor**: policies can deny even when POSIX bits appear permissive.
- **Read-only mount**: cannot write even if the directory has `w`.
- **Filesystem/network shares**: server-side permissions, root squash, or ACL mapping.
- **Immutable attributes** (on supporting systems): files cannot be edited/deleted.
- **Quota/disk full**: write errors that are not permission errors.
- **Container bind mounts**: inside and outside UID/GIDs can map differently.

`ls -l` is only **one piece of evidence** in an access check, not the complete verdict.

## 16. Stdout Redirection and "Permission denied" from the Shell Opening Files

In a shell, a command like:

```sh
some-command > /path/to/output.txt
```

usually causes the **shell to open the target file for redirection** before running the command. Thus, the permissions needed to open `output.txt` belong to the shell context performing redirection, not necessarily the `some-command` executable.

### 16.1. Why Can `sudo echo ... > file` Fail?

```sh
# Illustrative example; DO NOT run on real config files:
# sudo echo 'value' > /etc/example/app.conf
```

In a normal shell, `>` is processed by the shell invoking `sudo`, **before** `echo` runs via `sudo`. If the original shell lacks write access to `/etc/example/app.conf`, redirection still fails even though `echo` was asked to run with high privileges.

Never fix this by granting write-to-everyone on configs. If genuinely authorized to update system files, use an explicit deploy workflow/privileged helper with staging + validation, backup, and exact permissions.

### 16.2. `tee` Has Its Own Trust Boundary

`tee` can open a file under the **`tee` process's** identity rather than the shell's redirection. That **does not** make it safe for writing arbitrary secrets: stdin/stdout contents, elevated privileges, and file truncation still require control. Do not use `sudo tee` as a "shortcut" bypassing approved deployment workflows.

### 16.3. Do Not Let `set -x` Leak Data

```sh
# Do not enable trace when commands contain secrets:
# set -x
# printf '%s\n' "$APP_TOKEN" > "$config"
```

Shell xtrace can log expanded commands and secret values to stderr/logs. A `0600` secret file can still leak through logs. In automated jobs, minimize diagnostic output and mask secrets across both stdout and stderr per policy.

## 17. Config-Reading Scripts and "Exists Yet Cannot Be Opened" Errors

Hypothetical setup:

```text
/srv/app/                 drwxr-xr-x root root
/srv/app/private/         drwx------ root root
/srv/app/private/app.yml  -rw-r--r-- root root
```

A process runs as non-root `appuser`. Even though `app.yml` has `r` for others, `appuser` lacks `x` on `private/`, so it cannot traverse the directory to open the file along that path.

### 17.1. The Fix Is Not Opening the Whole Directory

Reasonable options (requiring ownership/approval) include:

- Grant the runtime process a **group** permitted to traverse/read the directory/config within strict scope.
- Use ACLs granting `x` on the directory and `r` on the file to the service identity when suitable.
- Move the config to a location designed for the application with right permissions.
- Use a suitable secret manager/credential injection instead of direct service file reads.
- Re-verify runtime UID/GID, ACL mask, mounts, and policies.

Setting `chmod 755` on a directory holding multiple secrets can expose **filenames and structure**, even when individual files are restricted. Consider `--x` (traverse without listing) in appropriate trust models and ACLs.

### 17.2. Wrong User Can Look Like Wrong Permissions

A `0600` config owned by `alice` will not be readable by a job running as `ci-agent` without extra grants. Do not change mode to `0644` merely upon seeing "Permission denied": first verify **which identity the job is supposed to run under**.

## 18. Windows: NTFS ACLs and Access Tokens Are the Primary Model

Windows NTFS uses **Access Control Lists (ACLs)** and security descriptors. A file has an owner and a **DACL** (discretionary access control list) containing allow/deny entries for users, groups, or principals. Processes access objects based on their **access token**, requested rights, and other Windows protections.

| Unix concept | Rough Windows counterpart | Do not equate directly |
| --- | --- | --- |
| UID/GID | User SID, group SIDs in access token | Tokens have enabled/deny-only states, UAC, and privileges |
| File mode `0600` | NTFS ACL limiting read/write to owner/principals | No 1:1 mapping between `rwx` modes and all NTFS rights |
| Directory `x`/search | Directory traverse/check and enumerate rights | Windows has traverse privilege/ACL nuances |
| `chmod`/`chown` | ACL editor, `icacls`, owner/security APIs | Ownership does not automatically equal Full Control |
| POSIX ACL | NTFS DACL/ACE | Inheritance and deny/allow semantics differ |
| Sticky bit | Delete/delete-child rights and share semantics | No direct equivalent |

### 18.1. Reading ACLs with PowerShell

In PowerShell on Windows, when the file exists and the identity has metadata read permission:

```powershell
$path = 'C:\Example\config\app.json'
Get-Acl -LiteralPath $path | Format-List Owner, Access
```

`C:\Example\...` is illustrative and may not exist. `Get-Acl` reads security descriptors/ACEs, yet **does not prove** a specific account will successfully open the file: token, inheritance, policy, sharing mode, access type, deny ACEs, and filesystem must all be evaluated.

### 18.2. Reading ACLs with `icacls`

```bat
rem Illustrative only when path actually exists:
rem icacls "C:\Example\config\app.json"
rem icacls "C:\Example\config"
```

Running `icacls` without ACL-modifying flags is an observation method. **Do not copy** `/grant Everyone:F`, `/reset`, or `/inheritance:r` commands from Internet examples into production configuration directories. They can alter access for many principals and disrupt applications.

### 18.3. Windows Rights Symbols

Common symbols in `icacls` output:

- `(F)`: Full control.
- `(M)`: Modify.
- `(RX)`: Read and execute.
- `(R)`: Read.
- `(W)`: Write.
- `(I)`: Inherited ACE.
- `(OI)` / `(CI)`: object/container inheritance flags in applicable ACLs.

Do not treat these symbols as replacing all granular NTFS rights; ACEs can hold advanced rights, deny rules, inheritance flags, and security descriptor restrictions.

### 18.4. Owner Is Not Guaranteed to Open a File to Read Data

On Windows, **being owner** does not guarantee all data access rights. The owner holds specific capabilities over the security descriptor per policy, yet opening the file to read/write still must pass access checks and restrictions. Do not treat `Owner: Alice` in `Get-Acl` as proof Alice can always read a secret.

## 19. NTFS Inheritance and Temporary Folders on Windows

New files on NTFS typically receive ACLs influenced by the creation-time security descriptor and **inherited ACEs** from the parent directory per Windows mechanisms. Consequently, a new file inside a shared directory can have broader read permissions than expected, even if an app picks a random name.

### 19.1. Random Names Differ from Private ACLs

An unguessable name like `Temp\file-8F4...tmp` does not protect contents if the DACL lets other users read the directory/file. Conversely, a private directory protected by ACLs limits who can enumerate/traverse/open files inside.

**Rule:** Control **creation location, directory ACL, and file ACL**—never rely on filename randomness as the sole security boundary.

### 19.2. Selecting the Right Temp Directory via API

In PowerShell/.NET on Windows:

```powershell
[System.IO.Path]::GetTempPath()
```

This API returns a temp path per runtime/OS rules, does not confirm every process has write access, does not prove the path already has a user-private ACL, and does not indicate any file was created.

Do not hardcode `C:\Windows\Temp`, `C:\Temp`, or another user profile path without an explicit contract.

### 19.3. `GetTempFileName` Differs from `GetRandomFileName`

In .NET:

```powershell
[System.IO.Path]::GetTempFileName()
```

**creates an empty temporary file** inside the temp directory per the runtime's contract and returns its path; that differs from merely generating a name. It causes real file-creation side effects, so do not run it just to "print a nice name" on production hosts.

By contrast:

```powershell
[System.IO.Path]::GetRandomFileName()
```

returns a random string name **without creating a file**; if you later join the path and open it without atomic collision checks, a race still exists. Also note `GetTempFileName` has limits/behaviors varying across .NET versions; production apps must check exact API/runtime behavior.

### 19.4. Temp ACLs Can Differ Under Service Accounts

Temp paths and DACLs can differ across interactive users, Administrators, scheduled tasks, `LocalSystem`, containers, and CI services. A temp file pre-created by an interactive user may be unreadable by a service—or vice versa. **Never use a per-user temp directory as a sharing channel between two identities** unless ACLs/lifecycle are explicitly designed for that sharing.

## 20. Windows: Delete/Rename Permissions and Open Files

On Windows, deleting or replacing a file can depend on:

- NTFS rights such as **Delete** on the file and/or **Delete Child** on the directory per rules.
- **Sharing modes** permitted or denied by processes holding open file handles.
- Whether the file is opened by antivirus/indexers/backups/other apps.
- Reparse points, ACL inheritance, and filesystem policies.
- Controlled Folder Access and additional protections.

Hence, "the file is being used by another process" **does not equal** missing POSIX `w` permission. Retry scripts handling locked files need timeouts, backoff, and clear logs; never grant `Full Control` to all principals to solve a share violation.

### 20.1. PowerShell Reading a Config File

```powershell
$path = 'C:\Example\config\app.json'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    # Read only if you are permitted to view this file:
    Get-Content -LiteralPath $path -ErrorAction Stop
}
```

**Security note:** Never print files containing tokens/secrets to console/logs. `Test-Path` is only an existence/type check at observation time; it **does not guarantee** the subsequent `Get-Content` avoids races or permission changes.

### 20.2. `Remove-Item` and Symlinks/Reparse Points

Deletion operations in PowerShell behave differently depending on version, provider, and reparse point type. If a path comes from user input or a shared directory that could be tampered with, never run `Remove-Item -Recurse -Force` on it without ownership/trust-boundary verification. Use application temp-lifecycle APIs/libraries when strong guarantees are required.

## 21. CMD: Redirection and Config Files on Windows

In CMD, these commands can write files:

```bat
rem Illustrative only; do not run on important data:
rem echo demo> "C:\Example\output.txt"
rem echo more>> "C:\Example\output.txt"
```

- `>` typically creates/truncates the output file under CMD process permissions.
- `>>` appends, if open/append permissions exist.
- Quotes protect paths with spaces; quotes **do not grant extra permissions**.
- If the path targets a protected directory, access errors occur even though `echo` is built-in.

### 21.1. CMD `set` Does Not Update ACLs

```bat
set "TEMP=C:\Example\Temp"
```

only modifies the current CMD process's environment; it **does not create the directory**, does not grant write access, and does not prove the temp path is safe. A child program launched later by CMD may receive the new `TEMP` and fail because the path is missing or unwritable.

### 21.2. Running CMD as Administrator Does Not Fix Configuration Root Causes

If a batch script needs to write to `C:\ProgramData\App\Config`, first determine **runtime identity**, required rights, and directory ownership before running the whole batch under UAC elevation. High privileges can let the batch perform unintended actions and pick up a different environment/credentials than a normal user.

### 21.3. Avoid Putting Secrets on Command Lines or in Temp Files via Careless `echo`

```bat
rem NOT recommended:
rem echo SUPER_SECRET> "%TEMP%\token.txt"
```

Command lines, command echo, launcher histories/logs, and temp directory ACLs can all expose secrets. Use credential stores/secret managers or secret-exchange APIs designed for that purpose.

## 22. Temporary and Config Files Under Cron, CI, Containers, and Services

| Runtime | Common error cause | What to verify |
| --- | --- | --- |
| Linux cron | Different UID, `HOME`, `umask`, `TMPDIR`/`PWD` than terminal | `id`, `umask`, absolute paths, process env |
| systemd service | `User=`/`Group=`, `DynamicUser`, sandboxing, `ProtectSystem`, directory access | Unit policy, runtime identity, writable state dirs |
| CI runner | Shared workspace, artifact ACLs, job user, secret injection | Runner user, job isolation, temp path, cleanup |
| Container | UID/GID mapping, read-only root FS, bind mount ownership | Inside/host UID/GID, mount options |
| Kubernetes workload | `runAsUser`, `fsGroup`, volume modes, projected secrets | Pod security context and volume policy |
| Task Scheduler | Account, "Start in", UAC, profile/temp path | Task action/account and actual ACLs |
| Windows Service | Service SID, access token, NTFS inheritance | DACL, service account, share mode |
| SSH remote command | Different host user, `HOME`, permissions/policies | Measure on remote process, not just local |
| NFS/SMB shared volume | Server ACLs, root squash, identity mapping | Server and client rules simultaneously |

### 22.1. Containers: Root Inside a Container Does Not Guarantee Mount Permissions

A container process with UID `0` may bind-mount a host filesystem with different mapping/ACLs. On systems with user namespaces or rootless containers, "root" inside can map to a different UID outside. Thus permission errors writing volumes require checking **UID/GID mappings, ownership, mount modes, and policies**, not just running `id -u`.

### 22.2. Read-Only Filesystems and Writable Scratch

A container with a read-only root filesystem can read the app yet fail to write temp files at default paths. The right approach is providing a **writable temp/work volume** or memory-backed storage per policy with proper owner/permissions, rather than disabling read-only mode entirely for one temp file.

### 22.3. Mounted Secret Files Have Their Own Lifecycle

Kubernetes/projected secrets, service managers, and secret stores may mount secret files read-only, update them via symlink/volume swaps, or set owner/mode per runtime policy. Applications should only **read**, never `chmod`/`chown`/overwrite mounted secrets directly. Understand rotation/reload contracts and actual read rights.

### 22.4. Shared CI Workspaces and Cleanup Between Jobs

If multiple jobs reuse a workspace:

- Never create fixed overlapping temp names.
- Never leave token files behind after the job lifecycle ends.
- Never let another job user read sensitive artifacts.
- Never delete `/tmp/*` or another job's workspace.
- Never allow untrusted PRs/inputs to arbitrarily select config paths run with privileged credentials.
- Never put paths controlled by other workers on `PATH` when running secret-bearing tools.

A "cleanup" step targeting the wrong path can be worse than the original file-creation error; permissions and ownership belong in cleanup design.

## 23. Logging and Diagnostics Without Exposing Secrets

A job reports an error:

```text
ERROR: Permission denied: /srv/app/private/credentials.json
```

To investigate, you may need the path, UID/GID, file mode, ACL, and mount policy; you **do not need** to print the secret file's contents.

### 23.1. Useful Logging Detail

- Failed operation: read, create, append, replace, delete?
- Normalized path per policy, **masked for sensitive parts** if required.
- Runtime user, group, process, container/service identity.
- Owner, permission bits/ACLs of the file **and parent directory**.
- Relevant filesystem/mount state or service security policy.
- Exact error code/`errno` or exception.
- Which open/create call failed, before or after data existed?

### 23.2. What Not to Include in Logs

- Contents of `credentials.json`/private keys.
- Entire environments containing `TOKEN`, `PASSWORD`, `SECRET`.
- Overly sensitive internal filenames if logs are public.
- `set -x` or verbose dumps without checking masking.
- Full command lines containing credentials.
- `Get-Content` output on secrets just to prove readability.

### 23.3. "Permission denied" Can Be a Generic Name for Multiple Errors

On Unix, `EACCES` and `EPERM` appear in different situations. On Windows, `UnauthorizedAccessException` and `IOException` can describe missing rights, sharing violations, path-is-a-directory, or different policies.

Do not assume "missing write bit" just because an app translates exceptions into "permission error". Preserve original error codes, operation paths, and reproduction steps.

## 24. Systematic Diagnostic Workflow

### Step 1 — Identify the Exact Failing Operation

Was the command trying to **read an existing config**, **create a temp file**, **append a log**, **replace a config**, or **clean up**? Each operation has different permission requirements.

### Step 2 — Identify the Process Performing the Operation

- POSIX: `id`, `id -u`, `id -Gn`, and process launcher.
- Windows: `whoami`, token/UAC, service/task identity.
- CI/container: UID/GID mappings, runner account, mount/volume identity.

Never alter permissions based on the **local terminal** user when the error happens in a remote/service process.

### Step 3 — Verify Absolute Path and Working Directory

A script using `./config.yml` can look up the wrong file due to a different `PWD`/"Start in". For apps needing configs alongside the script, resolve paths via interpreter-supported mechanisms; never add `cd` to profiles to hide errors.

### Step 4 — Check the File **and Parent Directories**

- Does the file exist and is it a regular file?
- Do parent directories and all ancestors permit traverse/search?
- Does the parent allow creating/deleting entries per operation?
- Do owner/group/mode/ACLs match the runtime identity?
- Are there unexpected symlinks, reparse points, or mounts?

### Step 5 — Check Additional Control Layers

- POSIX ACL mask/default ACL.
- SELinux/AppArmor or filesystem flags.
- Read-only mounts, quota/full disk, bind mounts.
- Windows DACL inheritance, deny entries, sharing locks, UAC/policy.
- Network share ACLs/server permissions.

### Step 6 — Check Creation Method and Lifecycle

- Are temporary filenames created **atomically**?
- Are modes/ACLs sufficiently restrictive **at creation time**?
- Is TOCTOU/path substitution possible?
- Does cleanup delete only the job's own files/directories?
- Do config updates properly stage, validate, and replace?

### Step 7 — Fix at the Right Layer Without Over-Broadening Permissions

A valid outcome might be switching the runner identity, fixing group/ACL per policy, picking a dedicated temp directory, fixing mounts, or switching to safe file-creation APIs. Never default to `chmod -R 777`, `sudo`, or granting `Everyone:F`.

### Step 8 — Verify on the Actual Runtime

After fixing, rerun the **exact failing process/job**. Verify read/write/replace/cleanup operations, permissions on **newly created files**, exit code, stderr, and absence of data leaks.

## 25. Quick Diagnostic Matrix

| Symptom | First cause to investigate | What not to do |
| --- | --- | --- |
| File `0644`, yet service cannot read it | Parent directory lacks `x`/ACL/policy | `chmod 777` the entire tree |
| Directory has `r`, yet cannot enter | Missing `x`/traverse | Only increase `r` on file |
| `/tmp` is `1777`, yet secret leaked | Temp file mode/ACL too broad | Trust sticky bit as encryption |
| Job creating `/tmp/job.$$` fails oddly | Collision/symlink/TOCTOU | Check then `touch` again |
| `chmod 600` after writing | Creation phase may have exposed data | Protect only after writing |
| `sudo echo ... > file` denied | Redirect opened by caller shell | Grant everyone write to config |
| Replaced file unreadable | Staging file has different owner/mode/ACL/label | Immediately blame parser |
| Script reads different config under `sudo` | `HOME`/identity/config path changed | Blindly copy secrets to root's `HOME` |
| CI cleanup deletes another job's files | Wrong cleanup path/scope | `rm -rf "$UNKNOWN"` |
| Container cannot write `/tmp` | Read-only FS or different temp mount | Disable all security policies |
| Windows file has right owner yet denied | NTFS ACL/token/share policy | Blindly grant owner Full Control |
| `GetTempFileName` creates file in shared space | Temp directory and ACL need checking | Treat random name as private |
| Config secret appears in CI log | `set -x`/`cat`/verbose tool | Just `chmod 600` and ignore logs |
| Deleting Windows file reports file in use | Handle sharing lock | Grant `Everyone:F` |
| Config directory writable by untrusted user | Config can be swapped despite readonly file | Look only at file mode |

## 26. Safe Practice Patterns and Check Limitations

### 26.1. Checking a Config in POSIX Shell (Without Printing Secrets)

```sh
#!/bin/sh
set -eu

config=${APP_CONFIG:-"$HOME/.config/example/app.conf"}

if [ ! -f "$config" ]; then
    printf 'ERROR: config is missing or inaccessible\n' >&2
    exit 2
fi

if [ ! -r "$config" ]; then
    printf 'ERROR: config is not readable\n' >&2
    exit 3
fi

# Proceed with a trusted data parser, without printing secrets.
printf 'Config passed preliminary checks\n'
```

Limitations:

- `-f` and `-r` are **preliminary checks**, neither locking the file nor guaranteeing path/ACL stay unchanged upon opening.
- `APP_CONFIG`/`HOME` can be overridden; control the config path's trust boundary.
- `-f` can fail due to missing traverse permission, not only when the file truly does not exist.
- The real program must **open the file and handle open/parse errors**. Never replace access checks with `test -r` results.
- If an attacker can alter paths, prefer handle/descriptor-based opening APIs and symlink policies rather than checking and reopening by name.

### 26.2. Private Temp Directory and Cleanup

```sh
#!/bin/sh
set -eu
umask 077

# Requires an mktemp implementation supporting -d.
workdir=$(mktemp -d) || {
    printf 'ERROR: cannot create temp work directory\n' >&2
    exit 1
}

trap 'rm -rf -- "$workdir"' 0

printf '%s\n' 'intermediate data' > "$workdir/step.txt"
```

`workdir` must be a path **successfully created by the job itself**, never received from user input or random overwrites. `rm -rf` deletes recursively, requiring strict control of ownership and the temp location's trust boundary; traps do not run on power loss/`SIGKILL`. Under threat models where attackers can swap directory paths, use APIs/libraries managing file descriptors and safe cleanup.

### 26.3. PowerShell Reading Temp Path Info and ACL

On Windows PowerShell with `WindowsIdentity`:

```powershell
$path = [System.IO.Path]::GetTempPath()

[pscustomobject]@{
    TempPath = $path
    User     = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
} | Format-List

Get-Acl -LiteralPath $path | Format-List Owner, Access
```

`GetTempPath` only returns a path; it **creates no files** and does not guarantee a private DACL. `Get-Acl` is a snapshot at read time and does not confirm a process with another token can access it.

### 26.4. Diagram of Provisioning Configs to a Runtime Process

```text
Authorized launcher / secret manager
             |
             +-- verifies identity and permissions
             |
             +-- creates secret source with suitable ACL
                      |
                      +-- supplies path or handle to reading process
                      |
                      +-- app reads/parses without printing secrets
                      |
                      +-- rotation and cleanup per policy
```

Passing a path does not grant permission: the process still needs directory traversal and file open rights. Handle/socket APIs or secret managers help reduce secrets sitting on storage disks.

## 27. Scenario-Based Practice Exercises

These exercises primarily ask you to **explain outcomes**, without changing permissions on real machines or reading production secrets.

### Exercise A — Owner Can Read, Yet Service Is Denied

File mode `0600` owned by `alice`, service runs as `appuser`.

**Answer:** `0600` grants read/write only to owner. `appuser` generally lacks read access; configure service identity, group/ACL, or secret injection rather than switching to `0644` if it contains secrets.

### Exercise B — File Has `r` for Others, Yet Still Cannot Open

```text
drwx------ root root /srv/app/private
-rw-r--r-- root root /srv/app/private/data.conf
```

**Answer:** Non-root users lack `x` on `private` to traverse the path. `0644` on the file is insufficient.

### Exercise C — Directory Mode `0711`

A user in the others class knows a filename inside a `0711` directory.

**Answer:** Others have `x` to traverse the known path yet lack `r` to list entries. Opening the file still depends on the file's own permissions and ancestor directories.

### Exercise D — File Mode `0444` Still Gets Deleted

The user has `w+x` on the parent directory with no blocking sticky bit/policy.

**Answer:** Unlinking an entry normally requires permissions on the **parent directory**; file mode `0444` is not enough to prevent deletion.

### Exercise E — Umask `0077`

A program creates a regular file with requested mode `0666`.

**Answer:** Baseline mode typically becomes `0600` before considering default ACLs/additional policies.

### Exercise F — Umask and New Directory

A process requests mode `0777` to create a directory, with umask `0027`.

**Answer:** Baseline mode typically becomes `0750`: owner full permissions, group read/traverse, others no permissions.

### Exercise G — Why Is `chmod 600` After Writing Secrets Insufficient?

**Answer:** Before `chmod` runs, the file may already have been created with a broader mode/ACL and its contents read. Restrictive permissions must be set at creation time, not merely fixed after writing data.

### Exercise H — If `/tmp` Has the Sticky Bit, Are Secrets Safe?

**Answer:** Not by default. The sticky bit restricts certain unlink/rename actions by other users; it does not automatically grant `0600` mode or encrypt file contents.

### Exercise I — Temp Name Containing PID

```text
/tmp/report.12345
```

**Answer:** PIDs are predictable; another process can pre-create a file/symlink. Use utilities/APIs that create atomically with collision-free names.

### Exercise J — `test -e` Then `touch`

**Answer:** Not safe enough in shared directories due to TOCTOU. Between test and open, the object can be swapped.

### Exercise K — Does `mktemp` Guarantee Cleanup After `SIGKILL`?

**Answer:** No. Traps do not execute on `SIGKILL`, power loss, or OS crash; retention/cleanup policies are needed if leftover files can remain.

### Exercise L — `TMPDIR` Points to an Unwritable Directory

**Answer:** A utility using `TMPDIR` may fail to create temp files. Inspect path, owner/mode, ACLs, and runtime identity; do not change shared directory permissions yourself.

### Exercise M — Are "Temporary" Files Stored in RAM by Default?

**Answer:** No. Temp files can reside on persistent storage filesystems, get backed up/snapshotted, or survive crashes.

### Exercise N — Config Directory Writable by Stranger

`app.conf` has mode `0400`, yet its parent directory is writable by an attacker.

**Answer:** An attacker can swap the directory entry under suitable conditions. Making only the file read-only does not protect against replacement when the directory is untrusted.

### Exercise O — Why Is `sudo echo value > config` Denied?

**Answer:** The caller's shell typically opens the target for `>` **before** running `echo` via `sudo`. The caller shell's permissions may be insufficient. Fix with an authorized deployment workflow rather than opening write-to-everyone.

### Exercise P — Can `set -x` in a Shell Leak Secrets?

**Answer:** Yes. Trace output can write expanded variables or commands containing tokens to stderr/logs; `chmod 600` on the target file does not prevent log leaks.

### Exercise Q — What Mode Does `mktemp -d` Typically Create Directories With?

**Answer:** Common implementations aim to create private directories with restricted permissions, typically `0700` prior to additional policies. Verify the contract and actual mode on the target OS without assuming all variants match.

### Exercise R — ACL Mask Restricting Named User?

An ACL has `user:app:rwx`, yet effective permission is only `r--` due to the mask.

**Answer:** The ACL mask can restrict effective permissions; read `mask`/`effective` rather than only the `user:app:rwx` line.

### Exercise S — File Still Denied Despite Right Mode and Group

A Linux machine has SELinux/AppArmor policies or a read-only mount.

**Answer:** Access controls outside mode bits can block the operation. Check policies/mounts in the exact runtime instead of `chmod -R 777`.

### Exercise T — Container Root Yet Cannot Write Bind Mount

**Answer:** UID/GID mapping, rootless containers, host ACLs, or read-only mounts can block writes. Never conclude container root must be able to write every host file.

### Exercise U — Config File Replaced, Service Suddenly Cannot Read It

**Answer:** The staging file may have carried a different owner, mode, ACL, or security label than the old file. Validating contents alone is not enough; verify metadata and service identity after publishing.

### Exercise V — Does `mv` Guarantee Durability After Power Loss?

**Answer:** Rename on the same filesystem is typically atomic for the name, yet does not guarantee durability across power loss without proper flush procedures. Nor does it make the service automatically reload configs.

### Exercise W — Windows Temp File with Random Name: Can Others Read It?

**Answer:** Depends on the NTFS DACL of the file/directory and access tokens. An unguessable name does not replace a private ACL.

### Exercise X — Does `GetTempFileName` Create an Actual File?

**Answer:** Yes, per the .NET API it creates an empty temporary file and returns the name. `GetRandomFileName` only generates a name without creating anything.

### Exercise Y — PowerShell `Get-Acl` Shows Owner Is Alice

**Answer:** Do not conclude Alice has permission to read/write everything. Consider DACL, deny ACEs, tokens, sharing modes, and other policies.

### Exercise Z — Windows Reports "File in Use" When Deleting

**Answer:** Likely caused by another process's open handle disallowing share-delete; not simply missing `Write`. Manage handle/lifecycle and bounded retries rather than granting `Everyone:F`.

### Exercise AA — Task Scheduler Reads Config Differently Than Terminal

**Answer:** Check account/token, `HOME`/profile, working directory, config path, and DACL inside the task process. Do not infer from the user opening CMD.

### Exercise AB — Secret File Mounted Read-Only in Kubernetes

**Answer:** The application should normally only read; never try to `chmod`/write directly to the mount. Manage permissions and rotation via Kubernetes/secret delivery policies.

### Exercise AC — Config Is YAML: Should It Be `source`d in Bash?

**Answer:** No. `source` runs **shell code**, not safe YAML parsing. Use a trusted YAML parser and validate configuration.

### Exercise AD — Most Reliable Way to Fix a Temp Permission Error?

**Answer:** Record the failing operation → identify runtime identity → check path, parent directories, ACL/mount/policy → check atomic creation, temp mode, and cleanup → apply the **smallest-scope fix** → verify with the real job, rather than running as root just to "make it work".

## 28. Self-Check Questions

1. **Why is checking file existence insufficient?** Filenames can be swapped, permissions may be missing, or the operation requires different rights.
2. **Main difference between temp files and configs?** Temp files usually have short lifecycles needing creation/cleanup; configs are managed inputs that may hold secrets.
3. **Whose identity do actual permissions depend on?** The identity/access token of the process performing the operation.
4. **What does `id -u` tell you?** The UID per utility/system for the running process.
5. **On Windows, what is `whoami /groups` useful for?** Observing groups/token of the user process.
6. **Why can a file with `r` still fail to open?** Parent directory lacks traverse, or another ACL/policy denies it.
7. **What is `r` on a directory for?** Typically permits listing entry names.
8. **What is `x` on a directory for?** Traversing/searching entries along a path.
9. **What does `w` on a directory govern?** Creating/deleting/renaming entries subject to permission/ACL rules.
10. **Does file mode `0444` absolutely prevent unlinking?** No; unlinking depends on the parent directory and additional policies.
11. **What is mode `0600` typically used for?** Private files where only the owner has read/write rights.
12. **What is mode `0700` typically used for?** Private directories where only the owner has traverse/list/write rights.
13. **Can `umask` add permissions to a requested mode?** No; it primarily strips permission bits.
14. **Requested mode `0666`, `umask 0077` yields what baseline result?** `0600`.
15. **Requested directory `0777`, `umask 0022` yields what baseline result?** `0755`.
16. **What does the sticky bit on `/tmp` protect?** Restricts certain unlink/rename actions on entries in shared directories.
17. **Does the sticky bit encrypt temp files?** No.
18. **Is a filename containing PID safe against attackers?** No; easily guessed and prone to collisions.
19. **What is TOCTOU?** A race between checking a path/state and performing the actual operation.
20. **How does `O_CREAT|O_EXCL` help?** Supports atomically creating a file while rejecting existing names per OS/API conditions.

21. **Which risks does `mktemp` typically reduce?** Name collisions/predictable names and non-atomic file creation per implementation contract.
22. **When is `mktemp -d` appropriate?** When needing a private workspace holding multiple temporary files.
23. **Does `TMPDIR` automatically guarantee writable/private storage?** No; check path, ACLs, and runtime.
24. **Does a trap run when a process receives `SIGKILL`?** No.
25. **Are "temporary" files guaranteed to stay in RAM?** No.
26. **What can a symlink in a config path cause?** The process reads/writes an unintended object if the link is controlled.
27. **Does `realpath` followed by reopen completely prevent races?** No; the path can change between the two operations.
28. **Why is an already-opened file descriptor useful?** Reduces the need to re-resolve paths that could be tampered with.
29. **What is the risk of writing configs directly with `>`?** Truncation and incomplete data if the process is interrupted.
30. **Does same-filesystem rename provide every transactional property?** No; consider durability/metadata/reloading.
31. **Can a staging file alter the published config's ACL?** Yes, because the replacement file's metadata can differ.
32. **Does `XDG_CONFIG_HOME` apply to every app?** No; only apps following the corresponding specification.
33. **Is an `APP_CONFIG` path from env automatically trusted?** No; validate the trust boundary.
34. **Why not `source` untrusted YAML?** `source` executes shell code instead of parsing data.
35. **What does `getfacl` report?** POSIX ACLs on systems supporting the utility.
36. **Can an ACL mask reduce effective permissions?** Yes.
37. **Do `SELinux` or read-only mounts have an impact?** Yes, beyond mode bits.
38. **Where are permissions checked in `sudo echo secret > file`?** The caller shell opens redirection before `echo` runs under `sudo`.
39. **Can `set -x` leak secrets?** Yes, it can write expanded commands/values to stderr.
40. **Do NTFS DACLs and POSIX modes map 1:1?** No.
41. **Does a Windows file owner always have Full Control?** No.
42. **Does `Get-Acl` prove another process's permissions?** No; consider tokens and policies.
43. **Does `GetTempFileName` create a file?** Yes, per the .NET contract; `GetRandomFileName` only generates a name.
44. **Can container root always write to host bind mounts?** No; mappings, ACLs, and mount options can block it.
45. **What is the most reliable diagnostic method?** Identify the real operation and process, inspect file + parent + ACL/mount, apply the smallest-scope fix, and retest.

## 29. Checklist for Controlling Temporary and Configuration File Permissions

### 29.1. Identity and Paths

- [ ] Identified which process **actually opens/creates/deletes** the file?
- [ ] Know the process's UID/GID/supplementary groups or Windows access token?
- [ ] Distinguished terminal user from cron, CI, service, container, and task users?
- [ ] Determined absolute path, working directory, and `HOME`/config root?
- [ ] Checked the source of `TMPDIR`/`TEMP`/`TMP` or config paths?
- [ ] Never take untrusted paths as cleanup directories or high-privilege config sources?
- [ ] Checked whether the pathname may contain symlinks/reparse points?
- [ ] Checked permissions on **all ancestor directories**, not only the file?
- [ ] Distinguished file read, entry creation, and delete/rename permissions?
- [ ] Verified whether the actual account/service has needed permissions per policy?

### 29.2. Unix/POSIX Permissions

- [ ] Read owner/group/mode of both file and parent directory?
- [ ] Understood `r`, `w`, `x` on files differ in meaning from directories?
- [ ] Checked directories for missing `x`/search when a file with `r` is denied?
- [ ] Checked `umask` and requested mode at creation time?
- [ ] Used private `0600` files/`0700` directories when sensitive data warrants it?
- [ ] Checked for sticky bit presence without treating it as content protection?
- [ ] Checked ACL/mask/default ACL if supported by the filesystem?
- [ ] Considered SELinux/AppArmor, immutable flags, and read-only mounts?
- [ ] Checked UID/GID mapping on bind mounts/containers/rootless setups?
- [ ] Avoided proposing `chmod -R 777` or running as root by default?

### 29.3. Creating and Cleaning Up Temp Files Safely

- [ ] Temp files/directories created atomically with non-trivial names?
- [ ] Avoided `/tmp/fixed-name` or `/tmp/file.$$` as file protection?
- [ ] Avoided `test -e` followed by `touch` in place of safe creation?
- [ ] Used `mktemp`/verified runtime temp-file APIs?
- [ ] Restricted file/directory permissions right at creation, without waiting for post-write `chmod`?
- [ ] Temp directory has proper owner/ACL and filesystem placement?
- [ ] Never assumed temp files live in RAM, are encrypted, or auto-clean on reboot?
- [ ] Cleanup deletes only job-created/owned objects whose paths remain uncompromised?
- [ ] Never ran `rm -rf` on user-input paths or unverified variables?
- [ ] Handled create/write/close/cleanup errors and business-step exit codes?
- [ ] Maintained an orphan-file cleanup policy when processes are killed/crash?
- [ ] Avoided writing secrets to temp if safer handles/sockets/secret stores exist?

### 29.4. Config Permissions and Update Workflow

- [ ] Classified whether the config contains secrets or only non-sensitive data?
- [ ] Runtime identity holds only the **minimum required permissions**?
- [ ] Config directory is not writable by untrusted users?
- [ ] File has proper owner/group/ACL and read permission for the service identity?
- [ ] Never `source`/`eval` configs supplied by untrusted parties?
- [ ] Used format-appropriate parser, validation, and error handling?
- [ ] Updates use proper staging/validation/atomic replacement?
- [ ] Checked whether staging file metadata changes owner/ACL/SELinux label upon publishing?
- [ ] Verified reload/rotation and durability if required by the system?
- [ ] Maintained valid backups/rollback without exposing secrets?
- [ ] Avoided printing credential-containing config contents to stdout/stderr/CI logs?

### 29.5. Windows and Automated Environments

- [ ] Checked NTFS DACL, inheritance, deny ACEs, and tokens, not only owner?
- [ ] Used `Get-Acl`/`icacls` for observation; ACL edits follow authorized workflows?
- [ ] Obtained temp paths via APIs without mistaking random names/paths for private ACLs?
- [ ] Distinguished `GetTempFileName` (creates file) from `GetRandomFileName` (name only)?
- [ ] Distinguished missing permissions from sharing violations/file locks?
- [ ] Avoided granting `Everyone:F` or elevating UAC just to "test if it runs"?
- [ ] Checked which account/token Task Scheduler/Windows Services run under?
- [ ] Checked mounts, volumes, and namespaces of CI/Kubernetes/containers?
- [ ] Used read-only mounted secret configs per policy, without trying to `chmod`/overwrite?
- [ ] Reran the **actual job/runtime** and verified permissions of **newly created files**?

**Takeaway:** access permissions for temporary files or configuration files are not decided solely by a filename or a single `ls -l` line. Look at **process identity**, ability to **traverse parent directories**, file/ACL rights, OS mounts/policies, and **how files are created**. For temp data, prefer atomic creation, private permissions, and ownership-verified cleanup; for configs, protect both file and directory, parse as data, and update via staged/validated workflows. On both Unix and Windows, the sound solution is **granting least privilege and verifying on the real runtime**, never opening permissions to everyone or elevating rights to mask an unidentified error.
