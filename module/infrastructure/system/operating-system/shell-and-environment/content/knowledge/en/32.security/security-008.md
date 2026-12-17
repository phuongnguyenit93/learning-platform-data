# Loading Configuration or Scripts From Sources With Improper Write Permissions

## 1. How Can a Single Configuration-Loading Line Shift a Trust Boundary?

Suppose there is a system-administered backup task. The task runs under a service account with permissions to read critical data. Inside the script is a line:

~~~bash
# Example for reading/analysis only; do not run with elevated privileges.
. /opt/example/config/backup.env
~~~

The author intended to use this file to pull variables such as the environment name and output directory. However, the dot in Bash/POSIX shells is a command that **loads and executes shell source directly in the current shell**. If <code>/opt/example/config/backup.env</code> or one of its path components can be modified by an untrusted party, that party can place shell commands into the file, which the service account will execute the next time the job runs.

The weakness here is **not** that the dot has a secret meaning or a Bash-specific bug. The weakness is that **code executed with the privileges of a trusted process was fetched from a source that a lower-trust principal can modify**.

A similar example in PowerShell:

~~~powershell
# Example for analysis, do not dot-source untrusted files.
. 'C:\ProgramData\ExampleApp\config\startup.ps1'
~~~

If the <code>.ps1</code> file resides in a directory where an untrusted user has Modify permission, dot-sourcing can inject code modified by that user into a PowerShell process running with higher privileges.

The lesson **"Loading Configuration or Scripts From Sources With Improper Write Permissions"** belongs to the **Security** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Per the module's goals, learners must master shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripts, PATH, and the differences between Bash and PowerShell to automate safely and inspectably. Those skills are only trustworthy when **command and configuration sources cannot be replaced unintentionally**.

**Learning objectives:**

1. Distinguish **reading configuration data** from **executing code from a file**.
2. Identify trust boundaries between principals with write access to a source and the executing account.
3. Read owner/group/other permissions, ACLs, directory permissions, and every path component.
4. Recognize risks when using <code>source</code>, <code>.</code>, <code>eval</code>, <code>Import-Module</code>, profiles, <code>PATH</code>, and launch environments.
5. Understand symlinks, path substitution, race/TOCTOU issues, and the limits of a point-in-time permission check.
6. Select appropriate distribution methods for configuration, scripts, and artifacts across CI, schedulers, services, and Windows Task Scheduler.
7. Write loaders that read **schema-validated data** without turning those values into code.
8. Diagnose sources with improper write permissions without applying dangerous permission fixes or running unfamiliar code.
9. Distinguish detection, containment, remediation, and post-incident verification.
10. Apply a review workflow and checklist before putting an automated task into an environment with sensitive privileges.

**Safety scope:** file-manipulation examples use hypothetical paths or a test area owned by the learner. Do not run untrusted files as root/Administrator, do not widen ACLs to "test exploitability," do not modify production cron/systemd/Task Scheduler entries, and do not perform privilege-escalation techniques. An unsafe file may exist in practice; the first duty is to **observe without executing** and then report to the system owner.

## 2. Threat Model: Who Can Modify, Who Will Execute?

Let us define:

- **Source:** the script file, configuration file, module, executable, or path loaded by a process.
- **Writer:** a user, group, process, CI job, service account, or entity that can modify or replace the file/path.
- **Consumer:** the shell or application reading/loading that file.
- **Consumer privileges:** filesystem rights, network access, credentials, environment, and OS privileges held by the consumer.
- **Load time:** startup, scheduled run, per request, before command execution, or on module autoload.
- **Trust boundary:** the difference in privilege or trust level between the writer and the consumer.

A concerning source does not have to be <code>world-writable</code>. Whenever a user, group, pipeline, or account can alter contents **without being authorized to control the consumer's behavior**, a permission-design flaw already exists.

### 2.1. Diagram of Turning Lower-Trust Data Into High-Privilege Code

~~~mermaid
flowchart TD
    A["Untrusted user or job has write access"] --> B["Config/script file or containing path"]
    B --> C["Task scheduler / service selects file"]
    C --> D{"Loaded by which method?"}
    D -->|"source, dot-source, eval, module import"| E["Executes code in consumer context"]
    D -->|"Schema-based data parser"| F["Extracts values only; validates and uses as data"]
    E --> G["Commands run with consumer privileges/secrets/network"]
    F --> H["Operations constrained by schema and policy"]
    G --> I["Risk: altered logic, data exposure, data modification"]
    H --> J["Still must control config permissions and side effects"]
~~~

The diagram illustrates **potential risk**. Not every editable configuration file permits arbitrary command execution: that also depends on **how the parser consumes the file**, how fields are used, and the process's privileges.

### 2.2. Impact Classification Table

| Source | Who can modify | Who uses it | Primary risk |
| --- | --- | --- | --- |
| Root startup script | Regular user | Root-owned scheduled task | Privilege boundary crossing |
| Administrator's PowerShell profile | Another account with Modify rights | Administrator opening a shell | Code runs at startup with admin token |
| CI script after pull-request checkout | Untrusted PR contributor | Job with deploy secrets | Secret exposure or altered deployment |
| Sourced .env file | Unmanaged group | Service account | Unintended shell command execution |
| Module in PSModulePath | Folder writable by another user | Privileged PowerShell process | Module shadowing/hijacking |
| Executable on PATH | Directory writable by another user | Scheduled script invoking command by name | Running a replaced executable |
| JSON configuration | Untrusted writer | Service parsing JSON | Altered endpoint/path/permissions, even without shell code |
| Temp file with predictable name | Multiple users/processes | Task using file in subsequent run | File replacement/symlink/race |

**Governance objective:** allow only trusted identities to edit **sources capable of controlling the consumer**. This is a problem of permissions and chain of trust, not merely file extensions.

## 3. "Loading" Does Not Mean the Same Thing in Every Program

Distinguish four ways of using a file:

| Usage | Example | File interpreted as | Consequence |
| --- | --- | --- | --- |
| Direct execution | <code>bash task.sh</code> | Shell code | Commands in the file execute |
| Loading into current shell | <code>source settings.sh</code> | Shell code | Code runs in caller's own session |
| Data parsing | <code>ConvertFrom-Json</code>, safe INI parser | Data fields | Does not become shell code by itself, but values remain dangerous if misused |
| Extension import | <code>Import-Module</code> | Module that may contain code/initialization | Code can run on import or command invocation |

### 3.1. A .env Extension Does Not Turn Contents Into Pure Data

~~~bash
# Harmless example contents:
APP_MODE=demo
OUTPUT_DIR=/var/tmp/example
~~~

If <code>.env</code> is consumed via Bash <code>source</code> or <code>.</code>, the shell treats it as **source code**. Command substitutions, expansions, function definitions, redirections, and arbitrary commands can appear in the file.

There is no "automatic secure parser" just because someone named the file <code>config.env</code>.

### 3.2. JSON Is Not Executed by the Parser, Yet Still Exercises Control

A JSON file parsed as data does not run a shell on its own:

~~~json
{
  "mode": "check",
  "timeoutSeconds": 15,
  "outputDirectory": "/var/tmp/example"
}
~~~

However, if the application lets a writer arbitrarily set <code>outputDirectory</code> to a critical path and a script runs delete/write commands without checking, risk persists even though the file contains no source code. **Data-only parsing is one layer of defense**, not a replacement for validation, authorization, path ownership, and side-effect limits.

### 3.3. YAML Files and "Unsafe" Loaders

Some YAML libraries offer object/tag deserialization modes with execution or class-instantiation semantics. Never use unrestricted deserializers on untrusted YAML. At the shell layer, do not equate YAML syntax with shell assignments or PowerShell data files either.

**Principle:** know **exactly which parser**, which schema, and where data turns into commands or program names before trusting a source.

## 4. Controlling Permissions Means Controlling the Ability to *Alter Behavior*

A readable script (r) usually must **be read** by the consumer. Yet a writer with write access (w) to the file or file-replacement rights via the directory can alter what gets loaded. Key distinctions:

- **Read permission:** allows viewing contents if path components also allow traversal.
- **Write permission to the file:** can modify the file's bytes unless OS/ACLs restrict it.
- **Write + search/execute permission to the directory:** can create, delete, or rename entries in the directory, subject to sticky bit/ACL and policy rules.
- **Owner/ACL control:** can grant further rights or alter owner/permissions if policy permits; do not look only at displayed mode bits.
- **Process privileges:** determine the impact when a file is loaded.

### 4.1. "Only Root Can Write the File" Is Not Enough if the Directory Allows Replacement

Illustrative example:

~~~text
/opt/example/                    owned by root, mode 0755
/opt/example/bin/                owned by root, mode 0777   <-- risk
/opt/example/bin/verify.sh       owned by root, mode 0644
~~~

Even though <code>verify.sh</code> has no write bit for others, if an untrusted user can modify its directory entry via directory permissions, that user can **swap the file invoked by the scheduler** under applicable filesystem conditions.

You must inspect the **entire chain of directory components** and symlinks/reparse points, not just the mode of the final file.

### 4.2. Write Access by the Same User Can Still Be Improper

A user running both a browser/untrusted downloads and privileged automation under **the same identity** can inadvertently create a weak trust boundary. User-level write permission is not necessarily a POSIX permission bug, yet **a workflow running untrusted code as the same user and then loading it into a job holding secrets** can still pose risk.

Do not ask only "is the file world-writable?" Ask **which users/applications are allowed to alter the consumer's logic**.

### 4.3. Execute Permission Does Not Determine Whether a File Can Be Sourced

On Unix, a <code>0644</code> file can be read and sourced by a shell if the consumer has read permission and path traversal; it does not need the execute bit when invoked via <code>. file</code> or <code>bash file</code>.

Therefore, removing <code>chmod +x</code> does not disable execution if another launcher reads the script through an interpreter.

## 5. Secure Design Principles Before Platform Specifics

1. **Separate code and data:** package scripts from trusted sources; keep configs strictly as schema-governed data.
2. **Least privilege for writers:** only identities responsible for maintaining code may modify code files or containing directories.
3. **Least privilege for readers/consumers:** processes only hold permissions to read needed secrets and write required outputs; avoid running as root unnecessarily.
4. **Trust the entire path:** parent directories, symlinks, mounts, CI workspaces, and the artifact supply chain all matter.
5. **Versioning + integrity:** review script/artifact sources and pin them using appropriate versions/digests/signatures.
6. **Minimize race windows:** check-then-use on a file is not atomic; use deployment and file-handling patterns that prevent replacement.
7. **Do not rely solely on extensions or execution policy:** <code>.sh</code>, <code>.ps1</code>, <code>.env</code>, and <code>.json</code> are not inherently safe.
8. **Fail closed on ambiguous provenance:** refuse to load files that were modified, have the wrong owner, or come from an untrusted workspace.
9. **Record identity and audit:** know who can modify, who approved, which process loaded it, and when.
10. **Verify post-deployment:** confirm the right code/version actually runs, not merely that a file exists.

**A mental formula:** risk rises when *writers have lower trust than the consumer* and *the source directly influences code, command selection, or resource permissions*.

## 6. Unix/Linux: Reading Owner, Group, and Permission Bits Accurately

On POSIX-like systems, a listing typically shows columns such as:

~~~text
-rw-r--r-- 1 root root 640 ... /opt/example/config/backup.env
drwxr-xr-x 2 root root 4096 ... /opt/example/config
~~~

The first character indicates the object type, followed by three permission groups: **owner**, **group**, and **others**. For regular files, the three characters <code>rwx</code> can appear in each group.

| Symbol | Regular file | Directory |
| --- | --- | --- |
| <code>r</code> | Read contents | List entries (still depends on traversal) |
| <code>w</code> | Modify contents | Add/remove/rename entries per OS rules |
| <code>x</code> | Direct execution when applicable | Traverse/search a path component |
| <code>-</code> | Corresponding permission absent | Corresponding permission absent |

### 6.1. Understanding Octal Modes

| Mode | Meaning for typical owner/group/other file | Contextual guidance |
| --- | --- | --- |
| <code>0644</code> | Owner rw, group r, others r | Publicly readable config if contents are non-sensitive and path is trusted |
| <code>0640</code> | Owner rw, group r, others - | Config readable only by the service group |
| <code>0600</code> | Owner rw, group -, others - | Secret file managed by the appropriate owner |
| <code>0755</code> | Owner rwx, group r-x, others r-x | Trusted script/executable permitted for others to run |
| <code>0750</code> | Owner rwx, group r-x, others --- | Script restricted to group read/execute |
| <code>0666</code> | Every principal in mode bits has rw | Risk when used for high-impact code/config |
| <code>0777</code> | Every principal has rwx | Especially risky for a directory holding files loaded by a privileged job |

**There is no single "universally safe mode for every file."** Appropriateness depends on **owner UID/GID, group membership, ACLs, directory chain, mounts, and consumer**.

### 6.2. Read-Only Checks on Linux

~~~bash
# Read metadata of specified paths; does not modify files.
ls -ld -- /opt/example /opt/example/config
ls -l -- /opt/example/config/backup.env
stat -c '%A %a %U %G %n' -- /opt/example/config/backup.env
~~~

<code>stat -c</code> follows GNU/Linux syntax; on macOS/BSD, <code>stat</code> uses different options, such as <code>stat -f</code>. Do not place this syntax in cross-platform scripts without checking OS/tool version.

### 6.3. "Group-Writable" Requires Evaluating Group Membership

A group-writable file such as <code>0664</code> may be appropriate if the group contains **exclusively maintainers authorized to change code** and the process is in the same trust tier. Conversely, if the group includes numerous build users or accounts that may accept untrusted data, it may be unsuitable for a root service script.

Looking at the group name alone is insufficient: verify **actual membership and additional authorization mechanisms**; organizations may also use LDAP/NSS, ACLs, and centralized administration.

### 6.4. Do Not Treat chmod as "Proof the Risk Is Fixed"

If you find a <code>0666</code> script file, a change like <code>chmod 0644</code> can reduce direct write rights, yet **does not guarantee safety** if the parent directory remains replaceable or code was already injected beforehand.

You must verify **content provenance/integrity**, directory ownership, and which identities can swap the file. Changing production permissions requires the proper owner, a rollback plan, and never running article examples blindly.

## 7. Directory Permissions and Path Chains: An Often-Overlooked Weakness

A script may reside at:

~~~text
/opt/example/bin/verify.sh
~~~

To trust that bytes come from the intended file, analyze:

~~~text
/
└── opt/
    └── example/
        └── bin/
            └── verify.sh
~~~

If an unauthorized party has write permission on **any path component**, under certain conditions they can replace an entry, route the path through a symlink, or swap the file before the consumer opens it.

### 7.1. Why Do Directory Write Permissions Matter?

In standard Unix permissions, deleting/renaming a filename depends largely on the **parent directory's** permissions, not necessarily the file's write bit. If an attacker has <code>w+x</code> on a directory without other protections, a root-owned 0644 file inside can still be replaced with another file through entry operations under matching conditions.

That is why concluding "the file is owned by root, so the root-run task is safe" can be wrong.

### 7.2. Inspecting the Path Chain on Linux With namei

~~~bash
# Read metadata only; does not execute verify.sh.
namei -l -- /opt/example/bin/verify.sh
~~~

<code>namei -l</code> on common Linux distributions displays path components and symlink resolution. Combine it with ACL and mount-point checks. If the tool is not installed, do not install packages with elevated privileges just for a lab; inspect each directory with <code>ls -ld</code> as permitted.

### 7.3. Directory Paths Containing Symbolic Links

~~~text
/opt/example/current -> /srv/releases/release-2026-12
/opt/example/current/bin/run.sh
~~~

If <code>current</code> is a symlink managed by a trusted deployment user, the release pattern can be valid. If a lower-trust account can alter that symlink, a privileged loader can read **a different release**.

Do not check only the final resolved file's permissions. Ask who can modify the symlink/entry, the directory holding the symlink, the target directories, and the deployment mechanism updating it.

### 7.4. Relative Paths Add Another Uncertainty

~~~bash
. ./config/app.env
~~~

This command depends on the process's **current working directory**. A cron job, systemd service, or CI step has a different cwd than an interactive terminal; the path may resolve to a similarly named file in a less-trusted location.

Use absolute/trusted-source-relative paths, while checking ownership and contents. **An absolute path does not create trust on its own**: an absolute directory can still be writable by the wrong principal.

## 8. ACLs, Sticky Bit, umask, and Mounts: When Mode Bits Are Not Enough

### 8.1. POSIX ACLs Can Grant Rights Beyond the Three rwx Sets

A file's mode may look restrictive while an ACL grants additional rights to a specific user/group. On Linux, use <code>getfacl</code> where installed:

~~~bash
# Read ACLs only on paths you are authorized to view.
getfacl -- /opt/example/config/backup.env
getfacl -- /opt/example/config
~~~

With ACLs, check the effective mask, extra entries, and inherited/default ACLs on directories for newly created files. A <code>+</code> sign in <code>ls -l</code> output on some systems indicates extended ACL entries; it does not replace a thorough inspection.

### 8.2. Sticky Bit Does Not Turn Shared Directories Into Trusted Script Stores

<code>/tmp</code> on many Linux systems has mode <code>1777</code>: any user can create files, while the sticky bit restricts deleting/renaming others' entries per OS rules.

That **does not mean** a privileged job can trust a fixed path like <code>/tmp/job-config.sh</code>. An attacker could pre-create the entry before the job runs, the app could create the file with wrong permissions, or races could arise around symlinks/paths.

Use secure temporary directory/file APIs, unpredictable names, proper ownership, and <code>O_EXCL</code>/<code>O_NOFOLLOW</code> policies or equivalent primitives when the threat model demands it. Never treat the sticky bit as a sole trust boundary.

### 8.3. umask Controls *Default* Permissions at Creation Time

~~~bash
# View current mask only:
umask
~~~

<code>umask 077</code> in an isolated subshell/process generally prevents newly created files from receiving group/other read/write bits from creation mode requests. However:

- It does not change permissions of **existing** files.
- It does not stop an application from picking an untrusted directory.
- It does not verify script contents.
- It does not override ACLs, ownership, or mount policies absolutely.

In automation, set an appropriate umask **inside the job's process** before creating secret/temp files rather than altering the user's global interactive shell unconditionally.

### 8.4. noexec, nosuid, and Read-Only Mounts Solve Different Problems

A <code>noexec</code> mount can block direct execution via OS mechanisms, but should not be treated as blocking an interpreter from reading a source script as data and running its logic in the shell. <code>nosuid</code> governs SUID/SGID semantics; a read-only mount blocks modification **through that mount**, while other paths or deploy rights may still change underlying contents.

Select controls based on the threat model; do not confuse a mount flag with chain-of-trust verification.

## 9. Symlinks, Hard Links, and TOCTOU: Checking the Right File, Using the Wrong One

**TOCTOU** (Time Of Check To Time Of Use) occurs when a process inspects an object at time A, yet by the time it opens/loads it at time B, the path target may have changed.

~~~mermaid
sequenceDiagram
    participant S as Script/Service
    participant F as File system
    participant W as Untrusted Writer
    S->>F: Check path owner, mode, hash
    F-->>S: State at time A
    W->>F: Change contents or entry/symlink if permitted
    S->>F: Load path at time B
    F-->>S: May be a different object
~~~

### 9.1. Common Mistake: Check-Then-Source

~~~bash
# THIS PATTERN IS INSUFFICIENTLY SAFE:
# if test -f "$path"; then
#     . "$path"
# fi
~~~

<code>test -f</code> only states that the path pointed to a regular file at that moment; it does not prove writers are trusted and does not prevent the file from changing before sourcing.

### 9.2. Hashing Does Not Solve Races if the Path Is Reused

~~~bash
# Do not treat this pseudocode as TOCTOU-safe:
# sha256sum -- "$path"  # checked at A
# . "$path"              # reopened at B
~~~

If the path can change between the two moments, the hash check may apply to different bytes than those executed. Integrity verification must be tied to **pinned/locked-permission artifacts, open file handles, or immutable releases** as supported by the platform.

### 9.3. Hard Links and Inodes Can Affect Ownership Logic

Hard links are multiple directory entries pointing to the same inode on supported filesystems. Someone permitted to modify an inode's bytes through one valid path can change the contents seen at another path. Linux hardlink/symlink protection controls can mitigate risks in some scenarios, but should not be assumed universally enabled/identical.

Therefore, running <code>stat</code> or <code>ls -l</code> is merely **observing state**, not proof that the entire code chain is verified.

### 9.4. Grant Permissions via Immutable Releases

A more reliable design for privileged scripts is:

- Code is built/reviewed from trusted sources.
- Release artifacts are verified prior to publishing.
- Files/directories belong to restricted owners and deployment principals.
- Jobs load pinned releases; writers outside the trust boundary cannot alter them.
- Deployments use atomic replacement/rename inside **trusted directories** when needed.
- Rollbacks target only verified artifacts, never unverified copies.

Even an atomic rename does not protect automatically if untrusted users retain entry-replacement rights. **Deployment directory permissions** remain essential.

## 10. When Are Group-Writable, User-Writable, or World-Writable Permissions a Problem?

Not every write permission carries equal risk. Ask three questions:

1. **Which writers can modify the source?** Do they hold trust equivalent to those authorized to release code?
2. **What can the consumer do?** Root, deployment credentials, secret access, network/write access, service account?
3. **How is it loaded?** Shell execution, module loading, data parser, command selection, template evaluation?

### 10.1. Acceptable Example in a Development Environment

A developer runs a script under their own account inside a workspace only they can edit. This is normal workflow; user-writable files alone do not demonstrate privilege escalation.

However, if the workspace accepts pull requests from untrusted contributors and the same user holds deploy tokens/an SSH agent, risk must be re-evaluated. Having the same UID does not mean all code sources share the same process-level trust.

### 10.2. Dangerous Example in a Privileged Environment

A root-owned cron script automatically sources a file from a shared directory editable by many unprivileged users. When one changes the source, the root job can execute unintended code. Naming the file <code>settings</code> or keeping mode 0644 on the leaf path does not compensate for a dangerous directory writer.

### 10.3. Do Not Classify by a Single Permission Bit

**Group-writable** may be acceptable if the group consists strictly of trusted release maintainers and the consumer account is not in a higher trust tier. **World-writable** on scripts/configs used with elevated privileges is a serious warning sign, though sticky bits/ACLs/namespaces and ownership can complicate the technical picture.

The goal is **evaluating effective permissions and content-modification paths**, not running `mode & 022 == 0` and declaring the system safe.
## 11. Bash and POSIX Shells: source, Dot, and eval Are Code-Loading Points

In Bash:

~~~bash
# In a test environment, only with verified files:
source ./trusted-settings.sh
. ./trusted-settings.sh
~~~

Both forms load shell code into the **current shell**. POSIX sh supports the dot <code>.</code>; the keyword <code>source</code> is primarily Bash and some other shells. The file is not executed as an isolated child process when dot-sourced.

### 11.1. Sourcing Can Alter the Caller Shell's Entire Behavior

Beyond configuration variables, a sourced file can:

- Reset <code>PATH</code>, <code>IFS</code>, <code>CDPATH</code>, options, and the environment.
- Define or override functions, aliases, and traps.
- Change cwd using <code>cd</code>.
- Invoke other programs or open network connections.
- Read files/credentials accessible to the caller shell.
- Write stdout/stderr and alter the execution flow's exit status.
- Call <code>return</code>, <code>exit</code>, or alter control flow in applicable contexts.

Harmless example to illustrate impact:

~~~bash
# This merely models state mutation in a learner's lab.
# File contents are already trusted:
APP_MODE=check
PATH=/usr/bin:/bin
~~~

If a root shell sources that file, the root shell's environment state changes. If the file can be edited by a lower-privilege user, the impact is far greater than an app merely reading an <code>APP_MODE</code> string.

### 11.2. eval Directly Turns Data Into Code

~~~bash
# DO NOT USE with untrusted data:
# eval "$config_line"
~~~

<code>eval</code> parses and executes a string's contents as shell commands. Even when double-quoted during the initial expansion, it gets **reparsed** by <code>eval</code>. This turns input into shell syntax.

The same holds for <code>bash -c "$user_input"</code> or <code>sh -c "$config"</code>: they are suited only for **controlled code**, not arbitrary data from uploaded files or environments outside the trust boundary.

### 11.3. Command Substitution Can Execute Immediately Upon Sourcing

A line resembling a shell assignment can contain expansions with execution semantics:

~~~bash
# Harmless example to read, DO NOT pull from untrusted sources:
# APP_MODE=$(printf 'check')
~~~

In Bash/POSIX shells, <code>$(...)</code> represents command substitution. When sourcing the file, the interior executes before the assignment completes. Thus, a "KEY=value-only file" is unsafe if interpreted by a shell parser without source control.

### 11.4. Shell Options Do Not Sandbox Sourced Files

<code>set -euo pipefail</code> aids error handling in Bash, but **creates no sandbox** for sourced code. Quoting the variable in <code>source "$config_path"</code> keeps the path as a single argument; it **does not verify contents or ownership**.

### 11.5. Do Not Source "Every File in the Config Directory"

A loop sourcing every glob-matched file in a directory writable by multiple users allows a new file to be loaded without review. Danger lies not only in existing file bytes, but in the **ability to create new entries** in the directory.

If a design needs plugin loading, enforce an allowlist, provenance, signatures/versions, and controlled ownership instead of loading blindly by extension or directory enumeration.

## 12. Bash Startup: BASH_ENV, ENV, .bashrc, and Profiles Are Also Code Sources

Code loading does not happen only at explicit <code>source</code> lines in a script. Shells have **startup behaviors** and automatically read file paths depending on launch mode.

### 12.1. BASH_ENV for Non-Interactive Bash

Under standard Bash behavior, when starting a non-interactive shell, Bash can read the file specified via the <code>BASH_ENV</code> variable. Conceptual illustration:

~~~text
Runner sets environment
    |
    +-- BASH_ENV points to a script
    |
    +-- Non-interactive Bash startup
            |
            +-- May read BASH_ENV script before main logic
~~~

If an attacker controls a privileged launcher's environment or the file pointed to by <code>BASH_ENV</code>, shell startup can load code earlier than the very first line of the business script.

**Not every Bash invocation reads BASH_ENV:** privileged invocation, flags, modes, shell versions, and startup semantics have exceptions. For privileged jobs, inspect the launcher itself and do not accept unmanaged environments from lower-trust sources.

### 12.2. ENV and Login/Interactive Shells

Many shells such as interactive POSIX sh/ksh have mechanisms involving <code>ENV</code>; Bash login/interactive shells follow specific rules for <code>/etc/profile</code>, <code>~/.bash_profile</code>, <code>~/.profile</code>, and <code>~/.bashrc</code> depending on mode.

Do not assume <code>~/.bashrc</code> is always read in CI, or that <code>bash -lc</code> always skips all interactive code. Shell startup files are **code sources**; write permissions on them must match the loading process.

### 12.3. A Mis-Writable Profile Can Become a Privilege-Escalation Pivot

If a privileged process uses another account's profile, or if a profile/root startup file has improper ACLs/writable parents, code in the profile can run with consumer privileges when a new session starts.

The durable fix is **separating privileges and startup contracts**, not adding profile-skipping tricks blindly. <code>--noprofile</code>, <code>--norc</code>, or <code>-NoProfile</code> can eliminate certain startup sources, but do not verify all remaining dependencies.

### 12.4. CDPATH, PATH, IFS, and Variables Affecting Interpretation

An environment variable may contain no code yet alter shell behavior: <code>PATH</code> selects which executable runs; <code>CDPATH</code> affects how <code>cd</code> searches directories in certain cases; <code>IFS</code> affects word splitting; locale can change parsing/collation.

Do not ingest an entire environment from a source with improper write permissions merely because it contains no <code>.sh</code> file.

## 13. Bash: Reading Configuration as Schema-Validated Data

For simple keys such as <code>APP_MODE</code> and <code>RETRIES</code>, sourcing the file is unnecessary. A loader that only reads text and validates values significantly shrinks the code-execution boundary.

### 13.1. File Contract

~~~text
APP_MODE=check
RETRIES=3
~~~

Rules:

- UTF-8/ASCII text without BOM if required by the parser.
- One <code>KEY=value</code> pair per line; no shell quoting/expansion.
- Only two keys allowed.
- <code>APP_MODE</code> must be <code>check</code> or <code>report</code>.
- <code>RETRIES</code> must be an integer from 1 to 5.
- Duplicate keys are rejected.
- Unknown keys or invalid characters are rejected.
- File path/provenance are still verified separately before deployment.

### 13.2. Illustrative Bash Parser (No eval/source)

~~~bash
#!/usr/bin/env bash

load_config() {
    local config_file=$1
    local line key value
    local seen_mode=0
    local seen_retries=0

    APP_MODE=''
    RETRIES=''

    [[ -f $config_file && -r $config_file ]] || return 2

    while IFS= read -r line || [[ -n $line ]]; do
        [[ -z $line || $line == \#* ]] && continue

        # Accept only a valid key before the = sign.
        [[ $line == *=* ]] || return 2
        key=${line%%=*}
        value=${line#*=}

        case $key in
            APP_MODE)
                (( seen_mode == 0 )) || return 2
                [[ $value == check || $value == report ]] || return 2
                APP_MODE=$value
                seen_mode=1
                ;;
            RETRIES)
                (( seen_retries == 0 )) || return 2
                [[ $value =~ ^[1-5]$ ]] || return 2
                RETRIES=$value
                seen_retries=1
                ;;
            *)
                return 2
                ;;
        esac
    done < "$config_file"

    (( seen_mode == 1 && seen_retries == 1 ))
}

if (( $# != 1 )); then
    printf 'Usage: %s CONFIG_FILE\n' "$0" >&2
    exit 2
fi

if ! load_config "$1"; then
    printf 'Invalid or unreadable configuration\n' >&2
    exit 2
fi

printf 'Validated mode=%s, retries=%s\n' "$APP_MODE" "$RETRIES"
~~~

**Key difference:** the parser reads text via <code>read -r</code>, splits at the first equals sign, dispatches keys with <code>case</code>, validates values, and **does not ask the shell to parse file contents as code**. Any <code>$(...)</code> inside a value remains literal text and is not executed; moreover, because the value is not in the valid allowlist, the example rejects it.

**Improvements needed in real applications:** this illustration checks only the argument count and does not enforce strict source size/line limits, BOM/CRLF handling, Unicode normalization, symlink-race prevention, safe path resolution, or state rollback if parsing fails partway through. For critical systems, standard runtime parsers + schema validation + file provenance are easier to maintain.

### 13.3. Data-Only Does Not Fix Bad Permissions

A schema-enforcing parser avoids executing shell code from the file. Yet if an untrusted user can change <code>APP_MODE=report</code> to <code>APP_MODE=check</code>, they can still alter **business behavior**. Depending on impact, the file still needs protection against unauthorized modification, version control, and auditing.

### 13.4. Do Not Grant Privileges Based Only on Config Values

A config file containing <code>RUN_AS=root</code> is not an authorization command. A process must never elevate its own privileges merely from a text value; privileges must be governed by the OS/policy and launcher.

## 14. PATH: Loading Executables by Name Is Also a Trust Boundary

Even if a script calls <code>source</code> on nothing, it might invoke:

~~~bash
# For analysis, do not run when tool path is unknown:
# backup-tool --verify
~~~

The shell must locate <code>backup-tool</code> via PATH and command resolution. If a directory searched **before** the trusted executable's path is writable by a lower-trust user, the command name can resolve to a different executable.

### 14.1. Path Order Example

~~~text
PATH=/home/build/tmp-tools:/usr/local/sbin:/usr/bin:/bin
      ^^^^^^^^^^^^^^^^^^^^^
      directory requiring check on who has write access
~~~

If a privileged job uses such a PATH, anyone allowed to write to <code>/home/build/tmp-tools</code> may be able to influence the job's executable selection.

Do not run <code>which</code> or <code>command -v</code> and assume the path is trustworthy: those commands only observe resolution at that instant. Checking owner/ACLs/parent directories and artifact provenance is what makes the check complete.

### 14.2. Empty Entries in PATH

Depending on shell/OS, an empty PATH entry can mean the **current working directory**; if a job runs in an untrusted directory, that becomes a weakness. Avoid <code>PATH=:/usr/bin</code> or <code>PATH=/usr/bin:</code> in privileged automation without clear necessity.

### 14.3. Sudo and Environment Filtering

Sudoers may configure <code>secure_path</code>/<code>env_reset</code>, making PATH in a privileged command differ from the caller shell. Do not treat that as comprehensive proof that scripts are safe: the service may still source bad files, another launcher may bypass sudo policy, or an executable's absolute path may reside in an untrusted directory.

For high-privilege jobs, pin trusted absolute executable paths and avoid accepting PATH from lower-trust sources. Even so, **an absolute path alone does not prevent file replacement inside a writable directory**.

### 14.4. Shell Functions, Aliases, and Command Hashing

Bash has functions, aliases in certain modes, and a command hash table; PowerShell has its own alias/function/module resolution. A command name may not point to the external program the author assumed.

Check <code>type -a</code> in Bash or <code>Get-Command -All</code> in PowerShell to see what the shell will invoke. To reduce risk, pin trusted absolute program paths and avoid inheriting functions/aliases from untrusted startup code.

## 15. Environment Files: Does Every System Interpret Them Like a Shell?

Filenames like <code>.env</code> or <code>EnvironmentFile</code> easily cause confusion. Some frameworks use **dotenv parsers** reading key-value pairs under their own grammar; systemd <code>EnvironmentFile=</code> has its own assignment syntax; shell <code>source</code> executes Bash/sh code.

| Mechanism | File contents interpreted as | Consequence |
| --- | --- | --- |
| Bash <code>. file</code> | Shell code | Can execute commands/expansions |
| PowerShell dot-source .ps1 | PowerShell code | Can execute commands in caller scope |
| systemd <code>EnvironmentFile=</code> | Environment assignments per systemd grammar | Not a POSIX shell script parser |
| App's dotenv parser | Key/value per library grammar | Does not run shell code by default |
| Standard JSON parser | Typed data | Does not run shell code by itself |
| PowerShell data file restricted import | Supported PowerShell data subset | Must inspect grammar and field usage |

### 15.1. Do Not Use source as a Substitute for the Official Parser

An environment file containing quotes, spaces, or dollar signs can be interpreted differently by systemd/dotenv parsers than by a shell. If a script loads it via <code>source</code>, it can **execute expansions** or misparse data.

Choose one clear grammar, validate the schema, and use the same parser across test and deployment. Do not author configs meant to be "readable by every tool" based solely on a few trivial examples.

### 15.2. EnvironmentFile Can Still Drive Dangerous App Behavior

Although systemd does not execute shell code when parsing <code>EnvironmentFile</code>, values can change endpoints, PATH, HOME, library search paths, or arguments consumed by the app/service. If the file is writable by a lower-trust user while the service runs with elevated privileges, it remains a **risky configuration**.

### 15.3. Secrets in Environment Files Require Dedicated Policy

A secret file may require mode 0600 and service-identity ownership, or better yet, platform credential providers/secret stores. Do not dump secrets into logs, shell tracing, or environment dumps for "debugging."

A file with restricted read access yet **overly broad write access** can still be used to alter credentials, endpoints, or data destinations.
## 16. PowerShell: Dot-Sourcing, Invoke-Expression, and Import-Module Are Also Code Loading

In PowerShell, a dot before a path dot-sources a script:

~~~powershell
# Illustration only with reviewed and trusted script files:
. 'C:\ProgramData\ExampleApp\scripts\settings.ps1'
~~~

Unlike reading JSON, dot-sourcing executes PowerShell statements in the caller's scope. If the source file has improper write permissions, the consumer's behavior can be altered.

### 16.1. Difference Between Dot-Sourcing and Calling a Script

~~~powershell
# Two invocations with different scoping:
# .  '.\trusted.ps1'  # dot-sources into current scope
# &  '.\trusted.ps1'  # calls script in an appropriate execution scope
~~~

The <code>&</code> (call operator) generally runs the script in a script scope rather than dot-sourcing. This can limit leaking variables/functions into the caller, yet **creates no security sandbox**: the script still holds the filesystem/network/process rights of the running account.

If the file can be modified by a lower-trust writer, both are risky. Do not treat "using & instead of ." as an adequate trust boundary.

### 16.2. Invoke-Expression Also Turns Text Into Code

~~~powershell
# DO NOT USE with untrusted data:
# Invoke-Expression $configContent
~~~

<code>Invoke-Expression</code> parses text as PowerShell commands. If the text comes from an uploaded file, command output, or an untrusted party's config, this constitutes **code injection**.

Risk reduction means **invoking specific executables/cmdlets with parameters** or parsing data with a schema-enforcing parser. Quoting strings before passing them to <code>Invoke-Expression</code> does not guarantee every parser/expansion layer is safe.

### 16.3. Import-Module Can Run Initialization Code

~~~powershell
# This checks command existence only, does not import code:
Get-Command Import-Module
~~~

A PowerShell module can be a script module <code>.psm1</code>, a binary module DLL, or a module manifest coordinating additional modules/scripts. <code>Import-Module</code> can run initialization, execute module code, and load dependencies.

If a module directory searchable via <code>PSModulePath</code> is writable by a lower-trust principal, a privileged process calling <code>Import-Module SomeName</code> can suffer **module shadowing/replacement**.

### 16.4. Do Not Execute Configs as .ps1 Merely for Convenience

If the goal is purely configuration:

~~~powershell
# Illustrating static values only:
$Mode = 'check'
$Retries = 3
~~~

then there is no need to grant the configuration file the ability to invoke PowerShell commands. Choose JSON or a PowerShell data file under an appropriate schema and policy, with explicit write permissions.

## 17. PowerShell Profiles, PSModulePath, and Module Auto-Loading

A PowerShell process can read profile scripts at startup by user/host/scope and can auto-load modules when a command is invoked. These mechanisms are **indirect code-loading paths** that sometimes do not appear inside the business script itself.

### 17.1. Checking Profile Paths in the Actual Process

~~~powershell
$PROFILE
$PROFILE.CurrentUserCurrentHost
$PROFILE.CurrentUserAllHosts
$PROFILE.AllUsersCurrentHost
$PROFILE.AllUsersAllHosts
~~~

Paths can differ between Windows PowerShell 5.1 and PowerShell 7.x. A profile may not yet exist; a displayed path does not mean the file has been loaded.

For security evaluation, ask **who can modify profile files and each parent directory**, which identity runs the process, and whether profiles are permitted to inject commands into automation.

### 17.2. -NoProfile Reduces Startup Sources but Is Not a Sandbox

~~~powershell
# Illustrating a non-interactive launcher running only approved scripts.
# pwsh -NoProfile -NonInteractive -File ./approved-job.ps1
~~~

<code>-NoProfile</code> skips profile startup per PowerShell mechanics. Yet the process still has an inherited environment, PATH, module paths, autoloading behavior, and APIs capable of reading other files. It does not by itself verify that the target script or modules are trustworthy.

### 17.3. Observing Module Paths

~~~powershell
$env:PSModulePath -split [IO.Path]::PathSeparator

Get-Module -ListAvailable |
    Select-Object Name, Version, Path
~~~

This is metadata inspection, not module importing. If a privileged process has `PSModulePath` pointing to user-writable folders from a different trust tier, analyze module resolution and code provenance. Default module paths differ between Windows PowerShell and PowerShell 7; do not generalize from one host to every job.

### 17.4. Auto-Loading and Command Names

PowerShell can automatically import a module when a command name is resolved. If the module originates from a path with improper write permissions, a command like <code>Some-ApprovedCommand</code> can trigger unexpected code loading.

Do not inspect only the script file while overlooking **module name lookups, profiles, formatting/type configurations, and dependencies**. Related assets must also be treated as part of code deployment.

### 17.5. What to Prioritize

- Pin versions and paths of managed modules.
- Separate high-privilege jobs from user-writable PSModulePath locations.
- Do not use download folders or untrusted PR workspaces as module sources for privileged jobs.
- Evaluate inherited ACLs and reparse points along the chain.
- Do not import suspicious modules just to test whether they are malicious; inspect metadata, review artifacts, and investigate in an isolated environment.

## 18. PowerShell Data Files and JSON: Structured Data Still Needs Protection

PowerShell supports <code>.psd1</code> data files using hashtable-like syntax, and <code>Import-PowerShellDataFile</code> applies restrictions intended to read only the supported data-language subset instead of running arbitrary PowerShell statements like dot-sourcing a script.

### 18.1. Do Not Equate Three Ways of Reading .psd1

~~~powershell
# Methods with distinct semantics:
# . '.\settings.psd1'                        # Dot-source: code loading
# Import-PowerShellDataFile -LiteralPath ... # Constrained data-file import
# Import-Module '.\SomeModule.psd1'          # Module manifest import can load code
~~~

A module manifest <code>.psd1</code> can legitimately specify <code>RootModule</code>, <code>NestedModules</code>, <code>ScriptsToProcess</code>, or other dependencies. **Import-Module is not a harmless data parser.**

### 18.2. JSON With a Strict Schema Is a Cross-Platform Choice

A data file:

~~~json
{
  "Mode": "check",
  "Retries": 3
}
~~~

can be read with a JSON parser. This file will not automatically execute PowerShell code merely because of its <code>.json</code> extension; however, **the application must not use values as command text** via <code>Invoke-Expression</code>, <code>Start-Process</code> with arbitrary paths, or invoking scripts from untrusted paths.

### 18.3. Sample Parser in PowerShell

~~~powershell
param(
    [string] $ConfigPath
)

if ([string]::IsNullOrWhiteSpace($ConfigPath)) {
    [Console]::Error.WriteLine('Missing -ConfigPath')
    exit 2
}

try {
    # Use explicit parser and decoder; small example, do not load large files.
    $fullPath = (Resolve-Path -LiteralPath $ConfigPath -ErrorAction Stop).ProviderPath
    $utf8 = New-Object System.Text.UTF8Encoding($false, $true)
    $json = [IO.File]::ReadAllText($fullPath, $utf8)
    $cfg = ConvertFrom-Json -InputObject $json -ErrorAction Stop

    $names = @($cfg.PSObject.Properties.Name)
    foreach ($name in $names) {
        if ($name -notin @('Mode', 'Retries')) {
            throw 'Unknown configuration field'
        }
    }

    if ($names.Count -ne 2) {
        throw 'Missing required configuration field'
    }

    if ($cfg.Mode -notin @('check', 'report')) {
        throw 'Invalid Mode'
    }

    # Minimal demo; production must verify JSON type before casting.
    $retryCount = [int]$cfg.Retries
    if ($retryCount -lt 1 -or $retryCount -gt 5) {
        throw 'Retries must be in range 1..5'
    }

    [pscustomobject]@{
        Mode = $cfg.Mode
        Retries = $retryCount
    } | ConvertTo-Json -Compress

    exit 0
}
catch {
    [Console]::Error.WriteLine('Invalid or unreadable configuration')
    exit 2
}
~~~

**Strengths:** only parses JSON, checks an allowlist of fields and values, and never passes config text through the PowerShell parser. Yet this is a demo, not a security-complete loader:

- JSON input with duplicate property names or case variants may be normalized by the parser depending on version/object construction; strict schemas need a parser handling duplicates and formatting per contract.
- An <code>[int]</code> cast can accept string-formatted numbers; production should enforce the exact JSON numeric type before conversion.
- Large files can consume excessive memory; apply size/depth limits.
- Symbolic links/reparse points and TOCTOU must be handled at the file-opening/deployment boundary.
- Syntactically valid JSON can still steer business logic if the writer is untrusted.

### 18.4. Data Files Need Protection Proportional to Impact

A config controlling only terminal colors does not require the same permissions as one altering database endpoints or credentials. If a file can change deletion paths, module sources, or data-destination URLs, its write permissions must match the **privilege required to authorize that behavior**.

## 19. Windows ACLs: Check Effective Permissions, Not Just the ReadOnly Attribute

On NTFS, rights are typically represented via **security descriptors, owners, DACL entries, inheritance**, and group memberships; on network shares, **share permissions** also combine with filesystem ACLs.

### 19.1. The ReadOnly File Attribute Is Not a Security Boundary

A file carrying the Windows ReadOnly attribute can still be altered by an account with sufficient permissions to change attributes, write to the file, or replace directory entries. NTFS DACLs are a primary part of controlling effective access.

Do not see the "Read-only" checkbox in file properties and conclude nobody can edit the script.

### 19.2. Rights to Inspect

- Read/ReadAndExecute for the principal loading the file.
- Write/Modify/FullControl held by untrusted principals.
- Delete/DeleteSubdirectoriesAndFiles when assessing directory-entry replacement ability.
- WriteDac/ChangePermissions, TakeOwnership, and owner controls per policy.
- Inherited ACEs from the parent directory.
- Share permissions if using UNC/network paths.
- Reparse points/junctions/symlinks leading to different targets.

An NTFS ACL combines **Allow/Deny ACEs, group membership, and inheritance**. Reading a single line saying "Users: Read" is not enough to determine effective access when multiple rules overlap.

### 19.3. Read-Only Inspection in PowerShell

~~~powershell
# Read ACLs only; replace path with an authorized file within scope.
$path = 'C:\ProgramData\ExampleApp\scripts\startup.ps1'
Get-Item -LiteralPath $path -Force
Get-Acl -LiteralPath $path |
    Select-Object Owner, AreAccessRulesProtected, AccessToString
~~~

Parent directory ACLs must be checked similarly. <code>Get-Acl</code> lists the rules, without automatically computing **every effective permission** for a specific user when deny/allow precedence, nested groups, token privileges, or share rights interact.

### 19.4. icacls for Observing ACLs

~~~powershell
# Read ACLs only; do not use /grant or /reset in labs:
icacls 'C:\ProgramData\ExampleApp\scripts\startup.ps1'
icacls 'C:\ProgramData\ExampleApp\scripts'
~~~

<code>icacls</code> can reveal inherited entries, Modify/FullControl grants, and group identities. Still, interpretation depends on SIDs/group memberships and the actual process token. Never run <code>icacls /grant Everyone:(F)</code> to test; that weakens the system.

### 19.5. C:\ProgramData Is Not Automatically Safe for Every File

<code>C:\ProgramData</code> is commonly used by applications to store data, yet subdirectory ACLs are decided by the installer, organization, or operators. A service running as Administrator or SYSTEM that loads `.ps1` files from a subfolder writable by Standard Users faces serious risk.

What must be checked is the **actual write permissions on the folder and loaded file**, not whether the folder name sounds system-owned.

## 20. CMD/Batch and Windows Executable Search Order

In CMD, batch files can load/run other commands via <code>call</code>, invoke <code>.cmd</code>/<code>.bat</code> files, or call executables by name without a path. A scheduled job launched with elevated privileges that invokes a command name from an improperly writable location can have its behavior altered.

### 20.1. The CMD Parser Creates No Trust

~~~bat
@echo off
rem Illustrates the concept; DO NOT run untrusted files:
rem call C:\ProgramData\ExampleApp\config\prepare.cmd
~~~

Even when a path is properly quoted for CMD, <code>prepare.cmd</code> remains **batch source code**. Quoting preserves paths with spaces; it does not verify owner, ACLs, source integrity, or writer authorization.

### 20.2. PATH/PATHEXT and Current Directory

On Windows, command resolution can consult PATH, extensions in PATHEXT, and lookup rules of the caller/Win32 API. A bare name like <code>tool</code> can resolve to <code>tool.exe</code>, <code>tool.cmd</code>, or another file depending on search rules.

When handling privileged jobs, prefer **exact verified executable paths**, avoid placing script directories writable by untrusted users into PATH, and avoid relying on an uncontrolled cwd for command lookup.

### 20.3. CMD AutoRun and Startup Behaviors

CMD has startup mechanisms, including AutoRun settings in certain Windows environments. A new process can pick up behavior outside the script if the launcher/context permits it.

For automation, some invocations pass <code>cmd.exe /d</code> to skip AutoRun commands per CMD behavior. However, this **does not verify the main code or all dependencies** and should not replace ACL/provenance checks.

### 20.4. Do Not Fix "Command Not Found" by Opening ACLs

If a scheduled job cannot find a tool, determine the true executable path, user token, cwd, and PATH. Granting Everyone FullControl on the tool's folder just to make the job run turns a configuration error into a security risk.

## 21. Windows PowerShell Execution Policy, MOTW, and Signatures

### 21.1. ExecutionPolicy Is Not a Sandbox

Windows PowerShell and PowerShell 7 on Windows include execution policy mechanisms. They affect how scripts are permitted to run by scope and signature/source policy, but **are not an absolute security boundary replacing OS authorization**.

Do not pass <code>-ExecutionPolicy Bypass</code> or set the whole machine to Unrestricted by default whenever a loader encounters a blocked file. If a file originates from an untrusted source, bypassing the policy strips a control layer without resolving ACL/provenance issues.

### 21.2. Understanding MOTW and Signatures Correctly

A file downloaded from the Internet may carry Mark-of-the-Web/Zone.Identifier on Windows, affecting execution policy and warnings. Stripping this marker does not turn the file into safe code.

Authenticode/signature verification can help validate publisher and integrity when evaluated against a trusted policy, yet a valid signature **does not guarantee benign logic**; even trusted signers can suffer key compromise or ship flawed releases.

### 21.3. Combining Trust and Access Control

A sound governance process may require:

1. Code reviewed and built from trusted sources.
2. Artifacts carrying provenance/versions and checksums/signatures as appropriate.
3. Execution policy verifying signer/trust at the boundary.
4. File/deployment directories non-writable by lower-privilege writers.
5. All dependencies pinned/controlled.
6. Auditing, rollback, and incident response in place.

Do not treat a **signature** as justification for letting low-trust accounts modify active files between inspection and execution.

### 21.4. Do Not Substitute File Attributes for Owner/ACL Reviews

File extension, ReadOnly attribute, MOTW, signature, and access rights are distinct concepts. In an investigation, record them separately rather than marking a file "looks safe" from a single UI flag.

## 22. Cron, systemd, and Root Services: Do Not Turn Writable Configs Into Root Code

A root-owned cron job or service may need to run periodically with privileges regular users lack. If the job reads a shell source file from a location where ordinary users hold Modify rights, the privilege boundary is broken by design.

### 22.1. Example of Cron Loading Configuration Across a Broken Boundary

~~~text
Root cron/service:
  /usr/local/libexec/backup-runner
      |
      +-- source /srv/shared/backup-job.env

Shared directory:
  /srv/shared/  writable by a group that does not maintain the job
~~~

Even if <code>backup-job.env</code> appears to hold only variables, sourcing is code execution. If the file or parent directory can be altered, the root job can execute code unapproved by the root maintainer.

**Do not run exploit simulations on real machines.** During a review, establish who holds write access and whether the file source can be altered outside the approved deploy pipeline.

### 22.2. Designating Separate Code and Data Sources

A more controllable structure:

~~~text
/usr/local/libexec/backup-runner    trusted code, restricted write
/etc/example/backup.json           validated data, restricted write
/var/lib/example/                   job-owned mutable state
/var/log/example/                   job logs, controlled permissions
~~~

Not every directory in this example fits every distribution or service; the layout illustrates **separating code/config/state/logs**. Permissions on each directory must match the account, scope, and OS policy.

### 22.3. systemd EnvironmentFile Is Not Shell Source

Unit concept example:

~~~ini
# PSEUDOCODE FOR EVALUATION; do not deploy production units from this lesson.
[Service]
User=example-worker
ExecStart=/usr/local/libexec/example-worker
EnvironmentFile=/etc/example/worker.env
~~~

<code>EnvironmentFile</code> is parsed by systemd using its own grammar, not sourced by Bash. This eliminates one class of direct source-code injection, yet the file can still control endpoints, flags, PATH, or other values consumed by the service.

If the environment file can be edited by a user unauthorized to control the worker, it remains an **integrity problem**. The file must not be modifiable from any user-facing step without validation and authorization.

### 22.4. Privilege Separation Limits Blast Radius on Mistake

Do not run as root merely because the scheduler supports it. Use dedicated service accounts, restrict read/write paths, limit credentials, and apply platform filesystem sandboxing and capability scoping. Avoid mistaking **fewer privileges as an excuse to load untrusted code**; it only narrows blast radius and does not make unfamiliar code safe.

### 22.5. Sudoers, Shell Startup, and Command Paths Are the Same Trust Problem

If sudo policy grants permission to run a specific script, every config/source/module loaded by that script becomes part of the **effective privileged program**. A sudoers rule restricting only the executable path is insufficient if that executable sources untrusted files or calls commands from a writable PATH.

When evaluating sudo/privileged commands, review the **dependency chain**: scripts, configs, modules, helper executables, environment, working directory, and input data used by the command.

## 23. CI/CD: Pull-Request Code May Not Share the Same Trust Level as Deployment Secrets

A CI pipeline commonly performs:

~~~text
Checkout repository
  -> Install dependencies
  -> Run build scripts/tests
  -> Package artifact
  -> Deploy
~~~

Repository code, dependencies, and build artifacts can be modified by **contributors with varying trust levels**. If a job holding deploy secrets or publish rights loads a script from an untrusted pull request, the risk is not merely a broken build, but **code execution with the CI runner's credentials/permissions**.

### 23.1. Do Not Let the Same Job Run Untrusted Code and Hold Privileged Credentials

A risk-reducing model:

~~~mermaid
flowchart TD
    A["Untrusted pull request changes"] --> B["CI validation/build with minimal privileges"]
    B --> C["Artifacts checked for provenance and policy"]
    C --> D{"Review/approval + release trust?"}
    D -->|No| E["Do not provide deployment secrets"]
    D -->|Yes| F["Isolated trusted release/deploy job"]
    F --> G["Deploy pinned artifact + audit"]
~~~

Core point: **restrict privileges before running untrusted code**, rather than relying on log sanitization to protect secrets after code has already executed.

### 23.2. Scripts in the Repo Can Be Modified Directly by a PR

If CI runs <code>./scripts/deploy.sh</code> from a PR branch that can edit that file, while the step holds a production token, that is a trust-boundary flaw. A filename like <code>deploy.sh</code> and its presence in Git do not prove the source is approved.

Proper design identifies the **trusted commit/ref**, checkout location, workflow permissions, and how the deploy job retrieves scripts/artifacts. Never attach secrets to a step simply because the job YAML is labeled "secure."

### 23.3. Artifacts From Lower-Privilege Jobs Are Also Lower-Trust Sources

Even when the deploy script comes from a protected branch, it might download a build artifact produced by an untrusted job. If that artifact is used as a **script/module/executable** without verification and separation policy, the privileged deploy stage can still be compromised.

Check artifact provenance, hashes/signatures bound to a trusted build, versions, and transport paths; do not confuse "artifact file has a checksum" with "artifact came from a trusted source." A checksum computed by the untrusted job itself cannot establish independent trust.

### 23.4. CI Caches and Shared Workspaces

Caches, temp directories, and self-hosted runner workspaces can retain files from earlier runs. Know:

- Who can write/restore caches?
- Does the same runner serve jobs from other branches/tenants?
- Do PATH/PSModulePath search inside caches/workspaces?
- Does cleanup/reset between jobs truly isolate state?
- Can module/npm/python/plugin loading trigger code execution?

A privileged deploy job should not load scripts/modules directly from a shared cache writable by lower-privilege jobs.

### 23.5. Workflow Definitions Are Also Source Code

The CI workflow configuration itself specifies commands to run, container images, actions/plugins, and secret usage. Edit permissions on it must be reviewed at the level of pipeline impact. **Non-shell config text** can still govern command/runner selection and privilege grants.

## 24. Remote Servers, SSH, and Network Shares: Off-Host Sources Still Require Trust

Many systems deploy scripts from remote checkouts, shared NFS/SMB folders, or SSH file transfers.

### 24.1. Do Not Source Unverified Network-Fetched Files

~~~bash
# DO NOT USE as a deployment pattern:
# curl https://unverified.example/script.sh | bash
~~~

The "download text and pipe straight into an interpreter" pattern feeds network-sourced code directly into a process immediately, usually skipping review/verification. TLS protects the channel to the server per certificate trust; it **does not prove the content served is approved**.

Prefer fetching artifacts via a managed distribution system, verifying provenance/version/integrity, reviewing scripts, running with least privilege, and keeping rollback ready.

### 24.2. SFTP/SSH Protects Only Part of the Supply Chain

SSH/SFTP can verify host identity and transfer data over a protected channel, yet the file on the server **may still be writable by the wrong principal**. A valid SSH key also does not guarantee the final file belongs to the right release.

Do not treat "copied from an authenticated server" as proof of content integrity if artifact creation/writing on the server is uncontrolled.

### 24.3. SMB/UNC Shares and NTFS ACLs

A script executed by Windows Task Scheduler from:

~~~text
\\fileserver\SharedTools\Scripts\Nightly.ps1
~~~

requires checking **share permissions, server-side NTFS ACLs, folder chain, account tokens, and other users' permissions on the share**. If many users have Modify rights while the task runs with important credentials, the trust boundary may be broken.

### 24.4. Network Filesystems Have Different Semantics Than Local Disks

NFS/SMB differ in ACLs, caching, symlink/reparse behavior, permission mapping, and replacement semantics depending on configuration. A client-side path or hash check may miss distribution-layer races or consistency issues.

For privileged jobs, prefer local immutable/pinned verified artifacts and block untrusted writers from modifying releases after validation, per permitted architecture.

### 24.5. Remote PATH and Identity Differ From Local

When SSH executes a remote command, the remote shell has its own PATH/cwd/permissions rather than automatically inheriting local config. Both remote shell startup files and remote target scripts require permission control. A legitimate server does not make every user-writable startup/profile file on it a trusted code source.

## 25. Secret Files, Credentials, and Data Exfiltration via Misconfigured Permissions

A configuration file may hold no script, yet contain **credentials, URLs, destinations, and file paths** dictating where a process reads/writes data. If an untrusted writer can modify it, they may be able to:

- Change the endpoint where the app sends data.
- Pick a different output path within a readable area.
- Choose an unauthorized module/executable path.
- Change flags to disable logging or auditing.
- Cause the application to read files outside its workspace.
- Harm availability using inappropriate timeout/retry/quota values.

These impacts depend on design/validation and app privileges; not every config enables data exfiltration. Still, **config integrity** must be protected according to the consumer's privileges.

### 25.1. Distinguish Confidentiality and Integrity

| Property | Question | Common mistake |
| --- | --- | --- |
| Confidentiality | Who can **read** the secret? | Mode 0644 / Everyone Read on a file with credentials |
| Integrity | Who can **modify** the config/code? | Group/Everyone Modify on a file loaded by a service |
| Availability | Who can **delete/lock** the source? | Writable directory allowing artifact deletion |
| Authenticity | Did contents come from an **approved source**? | Copying scripts from shares without provenance |
| Freshness | Is it an **authorized version**? | Rolling back to an older vulnerable artifact |

A <code>0600</code> secret file may have reasonable OS-owner confidentiality, yet if managed by an improper owner or replaceable via its directory entry, integrity remains broken.

### 25.2. Do Not Display Entire Configs for Debugging

Running <code>cat</code>/<code>Get-Content</code> on an entire file can print secrets into terminals, CI logs, or tickets. When assessing permissions, prefer metadata and audit records, viewing contents only through authorized procedures.

Do not enable <code>set -x</code> or <code>Start-Transcript</code> by default when scripts handle secrets; these mechanisms can inadvertently record paths, values, or command arguments.

### 25.3. If Source Tampering Is Suspected

Do not merely adjust chmod or ACLs and resume trusting the file. Verify contents against a trusted release, inspect audit logs, check whether credentials may have been accessed, and execute rotate/revoke per incident processes if evidence indicates risk.

## 26. Safer Script/Config Deployment Workflow

A common workflow is:

~~~mermaid
flowchart LR
    A["Versioned trusted source"] --> B["Review and approval"]
    B --> C["Build artifact + provenance"]
    C --> D["Integrity verification"]
    D --> E["Staging in trusted directory"]
    E --> F["Atomic/controlled publish"]
    F --> G["Service uses pinned version"]
    G --> H["Audit + rollback"]
~~~

### 26.1. Separate Writable Staging From Active Releases

A staging folder controlled by a deployment service account may be writable by the deployment identity during publishing. However, privileged services should not load files directly from staging **prior to** review/provenance/permission checks and publishing.

### 26.2. Permissions on Both Content and Deployment Directories

To prevent file replacement, the owner and write permissions of the **active release directory** must align with release trust. Setting file mode 0444/ReadOnly inside a directory where untrusted users hold rename rights is not enough.

### 26.3. Scope of Atomic Renames

On supported filesystems, atomic rename/replace keeps consumers from seeing half-written files during publishing. However:

- It does not create access control by itself.
- It does not guarantee content correctness.
- It does not stop untrusted writers from altering the file again if they retain rights.
- Behavior can differ on network filesystems or under Windows file locks.
- Consumers may retain old open file handles or cached data.

Atomicity is a property of the **update process**, not proof of trust.

### 26.4. Content Hashes and Signatures Must Anchor to Independent Trust

Computing a file's SHA-256 shows whether bytes match **a trusted expected value**. If the expected hash sits in a config editable by the same attacker, hash comparison adds little protection.

Use signed releases or manifests verified against an independent trust anchor when appropriate, alongside protecting the target directory. For code running with sensitive privileges, policy requires explicit versioning/provenance.

### 26.5. Rollbacks Must Also Verify Provenance

An older version may have been tampered with, revoked, or contain vulnerabilities. Never roll back solely because a backup file sits in a shared directory. Confirm the rollback target is an approved artifact with appropriate permissions and integrity.

## 27. Why a Single Permission and Hash Check Still Does Not Prove Safety

A naive sequence:

~~~text
stat/Get-Acl file
  -> hash file
  -> source/dot-source file
~~~

performs three reads at **different points in time**. If a lower-trust writer controls the path, the file can change between them.

### 27.1. Limits of Pre-Execution Checks

- File bytes can change after hashing.
- The path target can change via a symlink/reparse point.
- Parent directory entries can be renamed/replaced.
- ACLs can be changed by another owner/admin.
- The process can load a different module via PATH/PSModulePath.
- The script can fetch new dependencies over the network at runtime.

### 27.2. Layered Risk Reduction

**Top priority:** design so untrusted writers **cannot replace active code/artifacts**, rather than merely checking whether a file appears safe at one instant.

Supplement with:

- Immutable/pinned artifact versions.
- Strict write restrictions on release directories.
- File-handle-safe APIs / no-follow semantics if the threat model requires preventing path substitution.
- Signature/hash verification against a trusted expected value.
- Sandboxed build/staging separated from privileged execution.
- Auditing of file changes and process identities.
- Monitoring for provenance/integrity anomalies.

### 27.3. Why Not Use a Shell One-Liner as a "File Lock"?

A shell script can inspect modes with <code>stat</code> and symlink markers with <code>test -L</code>, yet path-based checks **cannot eliminate TOCTOU** when multiple processes can modify the directory. In scenarios with active attackers, file access requires system-level primitives and sound permission/deployment design.

**Never write a "security checker" claiming absolute safety** solely from regular-file status + root owner + mode 0644.
## 28. Diagnostics on Linux: Inspect Metadata Before Loading Anything

A security review should never begin by **sourcing a suspicious file to see what it does**. Read only metadata and compare against trusted release sources.

### 28.1. Inspect the Path and Every Component's Permissions

~~~bash
# Read-only template; substitute an authorized path within scope:
ls -ld -- /opt /opt/example /opt/example/config
ls -l -- /opt/example/config/backup.env

# On Linux with GNU stat:
stat -c '%F | %U:%G | %A | %a | %n' \
    -- /opt/example/config/backup.env

# If namei is present on the host:
namei -l -- /opt/example/config/backup.env
~~~

Read the output sequentially:

1. Is the file currently a regular file, symlink, or another object type?
2. Do the file owner/group match deploy policy?
3. Who holds direct write access to the file?
4. Who holds write/entry-replacement access on parent directories?
5. Are there symlinks anywhere in the path chain?
6. Do ACLs/default ACLs grant permissions beyond mode bits?
7. Could the same path point to another target via mount/release switching?

### 28.2. Inspecting Symlink Resolution

~~~bash
# Read resolved real path if tool is present; does not prove TOCTOU safety.
readlink -f -- /opt/example/config/backup.env
~~~

GNU coreutils <code>readlink -f</code> resolves symlinks/paths at the time of reading. Do not apply this option blindly on BSD/macOS, and do not treat the result as a **pinning guarantee** if the path can change afterward.

### 28.3. Extended ACLs

~~~bash
# When getfacl is installed and you have read permission:
getfacl -- /opt/example/config/backup.env
getfacl -- /opt/example/config
~~~

Inspect users/groups granted write access, the ACL mask, and default ACLs. Do not overlook groups granted permissions through directory/service group identities during review.

### 28.4. Scoped Checks Within Authorized Paths, Not Unbounded Host Scans

~~~bash
# Illustrates finding others-writable files within a dedicated scope only:
# find /opt/example -maxdepth 3 -type f -perm -002 -print
~~~

This checks only **one class of signal based on mode bits**, without accounting for ACLs, directory replaceability, symlinks, or trust tiers. On production hosts, scanning should follow authorized scope and scheduling to avoid resource impact or excessive metadata collection.

### 28.5. Checking the Consumer Process's Groups

~~~bash
# Read information for the current user only:
id
id -nG
~~~

If the consumer is a separate service account, determine its actual identity/groups at **service runtime** per policy rather than guessing from the reviewer's interactive shell.

## 29. Diagnostics on Windows: ACLs, Owners, Profiles, Modules, and Signatures

### 29.1. Inspect the Actual File and Folder Read by the Task

~~~powershell
# Example paths only. Do not run commands on systems outside your authorized scope.
$scriptPath = 'C:\ProgramData\ExampleApp\scripts\startup.ps1'
$folderPath = 'C:\ProgramData\ExampleApp\scripts'

Get-Item -LiteralPath $scriptPath -Force |
    Select-Object FullName, Attributes, LinkType, Target

Get-Acl -LiteralPath $scriptPath |
    Select-Object Owner, AreAccessRulesProtected, AccessToString

Get-Acl -LiteralPath $folderPath |
    Select-Object Owner, AreAccessRulesProtected, AccessToString
~~~

Do not inspect only the file's ACL. Parent directories, junctions/reparse points, share ACLs, and account group memberships can all alter entry-replacement capabilities.

### 29.2. Viewing Rights With icacls

~~~powershell
# Read ACLs only:
icacls 'C:\ProgramData\ExampleApp\scripts'
icacls 'C:\ProgramData\ExampleApp\scripts\startup.ps1'
~~~

Rights such as Modify, FullControl, Write, Delete, or permissions to change ACLs/ownership held by untrusted principals require review. An <code>(I)</code> marker typically denotes inherited rights in icacls output, while actual effect still depends on multiple ACEs and the account token.

### 29.3. Determining Which Module/Script Is Selected

~~~powershell
# Metadata in the process under investigation:
$PSVersionTable.PSVersion.ToString()
$PSHOME
$PROFILE.CurrentUserCurrentHost

Get-Command Some-ApprovedCommand -All -ErrorAction SilentlyContinue
Get-Module -ListAvailable |
    Select-Object -First 20 Name, Version, Path
~~~

Which module is selected can differ across Windows PowerShell 5.1, PowerShell 7, or a service account. Never import a suspicious module in a privileged shell just to see what it does.

### 29.4. Hashes and Signatures Are Point-in-Time Evidence

~~~powershell
# Run only on files within authorized scope:
Get-FileHash -LiteralPath 'C:\ProgramData\ExampleApp\scripts\startup.ps1' -Algorithm SHA256
Get-AuthenticodeSignature -LiteralPath 'C:\ProgramData\ExampleApp\scripts\startup.ps1'
~~~

A hash is a fingerprint of **the file read at that moment**; compare it against a trusted expected digest. Signature status must also be evaluated against the certificate chain, trust policy, and signed-content semantics. These commands do not prove the parent directory is safe or that the file will not change before loading.

### 29.5. Do Not "Fix by Granting FullControl"

If a file has an improper ACL, identify the **intended writers**, owner policy, and trusted release source. Never grant <code>Everyone:FullControl</code>, disable UAC, bypass execution policy, or disable signature checks just to make a job run. Those changes can create greater risk than the original bug.

## 30. When Improper Write Permissions Are Found: Safe Response Procedure

A suspicious file may simply be a permission mistake or may already have altered contents. Do not assume compromise without evidence, nor treat adjusting permissions as a complete fix.

### 30.1. Phase A — Document and Limit Exposure

- Record the path, inode/file ID if applicable, owner, ACL/mode, timestamps, and the launcher loading the file.
- Identify processes/services/CI jobs able to load the file and their privilege levels.
- If active abuse is indicated, trigger the organization's incident process for authorized **containment**.
- Avoid running the suspicious file, downloading it to a privileged environment, or printing secrets in logs.

If you lack authority to stop the service or collect evidence, report to the administrative team instead of intervening unilaterally.

### 30.2. Phase B — Verify Scope of Change

- Are any writers outside the maintainer group granted access?
- Do parent directories/symlinks/mounts allow file replacement?
- Which commit/build/signature produced this artifact?
- Is there drift between the active file and the trusted release?
- Are other dependencies or startup files also improperly writable?
- Which processes loaded the file since the suspected start window?
- Were any secrets/credentials/output paths accessible to those processes?

Timestamps are merely metadata and may not reflect every alteration. When investigating an incident, use audits, backup/version history, and telemetry via proper forensic procedures.

### 30.3. Phase C — Remediate at the Proper Source

- **Do not edit a file suspected of injected code and declare it clean.** Restore from a verified release.
- Fix permissions/ACLs on **both the file and directory chain** per policy, including groups and inherited rights.
- Separate untrusted staging from active trusted code.
- Verify configuration invokes the pinned script/module/executable.
- If credential compromise is possible, perform rotate/revoke per incident policy.
- Run post-deployment integrity checks and define conditions to restore service.

### 30.4. Phase D — Verify and Prevent Recurrence

- Re-run effective read/write access assessments.
- Compare artifacts against approved trust anchors/digests.
- Test loader success/failure paths without granting overly broad rights.
- Verify CI jobs do not load untrusted code alongside secrets.
- Establish monitoring for changes to protected code paths.
- Document owners, review responsibilities, release rotation, and rollback.

### 30.5. Do Not Destroy Evidence

If intrusion is suspected, running chmod/chown or deleting files indiscriminately can erase timestamps, destroy evidence, or disrupt services. Coordinate with incident response. Only apply controlled remediation after required evidence has been preserved.

## 31. Scenario 1: Root Job Sources Shell Config From a Shared Directory

### 31.1. Initial Architecture

~~~text
Root scheduled job
    |
    +-- /usr/local/libexec/backup.sh
            |
            +-- . /srv/ops-shared/config.env

/srv/ops-shared/
  writable by multiple accounts without release responsibility for the job
~~~

The author assumed <code>config.env</code> only held <code>DESTINATION</code> and <code>RETENTION_DAYS</code>. Yet <code>.</code> in the shell is code loading, and shared-directory writers may be able to change contents or swap entries.

### 31.2. Flawed Assumptions

- "The target file is 0644, so nobody can edit it." Directory replacement risk may still exist.
- "The .env extension means data, so sourcing is safe." The shell still executes code.
- "Just chmod 600 the file and it's fixed." If the file was altered or the parent directory remains mis-writable, that is insufficient.
- "The job uses set -euo pipefail, so it's secure." That is neither a sandbox nor trust verification.
- "The path is absolute, so it must be trusted." An absolute path does not lock down owner/ACLs.

### 31.3. Redesign

1. Allow only trusted deploy identities to publish active scripts and configs.
2. Do not use <code>source</code> on data files when shell code is unnecessary; replace with a schema-enforcing parser.
3. Store code in a trusted release directory and properly permissioned configs.
4. If output directories must be writable by the job, separate them from code directories.
5. Use a least-privilege service account when root is not required.
6. Verify provenance/artifact hashes and inspect the directory chain.
7. Test the job with dummy configs in an unprivileged environment.
8. If unauthorized source use is suspected, report an incident and assess exposed credentials.

### 31.4. Acceptance Criteria

- Untrusted writers have no path to modify active code/configs controlling commands.
- The job does not source data files from shared directories.
- Config schema/allowed values are explicit.
- Binary/script paths are pinned with proper write access control.
- Release changes are audited and rollback from trusted artifacts is available.
- The process runs with least privilege and verifiable output/exit status.

## 32. Scenario 2: Task Scheduler Invokes a PowerShell Script in ProgramData

### 32.1. Initial Model

~~~text
Windows Task Scheduler
  Account: privileged service identity
  Program: pwsh.exe
  Arguments: -NoProfile -NonInteractive -File "C:\ProgramData\App\job.ps1"

C:\ProgramData\App\
  ACL grants a Standard Users group Modify access
~~~

<code>job.ps1</code> only runs a report-reading command, yet **the directory holding the script can be modified by principals in another trust tier**.

### 32.2. Why Does -NoProfile Not Solve This?

<code>-NoProfile</code> avoids loading profiles, yet the scheduler still executes <code>job.ps1</code> itself. If an untrusted party can modify the file or directory entry, the risk remains. <code>-NonInteractive</code> only handles host prompts and does not verify source provenance.

### 32.3. Remediation Steps

- Identify the account authorized to maintain the job and the scheduler's real identity.
- Inspect ACLs on <code>job.ps1</code>, parent folders, and helper modules/configs.
- Grant Modify/FullControl strictly to trusted deployment maintainers.
- Place writable data/logs in a separate folder; never let standard users edit active scripts.
- Pin the script hash/version from a reviewed release.
- Ensure Task Scheduler program and arguments explicitly specify the executable/runtime.
- Test under a least-privilege service identity without an interactive desktop.
- Do not grant Administrator privileges simply because the script needs to write logs.

### 32.4. Acceptance Criteria

Users outside the maintainer group cannot alter bytes/entries of active scripts or dependencies via inspected ACLs/shares/reparse paths; the script still succeeds under the real account and logs expose no secrets.

## 33. Scenario 3: CI Accepts Pull Requests While the Publish Stage Holds Secrets

### 33.1. Problem

A pipeline checks out code from a pull request and runs an in-repo script to build. Later, the same job uses release credentials to publish. If the PR can alter the executed script, the publish step can be influenced by unreviewed code.

### 33.2. Design Solution

- Untrusted PR jobs run with **minimal permissions** and no deployment secrets.
- Produce artifacts only in isolated sandboxes; avoid shared state across jobs.
- Trusted release jobs retrieve gated artifacts and verify provenance/versions and policy.
- Scripts used in the publish stage come from trusted refs/builds, not arbitrarily replaceable PR files.
- Credentials are scoped tightly in privilege and duration, excluded from inherited environments of untrusted steps.
- If a build artifact is consumed as an executable, treat it as a code source rather than plain data.

### 33.3. Acceptance Criteria

An unapproved PR cannot alter commands of the privileged publish job or obtain release credentials. The workflow has auditing, clear trust boundaries, and does not rely on promises that "the script only runs checks."

## 34. Decision Table: From File Source to Handling Mechanism

| Problem | Appropriate approach | What not to do |
| --- | --- | --- |
| File with 2–3 simple key-value pairs | Parse text/JSON against an allowlist schema | Source the file for convenience |
| Shell function library with legitimate code | Reviewed release code, trusted owner/path | Place in a shared writable folder |
| PowerShell module | Signed/pinned module, trusted path, compatibility tests | Autoload module names from untrusted PSModulePath |
| Code needing elevated privileges | Trusted release, restricted writers, least privilege | Let ordinary users Modify script directory |
| Non-interactive Bash startup | Control BASH_ENV/startup files | Accept arbitrary BASH_ENV from low-trust sources |
| CI deployment | Trusted release stage separated from untrusted PRs | Grant deploy secrets to PR scripts |
| systemd EnvironmentFile | Proper grammar parser, protect config values | Treat a data parser as a permission sanitizer |
| PowerShell JSON config | Parse/validate fields and value constraints | Invoke-Expression on config text |
| Windows ProgramData script | ACLs on files + directories + dependencies | Set only the ReadOnly attribute |
| Shared network scripts | Local trusted artifact/pinned provenance | Run scripts directly from world-modifiable shares |
| Temporary files | Dedicated file via safe temp API, clear ownership | Fixed filenames in shared /tmp |
| Release updates | Atomic publish in a trusted directory | Write directly into active file from untrusted paths |
| Permission audit | Read-only metadata + effective rights review | Run unfamiliar source files to inspect them |
| Tampered file detected | Incident response, restore trusted artifact | Chmod and keep running without verification |
| Signed file | Verify signer/trust + access controls | Treat a signature as proof code is harmless |
| Code loading with symlinks | Resolve provenance and control directory chain | Stat file only after following symlinks |
| Executable name on PATH | Pin path/version and trusted directories | Prepend untrusted workspaces to PATH |
| App needs runtime state writes | Dedicated directory without active code | Let app write directly into script folder |
| Cross-platform scripts | OS-aware paths/ACLs + data configs | Apply Linux chmod concepts to Windows NTFS |
## 35. Safe Experiments: Observe Trust Boundaries Without Running Unfamiliar Code

The experiments below separate **metadata observation** from **code execution**. Do not use root/Administrator, do not load scripts/configs of unknown origin, do not modify production ACLs, do not edit schedulers, and do not delete others' files.

### 35.1. Experiment A — How Do Data Files and Code Files Differ?

Consider two hypothetical files containing the same text:

~~~text
APP_MODE=check
RETRIES=2
~~~

- With Bash <code>source</code>, the shell interprets them as source-code assignments.
- With a two-key validating parser, the text is extracted as **data** and never executed by the shell parser.

**Question:** if a field is not in the allowlist, which approach catches the error before changing behavior?  
**Answer:** a schema-validating data parser can reject it; sourcing can execute commands and side effects before the script checks final values.

### 35.2. Experiment B — Reading Permissions of Your Own File on Unix

~~~bash
# Read only a file owned by you inside your workspace:
ls -l -- ./lesson-config.txt
stat -c '%A %a %U:%G %n' -- ./lesson-config.txt
~~~

**Expected on GNU/Linux:** displays owner/group/mode. macOS/BSD may require different <code>stat</code> flags. Do not alter modes just to make them "look dangerous."

### 35.3. Experiment C — Permissions of the Containing Directory

~~~bash
ls -ld -- .
ls -l -- ./lesson-config.txt
~~~

**Question:** why is the file mode insufficient?  
**Answer:** directory write/search bits and ACLs can let others rename entries/files under matching conditions. You must evaluate the path chain, not just the leaf file.

### 35.4. Experiment D — Inspecting Path Components With namei

~~~bash
# Only when namei is available, on paths you are authorized to inspect:
namei -l -- ./lesson-config.txt
~~~

**Expected:** shows path components and symlinks per tool behavior. A directory writable by the wrong trust tier must be evaluated even if the final file has the right owner.

### 35.5. Experiment E — Mode Bits and ACLs Are Two Layers

~~~bash
# Linux with getfacl; read only inside your workspace:
getfacl -- ./lesson-config.txt
~~~

**Question:** does mode 0644 prove no other user has effective write access?  
**Answer:** no. ACLs, group memberships, ownership, and directory entry replacement still require review.

### 35.6. Experiment F — Reading umask

~~~bash
umask
~~~

**Expected:** outputs a mask (e.g., 0022 or 0077). The mask affects only requested permissions on newly created files; it does not alter existing files and does not protect source files already injected with code.

### 35.7. Experiment G — Observing How source Affects the Caller Using Harmless Content

If a learner creates their own **trusted script** containing only the assignment <code>LESSON_MARKER=check</code>, they can observe in a Bash subshell:

~~~bash
# Structural illustration using a self-created file only, never from unfamiliar sources:
# (
#     unset LESSON_MARKER
#     . ./my-own-marker.sh
#     printf 'Inside: %s\n' "$LESSON_MARKER"
# )
# printf 'Outside: %s\n' "$LESSON_MARKER"
~~~

**Expected:** the sourced assignment exists inside the subshell without automatically appearing in the parent. This experiment needs no elevated privileges and sources no untrusted files.

### 35.8. Experiment H — Checking Whether BASH_ENV Is Set Without Printing Sensitive Values

~~~bash
if [[ -v BASH_ENV ]]; then
    printf 'BASH_ENV is set in this Bash process\n'
else
    printf 'BASH_ENV is not set\n'
fi
~~~

**Expected:** identifies a startup factor worth investigating. This does not prove `BASH_ENV` is read in every invocation. Do not print the entire environment, as that could expose secrets.

### 35.9. Experiment I — Viewing PATH Command Resolution

~~~bash
type -a -- bash
type -a -- sh
command -v -- bash
~~~

**Expected:** shows relevant paths/functions in the current shell. Output does not prove all corresponding directories are trusted; inspect owner/ACL/parent chain and process privileges.

### 35.10. Experiment J — Inspecting File Permissions Without Loading the File

Suppose you encounter <code>unknown-script.sh</code> in an area you are authorized to review. The right step is to inspect only metadata, compare provenance against trusted releases, and notify the owner. **Do not run** <code>bash unknown-script.sh</code>, <code>. unknown-script.sh</code>, or <code>source unknown-script.sh</code> to "see what is inside."

**Answer:** running suspicious code can cause immediate side effects in the investigator's session, regardless of how harmless the first few lines appear.

### 35.11. Experiment K — PowerShell Profile Paths

~~~powershell
$PROFILE.CurrentUserCurrentHost
$PROFILE.CurrentUserAllHosts
$PROFILE.AllUsersCurrentHost
$PROFILE.AllUsersAllHosts
~~~

**Expected:** reveals paths reported by the PowerShell engine. Windows PowerShell 5.1 and PowerShell 7 can use different locations. Observe paths; do not dot-source/import suspicious profiles.

### 35.12. Experiment L — Inspecting an ACL in PowerShell in an Owned Directory

~~~powershell
# Construct a temporary path from a trusted source; inspect only if the file actually exists:
$example = Join-Path ([IO.Path]::GetTempPath()) 'my-owned-lab-file.txt'

# No need to create/overwrite files; run only against a fixture you own.
# Get-Acl -LiteralPath $example |
#     Select-Object Owner, AreAccessRulesProtected, AccessToString
~~~

**Question:** why inspect the folder as well?  
**Answer:** directory permissions can permit entry replacement, and inherited ACLs on new files depend on the folder.

### 35.13. Experiment M — Viewing PSModulePath Without Importing Modules

~~~powershell
$env:PSModulePath -split [IO.Path]::PathSeparator

Get-Module -ListAvailable |
    Select-Object -First 8 Name, Version, Path
~~~

**Expected:** shows where the engine discovers modules. Do not import untrusted modules merely to observe behavior, and avoid publishing unnecessary system-layout details to public logs.

### 35.14. Experiment N — Program Paths Masked by Aliases/Functions

~~~powershell
Get-Command git -All -ErrorAction SilentlyContinue
Get-Command curl -All -ErrorAction SilentlyContinue
~~~

**Question:** does having the right command name prove the expected executable will run?  
**Answer:** no. Command resolution can yield aliases/functions/cmdlets/native binaries depending on profiles, PATH, and the engine.

### 35.15. Experiment O — JSON Parsing Is Not PowerShell Execution

~~~powershell
$json = '{"Mode":"check","Retries":2}'
$config = ConvertFrom-Json -InputObject $json
$config.Mode
$config.Retries
~~~

**Expected:** values are parsed as data. Still, a downstream consumer using Mode as an unvalidated command path remains risky. A data parser does not replace input authorization.

### 35.16. Experiment P — When Is a Hash Meaningful?

~~~powershell
# Only for a test file you own:
# Get-FileHash -LiteralPath './lesson-config.txt' -Algorithm SHA256
~~~

**Question:** does hashing a file at time A and sourcing the path at B prevent races?  
**Answer:** no. If a writer still has rights to modify the file/path between the two moments, executed bytes can differ from hashed bytes. Trusted deployment/immutable artifacts and proper file-access policies are required.

### 35.17. Experiment Q — Is CI Config a Code Source?

**Scenario:** an unreviewed pull request edits a workflow file to change a command from <code>test</code> to <code>publish</code> in a job holding release credentials.

**Answer:** workflow text is not necessarily shell code, yet it **controls command selection and permission flow**. Workflow write access must match the privilege level the workflow can grant; separate untrusted PR builds from trusted release jobs.

### 35.18. Experiment R — Distinguishing Confidentiality From Integrity

**Scenario:** a password file is readable only by the service, yet the service code loads configuration from a directory where many users hold Modify rights.

**Answer:** the password may be protected for reads, yet process behavior/config can still be altered. Confidentiality, integrity, and path replaceability all require control.

### 35.19. Experiment S — Ranking Risk Based on Trust Boundaries

Evaluate three cases:

1. A developer runs a script they wrote inside their private workspace.
2. A root cron job sources a file from a shared directory writable by staff who do not maintain cron.
3. A CI PR build without secrets runs tests on PR code inside a sandbox.

**Guided answer:** (2) typically represents a severe trust-boundary risk; (1) is normal development activity though external code still requires scrutiny; (3) is a reasonable least-privilege model when sandboxed without secrets, though untrusted code can still target the runner if isolation is weak.

### 35.20. Experiment T — Action Plan Upon Discovering Loose ACLs

A colleague discovers Standard Users have Modify access to a folder containing a scheduled script run by a privileged account. You should:

1. Record the path, file/directory ACLs, owner, and task identity.
2. Refrain from running that script yourself to investigate.
3. Notify the service/security owner per procedure.
4. Verify script contents against a trusted release.
5. Adjust ACLs per policy once authorized and required evidence is preserved.
6. Retest the launcher, dependencies, and process permissions.

**Answer:** never grant Everyone FullControl, never bypass execution policy, and never merely run chmod/flip attributes and declare the risk gone.
## 36. Twenty Self-Check Questions With Answers

### Question 1. Why is sourcing a .env file different from parsing JSON?

**Answer:** <code>source</code>/<code>.</code> feeds the file into the **shell interpreter** to execute as code, including expansions and commands. Standard JSON parsers read structured data and do not run shell code automatically, though JSON values still require validation before driving application behavior.

### Question 2. Is a root-owned 0644 file definitely safe if the parent directory is world-writable?

**Answer:** no. On Unix, directory permissions can permit entry replacement or file renaming depending on filesystem/sticky/ACL conditions. Inspect the full path chain, symlinks, and effective writers.

### Question 3. Does chmod -x prevent a shell from sourcing a file?

**Answer:** no. A shell can read the file as source/script via <code>.</code> or <code>bash file</code> if it has read permission; the execute bit is not a code-trust boundary in this case.

### Question 4. If another user lacks the write bit on the file, can they still alter what gets loaded?

**Answer:** potentially yes, if they can alter the directory entry, symlink, mount target, file dependencies, or control another artifact version the path resolves to. Inspect inodes, paths, and the deployment chain.

### Question 5. Should eval be used to parse KEY=value lines received from users?

**Answer:** no. <code>eval</code> turns text into shell code and can execute writer-supplied expansions/commands. Use a data-only parser with an allowlist of keys/values, rather than quoting strings and calling eval.

### Question 6. Does set -euo pipefail make sourcing an untrusted file safe?

**Answer:** no. These are shell error-handling options; they do not restrict permissions of code in the file or verify provenance/ACLs. Sourced code retains the caller process's privileges.

### Question 7. Why must BASH_ENV be examined in a non-interactive Bash job?

**Answer:** certain non-interactive Bash invocations read the startup file designated by <code>BASH_ENV</code>. If the path or environment is controlled by a lower-trust source, code can execute prior to task logic. Behavior depends on shell invocation and privileged-mode rules.

### Question 8. Does group-writable always mean a vulnerability?

**Answer:** no. Inspect group membership, whether writers belong to the same trust tier authorized to release code, what privileges the consumer holds, and how the source is loaded. Group-writable restricted to maintainers may be appropriate, whereas broad groups with lower-trust users can be dangerous.

### Question 9. Why is world-writable /tmp with the sticky bit still not ideal for storing root scripts?

**Answer:** the sticky bit restricts certain deletion/rename operations, yet establishes no provenance/trust for new files and does not block all path substitutions or races. Root scripts require trusted code deployment and proper path ownership.

### Question 10. Why does checking SHA-256 and then sourcing the same path not eliminate TOCTOU?

**Answer:** hashing checks bytes at time A; sourcing reopens the path at time B. If an attacker retains permissions to swap the file or directory entry, executed bytes can differ from checked bytes. Restrict writers, pin/verify trusted artifacts, and design appropriate file-access/deployment controls.

### Question 11. Does invoking a PowerShell script with & instead of dot-sourcing create a sandbox?

**Answer:** no. It changes scope/invocation style, yet the script still runs with the corresponding process permissions. Untrusted code in a script scope can still access files, network, or credentials permitted to the process.

### Question 12. How does Import-Module differ from ConvertFrom-Json?

**Answer:** Import-Module can load/execute module code and initialization with dependencies; ConvertFrom-Json parses JSON data into objects via a data parser. If an app uses parsed data values to select commands, validation is still needed even without script loading.

### Question 13. Why is a PSModulePath writable by another user dangerous?

**Answer:** a privileged PowerShell process can autoload/import a module by name from a directory with improper writers. This performs code loading through command-name resolution rather than an explicit main-script path.

### Question 14. Does -NoProfile fix untrusted module paths or modified script files?

**Answer:** no. It only suppresses PowerShell profile loading at startup. The main script, modules, PATH, inherited environment, and dependencies still need provenance/permission controls.

### Question 15. Can the Windows ReadOnly attribute replace NTFS ACLs?

**Answer:** no. File attributes differ from DACLs, owners, and effective permissions. Users with appropriate rights can clear attributes, write file contents, or swap directory entries. Review ACLs on the file, directory, and share if applicable.

### Question 16. Why is chmod 0600 on a secret file insufficient if a config can change data destinations?

**Answer:** secret confidentiality and config integrity are separate goals. An untrusted writer can modify the config so the application uses dangerous endpoints/paths without directly reading the secret file, if application logic allows it.

### Question 17. Are scripts inside a CI repository automatically trusted for deploy secrets?

**Answer:** no. If an unreviewed PR can edit executed scripts/workflows, supplying deployment credentials to the same stage can violate the trust boundary. Separate untrusted validation/build from trusted release.

### Question 18. Does systemd EnvironmentFile automatically execute shell code like source?

**Answer:** no. It uses systemd's environment assignment syntax rather than a shell interpreter, yet the file can still change values affecting PATH, endpoints, feature flags, and application logic. Config write permissions still matter.

### Question 19. Should you immediately modify chmod/ACLs upon seeing a suspicious file?

**Answer:** not by default. Verify ownership, release contents, service state, and forensic/incident-response needs. Premature edits can destroy evidence or fail to block path replacement; change permissions only through authorized procedures with post-change verification.

### Question 20. Which deployment model reduces risk best for privileged automation?

**Answer:** code and dependencies from trusted reviewed releases, pinned artifacts/provenance, active code directories non-writable by lower-trust principals, schema-governed config data, runtime state/logs in separate folders, least-privilege processes, integrity/auditing, and verified rollbacks. Never depend on a single flag like ReadOnly/noexec or an isolated hash check.

## 37. Checklist for Verifying Load Sources Before Running a Script or Service

### 37.1. Identify Sources and Trust Boundaries

- **Know every file/script/module being loaded**, not just the entrypoint script.
- **Know where the source originates**: repo/ref, artifact store, network share, temp folder, or user profile.
- **Know the consumer's identity/privileges**: user, service account, root, admin, CI credential.
- **Enumerate all legitimate writers** for active code/configs and the directory chain.
- **Compare writer trust to consumer trust**; lower-trust writers must not arbitrarily control privileged execution.
- **Do not treat filenames, extensions, absolute paths, or ReadOnly attributes as guarantees.**
- **Do not rely on hashes if expected hashes are controlled by the same writer.**

### 37.2. Unix/Linux Permissions and Filesystems

- **Verify leaf file owner/group/mode** against intended policy.
- **Verify parent directories** up to a trusted root for write/search permissions.
- **Check symlinks, hard links, and mount points** where paths might be redirected.
- **Read ACLs/default ACLs**, not merely mode bits.
- **Evaluate group memberships** and delegated writer permissions.
- **Do not trust shared /tmp solely because of the sticky bit.**
- **Set an appropriate umask when creating temp/secret files**, without expecting it to fix old files.
- **Do not use noexec/nosuid as substitutes for source-trust evaluation.**
- **Do not treat stat-then-source as TOCTOU protection.**
- **Do not clean up or chmod/chown production artifacts without authorization and process.**

### 37.3. Bash, POSIX Shells, and PATH

- **Source only reviewed shell code with trusted provenance.**
- **Do not source .env/config files writable by untrusted users** when only data is needed.
- **Never eval or sh -c untrusted input**, even if quoted at one layer.
- **Control BASH_ENV/ENV/startup files** according to shell and invocation mode.
- **Verify PATH resolution and directory permissions** before running privileged commands.
- **Avoid PATH containing empty entries/uncontrolled cwd** under elevated privileges.
- **Do not glob-load every file from a writable directory.**
- **Do not let untrusted input choose commands/paths directly.**
- **Separate log/temp/data directories from active code directories.**
- **Enforce validation, field allowlists, and side-effect limits in config parsers.**

### 37.4. PowerShell and Windows

- **Inspect file and parent folder NTFS DACLs**, including inherited ACEs.
- **Check share ACLs and reparse points/junctions**, not merely local file attributes.
- **Do not dot-source unverified .ps1 files** from ProgramData/Downloads/shared drives.
- **Never use Invoke-Expression to parse configuration text.**
- **Treat Import-Module and auto-loading as code loading.**
- **Control PSModulePath, profile paths, and command resolution** of the actual process.
- **Do not treat -NoProfile/-NonInteractive as sandboxing or signature verification.**
- **Never bypass execution policy/signatures/MOTW to work around broken source trust.**
- **For signed artifacts, verify signer/trust chain and artifact version**, not merely a status string.
- **Task Scheduler must point to pinned binaries/scripts** and run under an authorized account.
- **Do not grant Everyone/Users FullControl/Modify on active code folders** unless those principals are trusted maintainers.

### 37.5. CI, Remote Sources, and Supply Chain

- **Do not pass deployment secrets to untrusted PR or shared-build code.**
- **Separate build/untrusted stages from release stages** in both permissions and environments.
- **Do not load scripts/modules from shared CI caches writable by lower-privilege jobs.**
- **Verify artifact provenance prior to privileged execution**, not just filenames or self-asserted checksums.
- **When fetching code over the network, do not pipe straight to an interpreter** without review/verification.
- **SSH host-key validation and authenticated transport do not by themselves prove file contents are trustworthy.**
- **Network shares holding code require ACLs/share permissions matching the trust tier.**
- **Issue credentials with least privilege and short lifetimes**, never dumping them to logs.
- **Track dependencies along with their paths/owners**, not just the primary script.

### 37.6. Deployment, Detection, and Response

- **Release code from reviewed trusted sources with version pinning.**
- **Keep active directories write-restricted; separate staging.**
- **Use atomic publishing where suitable**, without mistaking it for access control.
- **Roll back to verified artifacts**, never arbitrary unverified backups/old releases.
- **Audit code/config changes and build provenance.**
- **If a file has anomalous permissions, do not immediately run it to test behavior.**
- **If unauthorized modification is suspected, follow incident response before editing.**
- **Assess credential exposure** if a process loading compromised code held sensitive access.
- **Re-verify effective write permissions after remediation.**
- **Test scripts under the real account, startup context, and filesystem policy.**

### 37.7. Seven Final Questions

1. **What is loaded?** Executable, shell script, PowerShell module, or configuration data?
2. **Who can modify it?** Do the file and every directory in its path have writers other than release approvers?
3. **Who runs it?** What privileges does the consumer hold that writers should not have?
4. **How is the file interpreted?** Source/eval/module execution or a schema-validated data parser?
5. **Can the file change between inspection and use?** Symlink, directory rename, or CI artifact replacement?
6. **Is provenance established?** Trusted version, integrity, signer, controlled deployment, and audit?
7. **What if an anomaly is found?** Is there an owner, containment plan, trusted rollback, and credential-response process?

**Only when these questions are answered within permission boundaries and the business contract is script/config loading technically controlled.**
## 38. Terminology, References, and Scope Limits

### 38.1. Terms to Use Accurately

| Term | Meaning in this lesson | What not to infer |
| --- | --- | --- |
| **Writer** | Identity able to modify contents or swap the source | Not necessarily the leaf file's owner |
| **Consumer** | Process reading/loading the source or config | Does not necessarily share the writer's privileges |
| **Code loading** | Interpreter/module loader executing a source as code | Not every config implies code execution |
| **Data parsing** | Turning bytes/text into values per a schema | Does not automatically make every value safe |
| **Privilege boundary** | Difference in privileges/trust between writer and consumer | Not synonymous only with root vs non-root |
| **Path chain** | Involved file, directories, symlinks, and mounts | Absolute paths are not inherently trusted |
| **Effective permissions** | Real rights considering identity, groups, ACLs/policy | Cannot be determined from a single mode string |
| **TOCTOU** | File can change between check and use | Hash/stat followed by source is not atomic |
| **Provenance** | Origin and build/approval lineage of an artifact | Checksums created by the same writer are insufficient trust |
| **Immutable release** | Active release cannot be modified by untrusted writers | Does not mean immutable against admins |
| **Least privilege** | Granting only needed rights to processes/writers | Does not turn untrusted code into safe code |
| **Fail closed** | Refusing sensitive actions when trust/input fails | Does not mean deleting suspicious files |
| **Containment** | Isolating risk per incident procedures | Does not mean destroying current state/evidence |
| **Rollback** | Reverting to a verified artifact/state | Never treat arbitrary old backups as trusted |

### 38.2. Core Documentation to Cross-Check During Implementation

- [GNU Bash Manual — Bash Startup Files](https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html): startup behaviors and files Bash may read per invocation mode.
- [GNU Bash Manual — Bourne Shell Builtins](https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html): the dot <code>.</code> command and related built-ins.
- [Linux man-pages — path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html): resolving directory components and search permissions.
- [Linux man-pages — acl(5)](https://man7.org/linux/man-pages/man5/acl.5.html): POSIX ACLs and effective rights.
- [Microsoft Learn — about_Profiles](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_profiles): PowerShell profile paths and startup behavior.
- [Microsoft Learn — about_Execution_Policies](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies): policy scopes and limits of execution policy.
- [Microsoft Learn — Import-PowerShellDataFile](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/import-powershelldatafile): reading PowerShell data files with constraints.
- [Microsoft Learn — Get-Acl](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.security/get-acl): reading security descriptors/ACL metadata.
- [Microsoft Learn — Get-AuthenticodeSignature](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.security/get-authenticodesignature): script/file signature information.
- [OWASP — OS Command Injection Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html): separating data from shell commands and validation.
- [NIST SP 800-218 — Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final): source governance, release management, and supply-chain safeguards.

**When consulting documentation:** manuals, API options, and policies vary by Linux distribution, kernel, filesystem, Windows version, PowerShell edition, account token, and CI system. Verify behavior in your authorized target environment; this lesson does not replace formal security reviews or incident response.

### 38.3. Limits of Learning Through Examples

- Linux/Windows paths in this lesson are hypothetical and do not assert that any specific system uses those layouts.
- Metadata-reading commands reflect point-in-time state and may not display all effective permissions.
- Data-parser snippets are **educational examples**, not security-audited libraries for all input formats, symlink races, and file sizes.
- No single <code>chmod</code>, <code>icacls</code>, hash, signature, or execution-policy flag fully protects every code source.
- When improper write permissions have existed in production, account for the possibility that **contents were modified before permissions were fixed**.
- Final acceptance criteria are governed by threat model, authorization, and release/operations policy.

---

**Key takeaway:** The risk of **"loading configuration or scripts from sources with improper write permissions"** arises when a lower-trust principal can **modify code, swap paths, or steer data** consumed by a higher-privilege process. Bash <code>source</code>/<code>.</code>, PowerShell dot-sourcing, <code>Invoke-Expression</code>, <code>Import-Module</code>, startup profiles, and executable lookup via <code>PATH</code> are critical surfaces to recognize. A non-writable target file can still suffer **entry replacement via parent directories, symlinks, or races**, so checking leaf modes/ACLs alone is never enough. **Configurations should be parsed as schema-governed data; code should originate from releases with approved provenance, be protected across both files and directory chains, run with least privilege, and undergo integrity/audit checks.** If anomalous permissions are found, never execute suspicious files or simply run chmod and trust them; assess sources, consumers, writers, potential tampering, and remediate through authorized procedures.
