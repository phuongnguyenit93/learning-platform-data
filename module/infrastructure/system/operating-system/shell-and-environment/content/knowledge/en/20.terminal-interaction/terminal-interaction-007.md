# Prompt and Session Status Information

In a terminal, a string like `alice@devbox:~/project$` may look like a simple invitation to type a command. In reality, the **prompt** is where the shell can display key details about the **active session**: user, host, current directory, Git branch, Python environment, previous command exit code, or an indicator that you are on a remote host. A well-designed prompt tells the operator **where they are and in what context the next command will execute**; a poorly designed prompt can display stale information, expose secrets, waste time, or mislead you into running commands in the wrong place.

This lesson belongs to the **Terminal Interaction** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The goal is to read and configure prompts in Bash and PowerShell, distinguish the prompt from the shell, terminal, and session state, recognize the limits of displayed labels, and build easily verifiable configurations for paths, `PATH`, environments, and safe automation. It also highlights key non-equivalencies in POSIX `sh`, Zsh, Fish, and CMD.

> **Principle:** The prompt is a **UI reflection of state**, not a source of security truth. Seeing `prod`, `root`, or `git:main` on screen does not prove your permissions, environment, account, or version are right; before critical actions, verify directly with an authoritative command.

## 1. What is a prompt? Who creates it?

Separate the components of a command-line session:

| Component | Role | Examples |
| --- | --- | --- |
| **Terminal / terminal emulator** | Renders characters and colors; captures keystrokes; may manage tabs and PTYs | GNOME Terminal, Windows Terminal, iTerm2 |
| **Shell** | Parses commands, expands variables, executes programs, and usually generates the prompt | Bash, Zsh, Fish, PowerShell |
| **Prompt** | Text printed by the shell inviting the user to enter a command | `user@host:~$`, `PS C:\Work>` |
| **Current working directory** | Base directory for resolving relative paths | `/home/user/project`, `C:\Work` |
| **Environment/session state** | Variables, shell options, last status, tool contexts | `PATH`, `VIRTUAL_ENV`, exit status |
| **Invoked application** | Performs work and writes stdout/stderr; may have its own prompt | `ssh`, `python`, `psql` |

The prompt is typically determined by the **interactive shell**. The terminal emulator displays the characters sent by the shell and may interpret **escape sequences** to change colors, update tab titles, or move the cursor. Seeing a colored prompt in a terminal does not mean the terminal understands Bash; it is merely rendering terminal control sequences emitted by the shell/plugin.

### 1.1. Breaking down an example

```text
alice@build-01:~/repo (main) [exit:0] $
│     │          │     │      │      └── prompt symbol
│     │          │     │      └───────── previous command status
│     │          │     └──────────────── Git branch (if configured)
│     │          └────────────────────── current working directory
│     └───────────────────────────────── displayed hostname
└─────────────────────────────────────── displayed username
```

This is an **illustrative example**, not universal syntax across all shells. Each part can be assembled by the shell, a profile script, or a prompt generator program. A `$` sign commonly indicates a non-privileged user session in many Unix prompts, yet **is never a permission verification check**.

### 1.2. Prompts do not belong in every shell invocation

Shells normally display prompts when running **interactively**. A script launched from cron, CI, containers, or without stdout attached to a terminal usually does not need a prompt. Invocations like:

```bash
bash ./build.sh
bash -c 'printf "hello\n"'
cat ./commands.txt | bash
```

are not normal interactive command-typing sessions. Forcing a prompt into pipelines or logs can corrupt data intended for another program to parse.

## 2. What session details can a prompt reflect?

Commonly useful components:

| Information | Practical value | Limitations |
| --- | --- | --- |
| User | Reminds you which account you are operating under | Prompt username can be hardcoded or spoofed |
| Hostname | Reduces confusion between local and remote hosts | Hostname does not authenticate the server |
| Current directory | Shows where relative paths will resolve | Can be truncated or masked |
| Git branch | Shows active checkout/repository | Can be detached, stale, or an untrusted repo |
| Virtual environment | Reminds you which Python/Conda env is active | Label does not guarantee which executable is chosen |
| Cloud/Kubernetes context | Lowers risk of acting in the wrong environment | Context text does not confirm actual account/permissions |
| Exit status | Surfaces nonzero returns from the previous command | Prompt helper commands can clobber it if written carelessly |
| Time/duration | Tracks timestamps or long commands | Running extra computation on every prompt adds overhead |
| Shell mode | Signals SSH, container, root, vi-mode | Heuristics and environment variables can be inaccurate |

**Include only the minimum info needed for your next decision.** Overly long prompts distract the eye, consume columns, and hurt command readability. In production environments, clear warning labels help, yet you still must **verify context with real commands** before dangerous actions.

## 3. "Session state" is not a single variable

A shell session spans multiple layers:

- **Shell state:** unexported variables, functions, aliases, shell options, history, jobs.
- **Process environment:** `PATH`, locale, variables exported to child processes.
- **System info:** effective user, groups, hostname, permissions, mounts.
- **Application state:** Git working tree, active venv, Kubernetes context, AWS profile.
- **Terminal state:** dimensions, color capability, tab/title, input mode.

A prompt can pull data from **several layers**, yet those layers are not always consistent. For instance, a `(venv)` label may remain in the prompt after `PATH` was altered, or a Git branch may change while another terminal runs checkout.

### 3.1. Facts to verify with real commands

In Bash on Linux/macOS, depending on the system:

```bash
id
pwd
printf 'PWD=%s\n' "$PWD"
printf 'PATH=%s\n' "$PATH"
command -v python
git status --short --branch
```

`git status` only applies inside a Git repository; other commands can also fail depending on the environment. In PowerShell:

```powershell
whoami
Get-Location
$env:PATH
Get-Command python -ErrorAction SilentlyContinue
```

Whenever the prompt and command checks disagree, **investigate the active context** instead of just patching the prompt label to make them look alike.

## 4. Bash: basic prompt variables

Bash provides several variables and mechanisms for prompts:

| Variable / mechanism | When used? | Description |
| --- | --- | --- |
| `PS1` | Primary prompt in interactive shells | Displayed before each command when the shell is ready for input |
| `PS2` | Secondary continuation prompt | Shown after an unclosed quote or incomplete construct |
| `PS3` | Prompt for Bash's `select` builtin | Used when prompting for menu selection |
| `PS4` | Prefix for `set -x` execution traces | Not a normal command-input prompt |
| `PROMPT_COMMAND` | Command(s) run before Bash displays the primary prompt | Can capture status, update labels, or trigger side effects |
| `promptvars` (`shopt`) | Controls parameter/command expansion inside prompts | Affects how dynamic `PS1` values are evaluated |

These variable names **do not behave identically across all shells**. For instance, `\u` and `\w` below are Bash prompt escapes, not mandatory POSIX `sh` conventions.

### 4.1. Quick inspection in interactive Bash

```bash
printf 'PS1=%q\n' "$PS1"
printf 'PS2=%q\n' "$PS2"
printf 'PS3=%q\n' "$PS3"
printf 'PS4=%q\n' "$PS4"
shopt promptvars
```

`%q` is a Bash format specifier printing a shell-escaped representation handy for debugging; it is not a universal data encoder across all shells. Under `set -u`, expanding an unset variable may require a default form such as `"${PS1-}"`.

### 4.2. Temporarily changing the prompt in the current session

```bash
PS1='demo:\w\$ '
```

When run in **interactive Bash**, the next prompt reflects the directory per `\w` and the `\$` prompt symbol. If run inside `bash script.sh`, the change happens inside the child Bash process and disappears when the script exits; it does not update the waiting parent shell's prompt.

**Practice tip:** Do not overwrite `PS1` in `~/.bashrc` of an important working shell right away. Test patterns in a practice interactive shell, record your old `PS1` first, and check whether a prompt framework is already managing it.

## 5. Bash: common escape sequences in `PS1`

Bash interprets backslash-prefixed **prompt escapes** when rendering `PS1`. Useful escapes:

| Bash escape | Typically displayed content |
| --- | --- |
| `\u` | Current username |
| `\h` | Hostname up to the first dot |
| `\H` | Full hostname per Bash |
| `\w` | Current working directory; HOME prefix may be abbreviated as `~` |
| `\W` | Basename of the current working directory |
| `\s` | Base name of the shell |
| `\v` | Short Bash version |
| `\V` | Bash version including patch/release level |
| `\t` | 24-hour time `HH:MM:SS` |
| `\T` | 12-hour time `HH:MM:SS` |
| `\A` | 24-hour time `HH:MM` |
| `\@` | 12-hour time with AM/PM |
| `\d` | Date in Bash's default format |
| `\D{format}` | Time formatted via `strftime`, on supported systems/Bash builds |
| `\n` | Newline inside the prompt |
| `\r` | Carriage return |
| `\j` | Number of jobs currently managed by the shell |
| `\!` | History number of the command |
| `\#` | Command number of the shell session |
| `\$` | Typically `#` if effective UID is 0; otherwise `$` |
| `\\` | A literal backslash |
| `\e` | ESC character, used for ANSI escapes on supporting terminals |
| `\[` and `\]` | Marks start/end of a **non-printing** sequence for Bash Readline width calculation |

Some escapes vary with shell version, OS, and interactive mode; never treat this table as a cross-shell standard for Zsh, Fish, or PowerShell.

### 5.1. Minimal single-line prompt template

```bash
PS1='[\u@\h \w]\$ '
```

For example, if user is `alice`, host is `build01`, and PWD is `/home/alice/project`:

```text
[alice@build01 ~/project]$␠
```

The `␠` symbol in this illustration represents **a trailing space at the end of the prompt** separating the label from your typed command; the `␠` glyph itself is not part of the actual prompt. The assignment above wraps `PS1` in single quotes so Bash does not expand variables or command substitutions **at assignment time**.

### 5.2. More compact form for narrow screens

```bash
PS1='\u:\W\$ '
```

`\W` displays only the directory basename. This saves horizontal space, yet can make **two prompts in different repos with the same folder name look identical**. Before critical actions, check the full path with `pwd`.

### 5.3. Two-line prompt for command readability

```bash
PS1='\u@\h:\w\n\$ '
```

Illustrative result:

```text
alice@build01:~/project
$ whoami
alice
```

A two-line prompt gives long commands room to breathe, though in logs or screenshots keep in mind that the context label and command **sit on separate lines**.

## 6. Why is quoting critical when setting `PS1`?

The assignment:

```bash
PS1='[\u@\h \w]\$ '
```

differs sharply from:

```bash
PS1="[$USER@$HOSTNAME $PWD]$ "
```

Double quotes cause `$USER`, `$HOSTNAME`, and `$PWD` to expand **at the moment of assignment**, freezing the prompt at those initial values. After running `cd`, the directory label never updates.

By contrast, a single-quoted literal containing `\w` is interpreted by Bash **every time the prompt renders**, so it tracks the current PWD.

### 6.1. Distinguishing three evaluation stages

1. **Assignment time:** Shell parses `PS1=...` and applies quoting.
2. **Prompt render time:** Bash expands prompt escapes like `\w`, `\u`, `\n`.
3. **Secondary expansion time:** When `promptvars` is on, Bash performs parameter expansion, command substitution, and arithmetic expansion on the resulting prompt string per Bash rules.

This third stage makes dynamic `PS1` very flexible, while also introducing **performance and security bugs** if untrusted data ends up inside **evaluated prompt code**.

### 6.2. `$PWD` and `\w` are not completely identical

`$PWD` holds the current shell variable value; `\w` is built by Bash for prompts using its own rules, typically abbreviating HOME to `~`. Assigning `PS1` with double quotes and `$PWD` creates a **snapshot** that stops updating.

Never treat the PWD displayed in a prompt as proof that the filesystem didn't change between seeing the prompt and running a command. Another program, hook, or automation could alter directories or contents after the prompt rendered.

## 7. `PS2`: continuation prompt for incomplete commands

When a user enters a command with an unclosed quote or unfinished construct, Bash normally displays the **secondary prompt**, governed by `PS2`.

Example:

```bash
PS2='continue> '
```

In an interactive session, the learner types:

```text
$ printf '%s\n' "hello
continue> world"
hello
world
```

Here the newline is **part of the string inside the quotes**, not two separate commands; Bash finishes parsing only when the quote closes. A clear `PS2` helps distinguish "shell waiting for more syntax" from "command finished running".

### 7.1. Situations that trigger `PS2`

- Strings with an unclosed `'` or `"`.
- Incomplete `if ... then`, `for ... do`, or block constructs missing `fi`/`done`.
- Trailing line continuations or incomplete pipeline expressions.
- Multiline input awaiting closing syntax.

**If you unexpectedly land at `PS2`**, check what you were typing; in an interactive shell, Ctrl+C usually cancels the current incomplete input line. Never rush to type a new administrative command at a secondary prompt: it could get concatenated as **part of the unfinished previous command**.

## 8. `PS3` for `select` and `PS4` for tracing

`PS3` is not the primary prompt. In Bash, the `select` builtin uses it to prompt the user to pick an item.

```bash
PS3='Select demo environment (number): '

select option in dev stage quit; do
  printf 'Selected: %s\n' "$option"
  break
done
```

Test this interactively with harmless values. `select` reads stdin and waits for input; do not drop it directly into non-interactive pipelines/CI without a clear input strategy.

### 8.1. `PS4` and `set -x`

In Bash:

```bash
PS4='+trace: '
set -x
printf 'example\n'
set +x
```

When `set -x` is enabled, trace lines normally go to stderr prefixed with `PS4`. This is **not** an input prompt, but a diagnostic prefix for executed commands.

**Security:** Traces can print expanded variables, paths, tokens, or arguments. Never leave xtrace enabled permanently in CI with secrets. For shared scripts, note that Bash's `PS4` also undergoes expansion when xtrace prints; never embed untrusted data into `PS4`.

## 9. ANSI escapes and colors in prompts

A terminal emulator can interpret **ANSI SGR sequences** to style text and backgrounds. Bash example:

```bash
PS1='\[\e[32m\]\u@\h\[\e[0m\]:\w\$ '
```

Here:

- `\e[32m`: requests green text under common SGR interpretation.
- `\e[0m`: resets display attributes.
- `\[` and `\]`: mark **zero-width** non-printing sequences for Bash Readline.
- `\u@\h` and `\w`: visible text occupying display columns.

### 9.1. Why omitting `\[ ... \]` breaks line editing

Readline must calculate **prompt display width** accurately to track cursor position. If color escape bytes are miscounted as visible characters, you may see:

- The cursor jumping to the wrong column when using arrow keys.
- Long lines wrapping at the wrong column.
- Garbled redraws when scrolling through history.
- Leftover characters stuck on screen.

Therefore, in Bash prompts, **non-printing** escape sequences must be wrapped properly with `\[` and `\]` (i.e., `\[...\]` around the non-printing content), rather than merely inserting raw ANSI codes and hoping the terminal handles it.

### 9.2. Spaces, Unicode, and character width

Even when color escapes are properly wrapped, characters such as emoji, combining marks, or **double-width** glyphs may render differently depending on terminal, font, and locale. When debugging cursor glitches over old terminals or SSH, test an **uncolored ASCII prompt** first to isolate the cause.

`dumb` terminals, non-TTY logs, and certain consoles do not fully support ANSI. Never emit color codes unconditionally into machine-parsed pipelines; check interactivity and terminal capabilities before enabling complex themes.

### 9.3. Color never replaces text labels

Include explicit text like `PROD` or `STAGE` rather than relying solely on red vs. green. Colors can be disabled, perceived differently by color-blind viewers, or stripped when pasted into logs. Clear text labels reduce dependence on visual styling.

## 10. Status-reporting prompts: why is `$?` so easily overwritten?

In Bash, `$?` holds the **exit status of the most recent command or pipeline** per shell rules. For example:

```bash
false
printf 'Last status: %s\n' "$?"
```

Here `false` returns `1` and `printf` prints `1`. Right after `printf` succeeds, however, `$?` becomes `0`. That is why a prompt showing "previous command failed" must **capture the status immediately**, before running helper commands for the prompt itself.

### 10.1. `PROMPT_COMMAND` runs before Bash prints `PS1`

In interactive Bash, `PROMPT_COMMAND` can hold a command or list of commands executed **before the primary prompt renders**. On Bash versions supporting array `PROMPT_COMMAND`, elements can execute sequentially per version rules.

Minimal test pattern **in an isolated interactive Bash session** (do not run in a session managed by an existing prompt framework):

```bash
PROMPT_COMMAND='__demo_last_status=$?'
PS1='[exit:${__demo_last_status}] \u@\h:\W\$ '
```

For references like `${__demo_last_status}` inside `PS1` to expand at render time, Bash requires `promptvars` enabled; in many interactive Bash setups it is enabled by default. Verify with:

```bash
shopt promptvars
```

Execution order:

1. User runs `false`; shell records status `1`.
2. Bash prepares the prompt and executes `PROMPT_COMMAND`.
3. The very first assignment saves status into `__demo_last_status`.
4. When Bash renders `PS1` and expands variables per settings, the prompt shows `exit:1`.
5. If `PROMPT_COMMAND` runs `git`, `date`, or `printf` **before saving `$?`**, the displayed status reflects that **helper command**, not the user's command.

**Warning:** Assigning `PROMPT_COMMAND` as above **replaces** any existing value. It is strictly a demo-shell exercise. On machines using prompt frameworks, use the framework's supported extension hooks instead of overwriting hooks arbitrarily.

### 10.2. Displaying status without relying on `promptvars`

You can rebuild `PS1` inside the hook, interpolating the **captured numeric code** at update time:

```bash
__demo_before_prompt() {
  __demo_last_status=$?
  PS1="[exit:${__demo_last_status}]"'\u@\h:\W\$ '
}

PROMPT_COMMAND=__demo_before_prompt
```

`PS1` concatenates a double-quoted segment expanded during assignment (the exit code) with a single-quoted segment holding **Bash prompt escapes**. This avoids embedding `__demo_last_status` into `PS1` for secondary expansion, though it can still conflict with other hooks and still uses `\W`.

**Demo only:** if `PROMPT_COMMAND` previously handled history syncing, cwd tracking, frameworks, or telemetry, replacing it drops those behaviors. In production environments, integrate hooks cleanly per the target framework/Bash version and ensure exit status is captured first.

### 10.3. Pipeline exit code is not the status of every stage

```bash
false | true
printf 'pipeline_status=%s\n' "$?"
```

By Bash default, a pipeline's status is the last stage's status, so this prints `0` even though `false` failed. With `set -o pipefail`, rules differ. A prompt showing `exit:0` reflects only **the status stored by the shell for the last command/pipeline**, not each internal stage.

For pipeline diagnostics in scripts, use Bash's `PIPESTATUS` or explicit per-command status checks. A shell prompt is not meant to diagnose every internal step.

## 11. `PROMPT_COMMAND` is not the place for heavy work

Prompt hooks run **frequently**, even when the user merely runs `pwd` or presses Enter on an empty line. If a hook spawns many subprocesses or scans huge repositories, every prompt becomes sluggish.

Potentially expensive operations:

- `git status` on massive repositories, huge file counts, or network filesystems.
- Querying cloud credentials, Kubernetes APIs, or network endpoints.
- Parsing large config files on every command line.
- Launching Python/Node runtimes just to format one label.
- Running helper hooks that block on locks or long timeouts.

### 11.1. A simple measurement

In Bash:

```bash
time git status --short
```

A single run's timing is only a **sample**: filesystem caches, file counts, repo state, and network conditions vary. If a prompt engine invokes that check on every prompt, small delays quickly add up to noticeable lag.

### 11.2. Design patterns for responsive prompts

1. Start from `\u`, `\h`, `\W`, or data already in shell memory.
2. Compute Git status **only inside actual repositories**, never scanning the whole filesystem.
3. Cache expensive data with sensible invalidation.
4. Disable network queries or enforce strict timeouts.
5. Never let hook logs/progress bleed into prompt stdout.
6. When a hook fails, render a short fallback like `?` or omit the segment—**never hang the terminal**.
7. Popular prompt tools are fine to use, provided you understand what commands they run and under what privileges.

**Rule of thumb:** Prompts should render fast enough that users never wait after commands. If metadata cannot be computed safely and quickly, it is better **omitted** than slow or misleading.

## 12. Git branch in the prompt: helpful hint, not trusted identity

Displaying a Git branch reduces mistakes across branches, yet repositories can:

- Not exist at the current directory.
- Be in **detached HEAD** state.
- Have very long branch names or hard-to-display characters.
- Change branches from another terminal or process.
- Use worktrees or sit on slow filesystems.
- Contain untrusted metadata relative to auto-executing prompt commands.

### 12.1. Checking the branch name read-only

Inside a Git repository:

```bash
git symbolic-ref --quiet --short HEAD
```

When HEAD points to a branch, this normally prints the short branch name. When HEAD is detached, it returns nonzero. A branch label does not indicate whether the working tree is clean or whether commits are pushed.

### 12.2. Illustrative function displaying the branch when present

```bash
__demo_git_segment() {
  local branch
  branch=$(git symbolic-ref --quiet --short HEAD 2>/dev/null) || return 0
  printf ' git:%s' "$branch"
}

PS1='[\u@\h \W]$(__demo_git_segment)\$ '
```

This requires **interactive Bash with `promptvars` enabled** so the command substitution in `PS1` runs on render. Outside a branch, the function omits the label. `git` still executes on every prompt render, incurring **overhead**. This minimal function does not sanitize branch names for control characters or unusual strings; **do not treat it as hardened for untrusted repositories**.

### 12.3. Why never interpolate Git data directly into `PS1` code strings?

Avoid patterns like:

```bash
# DISCOURAGED with untrusted branch names:
# branch=$(git symbolic-ref --short HEAD)
# PS1="($branch) \w\$ "
```

When Bash performs secondary expansion on prompts, external strings like branch or directory names **can interact with prompt expansion syntax** if spliced unsafely into the prompt string. Such strings can also contain terminal control characters that alter terminal display.

Never use `eval` or string-concatenate Git data into executed shell snippets. Prefer prompt interfaces with clean **data vs. code** separation, control-character escaping, and guards against untrusted text being evaluated as shell expressions.

## 13. Directory names, branch names, and external text are untrusted input

Even without Git, a directory may be named by someone else—for instance, a downloaded repository containing `$`, parentheses, or control characters in folder names.

A prompt like:

```bash
PS1='\w\$ '
```

is convenient, yet because Bash performs **prompt escape decoding followed by parameter/command expansion** when `promptvars` is active, feeding path data through multiple parsing passes can introduce injection risks in certain configs or versions.

### 13.1. Separating display from execution

- Never construct shell code by interpolating directory or branch names into `PROMPT_COMMAND`.
- Never `eval` strings built from repos, hostnames, SSH metadata, or external command output.
- Never assume quoting a string when printing to a terminal strips control characters.
- For sensitive prompts, consider **disabling `promptvars` in Bash** if your design needs no secondary expansion, keeping dynamic data in proper data-handling APIs.
- Avoid running scripts or hooks from untrusted repositories just to compute prompt labels.
- For third-party prompt plugins, audit their execution model, version, and configuration before enabling.

`shopt -u promptvars` changes `PS1` expansion and therefore **can break `$()`/`${var}` segments relied upon by themes**. Never toggle it blindly in your daily shell; test in a demo session and check both correctness and performance.

### 13.2. Control characters in prompts can mislead

Beyond ANSI colors, terminals support escape sequences affecting window titles, clipboards, and display behavior depending on the emulator. Printing an untrusted label unfiltered can **spoof displayed text** or corrupt copied logs. A secure prompt should **sanitize/encode displayed text**, not merely quote shell arguments.

**Key takeaway:** Prompt configuration is code executed repeatedly under **your shell user's privileges**. Treat prompt config like real application code, especially around networks, Git, and multi-account environments.

## 14. PowerShell: the prompt is a function, not Bash `PS1`

In PowerShell, prompt output is usually generated by the **`prompt` function** in the session. This is an essential difference: you cannot copy `PS1='\u@\h...'` from Bash into PowerShell expecting the same behavior.

Inspect the current prompt definition:

```powershell
Get-Command prompt -CommandType Function
(Get-Command prompt -CommandType Function).Definition
```

If no user-customized function exists, PowerShell/the host may supply a default prompt; host models and profiles also influence what renders.

### 14.1. A minimal prompt function

In a **test PowerShell session**:

```powershell
function prompt {
    $locationText = (Get-Location).Path
    return "PS $locationText> "
}
```

PowerShell calls `prompt` whenever it prepares to render the prompt. The returned string is displayed. When you run `Set-Location` to another directory, the next prompt reflects the new location.

### 14.2. `Get-Location` is not always a filesystem path

PowerShell has **providers**. A location may be a filesystem path (`C:\Work`) or another provider path like the Windows registry (`HKCU:\...`). Thus:

```powershell
$location = Get-Location
$location.Path
$location.Provider.Name
```

shows the active PowerShell context. Never assume every `$PWD.Path` is a valid filesystem path usable by native executables. Whenever a real filesystem path is required, check the provider and resolve properly.

### 14.3. Capturing previous command status in PowerShell

PowerShell provides:

- `$?`: Boolean indicating success/failure of the most recent operation under PowerShell semantics.
- `$LASTEXITCODE`: exit code of the most recent **native executable** recorded by PowerShell; it does not necessarily reset when a cmdlet succeeds.

When writing a prompt, capture `$?` **at the very start of the function**:

```powershell
function prompt {
    $previousSucceeded = $?

    $state = if ($previousSucceeded) { 'OK' } else { 'ERR' }
    $locationText = (Get-Location).Path

    return "[$state] PS $locationText> "
}
```

If you call `Get-Location` before reading `$?`, `$?` will reflect `Get-Location` rather than the user's command.

**Never treat `$LASTEXITCODE` as a drop-in replacement for `$?` in all cases**: PowerShell cmdlets and functions do not necessarily update it, leaving stale values. For example, if `Get-Item` fails after an earlier native command succeeded with `0`, a prompt reading only `$LASTEXITCODE` will mislead you.

### 14.4. Comparison with Bash

| Goal | Bash | PowerShell |
| --- | --- | --- |
| Primary prompt text | `PS1` variable and Bash escapes | `prompt` function |
| Pre-prompt updates | `PROMPT_COMMAND`, framework hooks | Logic inside `prompt`, framework integration |
| Directory | `\w`/`\W` or `$PWD` | `Get-Location`, `$PWD` |
| Last operation outcome | `$?` numeric status per shell | `$?` Boolean success |
| Native executable code | Typically in `$?` right after native command | `$LASTEXITCODE` |
| Styling/colors | ANSI SGR with Readline `\[...\]` markers | Host/VT sequences, `$PSStyle` on supported versions |
| Input line editing | Readline / Bash config | PSReadLine, host config |

## 15. PowerShell's prompt is not the place for arbitrary code from data

A `prompt` function can execute any PowerShell command allowed under the session's privileges:

```powershell
function prompt {
    # Good example: gather only necessary local metadata.
    $name = (Get-Location).Path
    "PS $name> "
}
```

Replacing the body with network `Invoke-RestMethod` calls on every prompt or `Invoke-Expression` on a Git branch name turns **every prompt render** into arbitrary code execution and external side effects.

### 15.1. Never use `Invoke-Expression` to render labels

```powershell
# INTENTIONALLY DO NOT RUN:
# Invoke-Expression $repositoryName
```

`Invoke-Expression` parses and runs strings as PowerShell code; a repository or context name is **display data**, not a script. Use string formatting or concatenation safely and strip/escape control characters before printing.

### 15.2. Simple status prefix template

```powershell
function prompt {
    $worked = $?
    $symbol = if ($worked) { 'OK' } else { 'ERR' }
    $path = (Get-Location).Path

    '[{0}] PS {1}> ' -f $symbol, $path
}
```

If a framework or profile already defines `prompt`, redefining it **overwrites** prior behavior. Just like `PROMPT_COMMAND` in Bash, configure prompts through the framework's supported API when using an integrated prompt engine.

## 16. `PSReadLine`, PowerShell profiles, and themes are distinct layers

In many interactive PowerShell sessions, **PSReadLine** manages command input: key bindings, syntax highlighting, history, and predictions. That is separate from **the prompt string returned by the `prompt` function**.

Inspect the module and options when available:

```powershell
Get-Module PSReadLine
Get-PSReadLineOption
```

Some hosts do not load PSReadLine, and different versions expose different options. A missing-cmdlet error does not mean PowerShell is broken; the console/host simply may not use that module.

### 16.1. PowerShell profiles and configuration order

`$PROFILE` relates to profile script paths; different hosts and platforms have multiple profile scopes. Inspect them:

```powershell
$PROFILE
$PROFILE.CurrentUserCurrentHost
Test-Path -LiteralPath $PROFILE
```

Profiles can define `prompt`, import theme modules, or alter environment variables. **Never edit someone else's profile or dot-source untrusted files** just to test prompt colors. Scripts running in CI commonly pass `-NoProfile` to avoid depending on personal user configs.

### 16.2. PowerShell theme engines

Tools such as **Oh My Posh** display branches, contexts, timings, or icons via themes. They require executables, configs, shell integration, and compatible fonts. These are **additional dependencies**:

- Verify the tool and version exist in the right host.
- Monitor commands/repo reads executed on every prompt.
- Never download and auto-execute configs from untrusted sources.
- Keep a plain-text fallback when remote terminals lack Nerd Fonts or color support.
- Themes never replace verifying cloud, Kubernetes, or production accounts.

This lesson focuses on **prompt mechanics**, without requiring any theme engine installation.

## 17. POSIX `sh`, Zsh, Fish, and CMD: shared goal, different syntax

| Environment | Common prompt mechanism | What not to do |
| --- | --- | --- |
| POSIX `sh` | `PS1`, `PS2` variables per shell | Do not assume support for all Bash `\u`/`\w` escapes |
| Bash | `PS1`, `PROMPT_COMMAND`, `shopt promptvars` | Do not treat Bash prompt config as POSIX-portable |
| Zsh | `PROMPT`/`PS1`, `RPROMPT`, prompt escapes and hooks | Do not copy Bash escapes verbatim into Zsh |
| Fish | `fish_prompt` function, optional `fish_right_prompt` | Do not use Bash `PS1='...'` assignments |
| PowerShell | `prompt` function, host/PSReadLine | Do not use Bash prompt escapes as format tokens |
| CMD | `PROMPT` command and prompt variables | Do not treat CMD prompt strings as PowerShell/Bash |

### 17.1. POSIX `sh`

`PS1` and `PS2` appear in POSIX shell environments, yet **Bash's rich escape tokens** are not a universal portable contract. A simple POSIX prompt:

```sh
PS1='$ '
PS2='> '
```

This applies mainly to interactive shells; in non-interactive scripts, avoid relying on prompts for coordination.

### 17.2. Zsh

Zsh uses escapes such as:

```zsh
PROMPT='%n@%m:%~%# '
```

In standard Zsh configs, `%n` is username, `%m` short hostname, `%~` abbreviated directory, and `%#` privilege-aware symbol. This is **not** Bash's `\u@\h:\w\$`. Zsh also supports right-hand prompts (`RPROMPT`), hooks like `precmd`, and theme frameworks.

If Zsh enables extra interpolation in prompts (such as `PROMPT_SUBST`), evaluate the **performance and security** of command substitutions just as in Bash.

### 17.3. Fish

Fish typically uses a function:

```fish
function fish_prompt
    printf '%s> ' (prompt_pwd)
end
```

`prompt_pwd` is a Fish helper formatting the working directory for prompts; Fish's parenthesized command substitution is **not** equivalent to Bash `$(...)`. Fish also has `fish_right_prompt` and its own event/config system, so never copy Bash scripts directly to Fish.

### 17.4. CMD

In Command Prompt:

```bat
prompt $P$G
```

`$P` displays the current drive and path, and `$G` prints `>`. These are **CMD prompt format codes**, not `$P` variable expansions from Bash or PowerShell.

To view CMD's prompt string:

```bat
echo %PROMPT%
```

In batch files, `%` obeys its own expansion rules. CMD's `PROMPT` does not share the contract of PowerShell's `prompt` function.

## 18. SSH, containers, and cloud context: labels to reduce mistakes

Prompts help most when operators switch between environments:

```text
LOCAL devbox ~/repo $
REMOTE staging-api ~/app $
REMOTE prod-db /srv/db #
```

These lines are illustrative labels only—not proof of user account, host, or privileges. On sensitive systems, **never decide solely by color or a prefix string**.

### 18.1. SSH state is more than environment variables

In Bash over SSH, variables such as `SSH_CONNECTION` or `SSH_TTY` may be present:

```bash
printf 'SSH_CONNECTION=%s\n' "${SSH_CONNECTION-}"
printf 'SSH_TTY=%s\n' "${SSH_TTY-}"
```

However, they **do not authenticate a remote session**, may be absent in some workflows, or can be set by other software. To verify a server, validate connection channels, host keys, accounts, system commands, and permissions via trusted mechanisms.

### 18.2. Kubernetes/cloud context is only a prompt label

Prompts can show a Kubernetes context, AWS profile, or subscription, yet:

- A context is merely a client config selecting an endpoint/credential.
- Credentials may be expired, swapped, or carry different permissions than the profile name implies.
- A repo or theme may show a cached stale label.
- A prompt could be spoofed by an untrusted configuration file.
- Across multiple terminals, which terminal talks to which cluster must be verified individually.

Before production-impacting commands, verify via **the platform's CLI** and current authorization checks rather than trusting `prod` text in the prompt.

### 18.3. Never display secrets in prompts

Never render raw tokens, passwords, access keys, cookies, or URLs containing credentials. Prompts routinely appear in:

- Screenshots and screen sharing.
- Terminal/session recordings.
- Debug logs and crash reports.
- Copy-pasted histories, guides, and demos.
- Remote pair-programming sessions.

If displaying context reminders, print only **non-sensitive labels**, never secret values.

## 19. Interactive sessions, login shells, and where prompt config lives

Not every Bash invocation reads the same startup files.

### 19.1. Common invocation categories

| Bash type | Example | Prompt relevance |
| --- | --- | --- |
| Interactive login shell | Logging in via terminal/SSH per system config | Has prompt; reads profile/login configs per Bash rules |
| Interactive non-login shell | Opening a terminal tab running non-login Bash | Has prompt; typically reads `~/.bashrc` |
| Non-interactive script | `bash ./script.sh` | Usually displays no primary prompt |
| Non-interactive command | `bash -c '...'` | Not a normal interactive prompt cycle |
| Forced interactive shell (`-i`) | `bash -i` | Has prompt, though stdin may not be a TTY |
| PowerShell running a file | `pwsh -NoProfile -File build.ps1` | Must not rely on prompts or interactive profiles |

In Bash, login shells read profile files in documented order, whereas interactive non-login shells normally read `~/.bashrc`. Distros and terminals vary, and profiles often source `~/.bashrc` explicitly.

Thus, a prompt edit in `~/.bashrc` may take effect in local terminal tabs yet fail to appear in an SSH login shell if the profile doesn't source it—or vice versa. **Do not assume a single OS's dotfile layout applies identically across all Linux and macOS systems.**

### 19.2. Checking Bash's interactive mode

```bash
case $- in
  *i*) printf 'Interactive Bash\n' ;;
  *)   printf 'Non-interactive Bash\n' ;;
esac
```

The `i` flag in `$-` indicates Bash is running interactively. This does not guarantee stdout is attached to a terminal or that a human can type input.

### 19.3. Checking whether a file descriptor is a TTY

```bash
if [ -t 1 ]; then
  printf 'stdout is a terminal\n'
else
  printf 'stdout is not a terminal\n'
fi
```

`[ -t 1 ]` tests whether stdout is attached to a terminal per shell/test rules. A script can run interactively with stdout redirected to a file, or have a TTY while driven by automation. **Checking TTY does not replace checking interactive shell mode**, nor does it guarantee color or specific font support.

### 19.4. Using `TERM` as a hint, not an absolute test

```bash
printf 'TERM=%s\n' "${TERM-}"
printf 'COLORTERM=%s\n' "${COLORTERM-}"
```

`TERM` and `COLORTERM` suggest terminal capabilities, yet they are environment variables that can be wrong, unset, or stale. For apps needing colors or cursor movement, check capabilities properly; for basic prompts, an ASCII text fallback usually suffices.

## 20. Prompts across SSH, tmux, screen, and multiplexers

A terminal can span multiple **session layers**:

```text
Terminal emulator on local machine
    |
    +-- local shell
          |
          +-- ssh remote-host
                 |
                 +-- tmux session
                       |
                       +-- window/pane: remote shell
```

The prompt inside `tmux` is rendered by the **pane's shell**, not the local shell. Emulator tab titles and tmux status bars are **separate UI layers** that can show different info from the prompt.

### 20.1. Status mismatches across layers

For example, the window title bar says `local-terminal` while the prompt is on `remote-prod`; or the tmux status bar says session `staging` while the pane SSH'd elsewhere. Never rely on any single label instead of **verifying where commands will execute**.

Simple diagnostic commands on Linux/Unix:

```bash
hostname
id -un
pwd
tty
```

`tty` may report "not a tty" in pipelines or CI even while a terminal emulator is open elsewhere. For host authentication, printed hostnames **do not prove server identity**; rely on trusted protocols and channels.

### 20.2. Updating window/tab titles is a separate side effect

Some prompts emit **OSC escape sequences** to update tab titles. That is distinct from printing `user@host` text inside the prompt line. On some terminals, other control sequences can even interact with the clipboard or UI.

When building prompt frameworks, never allow untrusted repo/branch names to become unescaped **terminal control sequences**.

## 21. Testing Bash prompts without breaking your main session

Editing `PS1`, `PROMPT_COMMAND`, `shopt`, aliases, themes, or profiles directly in your working terminal risks losing your working setup. The safe way to learn is opening **a separate interactive Bash** as a **shell-state sandbox**.

If Bash is installed:

```bash
bash --noprofile --norc -i
```

In the new Bash process, try:

```bash
PS1='[demo \u@\h \W]\$ '
false
printf 'Last status was: %s\n' "$?"
pwd
cd /tmp
pwd
```

Watch `\W` update with the directory. When finished:

```bash
exit
```

You return to the parent shell. Changes to `PS1`, `PROMPT_COMMAND`, or shell options inside the child Bash do not propagate back to the parent.

**Safety boundary:** A child Bash **is not a filesystem sandbox**. Running `rm`, downloading and running code, or writing files inside the child Bash still persists on disk. To test untrusted themes, use a least-privilege container or VM with no production credentials.

### 21.1. When the demo shell still reads external config

`--noprofile --norc` asks Bash to skip standard profile and rc files, yet **inherited environment variables** (such as `PATH`, certain Bash variables, and runtime libraries) can still affect behavior. The new shell is not guaranteed to be "completely pristine".

### 21.2. Restoring manually within the same Bash session

If you test in the current terminal and your prompt has no complex hooks:

```bash
old_ps1=$PS1
PS1='demo:\w\$ '

# After observing:
PS1=$old_ps1
unset old_ps1
```

This restores only **the `PS1` string**, not `PROMPT_COMMAND`, `shopt promptvars`, functions, shell options, or terminal titles if you modified them. When using a prompt framework, avoid manual overrides unless you know how to restore **the entire** configuration.

## 22. Testing PowerShell prompts in an isolated session

PowerShell can launch a fresh process without loading profiles:

```powershell
pwsh -NoProfile
```

This assumes `pwsh` is installed. On machines with only Windows PowerShell 5.1, use `powershell.exe -NoProfile` as appropriate.

In the new session:

```powershell
function prompt {
    $worked = $?
    $mark = if ($worked) { 'OK' } else { 'ERR' }
    $path = (Get-Location).Path
    "[$mark] PS $path> "
}

Set-Location -LiteralPath .
Get-Location
```

When done, run `exit` to close **only the demo PowerShell process**. Launching a child shell does not isolate file writes or deletions; never use this to test untrusted scripts.

### 22.1. Verifying a theme does not interfere with commands

When changing themes, test these cases:

1. Run a succeeding cmdlet and observe the `OK` label.
2. Run a controlled failing test command and observe `ERR`.
3. Run a native executable returning a nonzero exit code and distinguish `$?` from `$LASTEXITCODE`.
4. Switch locations within the filesystem and to another provider (if supported).
5. Open a `-NoProfile` session to compare prompts with and without your profile.
6. Verify Unicode and colors in your real terminal emulator.
7. Ensure branch names or env values with control characters cannot corrupt display.

If the prompt misbehaves, inspect the `prompt` function, profile/theme, and host before editing config files broadly.

## 23. Troubleshooting: prompt displays wrongly or slows down the terminal

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| PWD in prompt does not update after `cd` | `$PWD` expanded at `PS1` assignment time | Use Bash `\w`/`\W` or a dynamic render function |
| Prompt pauses briefly after every command | `PROMPT_COMMAND`/theme runs slow Git/network calls | Remove heavy checks, cache, set timeouts, profile latency |
| Cursor jumps wrongly on long lines | ANSI escapes not wrapped in `\[…\]` in Bash | Wrap non-printing sequences; test ASCII prompt |
| Color codes print as garbled characters | Terminal lacks support / wrong `TERM` | Disable colors; check terminal capabilities |
| Exit status label always shows `0` | Hook runs helper commands before saving `$?` | Capture status **first** |
| Prompt skips variable `${x}` | `promptvars` disabled or quoting/config differs | Check `shopt promptvars`; use a non-dependent design |
| Command in `PS1` errors on every prompt | Command substitution re-runs on every prompt | Inspect `PS1` code and data; remove unneeded commands |
| `PS2` appears unexpectedly | Unclosed quote or block construct | Check typed syntax; press Ctrl+C to cancel |
| CMD prints literal Bash escapes | Copied Bash `PS1` config into CMD | Use CMD `PROMPT` syntax |
| PowerShell still displays the old prompt | Profile, `prompt` scope, or theme override | Inspect `Get-Command prompt`, profiles, and host |
| Prompt shows stale Git branch | Caching, detached HEAD, or unexpected cwd | Verify actual repo with `git status` |
| Prompt says `prod` while CLI hits staging | Stale/hardcoded context label | Verify config and permissions with real CLI commands |
| Secrets appear in terminal screenshots | Theme prints sensitive env variables | Remove secret fields immediately; rotate/handle per policy |
| CI logs contain ANSI/control sequences | Prompt/theme ran without a TTY | Enable interactive UI only when appropriate; keep stdout data-only |

### 23.1. Investigate layer by layer instead of guessing

When a prompt breaks:

1. Identify the active shell: Bash, Zsh, Fish, PowerShell, or CMD.
2. Check whether the shell is interactive and stdout is a TTY.
3. Inspect the files/profiles/themes configuring the prompt.
4. Test a **minimal plain-text prompt** in an isolated shell session.
5. Re-add components one by one: user/host → PWD → status → Git → color.
6. Measure latency if code runs before each prompt.
7. For critical contexts, verify with real CLI tools instead of trusting the UI.
8. For untrusted data, handle **escaping, injection, and terminal controls** before theme expansion.

### 23.2. Never "fix" errors by disabling checks unconditionally

If a prompt plugin complains about Git permissions, do not blindly disable repository safety checks or run everything under `sudo`/Administrator. Often the repo does not exist, paths are unreadable, or the plugin needs reconfiguration. A prompt is only UI; granting broad privileges just to decorate it is disproportionate risk.

## 24. Designing prompts for operations teams

Team prompts generally need to be **consistent without filling the screen**. Example layout:

```text
[USER@HOST] [PATH] [ENV] [STATUS]
$ command...
```

Suggested segments:

| Field | When to display | Rationale |
| --- | --- | --- |
| User + host | Always or during SSH | Distinguishes sessions |
| Abbreviated path | Always | Reduces relative-path mistakes |
| Env `dev/stage/prod` | When sourced from verified config | Prevents acting in the wrong environment |
| Git branch | When inside a repo and fast to query | Reminds you of code context |
| Exit status | When nonzero or always if team prefers | Spots failures quickly |
| Timestamp | When ops/log correlation requires it | Helps match events to logs |
| Color/icons | When terminal supports it | Aids quick scanning; never replaces text |

### 24.1. Accessibility considerations

- Always include **text labels** alongside colors.
- Avoid excessive emoji or glyphs requiring specialized fonts.
- Keep labels concise and free of unescaped control sequences.
- Test on narrow terminals, SSH, tmux, legacy consoles, and varied contrast themes.
- Avoid multi-line prompts that consume excessive screen height before every command.

### 24.2. Never perform critical admin work based solely on UI labels

Even if the prompt reads `PROD`, changing firewalls, deleting data, or deploying requires **verifying context and permissions at execution time**. In high-risk systems, enforce CLI/pipeline guards and confirmations rather than expecting operators to notice a prompt color.

## 25. Guided exercises — Bash and terminals

These exercises use an **isolated test session** and do not require permanent profile edits. If using a shell other than Bash, do not run Bash syntax expecting identical results. Usernames, hostnames, and PWDs shown are illustrative.

### Exercise A — Separating the terminal emulator from the shell

You open Windows Terminal: tab 1 runs PowerShell, tab 2 runs WSL Bash.

**Question:** Must both tabs' prompts use the same syntax?

**Answer:** No. The terminal emulator handles rendering and input; each tab runs its own shell. Bash typically uses `PS1`, while PowerShell uses the `prompt` function. Two prompts can look similar while being produced by completely different mechanisms.

### Exercise B — Showing user, host, and directory

```bash
PS1='[\u@\h:\w]\$ '
```

**Answer:** Bash expands `\u`, `\h`, `\w`, and `\$` when rendering the interactive prompt. When `HOME` matches, paths under HOME are typically abbreviated with `~`. Never treat `#` when running as root as complete permission verification.

### Exercise C — How do `\w` and `\W` differ?

```bash
PS1='\w\$ '
# Compare with:
PS1='\W\$ '
```

**Answer:** `\w` shows the working directory in full/HOME-abbreviated form, while `\W` shows only its final component. `\W` is shorter, yet two distinct directories sharing the same basename will look identical.

### Exercise D — Why did the PWD label "freeze"?

```bash
PS1="$PWD$ "
```

**Answer:** Inside double quotes, `$PWD` expands at assignment time. After `cd`, the prompt keeps displaying the old value. To update dynamically with directory changes, use Bash `\w` or a dynamic prompt hook/function.

### Exercise E — Creating a two-line prompt

```bash
PS1='\u@\h:\w\n\$ '
```

**Answer:** `\n` inside `PS1` inserts a newline before the input symbol. Its main benefit is making long commands easier to read, at the cost of extra vertical space.

### Exercise F — Colored prompts and cursor-position bugs

```bash
PS1='\[\e[35m\]\u\[\e[0m\]:\W\$ '
```

**Answer:** `\e[35m` sets foreground color via common ANSI SGR, and `\e[0m` resets it. `\[…\]` marks non-printing segments so Readline computes cursor width properly. On unsupported terminals, provide a plain-text fallback.

### Exercise G — Why did `PS2` appear?

You type in Bash:

```text
$ echo "hello
> world"
```

**Answer:** The double quote remained open on the first line. Bash waits for the rest of the command and shows secondary prompt `PS2`. The second line is still part of the same command, not an independent command.

### Exercise H — Is `PS4` an input prompt?

```bash
PS4='+debug: '
set -x
printf 'test\n'
set +x
```

**Answer:** No. `PS4` is the prefix for trace lines when `xtrace` is enabled, usually on stderr. It can expose sensitive values if commands contain secrets, so enable it only in controlled test scopes.

### Exercise I — Overwritten exit status

```bash
false
date
printf 'status=%s\n' "$?"
```

**Answer:** `status` reflects `date`'s exit code, not `false`, because `date` ran afterward. Prompts must capture the user command's exit status before running timestamp or Git helpers.

### Exercise J — Capturing status at the right moment

```bash
PROMPT_COMMAND='__demo_last=$?'
PS1='[exit:${__demo_last}]\$ '
```

**Answer:** In interactive Bash with `promptvars` enabled, the hook captures the last command's status right before rendering the prompt. This snippet **overwrites any existing PROMPT_COMMAND**; run it only in a demo shell, never verbatim in a shell managed by a framework/critical hook.

### Exercise K — What happens when `promptvars` is off?

```bash
shopt -u promptvars
PS1='[exit:${__demo_last}]\$ '
```

**Answer:** `${__demo_last}` will not undergo secondary expansion in `PS1`. Prompts relying on parameter or command substitution may display literal syntax or break, while backslash prompt escapes like `\w` still belong to an earlier pass. Test in a separate shell because themes may rely on `promptvars`.

### Exercise L — Git branch after checkout

A prompt shows `main`, and another task checks out `feature`.

**Answer:** If a theme caches data without invalidation, the prompt can temporarily keep showing `main`. Verify with `git symbolic-ref --quiet --short HEAD` or `git status --short --branch` before branch-dependent actions. The prompt is a convenience hint, not branch verification.

### Exercise M — Git detached HEAD

`git symbolic-ref --quiet --short HEAD` returns nonzero.

**Answer:** One cause is the repository being in detached HEAD state. Prompt functions should handle this as a normal case per contract (e.g., omitting the branch or displaying `detached`) rather than letting the error break the prompt.

### Exercise N — Git config in an unfamiliar repository

A theme executes command substitution derived from branch or repo names.

**Answer:** This creates a code/data injection risk. Branch and directory names are untrusted inputs; never `eval` or interpolate them into shell code or `PROMPT_COMMAND`. When displaying them, escape control characters and use safe data-handling interfaces.

### Exercise O — Slow prompt after every command

`PROMPT_COMMAND` runs `git status`, makes network calls, and reads many files on every prompt.

**Answer:** Every prompt render incurs that latency. Measure latency, run only where applicable, cache with invalidation, enforce timeouts, and remove network calls from the hot render path. A slightly stale label is better than freezing for seconds.

### Exercise P — Why doesn't the prompt appear in scripts?

```bash
bash -c 'printf "done\n"'
```

**Answer:** This is a non-interactive Bash invocation; it does not run the interactive user-input prompt loop. Never use prompt text to coordinate scripts or CI.

### Exercise Q — What does `[ -t 1 ]` check?

```bash
if [ -t 1 ]; then
  printf 'terminal output\n'
fi
```

**Answer:** It tests whether stdout is attached to a terminal per shell/test rules. It **does not mean** the shell is interactive or that the terminal supports truecolor or emoji.

### Exercise R — SSH label vs. hostname

The prompt says `REMOTE prod-api`, yet `hostname` returns a different name.

**Answer:** The label could come from a framework, cache, or hardcoded string. Verify connection and target host through trusted channels; neither prompt text nor `hostname` alone replaces proper host identity verification.

### Exercise S — Virtual environment shown, wrong executable invoked

The prompt shows `(venv)`, yet `python` points to system Python.

**Answer:** The label does not verify which interpreter gets resolved. Check `command -v python` and `PATH` (Bash) or `Get-Command python` (PowerShell), and inspect whether activation scripts and prompt frameworks updated in sync.

### Exercise T — Can a production prompt skip confirmation?

A team displays `[PROD]` in red and then allows deleting data without guards.

**Answer:** No. Prompts easily go stale, display wrongly, or get spoofed; deleting data requires verifying context, permissions, and safeguards **at execution time**. Color is only an extra reminder.

## 26. Guided exercises — PowerShell, CMD, and mixed sessions

### Exercise U — Dynamic location in PowerShell

```powershell
function prompt {
    "PS $((Get-Location).Path)> "
}
```

**Answer:** PowerShell calls `prompt` on every render, retrieving the updated location. Note that a location can be a **provider path**, not necessarily a filesystem path.

### Exercise V — Reading `$?` too late in PowerShell

```powershell
function prompt {
    $path = Get-Location
    $status = $?
    "[$status] PS $path> "
}
```

**Answer:** `$status` reflects `Get-Location`, not the command run by the user prior to the prompt. Capture `$?` as the **very first statement** of the function.

### Exercise W — `$LASTEXITCODE` and `$?`

A native tool returns exit code `7`, and then the user runs `Get-Location` successfully.

**Answer:** `$LASTEXITCODE` may remain `7` while `$?` becomes `True` after the successful cmdlet. The two variables are not aliases for the same status.

### Exercise X — Dot-sourcing an untrusted theme?

```powershell
# Do not run files from unknown sources:
# . .\downloaded-prompt.ps1
```

**Answer:** Dot-sourcing **executes** code directly in the current scope, able to replace functions, modify environment variables, or alter files. Verify source and contents; never treat themes as harmless data.

### Exercise Y — PSReadLine and the prompt

You change PSReadLine options, yet the `PS C:\...>` label stays the same.

**Answer:** PSReadLine primarily manages the **command-input editing** experience, whereas prompt text is supplied by the `prompt` function or theme integration.

### Exercise Z — CMD prompt

```bat
prompt $P$G
```

**Answer:** `$P` represents drive/path and `$G` represents `>` per CMD rules; this differs from Bash and PowerShell mechanisms.

### Exercise AA — Do Zsh and Bash share the same syntax?

```bash
PS1='\u@\h:\w\$ '
```

```zsh
PROMPT='%n@%m:%~%# '
```

**Answer:** Both strings display similar info, yet use different **shell-specific** syntax.

### Exercise AB — Does Fish use `PS1`?

```fish
function fish_prompt
    printf '%s> ' (prompt_pwd)
end
```

**Answer:** Fish normally builds its prompt via `fish_prompt`, not Bash-style `PS1='...'` assignments.

### Exercise AC — Title bar, tmux status, and prompt disagree

The tab title shows `laptop`, tmux status shows `staging`, and the pane prompt reads `prod`.

**Answer:** These are independent UI layers; verify where commands will actually execute using trusted tools and channels rather than picking any one label as absolute proof.

### Exercise AD — Color codes leaking into CI logs

A pipeline emits JSON, yet shell startup prints ANSI colors and prompt labels into stdout.

**Answer:** Machine-readable data was polluted. Generate interactive UI only in appropriate interactive sessions, keep stdout strictly contract-compliant, and separate diagnostics.

## 27. Self-check questions

1. **Is the prompt generated by the terminal or the shell?** Typically the shell generates the text, while the terminal emulator renders characters and control codes.
2. **Does a prompt prove a user's real permissions?** No; user/root/prod labels can be wrong or spoofed.
3. **When is Bash's `PS1` used?** When interactive Bash prepares to render the primary prompt.
4. **What does `PS2` do?** Shows the continuation prompt when a command is incomplete.
5. **Where is `PS3` used?** Usually for Bash `select` menu prompts.
6. **What is `PS4` related to?** The trace prefix when xtrace runs; not an input prompt.
7. **What does Bash `\u` represent?** Username under Bash prompt rules.
8. **How does `\h` differ from `\H`?** Short hostname vs. full hostname per Bash.
9. **How does `\w` differ from `\W`?** Full/abbreviated working directory path vs. only its final component.
10. **Is `\$` always `$`?** No; many Bash setups show `#` when effective UID equals 0.
11. **What does `\n` in `PS1` do?** Adds a newline, creating a multi-line prompt.
12. **Why use single quotes with dynamic `PS1` escapes?** Preserves prompt escapes and prevents expanding variables/commands at assignment time.
13. **Where can `PS1="$PWD$ "` go wrong?** PWD expands at assignment time, so the label stops updating after `cd`.
14. **What is `\e[32m`?** ESC plus an ANSI SGR sequence used to color text on supporting terminals.
15. **Why does Bash wrap non-printing ANSI codes in `\[…\]`?** Helps Readline compute prompt width and cursor position accurately.
16. **Is showing red color alone enough to indicate production?** No; include text labels and context verification checks.
17. **When does `PROMPT_COMMAND` normally run?** Right before interactive Bash displays the primary prompt.
18. **Why is `$?` in prompts easy to get wrong?** Helper commands in hooks can overwrite status before saving the user command's result.
19. **Does `$?` summarize every pipeline stage's status?** No; it depends on pipeline rules and `pipefail`.
20. **What does `promptvars` affect?** Secondary parameter/command expansion after Bash prompt-escape decoding.
21. **Why must command substitutions in prompts be controlled?** They can execute on every render, causing lag or side effects.
22. **Is a Git branch name always trustworthy?** No; repo and path strings must be treated as untrusted input data.
23. **How does detached HEAD affect branch names?** `git symbolic-ref` can return nonzero; prompts need a fallback.
24. **What risk comes with prompts showing only `\W`?** Two distinct directories with the same basename look identical.
25. **What does `[ -t 1 ]` check?** Whether stdout is attached to a terminal, not whether the shell is interactive or supports truecolor.
26. **What does `i` in Bash `$-` indicate?** Bash is running in interactive mode.
27. **Why shouldn't CI rely on prompts?** Shells are normally non-interactive; UI text/colors can corrupt data stdout.
28. **Does PowerShell use Bash `PS1` to build prompts?** No; it normally uses the `prompt` function.
29. **In PowerShell, when should `$?` be read inside `prompt`?** At the very beginning of the function, before running helper cmdlets.
30. **Does `$LASTEXITCODE` replace `$?` for all commands?** No; it mainly holds native command exit codes and can stay stale across cmdlets.
31. **Does `Get-Location` only return filesystem paths?** No; PowerShell supports multiple providers.
32. **Is PSReadLine the sole component generating the prompt?** No; it primarily handles command input and editing.
33. **What role does PowerShell's `$PROFILE` play?** Identifies session/host profile script paths executed at startup.
34. **Must POSIX `sh` understand Bash `\u` and `\w`?** No.
35. **Does Zsh use the exact same prompt tokens as Bash?** No; Zsh has its own escapes and hooks.
36. **What does Fish normally use to generate its prompt?** The `fish_prompt` function.
37. **What does CMD `prompt $P$G` mean?** Displays drive/path followed by `>` per CMD codes.
38. **Does `SSH_CONNECTION` authenticate a remote host?** No; it is an environment variable that can be wrong or forged.
39. **Can a `prod` label in a prompt be stale?** Yes; it does not verify actual CLI permissions or context.
40. **What are the design principles of a reliable prompt?** Concise, fast, has fallbacks, avoids secret leaks and code injection, and pairs with real context checks for critical actions.

## 28. Checklist for configuring prompts and session info

- [ ] Identified the exact shell: **Bash, POSIX `sh`, Zsh, Fish, PowerShell, or CMD**?
- [ ] Distinguished terminal emulator, shell, prompt, profile, and application-internal prompts?
- [ ] Checked for interactive shell mode before configuring prompts?
- [ ] Avoided printing prompts/themes into stdout parsed by CI or downstream tools?
- [ ] Used proper shell escapes in Bash `PS1` without premature assignment-time expansion?
- [ ] Understood `\w`/`\W` differences and picked suitable path detail?
- [ ] Configured `PS2` to help recognize unclosed quotes or blocks?
- [ ] Used `PS3`/`PS4` strictly for their intended purposes, never xtracing secrets?
- [ ] Wrapped non-printing ANSI sequences with `\[…\]` in Bash syntax?
- [ ] Included plain-text fallbacks for `dumb` terminals, SSH, tmux, or missing fonts?
- [ ] Paired critical environment colors with explicit text labels?
- [ ] Captured `$?` first in `PROMPT_COMMAND` if displaying exit status?
- [ ] Avoided overwriting a framework's `PROMPT_COMMAND` or `prompt` function without a restore plan?
- [ ] Checked `promptvars` and command substitutions for unintended code execution?
- [ ] Never passed repo, branch, directory, or cloud names to `eval`/`Invoke-Expression`?
- [ ] Escaped or filtered control characters from untrusted text printed to the terminal?
- [ ] Measured execution time of Git/cloud/network queries run per prompt?
- [ ] Kept heavy work, un-timeouted network calls, and risky file operations out of prompts?
- [ ] Handled Git detached HEAD, non-repo directories, and query failures gracefully?
- [ ] Distinguished "label from environment variable" from "verified active context"?
- [ ] Kept tokens, passwords, keys, and credentialed URLs out of prompts?
- [ ] In PowerShell, distinguished `$?` from `$LASTEXITCODE` and captured status immediately?
- [ ] Checked which provider `Get-Location` belongs to before assuming a filesystem path?
- [ ] Understood PSReadLine, PowerShell profiles, and themes as separate layers?
- [ ] Tested changes in a **separate shell session** before editing rc/profile files permanently?
- [ ] Remembered tab titles, tmux status bars, and prompts can originate from different layers?
- [ ] Tested prompts on narrow screens, Unicode, remote sessions, and non-TTY runs?
- [ ] Verified CLI/context independently before risky production operations?
- [ ] Kept a quick path back to a minimal prompt if a theme breaks or lags?

**Takeaway:** A prompt is the **interface of an interactive shell**, typically reflecting user, host, directory, environment, and recent status. Bash uses `PS1`/`PS2` and `PROMPT_COMMAND`; PowerShell normally uses the `prompt` function; Zsh, Fish, and CMD use their own syntaxes. Dynamic prompts can **execute code, introduce lag, emit control characters, or show stale data**. Design prompts to be concise, verifiable, and free of secrets, test in isolated sessions, and **verify real context with authoritative tools** before critical operations.