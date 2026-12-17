# sudo, su, and Policies for Keeping or Stripping Variables

## 1. Why Does Adding `sudo` Cause a Command Not to Find a Tool?

In a normal Linux shell, suppose the program <code>my-tool</code> has been installed into a user's private directory. You run:

~~~bash
command -v my-tool
my-tool --version
~~~

The command works. However, when running under another account's privileges via <code>sudo</code>, you may hit **command not found**, miss a configuration variable, or see the program unexpectedly read a different <code>HOME</code> directory. That is not necessarily an executable bug: **changing execution identity does not mean keeping the environment intact**.

The process typically involves these layers:

1. The calling shell has its own set of environment variables, <code>PATH</code>, working directory, and identity.
2. <code>sudo</code> or <code>su</code> authenticates/checks permissions and then selects **UID/GID, groups, and shell** according to applicable conditions.
3. The tool builds a **new environment**: it may keep, strip, check, or replace certain caller variables.
4. The target shell or program may also read startup files, receive settings from PAM, or modify the environment itself.
5. Processes spawned afterward typically inherit the environment **of the process that created them**, rather than automatically pulling everything back from the original shell.

The lesson **"sudo, su, and Policies for Keeping or Stripping Variables"** belongs to the **Permissions and Identity** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module's goal is mastering shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, PATH configuration, and safe, verifiable Bash/PowerShell automation. This lesson focuses on the **relationship between execution privileges and the environment**, without teaching how to bypass authorization policies.

**After this lesson, you will:**

- Distinguish OS identity from environment strings such as <code>USER</code>, <code>HOME</code>, and <code>SUDO_USER</code>.
- Explain differences among <code>sudo command</code>, <code>sudo -i</code>, <code>sudo -s</code>, <code>su</code>, and <code>su -</code>.
- Understand the purpose of <code>env_reset</code>, <code>env_keep</code>, <code>env_delete</code>, <code>env_check</code>, and <code>secure_path</code>.
- Predict why <code>-E</code>/<code>--preserve-env</code> is not a command to "keep everything" regardless of policy.
- Diagnose <code>PATH</code>, <code>HOME</code>, locale, proxy, runtime paths, and differences between login and non-login shells.
- Design scripts/CI with explicit executable paths, inputs, exit codes, and environments without leaking secrets or broadening privileges unnecessarily.

Examples primarily target Linux/Unix with common <code>sudo</code> and <code>su</code>. Results may vary by version, sudoers, PAM, distribution, and organizational policy. Examples requiring elevated privileges are marked as **illustrative**; do not run them on critical machines without operational authorization and reason.

## 2. Running Identity and Environment Are Two Independent Layers

A process has distinct attributes:

| Attribute | Example | Source of truth |
| --- | --- | --- |
| Real/effective UID and GID | Real UID, EUID, groups | Credentials managed by kernel and OS |
| Supplementary groups | Groups granted to the process | OS/launcher |
| Environment | <code>PATH</code>, <code>HOME</code>, <code>LANG</code> | Parent process, launcher, policy |
| Current working directory | A directory on the filesystem | Process cwd attribute |
| File descriptors/streams | stdin, stdout, stderr | Redirection, pipe, launcher |
| Additional security context | Capabilities, SELinux/AppArmor, namespaces | Corresponding OS/policy |

There is no rule that <code>HOME=/root</code> proves a process has UID 0, or <code>USER=root</code> proves root privileges. Environment variables can be set to arbitrary strings, whereas **execution credentials** can only be changed through authorized OS mechanisms.

### 2.1. Read-Only Commands That Do Not Require High Privileges

~~~bash
id
id -u
id -un
id -g
id -Gn
whoami
pwd -P
~~~

On GNU/Linux, <code>id -u</code> normally returns **effective UID**; <code>id -ru</code> returns real UID. This matters when checking whether a process has differing real and effective identities. <code>whoami</code> is not a simple read of the <code>$USER</code> variable.

### 2.2. A Fake `USER` Variable Does Not Change UID

~~~bash
USER=not_the_real_account /usr/bin/id -u
~~~

This command only sets the <code>USER</code> variable for the **child process**. The output of <code>id -u</code> reflects the real credential; it does not switch to the UID of <code>not_the_real_account</code>.

Do not use <code>$USER</code>, <code>$LOGNAME</code>, or <code>$SUDO_USER</code> as conditions for **granting access**. These values can be useful for display/audit when obtained from trusted sources, yet they do not replace kernel credentials.

### 2.3. Shell Variables vs. Exported Variables

~~~bash
local_note='only-in-current-shell'
export DEMO_MODE='test'

/usr/bin/env | grep '^DEMO_MODE='
~~~

Children usually see only exported variables. In Bash, unexported <code>local_note</code> stays in the calling shell's state. Do not confuse shell variables with the child's environment.

**Safety:** this example filters strictly for <code>DEMO_MODE</code>. Never post full <code>env</code>/<code>printenv</code> output to CI logs; environments can contain secrets, endpoints, and tokens.

## 3. Inheritance Chain and Environment Filtering

~~~mermaid
flowchart TD
    A["Caller shell: identity A, environment E1"] --> B{"sudo / su"}
    B -->|"Authenticate and apply policy"| C["Target credentials"]
    B -->|"Keep, delete, check, replace vars"| D["Environment E2"]
    C --> E["Target command or shell"]
    D --> E
    E --> F["Subsequent children typically inherit E2"]
~~~

A shell launched through sudo/su **does not** necessarily share the caller's environment. Likewise, when the target command exits, it **does not write new variables back to the parent shell**. If you enter an interactive shell via sudo/su, commands run inside that child shell until you exit it.

Key timeline:

~~~text
T0 Shell A has PATH=/home/u/bin:/usr/bin
T1 sudo applies policy and launches command B with PATH=/usr/sbin:/usr/bin
T2 B spawns child C: C normally inherits B's PATH
T3 B/C exit: Shell A normally still holds its PATH from T0
~~~

Values here are illustrative only. <code>sudoers</code> and <code>su</code> can construct different values, and shell startup scripts can continue modifying them.

## 4. `sudo`: Executing a Command Under a Permitted Identity

<code>sudo</code> lets a caller execute a command or shell under a target identity **if policy allows**. The default target on many systems is root, though callers may be allowed to select another user/group.

| Invocation | Typical meaning | Caution |
| --- | --- | --- |
| <code>sudo command</code> | Run a command with default target identity | Environment is filtered/reset per policy |
| <code>sudo -u user command</code> | Run as target user | Permissions and target env depend on sudoers |
| <code>sudo -g group command</code> | Select target group when permitted | Does not mean every group is allowed |
| <code>sudo -s</code> | Launch a shell | Not a login shell by default |
| <code>sudo -i</code> | Simulate target user login | Can change cwd, HOME, startup config |
| <code>sudo -E command</code> | Request keeping caller environment | May be denied/restricted by policy |
| <code>sudo -H command</code> | Request HOME be target's home | Details depend on version/policy |

### 4.1. Reading Granted Permissions Before Acting

~~~bash
sudo -l
~~~

This command can show applicable policies and permitted commands. It may require authentication; its output is not necessarily safe to share publicly. If policy forbids something, **do not try to work around it by tweaking environment variables or shells**.

A read-only example without triggering a password prompt:

~~~bash
# Use only when authorized; path to id may vary by OS.
# sudo -n -- /usr/bin/id -u
~~~

If sudo lacks cached credentials or policy forbids it, <code>-n</code> makes the command fail instead of prompting for a password. That failure does not prove `PATH` is wrong.

### 4.2. Bash Functions and Aliases Do Not Automatically Become Executables Under `sudo`

~~~bash
my_shortcut() { printf 'local function\n'; }

# Do not assume sudo knows the Bash function above:
# sudo my_shortcut
~~~

Functions/aliases live inside the caller's shell. <code>sudo</code> normally runs executables per policy rather than importing all caller shell functions. For automation, separate logic into a **reviewed script/executable placed at a trusted path** rather than exporting functions into a privileged shell using tricky parsing.

## 5. `su`: Running a Shell or Command as Another Account

<code>su</code> is commonly used to switch identity for a shell/command. Depending on the system, it requires authenticating as the target account or uses existing privileges; PAM and policy details vary.

~~~bash
# Illustrative only; may require privileges/authentication:
# su target_user
# su - target_user
# su -c 'id -un' target_user
# su -l target_user -c 'id -un'
~~~

Conceptual comparison:

| Criterion | `sudo` | `su` |
| --- | --- | --- |
| Focus | Policy permitting command/target | Entering shell/command under target |
| Typical authentication | Caller-based, policy-dependent | Target-based, policy-dependent |
| Per-command control | Sudoers rules and configurable audit | Does not replace granular sudoers policy |
| Environment | Sudoers policy, PAM, flags | Login/non-login, PAM, flags |
| Suitable use | A task with explicit authorization | Another account's shell session when permitted |

Do not assume `sudo` is "always more secure" or `su` "always keeps variables" across every system. Both are governed by multiple layers of policy and configuration.

## 6. `sudo command`, `sudo -s`, and `sudo -i` Differ

### 6.1. Running a Specific Command

~~~bash
# Read-only example, if permitted:
# sudo -u target_user -- /usr/bin/id -un
~~~

A command does not necessarily need an interactive shell or login profile. For CI/schedulers, specifying the **executable path** and arguments reduces side effects.

### 6.2. `sudo -s`: A Shell, Not a Login Shell by Default

~~~bash
# Illustrative only:
# sudo -s
~~~

A shell can be chosen from <code>SHELL</code>, the passwd database, or sudo options/version. It may read startup files different from a login shell. Do not conclude from the prompt that <code>HOME</code> or <code>PATH</code> matches a login session of the target user.

### 6.3. `sudo -i`: Simulating Login

~~~bash
# Illustrative only:
# sudo -i
# sudo -iu target_user
~~~

<code>-i</code> typically prepares the environment according to the target's login context, can switch cwd to home, and runs a login shell. Login startup files can alter PATH, locale, umask, aliases, and output.

**Automation risk:** a script that works under <code>sudo -i</code> yet fails under <code>sudo command</code> may **depend on a profile**. That is not a sustainable fix for command-not-found. Design tasks not to rely on interactive profiles unnecessarily.

## 7. `su -` (Login) Differs from Non-Login `su`

With common util-linux <code>su</code>:

- <code>su target_user</code> typically keeps the caller's cwd and some variables, yet may update <code>HOME</code>, <code>SHELL</code>, <code>USER</code>, and <code>LOGNAME</code>.
- <code>su - target_user</code> corresponds to common login mode: initializes environment toward target, changes directory, and launches a login shell.
- <code>su -c 'command' target_user</code> runs the command with non-login initialization; <code>su -l target_user -c 'command'</code> requests login mode.

| Attribute | Non-login `su` | Login `su` |
| --- | --- | --- |
| Cwd | Usually keeps caller cwd | Usually switches to target home |
| HOME/SHELL | May be set for target | Usually set per target |
| USER/LOGNAME | Per implementation/config rules | Usually target |
| PATH | May be kept or reset | Usually initialized per login policy |
| Custom exported variables | May retain more variables | Mostly cleared, with exceptions |
| Startup files | Not login startup by default | Per login shell |
| PAM | Can update environment | Can update environment |

This table is a **predictive model**, not a promise of exact values across all Unixes. PAM can apply variables after `su`'s environment setup step. If a system uses a non-util-linux `su` variant, rely on that system's documented behavior.

## 8. Which Variables Deserve Attention on Identity Change?

| Variable/group | Role | Risk if kept from caller |
| --- | --- | --- |
| <code>PATH</code> | Selects executable by name | PATH hijacking |
| <code>HOME</code> | Application config/cache | Reading/writing wrong account |
| <code>USER</code>/<code>LOGNAME</code> | Application-level username | Does not reflect trusted credentials |
| <code>SHELL</code> | Selects shell in certain cases | Launching unintended shell |
| <code>LANG</code>/<code>LC_*</code> | Locale, numbers, sorting, messages | Parser/formatting changes |
| <code>TMPDIR</code> | Temp file location | Unwanted files, permissions, and symlinks |
| <code>XDG_CONFIG_HOME</code>/<code>XDG_CACHE_HOME</code> | Config/cache directories | Privileged app uses caller's config |
| <code>EDITOR</code>/<code>VISUAL</code>/<code>PAGER</code> | Helper utilities | Executing unexpected binaries |
| <code>PYTHONPATH</code> | Python module import path | Importing untrusted code |
| <code>NODE_OPTIONS</code> | Node runtime settings | Altered runtime behavior |
| <code>LD_PRELOAD</code>/<code>LD_LIBRARY_PATH</code> | Dynamic linking on Linux | Loading untrusted libraries |
| <code>HTTP_PROXY</code>/<code>HTTPS_PROXY</code> | Networking for some clients | Routing data through another proxy |
| <code>SUDO_USER</code>/<code>SUDO_UID</code> | Caller metadata sudo may set | Do not use as permission checks |
| Custom credentials | Tokens/API keys | Leaking secrets to privileged child |

**There is no universal keep/strip list across all machines.** Sudoers config, PAM, OS loader, target login shell, and the application itself decide the outcome. One variable being kept does not mean every other variable is kept.

### 8.1. `HOME` and cwd Are Two Distinct Pieces of Information

~~~bash
pwd -P
printf 'HOME=%s\n' "$HOME"
~~~

<code>HOME</code> is an environment string; cwd is a process attribute. <code>sudo</code> running a command under target identity **does not necessarily switch cwd to target home**, unless the invocation form or policy specifies it. A program reading relative paths from cwd can still touch the caller's directory even when <code>HOME</code> changed.

### 8.2. `PATH` Changing Does Not Prove Permissions Changed

A command found via the new PATH does not mean the runner has permission to read/write every resource; conversely, a command shadowed by PATH may still run via absolute path **if policy and OS permissions allow**. Evaluate **command resolution** and **authorization** separately.

## 9. `sudoers`: Permission Policy Also Decides Environment Variables

On systems using the **sudoers policy plugin**, sudoers does not only decide whether a caller may execute a command under a target identity. It also governs **how the environment is built**.

| Setting name | Main role | Easy-to-misunderstand aspect |
| --- | --- | --- |
| <code>env_reset</code> | Builds a restricted environment instead of keeping everything from caller | Thinking every single variable is deleted |
| <code>env_keep</code> | List of variables considered for keeping during reset | Thinking this safely sanitizes all values |
| <code>env_delete</code> | Variable names to remove per applicable rules | Thinking a deletion list replaces app validation |
| <code>env_check</code> | Checks values of certain variables per sudoers rules | Thinking passing checks makes data fully trusted |
| <code>secure_path</code> | Assigns policy-defined PATH for sudo commands when applicable | Thinking <code>-E</code> always preserves PATH |
| <code>setenv</code>/<code>SETENV</code> | Controls certain capabilities to pass/keep environment | Thinking users can override policy via options |

Rules can also depend on **host, user, target (Runas), command, options**, and sudo version. Do not guess exact config from distro name; check the policy published by administrators.

### 9.1. `env_reset` Does Not Delete Every Variable

When <code>env_reset</code> applies, sudo typically constructs a **minimal environment** containing variables required for the target/command, then processes the permitted keep list. Certain names receive special handling; PAM may add/modify values afterward.

Both of these statements are inaccurate:

- "When `env_reset` is enabled, the target program has no variables at all."
- "`sudo` always keeps all normal caller variables and only switches UID."

Instead of guessing, inspect **the values inside the target process** for each truly needed variable.

### 9.2. `env_keep` Is a Conditional Allowlist

Example of **conceptual syntax** in sudoers:

~~~sudoers
# ILLUSTRATIVE ONLY; do not write sudoers yourself unless authorized.
# Defaults env_reset
# Defaults env_keep += "LANG LC_ALL"
~~~

This illustrates that an administrator can configure keeping selected names. It is **not a sample config to apply unconditionally**: locale affects tool parsers/formats, and a kept variable's value still needs application-level validation for its intended use.

Editing real policies belongs exclusively to authorized administrative workflows with syntax checkers like <code>visudo</code>, review, testing, and rollback. Do not add privilege-widening rules like <code>NOPASSWD: ALL</code> just to fix a filtered variable.

### 9.3. `env_delete` and `env_check` Are Not Application Sanitizers

When normal reset is not used or when special filtering is required, <code>env_delete</code> specifies variables to remove. <code>env_check</code> inspects values of designated variables per sudoers rules before deciding whether to keep them.

Even if a value passes these filters, it can still be an **untrusted path**, a wrong proxy, or an inappropriate runtime setting. Sudoers does not replace input validation, file permission checks, or application-specific security.

### 9.4. There Is No Absolute Variable Addition/Subtraction Formula

Do not assume the post-sudo environment always equals:

~~~text
caller environment - env_delete + env_keep
~~~

Because minimal variables, target account, login mode, `secure_path`, PAM, OS dynamic loader, startup shells, and command-specific policies also participate. The most accurate model is **observing results under exact command conditions**.

## 10. `secure_path` and `command not found` Errors

Suppose a normal shell has:

~~~text
PATH=/home/user/.local/bin:/usr/local/bin:/usr/bin:/bin
~~~

Yet commands under `sudo` receive a separate `PATH`:

~~~text
PATH=/usr/sbin:/usr/bin:/sbin:/bin
~~~

A tool in <code>/home/user/.local/bin</code> can be found in normal runs yet go missing under sudo. **This does not mean the executable disappeared.**

### 10.1. Why Does `secure_path` Exist?

If a privileged process looks up executables through directories writable by others, a **similarly named** program could be chosen instead of the intended binary (*PATH hijacking*). <code>secure_path</code> reduces that risk by providing a policy-controlled PATH where applicable.

It does not replace verifying ownership/permissions of the directories inside PATH themselves.

### 10.2. Using Absolute Paths Separates Lookup from Authorization

~~~bash
# Illustrative; do not run unverified tools with high privileges:
# sudo -- /opt/trusted-tools/my-tool --version
~~~

If the path is securely managed and sudoers allows that command, using an absolute path reduces dependence on PATH when locating the **primary executable**.

However:

- An absolute path **does not bypass sudoers/OS permissions**.
- The tool itself might invoke helper commands via PATH.
- The file can still be swapped if the directory or symlinks are not safely managed.
- <code>/opt/trusted-tools</code> is only an illustrative name, not inherently trustworthy.

### 10.3. Do Not Blindly Add User-Writable Directories to `secure_path`

A dangerous "fix" is placing the caller's writable directory at the front of `secure_path` so sudo finds custom tools. That increases the risk of executing forged executables under high privileges.

The right approach is **installing tools in admin-managed locations, checking ownership/permissions, using specific command rules, and using explicit paths**.

### 10.4. Policy May Have Exceptions

Some sudoers setups have per-group exemptions or vary by command. If one sudo attempt preserves `PATH`, do not conclude the whole machine lacks <code>secure_path</code>. Always evaluate caller, target, and matching rule conditions.

## 11. `sudo -E` and `--preserve-env` Are Not Promises to Keep All Variables

~~~bash
# Illustrative only; do not run privileged commands:
# sudo -E /usr/bin/id -u
# sudo --preserve-env=LANG,EXAMPLE_MODE /usr/bin/id -u
~~~

- <code>-E</code> requests keeping caller's environment when policy permits.
- <code>--preserve-env=NAME1,NAME2</code> requests keeping **specific names**.
- Sudoers can deny preserving env even though the option exists in the `sudo` binary.
- <code>secure_path</code> can replace `PATH`; some dynamic loader variables receive special handling.
- Login mode <code>-i</code> constructs its own environment, so it should not be mixed with expectations of keeping all variables intact.

### 11.1. A Denied Permission Is a Policy Signal

If sudo reports preserving environment is disallowed, do not try to "go around" it with <code>env</code>, wrapper shells, or extra parsing to smuggle variables past filters. Identify the exact variable needed, its purpose and risk, and request appropriate configuration from administrators.

### 11.2. Variables Requiring Caution When Preserved

~~~text
PATH
HOME
XDG_CONFIG_HOME
LD_PRELOAD
LD_LIBRARY_PATH
PYTHONPATH
NODE_OPTIONS
EDITOR
PAGER
HTTP_PROXY
HTTPS_PROXY
~~~

These names can alter how a program **picks executables, loads code, reads configs, launches editors, or sends network traffic**. Hence when a tool only needs one non-sensitive mode variable, requesting preservation of the **entire environment** is typically far broader than necessary.

### 11.3. Inline Variable Assignments in `sudo` Commands Also Follow Policy

Some `sudo` invocations permit assignments:

~~~bash
# Only when policy allows:
# sudo EXAMPLE_MODE=readonly /usr/bin/id -u
~~~

Do not treat this style of passing variables as a valid "workaround" to bypass blocked variable lists. Sudoers can restrict assignments, and OS loaders may still strip special names.

## 12. `su -p` / `-m` and Preserve-Environment Policies

On many Linux systems using util-linux `su`, <code>-p</code> or <code>-m</code> requests keeping the environment under implementation rules:

~~~bash
# Illustrative only; su may require password/authorization:
# su -p target_user
# su -m target_user -c 'id -un'
~~~

### 12.1. Preserving Does Not Mean Credentials Did Not Change

Cases occur where <code>USER</code> still holds the caller's string while the process holds the target account's credentials. Therefore, identity for permission checks must come from the kernel/OS via <code>id</code>, not by trusting a text variable.

### 12.2. `su` Login and Preserve Are Two Different Behaviors

In util-linux `su`, login mode normally builds a fresh environment, while preserve-environment requests retaining values under different rules. Do not combine <code>su -p - target</code> expecting both a target login and all caller variables retained; behavior may be incompatible, ignored, or version-dependent.

### 12.3. Whitelists in `su` Login Do Not Keep All Identity Variables

Some util-linux `su` builds support a whitelist of variables kept in login mode. Even then, key variables like <code>HOME</code>, <code>SHELL</code>, <code>USER</code>, <code>LOGNAME</code>, and <code>PATH</code> typically receive special treatment; PAM can also adjust the environment.

Even if an option permits keeping variables, **do not turn it into a default choice** for passing secrets or runtime-injection variables across privilege boundaries.
## 13. PAM: Why Reading `sudoers` Alone Is Not Enough to Predict Environment

**PAM** (Pluggable Authentication Modules) can participate in authentication, account checks, session setup, and supplying or adjusting environment variables per configuration. In PAM-integrated `sudo`/`su` builds, the environment can continue changing **after initial setup steps**.

~~~mermaid
flowchart TD
    A["Caller env and credentials"] --> B["sudoers / su policy and env filtering"]
    B --> C["PAM may add or modify variables"]
    C --> D["Login shell / startup scripts if invoked"]
    D --> E["Command sees final environment"]
~~~

This diagram illustrates **layers that may participate**, not an assertion of exact order and presence on every Unix system. There is no guarantee every system shares the same PAM modules, config files, or rules.

### 13.1. Authentication, Authorization, and Environment Are Three Questions

- **Authentication:** has the caller proven their identity as required?
- **Authorization:** which commands/targets is that identity permitted to run?
- **Environment construction:** which variables is the target process given?

If <code>sudo</code> reports the user is not allowed to run the command, that is an authorization error. If the command ran yet lacked <code>APP_MODE</code> or failed to locate a tool, that may be an environment, `PATH`, or application issue. Do not "fix" an authorization error by editing `PATH`, and do not "fix" a `PATH` error by granting unlimited permissions.

### 13.2. Locale Can Come from Multiple Layers

A login session can have <code>LANG</code>/<code>LC_*</code> defined by the session manager, PAM, or shell startup. When `sudo`/`su` changes the environment, these variables may change or be preserved.

If a script parses **text messages** that depend on locale, results can vary. In automation, prefer machine-readable output, exit codes, and specified formats over depending on localized error strings.

### 13.3. Do Not Guess PAM Order by Inspecting One Variable

A final variable having a different value from the original shell does not prove PAM was the sole place modifying it. The same name could be set by sudo policy, adjusted by PAM, and overwritten by shell startup.

Observe the actual process and use authorized internal configuration sources to investigate; this task does not require reading or editing administrative PAM files.

## 14. `LD_PRELOAD`, `LD_LIBRARY_PATH`, and Why Not All Variables Are Kept

On Linux with an appropriate dynamic linker, variables like <code>LD_PRELOAD</code> and <code>LD_LIBRARY_PATH</code> can affect how libraries are searched and loaded. Passing untrusted values into a high-privilege process is a security risk.

Multiple control layers exist:

1. Sudoers may filter out these variables.
2. The OS/dynamic loader may apply **secure-execution mode**, stripping or ignoring certain variables when corresponding security conditions apply.
3. Applications can control their own module/library loading paths.
4. Systems like SELinux/AppArmor can impose further security constraints.

Thus, you cannot assert <code>sudo -E</code> definitely preserves <code>LD_PRELOAD</code> or that preserving it means the loader will honor it.

### 14.1. Other Runtime Paths Also Warrant Attention

Variables like <code>PYTHONPATH</code>, <code>NODE_OPTIONS</code>, or plugin-loading config variables can cause applications to search for code outside defaults. An admin tool built on an interpreter can suffer similar risks to PATH hijacking even when the main executable is invoked by absolute path.

When designing privileged scripts:

- Do not run code from directories writable by untrusted users.
- Do not automatically inherit plugin/module search paths from the caller shell.
- Do not use environment variables holding paths constructed directly from unvalidated input.
- Select runtimes, dependencies, and versions through managed processes.

### 14.2. No Need to Experiment with Library Injection

This lesson **does not require** attempting library injection into root processes to verify filtering. Use harmless dummy variable names in normal-process experiments, read documentation, and inspect permitted policies legitimately; avoid actions that alter privileged command behavior.

## 15. `PATH`, `HOME`, and XDG: Three Common Failure Groups

### 15.1. Tool in `~/.local/bin` Vanishes Under `sudo`

~~~text
Caller PATH:
  /home/example/.local/bin:/usr/local/bin:/usr/bin:/bin

Target PATH:
  /usr/sbin:/usr/bin:/sbin:/bin
~~~

Here the command name is found in the normal shell yet not in the target process. Determine **where the tool is installed, who owns it, whether the directory is safe**, and whether sudo rules allow the needed path.

Do not just run <code>sudo -E</code> and treat it as a permanent fix. If <code>secure_path</code> applies, `PATH` can still differ.

### 15.2. Wrong `HOME` Causes Configs/Caches to Be Created with Unwanted Owners

An application may read configs from <code>$HOME/.config</code>. If EUID is the target account yet `HOME` still points to the caller's directory, the program may:

- Read the wrong user's config file.
- Create root-owned cache files inside a normal user's home.
- Hit permission denied when accessing directories not owned by target.
- Use credentials/configs not meant for the executing account.

When fixing, know **whose `HOME` the application expects**. Do not set the caller's `HOME` on a privileged process just because it makes an error disappear in one test run.

### 15.3. `XDG_CONFIG_HOME` and `XDG_CACHE_HOME` Also Have Impact

Not every application uses <code>HOME/.config</code> directly. Under XDG conventions, configuration variables can dictate config/cache directories. Keeping XDG variables from the caller when running privileged commands can cause reading/writing files in unexpected places.

Use the application's API/configuration flags if available, and check directory owner/permissions before running system-affecting tasks.

### 15.4. `TMPDIR` Can Affect Temporary Files

<code>TMPDIR</code> can direct an application to a caller-chosen temp directory. For privileged programs, an untrusted directory can create symlink or file-race risks if the app uses unsafe file creation.

Do not point `TMPDIR` to a user-writable folder and run with high privileges just to bypass a permission error. Use safe runtime temporary-file creation APIs with proper permissions/modes and filesystem policies.

## 16. Safe Experiment: Building a Minimal Environment Without `sudo`

You can understand most variable keeping/stripping mechanics using <code>env</code> and an **ordinary shell process**, without root or editing sudoers.

### 16.1. A Child Passed a Selected Environment

~~~bash
export LESSON_MODE='from-parent'

/usr/bin/env -i \
    PATH=/usr/bin:/bin \
    HOME=/tmp \
    LANG=C \
    LESSON_MODE='controlled' \
    /bin/sh -c '
        printf "MODE=%s\n" "$LESSON_MODE"
        printf "HOME=%s\n" "$HOME"
        printf "LANG=%s\n" "$LANG"
    '

printf 'Caller MODE=%s\n' "$LESSON_MODE"
unset LESSON_MODE
~~~

Typical output:

~~~text
MODE=controlled
HOME=/tmp
LANG=C
Caller MODE=from-parent
~~~

Analysis:

1. <code>env -i</code> launches the child with an **initially empty environment** before adding assignments.
2. <code>PATH</code>, <code>HOME</code>, <code>LANG</code>, and <code>LESSON_MODE</code> are set **only for the child**.
3. <code>/bin/sh -c</code> uses values from the child's environment.
4. Once the child finishes, <code>LESSON_MODE</code> in the caller shell remains <code>from-parent</code>.
5. The final <code>unset</code> only cleans up the lesson variable; if a variable already existed before the experiment, save and restore it rather than unsetting it.

**Limitations:** this simulates **environment filtering**, not authentication/UID/GID or sudoers. <code>env -i</code> does not make the caller root.

### 16.2. A Minimal Environment Is Not Always Enough

Some programs require <code>TERM</code>, locale, CA certificates, config paths, <code>HOME</code>, or runtime variables to function. Stripping every variable can cause programs to fail even when the executable itself and permissions are correct.

The right policy is not "keep only PATH in every case", but **identifying the minimal set of variables required for the task**, trusted value sources, and how they are supplied.

### 16.3. Do Not Print All of `env` Just to Find One Variable

Instead of:

~~~bash
# Not recommended in CI/logs:
# env
~~~

read targetedly:

~~~bash
printf 'LESSON_MODE is set: '
if [ -n "$LESSON_MODE" ]; then
    printf 'yes\n'
else
    printf 'no or empty\n'
fi
~~~

If a value could be a secret, even printing it via <code>printf</code> is inappropriate. When needing to distinguish "unset" from "empty", use shell syntax with an explicit contract rather than checking length alone.

## 17. Checking the Right Place: Caller Shell or Target Process?

You might observe one <code>PATH</code> in the caller and a different `PATH` in a command run via `sudo`/`su`. Logging actions must **identify where execution takes place**.

### 17.1. A Read-Only Inspection Script

~~~bash
#!/usr/bin/env bash

printf 'Effective UID: %s\n' "$(id -u)"
printf 'Real UID: %s\n' "$(id -ru)"
printf 'Effective user: %s\n' "$(id -un)"
printf 'Working directory: %s\n' "$(pwd -P)"
printf 'HOME is set: '
if [[ -v HOME ]]; then
    printf 'yes\n'
else
    printf 'no\n'
fi
printf 'PATH is set: '
if [[ -v PATH ]]; then
    printf 'yes\n'
else
    printf 'no\n'
fi
~~~

<code>[[ -v NAME ]]</code> syntax is for **supporting Bash**, not a portable POSIX <code>/bin/sh</code> test. For safety, the script does not dump the entire environment, does not run system-modifying tools, and needs no high privileges.

### 17.2. Determining How a Command Is Found

~~~bash
command -v my-tool
type -a my-tool
~~~

<code>command -v</code> and <code>type -a</code> are diagnostic utilities in Bash/corresponding shells, though <code>type</code> can display shell aliases/functions, not only files on `PATH`. Commands run via `sudo` use a different lookup mechanism from caller shell aliases/functions.

To verify a target command, prefer an **actual executable path confirmed by administrators** and know what sudoers rules allow, rather than probing random command names under high privileges.

### 17.3. If Permitted to Check Target via `sudo`

Read-only, non-prompting example:

~~~bash
# Execute only when granted permission:
# sudo -n -u target_user -- /usr/bin/id -u
~~~

If the command returns nonzero, it could be due to permissions, missing authentication, wrong path, or policy environment. Do not conclude solely from an exit code without inspecting the error type. Never elevate privileges or edit sudoers to force the command through.

### 17.4. Do Not Treat `SUDO_USER` as Independent Proof

If a command is launched by `sudo`, variables like <code>SUDO_USER</code>, <code>SUDO_UID</code>, <code>SUDO_GID</code> can help record caller info within a sudo-created context. Yet an ordinary process can also **set strings with the same names**.

For authorization, rely on actual kernel credentials/OS policies. For security/compliance audit trails, use system-managed and protected logging rather than recording an environment string alone.
## 18. Login Shells, Startup Files, and Variables Reset by the Shell Itself

After `sudo`/`su` builds the environment, if the target command is a **shell**, the shell itself can read additional startup files and alter variables or shell options. This explains why two invocations under the same UID yet different shell modes can still yield different <code>PATH</code> or locale values.

### 18.1. Directional Bash Startup Model

| Situation | Commonly involved startup sources |
| --- | --- |
| Bash interactive login | System and user profile files per Bash rules |
| Bash interactive non-login | Usually Bash rc files for interactive sessions |
| Bash noninteractive | Does not load interactive rc by default; mechanisms like <code>BASH_ENV</code> apply |
| <code>sudo -i</code> with Bash target | May create a Bash login context |
| <code>sudo -s</code> with Bash target | Typically not a login Bash by default |
| <code>sudo command</code> running executable directly | Does not become interactive/login Bash |

Do not treat this table as a fixed list of startup files across every shell or OS. <code>zsh</code>, <code>dash</code>, and <code>fish</code> have different rules from Bash; distros can have custom system configs.

### 18.2. `BASH_ENV` Is Sensitive for Noninteractive Bash

Some noninteractive Bash invocations can read the file pointed to by <code>BASH_ENV</code> per Bash rules. When running high-privilege scripts, keeping such a variable from the caller can affect initialization commands before the script runs.

This is a classic example of how **environment can lead to code execution**, not merely display strings. Never preserve variables governing shell startup/runtime without a formal need and strict policy.

### 18.3. Aliases and Functions Do Not Automatically Cross Process Boundaries

~~~bash
report_status() { printf 'from current Bash\n'; }

# Shell functions are not present by default in another child shell.
# Do not use sudo to try calling this function name directly.
~~~

Even when a variable is exported, aliases/functions are a separate shell layer. Special mechanisms can serialize/export functions, yet should not be used to push caller code into a privileged shell; that is high-risk and implementation-dependent.

### 18.4. `umask` Can Give Newly Created Files Different Permissions

When a command via `sudo`/`su` creates a file, beyond UID/GID and environment there are <code>umask</code> and directory default permissions. A login shell may change `umask`.

Read-only check:

~~~bash
umask
id -u
id -g
~~~

If a command creates files with an unexpected mode/owner, do not check only `HOME`/`PATH`. Inspect identity, `umask`, ACLs, directory permissions, and how the application creates files.

## 19. CI, Cron, Systemd, and Containers: `sudo`/`su` Do Not Replace Launcher Configuration

A script succeeding in a personal terminal yet failing in a scheduler can stem from a **different launch environment**, not merely missing `sudo`.

### 19.1. CI Runners Are Usually Long-Running Processes

A CI runner may run under a dedicated service account, spawning jobs with a CI-constructed environment. The runner's `PATH`/`HOME` can differ from a developer's terminal.

Stable solutions:

- Pin tool versions and executable paths in the runner image.
- Provide non-sensitive variables in managed job configuration.
- Use the CI's secret store for credentials rather than passing secrets via <code>sudo -E</code>.
- Invoke commands under explicit privilege rules; never depend on interactive password prompts.
- Capture exit status and output from the **exact process executed in the job**.

### 19.2. Systemd Services Have Their Own Environment and Identity

With systemd, a service unit can declare <code>User=</code>, <code>Group=</code>, environment delivery, and unit sandboxing/working directory. That is a direct way to run a service under the right identity, **without embedding `sudo` inside the service's main process**.

A conceptual *pattern* (not a unit file you are asked to create):

~~~text
Service identity: dedicated_service_user
Environment: explicit non-secret configuration
Working directory: known service-owned directory
Executable: absolute path to verified binary
Secrets: service manager / external secret source
Logs and exit status: monitored by service manager
~~~

Do not edit units or restart production services just to practice this lesson.

### 19.3. Cron Has a Minimal `PATH`

Cron typically runs commands in an environment with **fewer variables** than an interactive login shell, depending on implementation and crontab. A cron job failing to find an executable does not necessarily mean `sudo` is missing; the scheduler's `PATH` may omit the tool directory.

When debugging, inspect the **cron process's** environment, use explicit executable paths, and set needed values via the scheduler's mechanisms. Never add <code>sudo -i</code> just to load a user's interactive profile.

### 19.4. Containers and Namespaces Complicate UID Interpretation

A container can run a process with UID 0 **inside the namespace/container** while real host permissions still depend on user namespaces, capabilities, mounts, and other security policies. Container environments normally come from the image, orchestrator, and entrypoint.

Do not assume <code>USER=root</code> inside a container equals full host privileges. Nor should you assume <code>sudo</code> belongs inside every container; many images do not install `sudo`.

### 19.5. Windows PowerShell Does Not Use `sudo`/`su` Under the Same Model

On Windows, <code>Run as administrator</code>, UAC, token elevation, and <code>Start-Process -Verb RunAs</code> belong to the Windows security model; they are not 1:1 equivalents of `sudoers` or util-linux `su`.

In WSL, <code>sudo</code> belongs to the WSL Linux environment, operating under the Linux instance's users/policies, and does not automatically grant a Windows Administrator token to Windows applications.

Because this module also covers PowerShell, identify **which OS is running** before transferring permission and environment concepts across platforms.

## 20. Shell Quoting, Redirection, and Pipelines with `sudo`

Not every error after `sudo` is a variable-filtering error. The shell parser can decide **redirection order, variable expansion, and where commands execute**.

### 20.1. Redirection Is Normally Handled by the Caller Shell

Consider this invocation:

~~~bash
# Illustrative only; do not write to system files:
# sudo some-command > /protected/path/output.txt
~~~

In an ordinary shell, <code>></code> is handled by the **caller shell** **before** `sudo` runs the command. If the caller lacks write access to the path, redirection can fail even when the command is meant to run with elevated privileges.

That has nothing directly to do with <code>env_keep</code> or <code>secure_path</code>.

**Do not** fix it by blindly wrapping the whole command in <code>sudo sh -c '...'</code> with untrusted input: that adds a parser layer and introduces injection risk. For legitimate admin tasks, use managed program file-write APIs/flags and scoped privilege workflows.

### 20.2. Quotes Decide Which Shell Expands Variables

~~~bash
printf 'caller HOME: %s\n' "$HOME"

# Illustrative only to show parsing difference:
# sudo /bin/sh -c 'printf "target HOME: %s\n" "$HOME"'
~~~

In the second illustrative command, the command string is inside the caller's **single quotes**; <code>$HOME</code> is evaluated by the target shell in the target context. If the outer shell expands <code>$HOME</code> before `sudo` runs, the value can be the caller's `HOME` even if the target process has a different environment.

In operational scripts, minimize multi-layer <code>sh -c</code> command strings; pass explicit arguments and use trusted executables/scripts.

### 20.3. Pipelines Pass Data, Not Shared Environments

~~~bash
producer | consumer
~~~

On Unix, a pipeline normally connects producer stdout to consumer stdin. It does not merge the two processes' environments into a single table. If one stage runs via `sudo`/`su`, it can have a different identity/environment from the other stage. Notably, stderr does not flow into consumer stdin unless redirected.

Do not mix logs/credentials of a privileged command into stdout for a downstream parser just for convenience. Keep machine-readable output, stderr, exit statuses, and data access scoped properly.

### 20.4. `sudo` Exit Codes Can Reflect Multiple Failure Layers

When running:

~~~bash
# Illustrative, only if authorized:
# sudo -n -- /usr/bin/id -u
~~~

Failure can stem from:

- Policy denial.
- Missing authentication while <code>-n</code> forbids prompting.
- Command does not exist or is not executable.
- Failure in the target program itself.
- Another session/launcher failure.

Do not infer from "exit code nonzero" that the target app ran and failed. Classify output/status per `sudo` and command documentation, without treating locale-dependent message text as an absolute API.

## 21. Comprehensive Diagnostic Table

| Symptom | Possible cause | Low-impact diagnostics |
| --- | --- | --- |
| Normal command runs, `sudo` says not found | Different `secure_path`/PATH | Check caller command path and target policy |
| `sudo -E` is denied | Sudoers forbids preserve | Check granted rights, request formal rule |
| `sudo -E` still does not keep PATH | `secure_path`/loader/policy | Do not assume `-E` overrides all variables |
| Target process sees caller's HOME | Mode/policy preserves var or shell startup | Compare UID, HOME, cwd, and app behavior |
| Process creates root-owned files in user home | HOME/cwd/config mismatch identity | Check path and owner before task |
| `su -` differs from `su` in PATH | Login environment differs from non-login | Inspect how the shell is launched |
| `su -` drops custom var | Login mode cleans environment | Use proper config-passing contract |
| `su -p` does not keep variables as expected | Implementation, login mode, or PAM | Check `su` version and policy |
| `LANG`/`LC` changes after sudo | Sudoers/PAM/profile | Observe exact target process |
| Python tool loads strange modules | Untrusted `PYTHONPATH`/module paths | Manage runtime and import paths |
| Tool picks different library | Loader/runtime paths and secure execution | Never use `LD_*` to "bypass" filtering |
| `sudo`: permission denied on file | OS filesystem rights/ACL | Do not conflate with PATH errors |
| Redirect `>file` gets permission denied | Redirection runs in caller shell | Identify which side performs I/O |
| Error occurs only in cron | Different scheduler PATH/HOME | Configure launcher/job properly |
| Error occurs only in CI | Different runner account/environment | Print non-sensitive diagnostics in job |
| Service uses stale variables | Long-running service, env not reloaded | Check service config/restart policy |
| `USER` says root yet `id` differs | `USER` is text, not a credential | Use `id`; never authorize on env |
| `SUDO_USER` absent | Not run via sudo or different policy/context | Do not require it for OS identity |
| Script needs password prompt in CI | Interactive sudo in wrong context | Minimal pre-granted rule, noninteractive contract |
| App reads config from wrong account | Unsuitable HOME/XDG variables | Identify target user and config path |
| Command output changes language | Locale changed | Parse stable format; pin locale if permitted |
| Different proxy causes network errors | `HTTP_PROXY`/`NO_PROXY` changed | Verify policy and actual endpoint |
| Command works in `sudo -i`, fails in `sudo command` | Login startup set PATH/config | Avoid interactive profile dependence |
| Broad permissions granted to fix env | Overly broad policy design | Switch to minimal rule and variable allowlist |

### 21.1. 10-Step Diagnostic Procedure

1. **Identify the error:** missing command, permission denied, missing config, or authentication failure?
2. **Check caller credentials** via <code>id</code>, not `USER`/`LOGNAME`.
3. **Identify target identity** and exact `sudo`/`su` invocation.
4. **Check granted permissions** via admin-supported methods without editing rules yourself.
5. **Identify mode:** direct command, login shell, or non-login shell?
6. **Record cwd, HOME, PATH, and config path** in the relevant context, avoiding secret output.
7. **Examine applied filters:** `env_reset`, `env_keep`, `secure_path`, PAM, loader.
8. **Check command lookup/quoting/redirection** separately from environment policy.
9. **Test with a read-only task and dummy variables** if permitted, without touching production data.
10. **Pick the least-privilege solution:** explicit executable path, explicit input config, minimal policy, tested and with rollback.

**Do not** start with <code>sudo -E</code>, editing sudoers, or disabling loader protections before knowing which layer caused the error.
## 22. Self-Check Exercises with Answers

The exercises below focus on **analyzing scenarios** or running read-only commands in a normal shell. No root account, sudoers edits, or running <code>su</code> on real machines is required.

### Exercise 1. Does `USER=root` Prove the Process Is Root?

~~~bash
USER=root id -u
~~~

**Answer:** no. The environment variable <code>USER</code> is only text; <code>id -u</code> reads the real effective UID of the process. If the caller is non-root, the output still matches that user's UID.

### Exercise 2. Why Can `sudo` Not Find a Tool in `~/.local/bin`?

**Question:** the normal shell's `PATH` includes <code>/home/u/.local/bin</code>, while the sudo process uses a `PATH` without that directory. Is the error because root has fewer rights than a normal user?

**Answer:** that is the wrong conclusion. This can be due to <code>secure_path</code> or a PATH-reset policy. Distinguish **command lookup** from **filesystem permissions** and check whether an admin-managed executable exists.

### Exercise 3. Does `sudo -E` Guarantee Keeping the Entire Environment?

**Answer:** no. It requests keeping the environment when sudoers/policy allows, yet blocked variables, environment resets, <code>secure_path</code>, and runtime/loader protections still apply. Do not use <code>-E</code> as a default fix for one missing variable.

### Exercise 4. Does `env_reset` Leave the Process with Zero Variables?

**Answer:** no. <code>env_reset</code> typically creates a minimal environment and may permit keeping selected variables; PAM, policies, and the target program can add variables. The goal is a controlled environment, not an absolutely empty one.

### Exercise 5. Do `env_keep` and `env_check` Mean the Same Thing?

**Answer:** no. <code>env_keep</code> lists variable names eligible to be preserved; <code>env_check</code> validates values of designated variables per sudoers rules. Neither replaces validation under the application's contract.

### Exercise 6. Can `secure_path` Include a Directory Writable by Another User?

**Answer:** it should not. A forged executable of the same name in a directory writable by an untrusted party could be picked. Prefer paths with controlled ownership/permissions and rules for only the needed command.

### Exercise 7. Do `HOME` and `cwd` Always Go Together?

~~~bash
pwd -P
printf 'HOME=%s\n' "$HOME"
~~~

**Answer:** no. Cwd is a process attribute; `HOME` is an environment variable. <code>sudo command</code> may change `HOME` per policy while keeping the caller's cwd, or shell startup may change one of them.

### Exercise 8. Can a Process Have the Target's EUID Yet the Caller's `USER`?

**Answer:** yes, depending on the environment and preserve mode. Do not use the <code>USER</code> variable to verify permissions. Use <code>id</code>/OS credentials.

### Exercise 9. Do `su - user` and `su user` Always Share the Same Environment?

**Answer:** no. Login mode typically resets many variables, changes directories, and starts a login shell; non-login mode can keep more values. PAM and the implementation determine exact details.

### Exercise 10. Does `su -p` Allow Keeping Every Variable in All Cases?

**Answer:** no guarantee. Depending on the <code>su</code> version, login mode, PAM, and special variables, <code>-p</code>/<code>-m</code> can be limited, ignored, or incompatible with the invocation.

### Exercise 11. Is Running `sudo -i` to Get Root's `PATH` Good CI Design?

**Answer:** not by default. It can depend on login profiles, startup output, or configuration variables outside the job contract. CI should specify explicit executable path, target identity, required variables, and exit code.

### Exercise 12. Why Cannot a Bash Function Be Invoked Directly with `sudo`?

~~~bash
show_status() { printf 'caller function\n'; }
# sudo show_status
~~~

**Answer:** functions belong to the caller shell's state, not an executable that `sudo` knows about. Package the logic into a trusted script and invoke its explicit path if the task is permitted.

### Exercise 13. What Can PAM Do to the Environment?

**Answer:** PAM session/environment modules can set, keep, or modify variables per configuration, so the final environment does not necessarily reflect only sudoers or the caller shell. Do not assume PAM uses identical files or ordering across all systems.

### Exercise 14. Is Keeping `LD_PRELOAD` Safe If "the Right Runtime" Is Needed?

**Answer:** you cannot conclude that. This variable affects dynamic loading and is subject to special loader protections. Do not test library injection under high privileges; use managed runtimes/dependencies and official policy.

### Exercise 15. Is `SUDO_USER` Enough for Authorization?

**Answer:** no. It is metadata in some sudo-spawned processes; an ordinary program can still set an environment variable with the same name. Verify identity/permissions via the OS.

### Exercise 16. Does Redirecting After `sudo` Let the Caller Shell Write as Root?

~~~bash
# sudo some-command > /protected/output
~~~

**Answer:** normally no. <code>></code> is handled by the caller shell when preparing the command. Permission errors on the output path can occur before the `sudo` command runs. Do not confuse this with environment filtering.

### Exercise 17. Why Did `LANG` Disappear and Output Language Change?

**Answer:** sudoers, PAM, or a login shell may alter locale. Use machine-readable output, fixed formats, and permitted settings; avoid parsing human messages in a single language.

### Exercise 18. Does `env -i` Grant Root Privileges?

~~~bash
env -i PATH=/usr/bin:/bin /usr/bin/id -u
~~~

**Answer:** no. It only creates a minimal environment for the child; UID remains the caller's unless another permitted OS mechanism applies.

### Exercise 19. After a `sudo` Command Exits, Does the Parent Shell Receive Target `PATH`/`HOME`?

**Answer:** not automatically. `sudo` launches a separate process, usually with its own environment; it does not edit the caller shell's environment upon exit. If using an interactive shell, you remain inside the child shell until exiting.

### Exercise 20. CI Needs One Variable, Yet `sudo -E` Is Denied: What Next?

**Answer:** identify the exact variable needed, whether its data is sensitive or affects runtime, which target command needs it, and request a minimal permitted policy from an administrator. You may also configure the job/launcher or application API to avoid passing variables across the sudo boundary. **Do not** edit sudoers haphazardly, use wrappers to bypass filters, or open broad privileges.

## 23. Integrated Scenario: CI Running a Tool Under Another Service Account

A development team has a CI job running under account <code>ci-runner</code> that needs to run an analysis step under a dedicated service account <code>analysis-user</code>. In a personal terminal, <code>analyze-cli</code> works. In CI, however, the command under `sudo` reports not found or writes cache files into the wrong directory.

The team wants to fix the error **without granting unlimited root privileges and without leaking secrets**.

### 23.1. Boundary Diagram

~~~mermaid
flowchart TD
    A["Developer interactive shell"] --> B["PATH contains private tool"]
    C["CI runner service"] --> D["Job environment E1"]
    D --> E{"sudo policy for specific command"}
    E --> F["Identity analysis-user"]
    E --> G["Environment E2: selective PATH/HOME/locale"]
    F --> H["analyze-cli"]
    G --> H
    H --> I["Output, status, cache files per target permissions"]
~~~

A CI job running in a developer's terminal **does not prove** the runner shares the same account, `PATH`, profile, or `sudo` policy. Investigate directly in the runner context.

### 23.2. Diagnostics Before Changing Policy

From a Bash step in CI (read-only):

~~~bash
printf 'Runner effective UID: %s\n' "$(id -u)"
printf 'Runner cwd: %s\n' "$(pwd -P)"

if command -v analyze-cli >/dev/null 2>&1; then
    printf 'Tool is discoverable in runner PATH\n'
else
    printf 'Tool is not discoverable in runner PATH\n'
fi

# Do not print the whole env and do not try sudo with unauthorized commands.
~~~

Follow-up questions:

1. Is the tool actually installed in the **runner machine/image**?
2. Which directory holds the binary, and who can write there?
3. Does `sudo` policy allow the **exact command path** and exact Runas user?
4. Does the target have a suitable `HOME`/cwd and permission to write output/cache?
5. Does the tool use Python module paths, XDG configs, or proxies that need control?
6. Does the job have secrets to pass, or can passing them be avoided altogether?
7. Is the runner relying on a login profile?
8. When the command fails, is it a `sudo` authorization error or an application exit status?

### 23.3. A Privilege-Scoped Design Approach

Instead of asking for "`sudo` runs everything with caller's environment", administrators can design the system so that:

- The tool sits at an **admin-managed absolute path**, pinned in version.
- The executable and its dependencies reside where untrusted users cannot write.
- Rules permit **one specific command/target user** per business need, without broad wildcards.
- Non-sensitive configuration variables are passed via API or formal allowlist.
- Secrets come from a job/service-supported secret store with clear permissions and logging policy.
- Target `HOME`/cache/output have proper ownership and cleanup designed in.
- The job collects stdout, stderr, and exit status without exposing environment variables.
- Invocation is noninteractive per granted rule; if denied it must fail, not switch routes to bypass.
- Policy or deployment changes include review, testing, and rollback.

This is a **reference design**, not a request for learners to create sudoers rules or alter real machine configurations.

### 23.4. Distinguishing Two Outcomes

**Outcome A:** <code>sudo</code> refuses to run because it is not permitted. This is an **authorization failure**; adjust requirements/permissions via administrative procedures, rather than tweaking `PATH` or using <code>-E</code> as a bypass tool.

**Outcome B:** <code>sudo</code> allows it and the tool starts, yet reports missing config/tool. This may involve **environment, `PATH`, `HOME`, dependencies, cwd, or application configuration**. Address it by observing the target accurately, managing dependencies, and keeping only approved necessary variables.

### 23.5. CI Completion Criteria

1. The job runs under the **right service account**, without privileges beyond need.
2. The actual selected executable has the right path and trusted version.
3. The target environment is restricted and verified to contain only genuinely needed variables.
4. No caller-writable `PATH` enters privileged command lookup.
5. No files are created with wrong owners or caches/configs placed in inappropriate homes.
6. No tokens/secrets leak via environment dumps, stdout, or error reports.
7. Exit codes propagate accurately to CI on policy denial or app error.
8. The workflow runs on a fresh runner without relying on developer interactive profiles.
9. Policy/deployment changes include testing, review, and rollback.
10. No workarounds bypass an ungranted permission.

**Scenario conclusion:** a command under `sudo` does not just switch UID. It requires a **clear contract for command path, target account, environment, data, permissions, and error handling**.
## 24. Practical Checklist: Switching Identity Without Losing Control of the Environment

Before deciding to use <code>sudo</code>, <code>su</code>, or pass variables across a privilege boundary, check each category.

### 24.1. Identity and Privilege Scope

- **Know which identity the process is running under.** Use OS credentials and <code>id</code>, not just <code>$USER</code>.
- **Identify the required target identity.** Do not pick root if a lower-privilege service account satisfies the business need.
- **Use `sudo`/`su` for their intended purpose.** <code>sudo command</code> for specific tasks, <code>su</code> for another account's shell/command when allowed.
- **Do not equate authentication with authorization.** Having entered a password does not mean being permitted to run every command.
- **Do not open sudoers rules yourself.** Only authorized administrators modify policy with review and rollback.
- **Do not treat `SUDO_USER` as a permission check.** It is environment metadata, not a substitute for kernel credentials.

### 24.2. Invocation Method

- **Know whether you are invoking a command directly or a shell.** A shell adds a parsing layer and startup behavior.
- **Distinguish <code>sudo -s</code> and <code>sudo -i</code>.** Login mode can change cwd, `HOME`, `PATH`, profile, and locale.
- **Distinguish <code>su target</code> and <code>su - target</code>.** Non-login and login environments can differ significantly.
- **Do not rely on <code>su -p</code> across all OSes** without verifying the implementation/PAM.
- **Avoid interactive profile dependencies in automation.** Use explicit commands, parameters, and configurations.
- **Know which shell expands variables before `sudo` runs.** Single vs. double quotes can change the source of `HOME`/`PATH`.
- **Remember redirection <code>></code> is usually done by the caller shell.** Do not misdiagnose output-write failures as env filtering.

### 24.3. Environment Policy

- **Determine <code>env_reset</code> and actual rules.** The environment may be rebuilt.
- **Evaluate <code>env_keep</code> selectively.** Never keep all variables just because one is missing.
- **Understand <code>env_delete</code>/<code>env_check</code>** as a filtering layer, not complete validation.
- **Check <code>secure_path</code>** before assuming `sudo` must find every caller executable.
- **Do not assume <code>-E</code> is always permitted.** Policy may deny it or continue altering variables.
- **Do not treat <code>--preserve-env</code> as a way to bypass policy.** Keep only needed, approved variables.
- **Remember PAM and shell startup can adjust the environment after initial filtering.**
- **Do not keep arbitrary code-loading variables** like <code>LD_PRELOAD</code>, module search paths, or shell startup variables without an administrative need.

### 24.4. `PATH`, `HOME`, Filesystem, and Runtime

- **Verify the actual executable path.** Finding a command name does not guarantee the right binary/version.
- **Avoid `PATH` entries writable by untrusted parties** when a process holds high privileges.
- **Do not change `HOME` alone to fix permission denied.** Check application config, cwd, owner, ACLs, and `umask`.
- **Be careful with `XDG_CONFIG_HOME`, `XDG_CACHE_HOME`, `TMPDIR`.** These decide where a privileged process reads/writes data.
- **Know locale/proxy alters app behavior.** Never parse human-readable messages when structured APIs exist.
- **Use trusted dependencies/versions.** An absolute path to the main executable is not enough if it loads modules or calls other tools from `PATH`.
- **Do not inject user secrets into privileged commands.** Use official secret stores/IPC when needed and control logs.

### 24.5. Automation and Operations

- **Prefer explicit job/launcher environments** rather than expecting a personal terminal to match a CI runner.
- **Remember cron, systemd, containers, and WSL have distinct contexts.**
- **Use noninteractive behavior when workflows require it**, under granted rules, so jobs fail clearly if lacking permission.
- **Capture stdout, stderr, and exit codes separately**; do not rely on a single output line to guess every error cause.
- **Minimize privileges and environment variables**, avoiding privilege escalation when only installing or locating the right tool is needed.
- **Use read-only checks** to separate environment, identity, and policy before modifying configs.
- **Never dump the entire env into logs/tickets.** Secrets can hide in unexpected variables.
- **Maintain rollback plans when changing policies, launchers, or tool deployments.** Never alter production services just to complete a practice exercise.

### 24.6. Decision Flowchart When a Command Only Fails Under `sudo`/`su`

~~~mermaid
flowchart TD
    A["Command fails via sudo / su"] --> B{"Permitted by policy to run?"}
    B -->|No| C["Request least privilege via official process"]
    B -->|Yes| D{"Did the target command start executing?"}
    D -->|No| E["Check path, loader, executable permissions, target"]
    D -->|Yes| F{"Error due to file, config, or variable?"}
    F -->|Yes| G["Compare HOME, cwd, PATH, locale, XDG, and app config"]
    F -->|Unclear| H["Collect limited exit code + stderr, classify error"]
    G --> I{"Is a variable genuinely needed?"}
    I -->|Yes| J["Pass only policy-approved variables"]
    I -->|No| K["Keep environment minimal; fix command/config"]
    J --> L["Test on exact target + rollback"]
    K --> L
    E --> L
    H --> L
~~~

This diagram guides **diagnostics**, not a procedure to grant permissions. Any step requiring changes to `sudoers`, service configs, or high-privilege filesystems must follow appropriate administrative processes and roles.

### 24.7. Final Five Verification Questions

1. **Who is running?** Determine UID/GID and target from OS credentials.
2. **Which command is running?** Know executable path, arguments, shell/launcher, and actual policy.
3. **Under which environment?** Know which names are kept, stripped, overridden, and why.
4. **Who owns the data?** Know cwd, `HOME`, temp/cache/output paths, file permissions, and secrets.
5. **When it fails, who knows?** Ensure stderr, exit status, audit, and rollback work at the right layer.

---

**Takeaway:** <code>sudo</code> and <code>su</code> do not merely switch execution identity; they can also **rebuild the environment of the target command/shell**. In `sudoers`, <code>env_reset</code>, <code>env_keep</code>, <code>env_delete</code>, <code>env_check</code>, and <code>secure_path</code> are tools for controlling variables, yet **no single keep/strip list applies to every machine**. <code>sudo -E</code> and preserve modes are only requests subject to policy; <code>sudo -i</code>, <code>sudo -s</code>, <code>su -</code>, and <code>su</code> can produce differing `PATH`, `HOME`, cwd, and startup behaviors. Environment variables like <code>USER</code> or <code>SUDO_USER</code> **are not OS credentials**. In automation, identify the right target identity and command path, keep **only the fewest needed variables**, exclude untrusted directories or code from privileged environments, inspect statuses/streams in the right place, and prioritize **least privilege, explicit configuration, testability, and rollback**.
