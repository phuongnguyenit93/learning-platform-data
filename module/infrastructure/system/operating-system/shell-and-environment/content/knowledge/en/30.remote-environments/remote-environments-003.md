# Multi-layer quoting when sending remote commands

> **Chapter:** Remote Environments
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment across shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice writing scripts, controlling processes, configuring `PATH`, and distinguishing Bash from PowerShell to automate work safely and testably.

An administrator wants to print the home directory path on a remote machine over SSH. They run `ssh server "printf '%s\n' '$HOME'"` from Bash and are surprised when the output turns out to be the **local machine's home directory**. Another person passes a user-entered filename into `ssh server "tool --input '$file'"`; a filename containing a single quote, newline, or shell control character breaks the command, or can even be interpreted as multiple commands. The problem is not simply a missing quote mark: there are **multiple parsing layers, each with its own rules and variable expansion timing**.

When running a command from an application or terminal over SSH, there are usually at least three boundaries: **the shell on the calling machine**, **the SSH client packaging the execution request**, and **the shell on the receiving machine**. If the remote command further invokes `sh -c`, `bash -c`, `cmd.exe /c`, `powershell -Command`, `sudo sh -c`, or a wrapper script, each layer can parse the string yet again. Thus, syntax that properly forms one argument for the local shell does not necessarily deliver **one intact argument** to the final program.

This lesson focuses on predicting *who interprets which part* and choosing a **data-passing interface** instead of endlessly adding quotes. Primary examples use POSIX shell/Bash and OpenSSH while noting differences with PowerShell, CMD, and Windows OpenSSH Server. Mandatory labs are **offline simulations** and do not connect to real hosts. Real SSH examples should only be tried on authorized hosts with verified host keys using harmless commands.

## 1. Learning objectives

After this lesson, you will be able to:

1. Trace the path of a command through the local shell, SSH client, remote shell, and target program.
2. Distinguish **local shell quotes** from **literal quotes transmitted to the remote shell**.
3. Predict on which machine `$HOME`, `$PATH`, or `%USERPROFILE%` gets expanded.
4. Understand why passing multiple arguments to `ssh` does not equate to a boundary-preserving remote argument vector.
5. Distinguish shell code from data being transmitted.
6. Identify injection risks when interpolating a path, branch name, or text into a remote command string.
7. Use **static** command text when only checking remote status.
8. Use SSH `stdin` to transmit data without placing data inside remote shell source.
9. Understand the difference between `ssh -T` and `ssh -n`.
10. Know why a pseudo-terminal can transform or merge data streams.
11. Distinguish sending a **script to execute** from sending a **file/text as data**.
12. Understand how `scp`/`sftp` and file-copy tools reduce remote shell quoting needs, along with version caveats.
13. Know why a Bash escaping technique cannot simply be applied to CMD or PowerShell.
14. Distinguish a remote POSIX shell from a Windows OpenSSH server configured with a different shell.
15. Explain why nested `sh -c` or `cmd /c` makes the problem harder.
16. Use `printf '%s'` instead of `echo` when text must be preserved accurately.
17. Distinguish empty strings, newlines, quotes, Unicode, and raw bytes passing through SSH.
18. Control executable lookup, `PATH`, `cwd`, environment, and the remote account.
19. Understand how SSH authentication/host-key verification differs from quoting.
20. Capture exit codes, stdout, stderr, and connection errors in their proper scopes.
21. Understand why `ssh` status `255` must be diagnosed carefully.
22. Prevent local pipelines from masking remote command failures.
23. Recognize when stdin is consumed by another command or read unexpectedly by SSH.
24. Use SSH-invoking APIs from Python/Node without mistaking local argv arrays for remote argv.
25. Design remote execution interfaces using protocols or parameterized remoting APIs.
26. Build an offline test matrix for parsing layers and edge-case characters.
27. Avoid using `eval`, `Invoke-Expression`, `StrictHostKeyChecking=no`, and dynamic command strings to "fix" quote bugs.
28. Write an operational checklist for safe, reproducible, and testable SSH command scripts.

## 2. Why are there multiple layers?

An invocation can pass through:

```text
Local Bash
    ↓ parses quotes, variables, command substitution
argv for ssh client
    ↓ joins command arguments into a remote command request
OpenSSH server
    ↓ invokes the remote account's shell with the command
Remote shell
    ↓ parses command text and expands remote variables
Target executable
    ↓ parses its own options and input
```

In the first step, local Bash **strips the quotes it used to group its own words**. Any quote mark that must survive to the remote shell has to be passed **as literal character data in the argument given to SSH**, not merely written as a quote for Bash itself.

In common OpenSSH configurations, a remote command is executed via the account's shell on the server; details can vary based on the shell, server config, forced commands, restricted accounts, subsystems, or Windows environments.

## 3. Diagram of parse boundaries

```mermaid
flowchart TD
    A["Local input\nfile name, variable, text"] --> B["Shell or API on client"]
    B --> C["Local argv of ssh"]
    C --> D["SSH protocol: exec request\nremote command string"]
    D --> E["Remote shell / forced command\nserver-dependent"]
    E --> F["Final executable\nargv and option parser"]
    G["Data via SSH stdin"] --> H["Remote process stdin"]
    H --> F
    A -. "Do not concatenate data into command text" .-> G
```

**Principle:** If you need to pass arbitrary text to a remote program, prefer a **data** channel such as stdin, SFTP files, or a parameterized API. Never place data where a downstream shell will interpret it as **source code**.

## 4. Separating two questions

When encountering a quoting bug, first answer:

1. **What is the local command passing to `ssh`?** After local shell parsing, have local variables already expanded? Which quote characters remain as real data?
2. **What does the remote machine interpret?** Is the remote shell sh/Bash/Zsh, PowerShell, or CMD? What command string does it receive, and are there any additional parsers?

For example, the same `$HOME` can carry three meanings:

- The value of **local `$HOME`** expanded before SSH runs.
- The literal string `$HOME` transmitted and then expanded by the **remote shell**.
- The literal string `$HOME` received by the target program as **data**, expanded by no shell.

Never guess meaning from the final printed appearance alone.

## 5. Foundational example: remote variable expansion

Example for a **local POSIX shell terminal**, assuming `lab-host` is a configured SSH host alias and you have access permission:

```sh
ssh -T lab-host 'printf "%s\n" "$HOME"'
```

What happens:

1. The local shell reads the pair of **single quotes** enclosing the remote command.
2. Because of local single quotes, `$HOME` is **not** expanded by the local shell.
3. The local quote characters are removed as the local shell builds argv for `ssh`.
4. SSH transmits the content `printf "%s\n" "$HOME"` as the remote command request.
5. The remote shell parses the double quotes and expands **remote `$HOME`**.
6. Remote `printf` prints the corresponding value.

This is a **read/print** command and modifies no files. Still, without the host alias and authorization, do not test it over the network.

## 6. Counter-example: variable expansion on the local machine

In a POSIX shell:

```sh
ssh -T lab-host "printf '%s\n' '$HOME'"
```

Inside **local double quotes**, `$HOME` is expanded by the local shell before `ssh` starts. Consequently, the local value is embedded into the **remote command string**, while the inner single quotes become literal characters seen by the remote shell.

### Why should this pattern not be used for arbitrary data?

If local `$HOME` or embedded data contains a single quote, the remote command's syntax can break. A value containing other characters can also change remote-layer semantics when the string is built naively.

**Use this example to understand expansion timing, not as a template for transporting untrusted input.** Do not try to fix it by randomly adding another pair of quotes.

## 7. Variable expansion timing table

| String entered in local Bash | What does the local shell do? | What can the remote shell do? |
| --- | --- | --- |
| `'printf "%s\n" "$HOME"'` | Preserves literal `$HOME` in argv. | Expands remote `$HOME`. |
| `"printf '%s\n' '$HOME'"` | Expands **local** `$HOME`. | Re-parses string containing local value. |
| `'printf "%s\n" "plain text"'` | Preserves static code. | Prints literal `plain text`. |
| `printf '%s' "$data" \| ssh -T host 'wc -c'` | Pipes data bytes. | Runs static command, reads stdin. |

The `\|` in the last row is solely so Markdown displays the pipe inside a table column; in real shell code, use a normal `|`.

**Rule:** A quote used by the local shell to group words usually **does not remain** in argv passed to SSH. For the remote shell to see a quote, it must be delivered as a **literal character** in local argv.

## 8. Quotes do not travel automatically across SSH

Compare:

```sh
ssh lab-host printf '%s\n' "two words"
```

against the naive expectation:

```text
Remote argv = ["printf", "%s\n", "two words"]
```

In traditional OpenSSH remote exec usage, the client-side command arguments can be **joined into a single remote command string**. Local double quotes were already stripped before that step. Thus the remote shell may see something close to:

```text
printf %s\n two words
```

and interpret it differently from what you expected.

### Key conclusion

**A client-side argv array passed to `ssh` does not equate to an argv array delivered intact to the remote executable.** This is the difference between invoking a native executable directly and invoking via the SSH remote command protocol.

Do not mechanically apply the rule "pass a list instead of a shell string" to what happens **after the SSH client**; you must account for how the SSH server executes the request.

## 9. SSH is a transport, not a general argv protocol

Calling:

```text
ssh client argv:
    ssh
    lab-host
    program
    argument1
    argument2
```

does not guarantee the remote application receives exact `["argument1","argument2"]` in all cases. The SSH protocol can transmit a **command string** for the remote shell to execute.

### Why does this matter?

- Whitespace can be split by the remote shell.
- Quotes consumed by the local shell are gone.
- Characters `$`, `;`, `&`, `|`, backticks, and newlines can become remote syntax.
- Joining arguments can turn one input into multiple words.
- The remote shell may differ from the local shell.
- If the remote command invokes `sh -c` again, another parse pass occurs.

**To keep arbitrary data intact across this boundary, use a data interface**, rather than expecting remote command arguments to preserve argv automatically.

## 10. The remote shell is not necessarily Bash

On Unix-like systems, the remote account may use:

- `/bin/sh` with its own implementation.
- Bash.
- Zsh.
- Ksh.
- Csh/tcsh.
- A restricted shell or forced command.

Therefore:

```sh
ssh lab-host '[[ -f "$HOME/file" ]]'
```

may fail to run if the remote shell does not support Bash/Zsh-style `[[ ... ]]`.

For static shell code requiring portability, use compatible POSIX syntax:

```sh
ssh -T lab-host 'test -f "$HOME/file"'
```

Even so, **this still assumes the remote command is executed by a POSIX-compatible shell**, which is not true for all Windows servers or restricted environments.

## 11. The remote shell may differ from an interactive login shell

Someone logging in via:

```sh
ssh lab-host
```

may get an interactive/login session different from:

```sh
ssh lab-host 'command'
```

Potential differences:

- Whether shell startup files are read.
- Different `PATH`.
- Different `HOME`, locale, timezone.
- Missing aliases/functions.
- Unactivated version manager shims.
- No PTY allocated.
- Default cwd determined by server/session.
- Environment constrained by restricted policy.

**Do not infer from an interactive terminal that automation will get the same executable and environment.** Measure directly in the remote process running the task.

## 12. Measuring remote context with static commands

On an authorized remote POSIX-like host:

```sh
ssh -T lab-host 'id; pwd; command -v sh; command -v java'
```

These commands only observe state, yet `id` output can be internal info; do not publish logs widely if policy forbids it.

### What to note

- Which account/UID/GID is running?
- Where is the initial working directory?
- Can `PATH` locate the needed executable?
- Might `java`/`python` be a shim or symlink?
- Is the default shell compatible with the syntax you intend to send?

**Do not treat this command as a complete security check.** It only describes part of the process context in that specific SSH session.

## 13. Layer count grows quickly when using `sh -c`

An invocation chain:

```text
Local Bash
  → ssh client
    → remote account shell -c
      → sh -c
        → target program
```

has two shell parsers **on the remote side**.

If you put data into the string meant for `sh -c`, it can be parsed all over again even if it survived the previous remote shell's quoting.

### Design anti-pattern

```text
local app builds:
  ssh host "sh -c '<command + untrusted input>'"
```

To fix it, do not ask "how many times should I escape the data?". Ask: "Why put data into the **command source** of `sh -c` at all?". If you need a native tool to take files/text, choose a **static remote command + stdin/file** or a parameterized remoting API.

## 14. Separating shell source from variable values

In a POSIX shell, once a variable already holds data:

```sh
data='A&B'
printf '%s\n' "$data"
```

the `&` inside the value **does not become a background operator** merely because it expands inside a quoted argument.

Conversely:

```sh
eval "$data"
```

tells the shell to **parse the variable's content as code**. This is an entirely different security boundary.

### Remote application

If the remote process **has already received data in a variable via a trusted channel**, using `"$variable"` preserves word boundaries at that shell layer. Risk usually arises **earlier**, when the local app concatenates data into the remote command string to construct the variable. Do not confuse the two steps.

## 15. Single quotes are helpful, not a "magic shield"

POSIX single quotes keep most characters literal during **one parsing pass**:

```sh
printf '%s\n' 'A&B;C'
```

Yet if a user-supplied string contains `'`, wrapping it naively as:

```text
' + user_string + '
```

is insufficient. The shell can treat the `'` inside the data as closing the quote.

### The right mental model

- In static shell source, quote variables in the right places.
- Never generate dynamic shell source from arbitrary input.
- If a specialized protocol requires shell text, use a **verified encoder for the exact parser and exact single layer**.
- When crossing multiple distinct parsers, you would have to encode **for each layer in order**, which is fragile and still breaks across shell/version changes.
- Prefer removing parsing layers using data APIs.

There is no single quoting syntax shared across Bash, CMD, PowerShell, Windows native argv, and remote shells.

## 16. Double quotes also allow expansion

In a POSIX shell:

```sh
printf '%s\n' "$HOME"
```

double quotes **do not stop variable expansion** of `$HOME`. They primarily keep the expanded result as one word and prevent unwanted word splitting/globbing.

Constructs like `$(...)` or backticks appearing **directly in shell source** can be executed by the shell inside double quotes. Never build source like:

```text
"echo " + user_input
```

hoping the entire user input stays literal.

**Conversely**, a literal `$(...)` character sequence **inside a value** expanded via `"$var"` in an ordinary POSIX shell is not re-parsed as command substitution unless an explicit re-evaluation mechanism like `eval` is used.

## 17. Escapes belong to a specific parser

| Parser | Common quotes/mechanisms | What to remember |
| --- | --- | --- |
| POSIX/Bash shell | `'...'`, `"..."`, `\` | Single/double quotes differ; local quotes are stripped after parsing. |
| CMD | `"..."`, caret `^`, `%VAR%`, `!VAR!` | Percent/delayed expansion and multiple parse passes can alter text. |
| PowerShell | `'...'`, `"..."`, backtick, call operator `&` | Expression/variable interpolation differs from Bash/CMD. |
| Windows native exe | Command line string → argv per custom runtime/parser | No single shell syntax shared by all executables. |
| SSH remote shell | Depends on account/server | May not match the local shell. |

**An escape can be consumed at an earlier layer.** For example, a backslash written for local Bash may never reach remote Bash unless passed through as a literal character.

## 18. Observing the command string without executing it

In Bash, instead of making a network connection, inspect a **simulated remote command text**:

```bash
local_value="Annual report & notes.csv"

remote_text="printf '%s\n' '$local_value'"

printf 'Remote command text would be:\n%s\n' "$remote_text"
```

This command **does not execute** `remote_text`; it only prints the string after local expansion.

### Lessons

- The local shell already substituted `$local_value` with its actual content.
- `remote_text` now holds data inside single quotes.
- If `local_value` had contained `'`, the remote command's quoting would break.
- Do not use `eval "$remote_text"` to "see if it runs".
- A program printing a string verbatim does not prove the string remains safe when parsed by a remote shell.

Use simulation labs to understand boundaries without testing on real hosts.

## 19. Preserving data: using SSH stdin

A useful way to send a text value from Bash to a **static** remote command:

```sh
value='Annual report & notes.csv'

printf '%s' "$value" |
    ssh -T lab-host 'wc -c'
```

If the host has `wc` and you have access permission, the output is the **byte count** sent over stdin, not new command code.

### Why is this good?

- The local shell keeps `$value` as one argument to `printf`.
- `printf '%s'` never treats data content as a format string.
- The pipe streams bytes through SSH's stdin.
- The remote shell receives static command text `'wc -c'`, containing no `$value`.
- Remote `wc` reads data from stdin and never parses data as shell code.

**Note:** Examples are instructional; mandatory labs remain offline. Never run with sensitive data on untrusted hosts.

## 20. Do not use `printf "$value"`

Compare:

```sh
printf '%s' "$value"
```

with:

```sh
printf "$value"
```

In the second pattern, `$value`'s content is used as **printf's format string**. Percent signs `%`, backslash escapes, or format directives can affect output depending on implementation.

### Data over stdin

If the goal is preserving text, use a fixed format:

```sh
printf '%s' "$value"
```

If you intentionally want to append a newline:

```sh
printf '%s\n' "$value"
```

These two expressions **differ by one newline byte** when value has no trailing newline. Byte counts and checksums must clearly state whether a newline was added.

## 21. `ssh -T` differs from `ssh -n`

| Option | Main purpose | Effect on stdin |
| --- | --- | --- |
| `-T` | Do not allocate a pseudo-terminal (PTY). | Can still pass stdin normally. |
| `-n` | Redirect SSH stdin from null per SSH support. | **Not** suitable when piping data into SSH. |
| `-t` | Request PTY allocation. | Subject to terminal line discipline, echo, signal processing. |
| `-tt` | Force PTY allocation more aggressively in some cases. | Should not be used for binary/protocol data not designed for terminals. |

Therefore, when sending a payload over stdin:

```sh
printf '%s' "$data" | ssh -T lab-host 'wc -c'
```

**do not** add `-n`. Adding `-n` can prevent the piped data from reaching the target process.

### When to use `-n`?

When the remote command **needs no stdin**, such as a background-friendly job that must not read from the terminal/pipeline. Verify behavior per command and SSH version.

## 22. A PTY is not a neutral byte-stream channel

A pseudo-terminal can:

- Echo input.
- Apply line discipline and newline conversions.
- Process control characters.
- Mix output/diagnostics in ways that look different to the client.
- Alter buffering and signal behavior.
- Cause a program to assume it is running interactively.

When transmitting JSON, CSV, binary, or streams via stdin, **do not force a PTY** unless the target protocol demands it and you understand the terminal transforms.

`ssh -T` disables PTY allocation on the SSH client side where applicable; it **does not automatically make every program binary-safe** if the target program itself processes text/encoding per its own rules.

## 23. stdin is occupied when running a script over SSH

One way to send a **trusted script** from the local machine:

```sh
ssh -T lab-host 'sh -s' < trusted-script.sh
```

Here SSH's stdin carries **shell source code** for `sh -s`, **not a data file** for an inner command reading stdin.

### Consequences

- If the inner script runs an unbounded `cat`/`read`, it may consume remaining lines of the **script source** or get EOF depending on shell read-ahead.
- You cannot by default share the exact same stdin independently for both **script source** and **payload** without an explicit framing/protocol.
- `trusted-script.sh` must be a script owned/reviewed by you; never feed user-controlled files into `sh -s`.
- `sh -s` requires a remote POSIX shell; unsuitable for default Windows PowerShell/CMD.
- Never test using scripts that write/delete on unfamiliar hosts.

**Distinguish intentionally sending code from sending data:** both can use stdin, yet the program reading stdin decides whether bytes are executed or merely processed.

## 24. Why not feed data into `sh -s` as a script?

A dangerous design pattern:

```text
User uploads text
    ↓
ssh remote 'sh -s'
    ↓
remote shell interprets uploaded text as commands
```

This is **arbitrary code execution from the user**, not uploading a document.

### Alternatives

- User sends JSON → remote JSON parser.
- User sends a file → SFTP/SCP to an approved location, then a tool reads the file.
- User sends text → remote process reads stdin with a text protocol.
- Truly providing remote code execution → separate sandbox/role/authorization, openly treating it as execution privilege rather than conflating it with data upload.

**No amount of quoting turns `sh -s` into a safe JSON/text parser.**

## 25. Separating script and payload channels

When a remote workflow genuinely needs both a trusted script and arbitrary data, choose an appropriate architecture:

1. Pre-deploy the reviewed script on the remote host via a trusted distribution mechanism.
2. Invoke the script using a **static** remote command, such as a fixed script name in a trusted directory.
3. Pass the payload over stdin or a separate data file.
4. Have the script parse the payload per a formal format without `eval` or `source`.
5. Return exit codes and structured output.
6. Restrict the remote account's permissions/secrets.

Framing over a single stream is possible, yet the framing must be proven sound for binary/text, lengths, and encoding. **Never concatenate "script + newline + payload" hoping the shell guesses the boundary.**

## 26. File transfer is often easier than remote quoting

If the goal is transferring files to another machine, consider:

- `sftp` with appropriate paths and protocol.
- `scp` per the active OpenSSH version and mode.
- `rsync` when syncing under an explicit contract.
- An authorized storage API.
- Runtime SSH/SFTP libraries when structured requests are needed.

### Why not concatenate a command?

A pattern like:

```text
ssh host "cat > " + remotePath
```

puts **remotePath** into remote shell source, failing easily on quotes, spaces, and newlines, and posing danger if the path is untrusted.

Using a file-transfer API that treats **paths as data** reduces shell parsing layers, though authorization, overwrite policy, and client/protocol filename handling still require verification.

## 27. Modern `scp` vs. legacy protocol

Modern OpenSSH releases switched **by default to the SFTP protocol** for `scp` starting in OpenSSH 9.0. Some compatibility cases use **legacy SCP protocol** via `-O` when supported.

### Why does this relate to quoting?

- In legacy mode, remote paths and patterns can undergo remote shell interpretation.
- In SFTP mode, going through the SFTP protocol changes shell expansion/globbing and quoting semantics.
- Different OpenSSH versions can handle path metacharacters differently.
- Paths with a leading or internal `:` can be parsed by the CLI under remote-spec grammar; consult client docs.
- Do not use `-O` merely to "fix quoting" without understanding protocol mode and compatibility needs.

**Do not copy SCP quoting rules from an old article without checking the actual OpenSSH version and mode.**

## 28. `sftp` does not use a remote shell to run commands like SSH exec

SFTP is a file-manipulation protocol; the client sends requests for file paths/handles rather than assembling a remote command like `sh -c "..."` for every operation.

### Yet there is still a client-side parser

The interactive SFTP client and batch files have their own syntax for:

- Commands like `put`, `get`, `cd`, `ls`.
- Path quoting/escaping per SFTP client version.
- Wildcard or pattern expansion.
- Distinguishing local paths from remote paths.
- Transfer errors and overwrite policies.

Thus, **"no remote shell parse" does not mean arbitrary filenames can be concatenated into SFTP batch command text**. For arbitrary input, use an SFTP API taking paths as data or the exact client's encoder.

## 29. `rsync` over SSH also has its own boundaries

`rsync` typically runs a remote rsync process over SSH. When filenames or remote paths contain metacharacters, behavior depends on the rsync version, remote shell, and argument passing.

Some versions support `-s`/`--secluded-args` (historically `--protect-args`) to pass certain filenames through the rsync protocol instead of letting the remote shell expand them.

### Do not over-extrapolate

- Must check **both local and remote rsync versions**.
- Not every remote option is protected identically.
- Do not choose `--delete` or mirror sync production without approval.
- `-s` is not an authorization mechanism and does not stop path traversal into the wrong destination.
- When the remote shell is Windows CMD/PowerShell, behavior can differ.

**Solving quoting does not replace previewing file-sync side effects.**

## 30. Remote path handling rules are part of the tool

A path may be parsed across multiple layers:

```text
Local shell
  → scp/rsync CLI grammar
    → SSH / SFTP transport
      → remote subsystem / shell
        → filesystem
```

Examples of hazards:

- Paths with spaces.
- Paths with newlines.
- Paths starting with `-` or containing `:`.
- Paths with wildcards.
- Paths that are symlinks.
- Paths resolved relative to a different home/cwd.
- Remote user lacking parent directory permissions.
- Paths differing in filesystem encoding between client/server.

For sensitive operations, **use controlled absolute paths** or an application-validated root directory and validate paths component-by-component, rather than relying on one quoting trick.

## 31. Remote paths are not automatically in the cwd you think

With:

```sh
ssh lab-host 'pwd'
```

you may get the remote home directory, though that is not guaranteed on all servers.

A remote command:

```sh
ssh lab-host 'cat report.txt'
```

reads the file relative to the remote process cwd, **not the directory you are standing in locally**.

### How to make it explicit

- Supply absolute remote paths when permitted.
- Use a static `cd` to a **verified remote directory** when needed.
- Avoid passing dynamic remote paths via shell command source.
- If the tool supports `-C`/`--directory`, check the tool's contract.
- Do not assume `HOME`/`PWD` from an interactive session carries to noninteractive exec.
- Measure `pwd` in the exact remote invocation while debugging.

Setting cwd and passing file path data are **two separate decisions**.

## 32. Remote environment does not match local environment

Suppose local Bash has:

```sh
export APP_MODE=development
```

The command:

```sh
ssh lab-host 'printf "%s\n" "$APP_MODE"'
```

does not automatically receive the local variable's value. The remote shell reads the environment supplied by the SSH server/session unless the system has an explicit forwarding/configuration mechanism.

### Do not "fix" it by concatenating

```text
ssh host "APP_MODE=" + localValue + " tool"
```

because `localValue` gets embedded into remote shell source.

### Better approaches

- Configure the remote service environment per policy.
- Use SSH `SendEnv`/`AcceptEnv` when permitted by both client/server and security-appropriate.
- Pass data over stdin/files for the remote program to read as data.
- Use a job runner/remoting API supporting separate environment maps and parameters.

**Environment forwarding is a policy, not an automatic SSH property.**

## 33. `SendEnv`/`AcceptEnv` have policy limits

OpenSSH has settings such as:

```text
SendEnv
AcceptEnv
SetEnv
```

depending on client/server side and configuration version. A client wanting to send a variable does not guarantee the server accepts it.

### Why be cautious?

- The server may allow only a specific list of variable names.
- Variables like `PATH` or library/runtime options have security implications.
- Sending secrets via environment can expose them to unintended processes/children.
- A variable may not exist even if exported locally.
- A server-accepted value is still **environment data**, not automatically shell source; yet scripts using `eval` or building command strings from it can create risk.

Never edit `sshd_config` or allow all variables just to finish a lab. Environment policy administration must remain controlled.

## 34. Do not use `ssh host "export VAR=...; command"` with arbitrary input

A remote command snippet:

```text
export NAME=<untrusted>; do_work
```

is shell source and is subject to word splitting, quotes, expansions, or command separators.

Even if the app wraps the value in single quotes, data containing `'` can break the structure. With nested parsers, quoting algorithms become even harder to maintain.

### If environment is genuinely needed

- Use a remote program with an **argument/data protocol** reading values via stdin/file.
- Use policy-permitted SSH environment requests where appropriate.
- Choose an application-owned config file parsed by a library.
- Keep the remote command static, restricting the executable.
- Never turn data into code via `eval`, `source`, or `sh -c`.

Inside a trusted script **already running remotely**, you can still `export VAR="$value"` from a value received over a data channel if the contract requires it.

## 35. `PATH` differs when a remote command runs noninteractively

On a remote host, `java`, `python3`, `node`, or `git` may resolve to a different version than in an interactive terminal.

Example situations:

- A version manager activated in `.bashrc` when interactive.
- Noninteractive shell does not load the same startup file.
- Remote account differs from local username.
- Login shell differs from non-login.
- SSH forced command or service wrapper sets a minimal PATH.
- Remote cwd and HOME differ.
- Remote `sudo` enforces `secure_path` or env reset per policy.

### Recommendation

When versions matter, use an explicitly managed executable path or check `command -v`/version inside the exact remote process. Never assume `which java` locally tells you anything about the remote executable.

## 36. SSH host identity and executable identity are two separate things

You could connect to the right server while remote `PATH` resolves an untrusted executable; or conversely, use a completely static command while SSH connects to the wrong host.

Two security layers:

1. **Host authentication:** does the SSH host key match the expected host?
2. **Remote executable selection:** does the remote process run the intended binary, user, and permissions?

### Avoid dangerous shortcuts

Never casually use:

```text
StrictHostKeyChecking=no
```

to skip host key verification. That alters SSH trust policy, **fixes no quoting issues**, and can send data/commands to an untrusted machine.

Use host aliases, `known_hosts`, host-key verification, and organizational key-management procedures.

## 37. SSH host aliases should come from trusted config

A system might take:

```text
target = userInput
```

and then execute:

```text
ssh target 'fixed-command'
```

Even with a fixed remote command, letting a user pick an arbitrary host becomes an **authorization and routing** issue: the app might connect to an unauthorized machine.

### Better approach

- Map user selections (`dev`, `test`, `prod`) to allowlisted host aliases.
- Define account, port, and host key policy in trusted config.
- Never allow users to pass arbitrary ssh options (`-o`, `-F`, `-p`, `ProxyCommand`) via input.
- Validate that the host alias cannot be interpreted as a CLI option.
- Do not rely on local string quoting to enforce the entire security boundary.
- Restrict worker network reachability if needed.

**SSH injection is not just remote shell metacharacters; choosing the wrong host/account is just as serious.**

## 38. `ssh -T` is not an "absolute safety mechanism"

`ssh -T` only disables pseudo-terminal allocation. It does not:

- Disable remote shell parsing.
- Validate remote command content.
- Guarantee the host key is right.
- Prevent `sudo` or executables from running with elevated privileges.
- Block network access from the remote process.
- Eliminate PATH hijacking.
- Preserve every kind of binary data inside the target program.
- Limit time or resources of the remote job.

When remote automation processes untrusted data, you need **data channel separation**, permission controls, host identity, resource limits, and error handling.

## 39. Noninteractive SSH connections and prompts

In automation, prompts can originate from:

- SSH key passphrases or authentication.
- Host-key acceptance.
- OTP/MFA.
- Remote `sudo`.
- A remote `read` command.
- Tools requiring a TTY.
- External dependencies asking for confirmation.

### Supporting options

Example read-only command on an authorized host:

```sh
ssh -o BatchMode=yes -o ConnectTimeout=10 -T lab-host 'pwd'
```

`BatchMode=yes` helps suppress interactive authentication/password prompts per SSH client policy; `ConnectTimeout=10` bounds connection time where applicable. It **does not** make every prompt inside **remote programs** noninteractive and does not guarantee an overall task timeout.

**Never disable host-key checking** to make a job run "smoothly".

## 40. Distinguishing `-n` from input sent to a remote process

A remote command only checking status:

```sh
ssh -n -T lab-host 'test -d "$HOME"'
```

can avoid consuming the parent job's stdin.

Yet when transmitting data:

```sh
printf '%s' "$payload" | ssh -T lab-host 'wc -c'
```

**do not use `-n`**.

### Pipeline lesson

The SSH client can read stdin unless instructed otherwise. If you run SSH inside a loop reading stdin, SSH can consume lines the parent loop meant to process. When the remote command needs no stdin, `-n` or appropriate stdin redirection helps avoid that bug.

Never apply a flag blindly regardless of whether data is being streamed.

## 41. Example of loop stdin consumed by SSH

A POSIX script like:

```sh
while IFS= read -r host; do
    ssh "$host" 'pwd'
done < hosts.txt
```

can hit the situation where `ssh` reads stdin from `hosts.txt`, causing the loop to lose later lines.

### When the remote command needs no stdin

```sh
while IFS= read -r host; do
    # Only use if host is validated/allowlisted and ssh config is safe.
    ssh -n -T "$host" 'pwd'
done < hosts.txt
```

This example solely illustrates the **stdin relationship between loop and child**; do not create `hosts.txt` or connect to any host in an offline lab.

### Other risks

If hosts come from an arbitrary file, ensure values cannot be interpreted as options/hosts outside policy. In strict automation, use fixed aliases mapped from validated IDs.

## 42. On which machine do path and glob expansion occur?

Look at these commands:

```sh
ssh lab-host 'ls "$HOME"'
```

and:

```sh
ssh lab-host 'ls "$HOME"/reports'
```

In both, `$HOME` is expanded by the remote shell if it receives POSIX-compatible command text.

If you write a wildcard:

```sh
ssh lab-host 'ls *.txt'
```

the remote shell can perform **filename globbing** against the **remote cwd**, not the local cwd.

### Do not assume globs always work cleanly

- Zero matches may leave the literal or error depending on the shell.
- Filenames with newlines/spaces break line-based parsing of output.
- Directories with restricted permissions.
- Different shells have different glob options.
- If a file path comes from a user, never treat it as a glob source.

To obtain a remote file list programmatically, prefer a protocol/data API that preserves filenames instead of parsing `ls`.

## 43. Local globs and remote globs differ

In a POSIX shell:

```sh
ssh lab-host ls *.txt
```

the local shell can expand `*.txt` **against the local cwd before SSH runs**. If there are multiple local matches, they become multiple local argv elements which SSH then joins into the remote command string.

Conversely:

```sh
ssh lab-host 'ls *.txt'
```

keeps literal `*.txt` past local parsing so the remote shell decides the glob.

### Conclusion

**A pattern like `*.txt` can expand locally or remotely depending on local quoting**, yielding completely different results. This is a logic bug even without malicious input.

To ensure reproducibility, explicitly choose which side lists files and use an API/command with a reliable output format.

## 44. Filenames with spaces and quotes

Suppose a remote file is:

```text
Monthly report (final).csv
```

If you concatenate the filename into remote command text, the remote shell can split it into multiple words if quotes were stripped at an earlier layer.

### Options

- Transfer files using SFTP/file-path APIs.
- Configure the remote process to read filenames from stdin per an explicit protocol.
- Use a **static remote command** operating in a directory with filenames defined in trusted remote config.
- If you must invoke a remote CLI taking a filename, design an endpoint/wrapper taking data parameters rather than calling `ssh host "tool <dynamic>"`.

**Never write a single custom escaping function expecting it to work for every remote shell**, especially when filenames include both quotes and newlines.

## 45. Newlines and NULs when transferring data

On Unix-like systems, filenames can contain newlines (though not NUL bytes in POSIX path components). A text value can contain tabs/newlines and Unicode.

### Consequences

- A "one filename per line" protocol does not preserve all filenames.
- `printf '%s\n'` adds a newline; `printf '%s'` does not.
- Shell `read` usually reads until newline and needs dedicated EOF/trailing-newline handling.
- Some tools support **NUL-delimited** records, yet shell variables generally cannot hold NUL bytes.
- For binary data, use file/byte-stream APIs instead of passing through shell strings.
- UTF-8 encoding between local and remote must be defined by protocol.

**Never rely on SSH command-line quoting to preserve NUL bytes in shell arguments.**

## 46. Base64 is not a quoting security solution

Someone suggests:

```text
encode input with Base64
embed Base64 into remote command
decode remotely
```

Base64 can represent binary as text for a specific protocol, yet:

- It **does not authenticate the source**.
- It does not prevent the target tool from executing decoded content as scripts/code.
- It does not replace authorization.
- Shell layers still parse the command string containing the decoder/wrapper.
- Newline, encoding, and command-length limit bugs can still occur.
- It does not prevent data from being logged or leaked.
- It adds parsers and temporary file cleanup if temp files are used.

**When stdin/file transfer is available, you rarely need to embed Base64 payloads inside command source.**

## 47. Remote commands and `sudo` create another context

A command like:

```text
ssh host 'sudo sh -c "..."'
```

can involve the remote shell, sudo policy, a privileged shell, and the final executable.

### Risks

- Adds another command string parsing pass.
- Different `PATH`, `HOME`, or `env_reset`.
- Elevated privileges raise the stakes of any quoting bug.
- Sudo may prompt for a password via terminal.
- Commands allowed in sudoers may differ from expectations.
- User data can be turned into command source inside a privileged shell.

### Safer approaches

- Design a privileged helper receiving data over controlled stdin/files/APIs.
- Restrict sudoers to **specific commands** and allowed arguments.
- Never let users control the `sh -c` snippet.
- In authorized automation, use `sudo -n` if policy fits to avoid interactive prompts.
- Verify identity/permissions inside the actual remote process.
- Never use `sudo` just to bypass quoting or path bugs.

**Privilege escalation is not a quoting fix.**

## 48. PowerShell as local shell: quotes and variable expansion differ from Bash

In local PowerShell:

```powershell
$target = 'lab-host'
$localValue = 'A&B'

# Illustrates only a static remote POSIX command:
ssh -T $target 'printf "%s\n" "$HOME"'
```

A PowerShell single-quoted string usually keeps `$HOME` literal locally so a remote POSIX shell can evaluate it. However, how PowerShell passes native arguments to `ssh` still depends on PowerShell version/argument-passing mode, especially Windows PowerShell 5.1 vs. PowerShell 7.3+.

### Do not do this

```powershell
# Anti-pattern: concatenating data into remote command source.
$command = "printf '%s\n' '$localValue'"
# ssh $target $command
```

If data contains quotes, the remote parser can see unintended code. **Use stdin** for untrusted data.

## 49. PowerShell: avoid `Invoke-Expression` to "fix" SSH quoting

A pattern to avoid:

```powershell
# Do not run arbitrary input:
# Invoke-Expression ("ssh " + $target + " " + $command)
```

`Invoke-Expression` makes **local PowerShell** parse another pass. Then SSH still sends the remote command string for the **remote shell** to parse again.

### Good approach

```powershell
$exe = (Get-Command ssh -CommandType Application).Source
& $exe '-T' 'lab-host' 'pwd'
$rc = $LASTEXITCODE
```

This is a static illustrative command; `Get-Command` only resolves an executable from the current environment and **does not prove the found file is trusted**. In strict automation, specify an official SSH executable and trusted host alias.

For data, use the pipeline/input stream or a remoting API supporting parameterization.

## 50. PowerShell native argument passing across versions

PowerShell 7.3+ has preferences like:

```powershell
$PSNativeCommandArgumentPassing
```

with `Legacy`, `Standard`, and `Windows` modes depending on platform. Windows PowerShell 5.1 has different legacy behavior.

### Implications when calling SSH

- A PowerShell string is not automatically a remote argv object.
- If local native argument passing alters quote characters, the remote string can change.
- PowerShell's `Start-Process -ArgumentList` is **not guaranteed equivalent** to .NET `ProcessStartInfo.ArgumentList`.
- Filenames with embedded quotes/empty strings must be tested on the exact version.
- `--%` stop-parsing does not disable the remote shell parser.
- Calling `cmd.exe /c ssh ...` adds a CMD parser before SSH.

Do not change session-wide preferences as an "SSH safety switch"; specify the protocol explicitly and test the exact deployed path.

## 51. CMD locally: `%VAR%` and caret add another layer

A workflow on Windows might call:

```text
cmd.exe /c
    → ssh.exe
        → remote POSIX shell
```

CMD has its own rules for `%NAME%`, delayed `!NAME!`, caret `^`, quotes, `&`, `|`, and blocks. These characters can be processed **before SSH ever sees the arguments**.

### Practical issues

- `%PATH%` expands in local CMD.
- Carets `^` can be consumed during parsing.
- Commands inside batch files can undergo extra passes via `call`.
- Nested `cmd /c` requires understanding each layer.
- A remote quote meant for `sh` can be kept or stripped unexpectedly by CMD.

**Never try to construct a hybrid dynamic CMD + SSH + Bash command string for arbitrary filenames.** Use PowerShell/.NET APIs and SSH stdin/SFTP or an SSH library with structured channels.

## 52. Windows OpenSSH Server may use PowerShell/CMD

On Windows, OpenSSH Server can be configured with different **default shells**; PowerShell or CMD have syntax distinct from POSIX sh. Configuring `DefaultShell` on Windows OpenSSH is an example of server-side shell selection per Microsoft documentation.

Therefore:

```sh
ssh win-host 'printf "%s\n" "$HOME"'
```

is **not** a portable command for every Windows host.

### How to design

- Confirm the remote OS and server-configured shell.
- For Windows remote PowerShell, use **static** PowerShell syntax, not Bash syntax.
- For Windows CMD, account for `%VAR%`, `!VAR!`, quotes/carets.
- Consider PowerShell Remoting, WinRM/SSH transport, or parameterized management APIs.
- For cross-platform workflows, provide explicit adapters per remote target.

Do not guess the remote shell from whether the client happens to run Bash or PowerShell.

## 53. Remote PowerShell: environment variables differ from POSIX

In PowerShell:

```powershell
$env:USERNAME
$env:USERPROFILE
```

differs from POSIX syntax:

```sh
$HOME
```

If an application sends a static remote command, it must use the **remote shell's** syntax.

### Quoting note

PowerShell single quotes usually yield literal strings while double quotes perform variable interpolation; yet when PowerShell text travels over SSH from Bash/CMD, the **local parser** can still strip quotes before remote PowerShell sees them.

**Quotes intended for remote PowerShell only take effect if they actually arrive at the remote parser as quote characters.**

## 54. PowerShell Remoting has dedicated parameters

In Windows/PowerShell systems with remoting configured and authorized, a **parameterized script block** mechanism can be used instead of concatenating command strings:

```powershell
$value = 'Annual report & notes.csv'

Invoke-Command -ComputerName 'authorized-server' `
    -ScriptBlock {
        param($Text)
        Write-Output $Text
    } `
    -ArgumentList $value
```

### Significance

- `$value` is passed as a **parameter** to the script block, not turned into PowerShell source by string concatenation.
- The script block is controlled by the author.
- `Invoke-Command` uses PowerShell Remoting, **not a standard `ssh remote "..."` invocation**.
- Transport, authentication, session configuration, serialization, and permissions depend on setup.
- `-ComputerName` applies to WinRM contexts; PowerShell versions supporting SSH transport have options like `-HostName` with corresponding constraints.
- Remote cmdlets still have their own parsers/options; validate business inputs.

**Do not enable remoting just to do a lab.** The goal is recognizing interfaces that take parameters **separating code and data**.

## 55. Python subprocess calling SSH: an easily overlooked limit

Python recommends:

```python
subprocess.run([executable, arg1, arg2], shell=False)
```

to avoid a local shell when invoking a native binary directly. That holds **locally**, yet when the executable is `ssh`, arguments after the destination can be **joined by SSH into a remote command string**.

Model example:

```python
subprocess.run([
    "ssh", "lab-host",
    "printf", "%s", user_value
])
```

is **not sufficient to guarantee `user_value` arrives as one intact remote argv**, because argument boundaries can be lost at the SSH/remote shell step.

### Fix at the protocol layer

Keep the remote command static and pass data via stdin:

```python
subprocess.run(
    ["ssh", "-T", "lab-host", "wc -c"],
    input=user_value,
    text=True,
    capture_output=True,
    check=True,
)
```

This is an illustrative pattern for authorized hosts only. `input=` tells Python to write data to SSH's stdin rather than putting data into remote shell source.

## 56. Python: remote call pattern with static command and timeout

A pattern with extra handling:

```python
import subprocess

host = "lab-host"  # Approved static host alias.
payload = "A&B; 'quoted'\nSecond line"

try:
    result = subprocess.run(
        [
            "ssh",
            "-o", "BatchMode=yes",
            "-o", "ConnectTimeout=10",
            "-T",
            host,
            "wc -c",
        ],
        input=payload,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )
except FileNotFoundError:
    print("ssh executable not found")
except subprocess.TimeoutExpired:
    print("Remote invocation exceeded timeout")
else:
    print("ssh exit:", result.returncode)
    if result.returncode == 0:
        print("remote byte count:", result.stdout.strip())
```

### Limitations

- To count **bytes** accurately, use `input=payload.encode("utf-8")` in binary mode instead of relying on default text encoding.
- A timeout does not prove the remote process produced no side effects.
- `ssh` may require pre-configured `known_hosts`, key agent, and policy.
- Never log `payload` if it contains secrets.
- `wc -c` is a remote program; the example only works if the host has the appropriate tool.

**Do not execute this example automatically in lessons.**

## 57. Python: sending bytes without text re-encoding

When byte-for-byte preservation is required:

```python
import subprocess

payload = b"A&B\n\x00C"

result = subprocess.run(
    ["ssh", "-T", "lab-host", "wc -c"],
    input=payload,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    check=False,
    timeout=30,
)

if result.returncode == 0:
    print(result.stdout.decode("ascii", errors="replace"))
```

Preconditions: valid host/account, remote `wc -c` available; data goes through the **stdin pipe**. A NUL byte in the payload **cannot** survive inside a typical shell variable, yet a byte stream can carry it.

This is an educational example about byte protocols, not guidance to send secrets to arbitrary hosts.

## 58. Node.js: `spawn` does not eliminate the remote shell

In Node.js:

```javascript
const { spawn } = require("node:child_process");

const host = "lab-host"; // Trusted host alias.
const child = spawn(
  "ssh",
  ["-T", host, "wc -c"],
  { shell: false, stdio: ["pipe", "pipe", "pipe"] }
);

child.stdout.on("data", chunk => process.stdout.write(chunk));
child.stderr.on("data", chunk => process.stderr.write(chunk));

child.on("error", err => {
  console.error("SSH launch failed:", err.message);
});

child.on("close", (code, signal) => {
  console.log("SSH ended:", { code, signal });
});

child.stdin.end(Buffer.from("A&B\n", "utf8"));
```

### Key points

- `shell:false` avoids a **local shell layer** added by Node.
- SSH still has its own remote command semantics.
- `host` must be validated/allowlisted.
- `stdin.end()` sends data to the remote program and closes the stream.
- Production code must handle stream errors, backpressure, timeouts, and cancellation.
- If the remote program does not read stdin, data may be rejected/error out.
- Check the exit code and do not treat the `close` event as automatic success.

**Never concatenate user input into `"ssh host " + dynamicCommand`.**

## 59. Go/Java/.NET face the exact same boundary

Runtimes like Go `os/exec`, Java `ProcessBuilder`, and .NET `ProcessStartInfo.ArgumentList` can all invoke `ssh` with **proper local argv**. Yet the SSH client may still construct a **remote command string**.

### Model

```text
Go exec.Command("ssh", host, command, userValue)
        ↓
proper local argv
        ↓
SSH creates remote command text
        ↓
remote shell parses
        ↓
userValue may lose boundaries
```

### General solution

- Local executable selected from trusted config.
- **Static** remote command.
- Send data over `stdin`/file transfer.
- If multiple fields are needed, define a JSON/binary protocol with framing and validation.
- Restrict host/account/authorization.
- Distinguish spawn failures, SSH transport failures, and remote command errors.
- Do not treat local `ArgumentList` as proof that the **final argv** stays intact.

This problem belongs to the **remote execution protocol**, not a quirk of Python or Node.js.

## 60. SSH exit status: avoid over-claiming

OpenSSH `ssh` usually returns the **remote command's exit status**; on client/connection errors, it typically uses `255`. Still, do not rely solely on `255` to deduce the exact cause: a remote program can also return that code, or special execution paths can obscure status.

### What to observe

- Local exit status of `ssh`.
- SSH client stderr for auth/host-key/connection errors.
- Remote program stderr (may share the stream depending on channel).
- Whether the remote command actually started.
- Whether failure happened mid-transfer.
- Whether remote side effects may have already occurred.

**Never assume an `ssh` timeout or nonzero exit means the remote machine did nothing.** Reconcile remote state before retrying writes/deploys.

## 61. Pipelines can mask SSH failures

Example:

```sh
ssh lab-host 'some-readonly-command' | grep pattern
```

In many POSIX shells, the default pipeline status reflects the last command (`grep`), hiding the `ssh` status.

### In Bash, when policy permits

```bash
set -o pipefail
ssh -T lab-host 'some-readonly-command' | grep pattern
rc=$?
```

Here `$?` reflects the **pipeline under pipefail**, not each individual stage status. If you need to distinguish an SSH transport error from grep finding "no matching lines", capture individual statuses or split the pipeline into controlled steps.

**Never let `tee`, `cat`, `grep`, or a logger mask nonzero SSH status in CI.**

## 62. Command substitution can also mask errors

A Bash script:

```bash
output=$(ssh -T lab-host 'pwd')
```

can capture remote output as local data. You must check SSH's status:

```bash
if output=$(ssh -T lab-host 'pwd'); then
    printf 'Remote cwd captured\n'
else
    rc=$?
    printf 'SSH failed (rc=%s)\n' "$rc" >&2
    exit "$rc"
fi
```

### Notes

- Command substitution normally strips **trailing newlines** from output.
- Shell variables cannot hold NUL bytes.
- Avoid logging output containing secrets.
- Never run `eval "$output"` or `sh -c "$output"` if output is data.
- `pwd` is a read command, yet `lab-host` must be an authorized host.

Never take a remote string and execute it as shell code merely because it came from a known machine.

## 63. SSH client options differ from remote command options

The command:

```text
ssh [ssh-options] destination [remote-command]
```

has at least two option parsers:

1. The SSH client parses options such as `-o`, `-p`, `-T`, `-n`.
2. The target program parses its own arguments/flags after the remote shell.

User input looking like `-o ...` in the host/SSH-options position can alter client behavior if the interface builds argv poorly. Input looking like `--delete` passed to remote `rsync` can affect the target app if unconstrained.

### Safeguards

- Use a **host allowlist** and code-defined options.
- Never accept raw SSH options from users.
- Keep the executable and command static.
- Guard against option injection in the target application.
- Where APIs support `--` to terminate options, place it accurately per contract; do not assume every client/remote command supports it identically.
- Never turn user paths into shell source.

**Shell injection and option injection are two distinct risk classes.**

## 64. Quoting does not replace remote authorization controls

Even when command text is quoted properly, the remote process can still access resources with the remote account's privileges.

Check:

- What is the remote user/account allowed to do?
- What privileges do `sudo`, capabilities, or Windows tokens hold?
- Are remote cwd and filesystem permissions correct?
- Can the task escape the workspace via `..` or symlinks?
- Might the remote API read a different config based on HOME/PATH?
- Does network policy restrict destinations?
- Could data be logged on the client, server, shell history, or application?

**Proper quoting is not a sandbox, does not prove the remote host is trustworthy, and does not grant authorization.**

## 65. Quoting errors vs. data-transfer errors must be separated

| Symptom | Which layer might it be at? | How to check |
| --- | --- | --- |
| `$HOME` prints local path. | Local shell expansion. | Compare local single/double quotes; print local argv in an offline lab. |
| `$HOME` prints literally. | No remote expansion or remote is not a POSIX shell. | Check remote shell/static command. |
| Filename with spaces splits. | Quotes consumed before remote shell. | Stop string concatenation; use stdin/file/API. |
| Input containing `'` breaks command. | Local data embedded inside remote single-quoted source. | Identify code/data boundary. |
| `*.txt` matches local files. | Local globbing before SSH. | Inspect local quoting. |
| `*.txt` matches remote files. | Remote globbing. | Inspect remote cwd and shell. |
| `ssh -n` fails to send payload. | SSH stdin redirected from null. | Use `-T` without `-n` for pipes. |
| JSON/binary is corrupted. | PTY/newline/encoding/text parser. | Use a non-PTY byte stream and clear protocol. |
| Code works in local `sh -c` yet fails remotely. | Additional remote shell parse pass. | Map all layers and inspect data channel. |
| PowerShell local literal yet remote Bash expands. | Two shells expanding at different times. | Note parser and literal quotes reaching each layer. |
| CMD `%VAR%` changes before SSH. | Local CMD percent expansion. | Avoid dynamic CMD command strings. |
| Windows remote does not understand `$HOME`. | Remote shell is PowerShell/CMD. | Confirm DefaultShell/OS. |
| `ssh` returns `255`. | Connection/client error or remote exit status. | Check stderr, host auth, and lifecycle. |
| Job reports `0` despite SSH failure. | Pipeline/logger masked status. | Capture SSH status before processing output. |
| Remote `java` differs from interactive. | Different PATH/startup context. | `command -v` and version in the remote invocation. |
| `scp` quoting differs from old docs. | SFTP vs. legacy SCP mode. | Check OpenSSH version and protocol mode. |
| `sudo` over SSH asks for password. | Remote authentication/policy. | Use authorized roles/commands; never disable auth. |
| Right host, wrong tool. | PATH/symlink/remote executable lookup. | Pin executable and verify trusted source. |
| Retry after timeout duplicates operation. | Missing idempotency/reconciliation. | Check remote state before retrying. |
| Remote text becomes local command. | Using `eval`/`sh -c` on remote output. | Parse output as data, never execute it. |

## 66. Lab 1 — Simulating two shell layers completely offline

In a local POSIX shell:

```sh
payload="A&B; 'quoted'"

sh -c 'printf "child received: <%s>\n" "$1"' local-simulation "$payload"
```

### Explanation

- The parent shell passes `$payload` as one argument.
- The child shell receives a **static** script via `-c`.
- Inside the child script, `$1` is a **data value**.
- `"$1"` preserves one argument to `printf`.
- `&`, `;`, and quotes do not become command separators because they are **not inside the child's shell source**.

**This models a parameterized interface**, without an SSH client. It illustrates what a structured remoting API does well; **do not assume an SSH remote command preserves `$1` identically just because local `ssh` accepts multiple argv items**.

## 67. Lab 2 — Printing a command text without executing it

In Bash:

```bash
data="O'Reilly & team"

remote_text="printf '%s\n' '$data'"

printf 'Constructed text:\n%s\n' "$remote_text"
```

### Questions

- Why is this string not a safe remote command?
- Does the command execute any text other than the two static `printf` calls?
- What is the right way if you want to send `data` to a remote program?

**Answer:** The quote inside `data` breaks remote source boundaries; the example only **prints the string** and never executes it. When sending data, use stdin/files/protocols. Never run `eval "$remote_text"` or `ssh host "$remote_text"` with arbitrary input.

## 68. Lab 3 — Preserving bytes through a local pipe

With no network:

```sh
value="A&B; 'quoted'"
printf '%s' "$value" | wc -c
```

Compared to:

```sh
printf '%s\n' "$value" | wc -c
```

### Expected

The second command typically counts **one more byte** because it adds a newline. Exact byte count also depends on encoding for Unicode text.

### Lesson

SSH can use this exact kind of byte stream if the remote program reads stdin. Shell quoting **does not need to touch** bytes flowing inside stdin.

## 69. Lab 4 — Local and child variable expansion

In a POSIX shell:

```sh
HOME_FOR_LAB='/local/fake-home'
export HOME_FOR_LAB

sh -c 'printf "child env: <%s>\n" "$HOME_FOR_LAB"'

sh -c 'printf "literal: <%s>\n" "$1"' demo '$HOME_FOR_LAB'
```

The first command prints the variable value inherited by the child in its environment. The second prints **literal `$HOME_FOR_LAB`** because that string was passed into `$1` as data.

### Equivalent reasoning

An SSH remote host can receive command text containing literal `$HOME` and expand it against the remote environment. Yet if the local shell expands `$HOME` first, the remote shell never gets a chance to pick its own value from that variable.

No real host connection is needed to understand the rule.

## 70. Lab 5 — Identifying parse layers in a table

Analyze these commands **on paper only**, assuming local Bash and a remote POSIX shell:

| Example | Where does the key expansion happen? |
| --- | --- |
| `ssh host 'printf "%s\n" "$HOME"'` | Remote `$HOME`. |
| `ssh host "printf '%s\n' '$HOME'"` | Local `$HOME`, then remote parses the command string. |
| `ssh host 'ls *.txt'` | Remote globbing. |
| `ssh host ls *.txt` | Local globbing if matches exist before SSH; then remote can parse text. |
| `printf '%s' "$x" \| ssh -T host 'wc -c'` | Local expands x as data to printf; remote `wc` reads bytes. |
| `ssh -n host 'wc -c' < input.txt` | `-n` stops SSH stdin from streaming the file as expected. |

**Lesson:** Read quotes per parser, rather than slapping a generic label "escaped" on a string.

## 71. Lab 6 — Testing edge-case characters offline with an argv observer

On a machine with Python, this is **illustrative code to understand direct argv**, no SSH needed:

```python
import json
import subprocess
import sys

values = [
    "",
    "two words",
    "O'Reilly",
    'double "quote"',
    "A&B;C",
    "$HOME",
    "%PATH%",
    "Vietnamese filename",
    "line1\nline2",
]

probe = "import sys,json; print(json.dumps(sys.argv[1:],ensure_ascii=False))"

result = subprocess.run(
    [sys.executable, "-c", probe, *values],
    capture_output=True,
    text=True,
    check=True,
    shell=False,
)

print(result.stdout)
```

### Mandatory note

The command above preserves distinct arguments for a **direct native Python process**. If you replace `sys.executable` with `ssh` and add a remote command, you cannot assume those boundaries survive the remote shell.

**Do not test SSH remote argv by concatenating payloads into source and running them on unfamiliar machines.**

## 72. Lab 7 — Designing a stdin protocol

An application needs to send these fields to a remote service:

```text
report_id = "2026-12"
file_name = "Annual report & notes.csv"
mode = "validate"
```

### Sound design

1. Choose a **fixed** remote executable/service.
2. Build a schema-compliant JSON object on the client using a JSON serializer.
3. Send JSON bytes over stdin or file upload.
4. Remote program parses JSON as data.
5. Validate `mode` against an enum, `report_id` against the contract, and paths within an allowed root.
6. Return a JSON response with status; caller checks SSH/transport exit code separately.
7. Never use JSON fields to dynamically construct `sh -c`.
8. Enforce payload size limits and encoding.

**Question:** Should the JSON object be dropped straight into `ssh host "tool '$json'"`?

**Answer:** No. That reintroduces nested quoting bugs. JSON should travel over a **data channel**.

## 73. Lab 8 — Simulating "SSH failure" vs. "remote failure"

Suppose a system observes:

```text
Attempt 1: ssh exit 255, connection message
Attempt 2: ssh exit 2, remote tool reports invalid input
Attempt 3: ssh exit 0, remote tool reports success
```

### Analysis

- Attempt 1: diagnose SSH/connection/command status; uncertain whether remote side effects happened if the link dropped mid-task.
- Attempt 2: likely a remote application error; check the tool contract and do not auto-retry invalid input.
- Attempt 3: success status, yet for important write operations still verify postconditions.

**Never auto-retry every nonzero exit code.** Remote execution might have updated state even if the caller never received the response.

## 74. Lab 9 — Simulating POSIX/PowerShell/CMD parser matrix

Given data:

```text
A&B
O'Reilly
%PATH%
$HOME
line1<newline>line2
```

Fill in:

| Data | POSIX shell source | CMD source | PowerShell source |
| --- | --- | --- | --- |
| `A&B` | Can be an operator if not kept as data. | `&` can separate commands. | `&` has special syntactic role. |
| `O'Reilly` | `'` can open/close quotes. | `'` generally lacks POSIX quoting meaning. | `'` acts as a string delimiter. |
| `%PATH%` | Usually literal text in POSIX source. | Subject to variable expansion. | Usually literal text; not `$env:Path` syntax. |
| `$HOME` | Subject to variable expansion. | Generally does not use `$` to expand env. | `$HOME` is PowerShell variable syntax. |
| Newline | Can terminate a command. | Has its own command text semantics. | Can act as a statement separator depending on context. |

**Conclusion:** There is no single escaping function shared by all three parsers. Whenever possible, avoid building source text from data.

## 75. Lab 10 — Separating file upload from running commands

Scenario A: You want to send a CSV file containing quotes, newlines, and `&` to a remote processing application.

**Good approach:** SFTP/file transfer to a controlled path, then invoke a static remote command reading the file from a server/application-configured path, or stream bytes via stdin.

Scenario B: You want to execute a team-reviewed deployment script on an authorized machine.

**Appropriate approach:** Deploy the script in a controlled manner and invoke a fixed executable/script path; log version, host, and status; if streamed via SSH stdin, remember it is **trusted source code**, not data.

Scenario C: You receive an arbitrary user-submitted shell script and want to "syntax-check" it on a production server.

**Do not do:** Run user scripts through `ssh host 'sh -s'` on production. Use a sandbox or parser/static validator in an environment designed for untrusted code.

## 76. Diagnostic workflow for quoting bugs

A workflow can proceed in order:

1. **Map every layer**: local shell, tool launcher, SSH, remote shell, wrappers, executable.
2. Identify the **command source** of each layer, not just the original app string.
3. Identify where data begins and whether it gets embedded into source anywhere.
4. Measure the calling program's local argv with an offline observer when needed.
5. Confirm remote OS/default shell and forced-command/subsystem policy.
6. If a static remote command still fails, check auth, host key, `PATH`, cwd, and identity.
7. If only inputs with quotes/newlines fail, **change the data channel** instead of stacking backslashes.
8. For file copies, check `scp` SFTP/legacy mode and path semantics.
9. Check stdin, `-n`, `-T`, PTY, encoding, and EOF.
10. Capture SSH exit status **before** logging/grep/cleanup.
11. Check remote tool status and output contract separately.
12. For writes, verify state before retrying.
13. Test on authorized hosts with harmless data.
14. Document assumptions about shells, client versions, and protocols.

**Never use `set -x` or verbose logs with real secrets** just to inspect command lines, as they can print sensitive data.

## 77. Common mistakes

| Mistake | Why it is wrong | Alternative |
| --- | --- | --- |
| Seeing the local command quoted and concluding remote argv is right. | Local quotes are consumed; SSH can join the remote string. | Separate data via stdin/file/API. |
| Using local `$HOME` to describe a remote path. | Variable expands on the wrong machine. | Static remote code with remote variables or remote config. |
| Interpolating a path with spaces into an SSH command. | Remote shell splits words or parses metacharacters. | File transfer/data protocol. |
| Putting simple single quotes around arbitrary input. | Input containing `'` breaks quotes. | Do not embed input in shell source. |
| Using Bash quoting against Windows remote CMD. | Different parser. | Confirm remote shell and platform-appropriate API. |
| Adding `sh -c` to "fix quoting". | Adds another parser and injection surface. | Remove unnecessary shell layers. |
| Using `eval` to execute remote output. | Turns remote data into local code. | Parse text/JSON as data. |
| Using `Invoke-Expression` for SSH commands. | Local PowerShell parses an extra pass. | Direct native invocation + stdin. |
| Trusting a Python SSH argv list to preserve remote argv. | SSH remote exec sends a command string. | Static remote command. |
| Adding `ssh -n` when piping a payload. | SSH ignores piped stdin. | Use `-T` without `-n` when sending payloads. |
| Using `ssh -tt` for JSON/binary. | PTY can transform the stream. | Do not allocate PTY for data protocols. |
| Using `sh -s` to send untrusted files. | Content executes as a script. | Data parser/file transfer. |
| Treating Base64 as injection protection. | Decoded text can still be eval'd; parser still exists. | Data channel and validation. |
| Using `StrictHostKeyChecking=no` on SSH errors. | Skips host authentication. | Configure trusted host keys. |
| Allowing arbitrary user SSH hosts/options. | Bypasses authorization/routing policy. | Host alias allowlist. |
| Concluding the remote script never ran because SSH returned 255. | Connection might fail after side effects. | Reconcile remote state before retrying. |
| Parsing `ls` for arbitrary filenames. | Breaks on newlines/escapes and globs. | SFTP or file enumeration APIs. |
| Using `scp -O` unconditionally. | Switches to legacy mode with different parsing. | Verify version/mode and intent. |
| Assuming remote PATH matches local terminal. | Shell startup/identity differ. | Measure actual remote process. |
| Printing full remote environment to CI logs. | Leaks secrets/internal data. | Log only redacted metadata. |
| Using `sudo sh -c` with dynamic data. | Privileged parser adds dangerous layer. | Low-privilege helper, static code, separate data. |
| Using SSH quoting to enforce file permissions. | Quoting is not authorization/sandbox. | ACLs/UIDs/sandboxing and path validation. |

## 78. Self-check exercises

### Exercise 1 — Number of layers

**Question:** How many shell parsing layers typically exist in `Bash → ssh → remote sh → program`?

**Answer:** At least **local Bash and remote sh**, not counting the program's own parser; adding `sh -c` introduces yet another shell layer.

### Exercise 2 — Local quotes

**Question:** Do the outer single quotes in `ssh host 'echo "$HOME"'` arrive on the remote host as that outer pair of quotes?

**Answer:** No. The local shell uses the outer quotes for word grouping and strips them while building argv. The remote command content is `echo "$HOME"`.

### Exercise 3 — Remote `$HOME`

**Question:** In the example above, where is `$HOME` expanded?

**Answer:** In the remote POSIX shell, if the remote side executes that command text under POSIX semantics.

### Exercise 4 — Local `$HOME`

**Question:** In `ssh host "echo '$HOME'"`, where is `$HOME` expanded when run from Bash?

**Answer:** Local Bash expands `$HOME` inside local double quotes before SSH runs, and then the remote shell parses the resulting string.

### Exercise 5 — SSH argv

**Question:** Does `subprocess.run(["ssh",host,tool,data],shell=False)` guarantee `data` becomes one exact remote argv?

**Answer:** No. Local argv has boundaries, yet SSH can concatenate remote command arguments into a string for the remote shell to parse.

### Exercise 6 — Stdin

**Question:** Why is passing data via stdin helpful?

**Answer:** Data is not embedded into remote shell source; the remote process reads bytes per an explicit protocol.

### Exercise 7 — `-T`

**Question:** What does `ssh -T` do?

**Answer:** Disables PTY allocation in the SSH client; it does not disable remote shell parsing.

### Exercise 8 — `-n`

**Question:** Should you use `ssh -n` when piping a CSV via stdin?

**Answer:** No, because `-n` stops SSH from reading stdin from the pipe as intended.

### Exercise 9 — `printf`

**Question:** Why use `printf '%s' "$value"` instead of `printf "$value"`?

**Answer:** The first keeps the format string static, preventing data from acting as a printf format string.

### Exercise 10 — `sh -s`

**Question:** Is feeding untrusted text into `ssh host 'sh -s'` a safe way to transmit data?

**Answer:** No. Remote `sh` reads the text as shell source code.

### Exercise 11 — `scp`

**Question:** Why might an old SCP remote path quoting example fail on modern OpenSSH?

**Answer:** Modern SCP can use the SFTP protocol by default, unlike legacy SCP mode with remote shell semantics.

### Exercise 12 — `sftp`

**Question:** Does SFTP eliminate all client-side path escaping concerns?

**Answer:** No. The SFTP client/batch commands still have their own parser; path-as-data APIs reduce errors.

### Exercise 13 — Remote shell

**Question:** Is a Windows SSH server guaranteed to use Bash?

**Answer:** No. Windows OpenSSH Server can be configured with PowerShell/CMD or another program as its default shell.

### Exercise 14 — Local PowerShell

**Question:** Is `Invoke-Expression` a proper way to fix remote quoting?

**Answer:** No. It makes local PowerShell parse another pass, increasing risk.

### Exercise 15 — CMD

**Question:** Why can `%PATH%` change before SSH runs when invoked from CMD?

**Answer:** CMD performs percent-variable expansion at the local layer.

### Exercise 16 — Quoting

**Question:** Is there a single shell-escape function that works across Bash, CMD, PowerShell, and arbitrary SSH hops?

**Answer:** No. Each parser differs and strings can be re-parsed at multiple stages.

### Exercise 17 — `eval`

**Question:** Why is `eval "$remote_output"` dangerous?

**Answer:** It turns output meant to be data into shell source on the local machine.

### Exercise 18 — Globbing

**Question:** Where can `ssh host ls *.txt` expand its wildcard?

**Answer:** In the local shell before SSH if the glob matches under local shell rules; the remote shell can further process the resulting command string.

### Exercise 19 — Remote glob

**Question:** Where does `ssh host 'ls *.txt'` typically expand its wildcard?

**Answer:** In the remote shell within remote cwd, if the shell supports globbing.

### Exercise 20 — Environment

**Question:** Does local `export VAR=value` automatically pass `VAR` to a remote command?

**Answer:** No. You need configuration/forwarding permitted by client and server, or a separate data channel.

### Exercise 21 — PATH

**Question:** Why can remote `java -version` differ from an interactive SSH session?

**Answer:** Noninteractive shells have different startup files/PATH/version manager behavior.

### Exercise 22 — Host key

**Question:** Does disabling host-key checking fix remote quoting?

**Answer:** No. It weakens host authentication security without altering parsing.

### Exercise 23 — SSH status

**Question:** Does `ssh` returning `255` prove the remote machine modified no data?

**Answer:** No. It may be a connection failure with no certainty about whether side effects already occurred.

### Exercise 24 — PowerShell Remoting

**Question:** What is the advantage of `Invoke-Command -ScriptBlock {param($x)...} -ArgumentList $x`?

**Answer:** Separates data parameters from script block source via the remoting interface rather than concatenating data into a PowerShell command string.

### Exercise 25 — Base64

**Question:** Does Base64-encoding data before inserting it into a command string guarantee safety?

**Answer:** No. It only changes data representation and eliminates neither parsers, privileges, nor eval risk after decoding.

### Exercise 26 — `sudo sh -c`

**Question:** Why does `ssh host 'sudo sh -c ...'` deserve extra scrutiny?

**Answer:** It adds a shell parser in a potentially privileged context; dynamic data must never enter its source.

### Exercise 27 — Multiple hops

**Question:** If a command passes through `local Bash → ssh gateway → sh -c → ssh target → remote shell`, is quoting simpler?

**Answer:** No. More parsers/hops increase the chance of losing boundaries; consider `ProxyJump`/SSH config or data-passing APIs instead of nested command strings.

### Exercise 28 — Remote identity

**Question:** Does proper quoting confine the remote process to `$HOME`?

**Answer:** No. Remote account/OS permissions and path policies enforce access boundaries.

## 79. Pre-execution checklist for remote commands

- [ ] Confirmed authorization to act on the chosen host/account?
- [ ] Verified host identity via trusted SSH host key/`known_hosts`?
- [ ] Used a host alias allowlist without allowing arbitrary user `ssh -o` options?
- [ ] Mapped local shell, SSH client, remote shell, wrappers, and final executable?
- [ ] Confirmed remote OS and remote default shell?
- [ ] Checked forced-command/restricted-shell/subsystem policies?
- [ ] Verified whether local shell is Bash/Zsh/PowerShell/CMD?
- [ ] Distinguished consumed local quotes from literal transmitted quotes?
- [ ] Verified `$HOME`, `$PATH`, `%VAR%`, `$env:VAR` expand on the right machine?
- [ ] Avoided concatenating untrusted input into remote command strings?
- [ ] Kept the remote command **static** wherever possible?
- [ ] Used SSH stdin/SFTP/APIs when data is required?
- [ ] If sending a script via `sh -s`, ensured the script is reviewed/trusted?
- [ ] Avoided mixing script source and payload on the same stdin without framing?
- [ ] If using `ssh -T`, understood it only disables PTY?
- [ ] If sending a stdin payload, avoided `ssh -n`?
- [ ] If stdin is unneeded, stopped SSH from consuming a parent loop's input?
- [ ] Avoided PTY when sending JSON/binary?
- [ ] Controlled text encoding, newlines, empty strings, and Unicode?
- [ ] Avoided passing NUL-containing data in shell variables?
- [ ] Avoided `echo`/dynamic `printf` format strings altering data?
- [ ] Picked a version-appropriate file transfer protocol when only copying files?
- [ ] For `scp`, checked SFTP vs. legacy mode?
- [ ] For `sftp`, checked client-side parser/path quoting?
- [ ] For `rsync`, checked versions and option side effects?
- [ ] Avoided `eval`, `Invoke-Expression`, dynamic `sh -c`, dynamic `cmd /c`?
- [ ] Eliminated unnecessary nested parser layers?
- [ ] For Windows servers, checked DefaultShell/PowerShell/CMD?
- [ ] Checked PATH/cwd/tool version inside an **actual remote invocation**?
- [ ] If forwarding environment, checked client/server policy for that variable name?
- [ ] Restricted secrets from environment, argv, and logs?
- [ ] Used least-privilege accounts and permissions without abusing `sudo`?
- [ ] Distinguished SSH transport failures from remote exit statuses?
- [ ] Captured status before pipelines/tee/cleanup that could mask errors?
- [ ] Configured timeouts and avoided retrying writes before reconciling state?
- [ ] Tested a matrix covering spaces, quotes, `%`, `!`, `$`, `&`, `|`, `;`, and newlines?
- [ ] Verified offline with an argv observer/`printf` before touching hosts?
- [ ] Never used production hosts to test unvetted input?
- [ ] Documented shell/client/server versions and protocol assumptions?

## 80. References

Official documentation to verify against **exact versions and operating systems**:

1. [OpenSSH manual — `ssh(1)`](https://man.openbsd.org/ssh): remote commands, `-n`, `-T`, `-t`, options, and exit status.
2. [OpenSSH manual — `ssh_config(5)`](https://man.openbsd.org/ssh_config): client config, `SendEnv`, `SetEnv`, host aliases, and trust policy.
3. [OpenSSH manual — `sshd_config(5)`](https://man.openbsd.org/sshd_config): server restrictions, `AcceptEnv`, forced commands, and authentication policies.
4. [OpenSSH manual — `scp(1)`](https://man.openbsd.org/scp): SFTP default in modern releases and legacy SCP mode.
5. [OpenSSH manual — `sftp(1)`](https://man.openbsd.org/sftp): SFTP commands, quoting, and batch operations.
6. [OpenSSH manual — `sftp-server(8)`](https://man.openbsd.org/sftp-server): file transfer subsystem.
7. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): quoting, expansions, tokenization, and command execution.
8. [GNU Bash Manual](https://www.gnu.org/software/bash/manual/): quoting, parameter expansion, pipelines, and command substitution.
9. [Microsoft Learn — PowerShell `about_Parsing`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing): PowerShell parser and native argument passing.
10. [Microsoft Learn — Windows OpenSSH DefaultShell](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh-server-configuration): server configuration and shell selection.
11. [Microsoft Learn — `Invoke-Command`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/invoke-command): parameterized remoting script blocks.
12. [Python documentation — `subprocess`](https://docs.python.org/3/library/subprocess.html): local argv, stdin, stdout/stderr, timeouts, and status.
13. [Node.js documentation — `child_process`](https://nodejs.org/api/child_process.html): spawn, native args, and streams.
14. [rsync manual](https://download.samba.org/pub/rsync/rsync.1): remote shell handling and `--secluded-args`.
15. [OWASP — OS Command Injection Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html): code/data separation and input safety.

**Limitations:** This is a conceptual model for OpenSSH and common shells, not a contract covering every SSH implementation, remote command wrapper, restricted shell, OS, and version. For file transfer, PowerShell remoting, or deployment tools with dedicated protocols, prioritize the target tool's documentation. Never run commands that connect to or modify data on a remote machine without authorization and clear verification of host key, account, and impact.

## 81. Summary

**Multi-layer quoting is the problem of identifying parser boundaries and when data turns into syntax.** Local Bash, PowerShell, or CMD can expand variables, strip quotes, or transform strings before SSH is invoked. The SSH client can then join remote command arguments into a **command string**, and the remote shell parses it according to the **remote machine's** rules and environment. Adding `sh -c`, `cmd /c`, `sudo sh -c`, batch wrappers, or multiple SSH hops adds further parsing passes.

A command like `ssh host 'printf "%s\n" "$HOME"'` illustrates preserving literal `$HOME` through the local shell for **remote** expansion; using local double quotes can cause **local** expansion first. Still, understanding that does not mean you should embed **arbitrary data** into remote shell source and try to count how many quotes to escape. For user data, filenames, CI values, or API inputs, the durable approach is a **static remote command + stdin/file/SFTP or a parameterized remoting API**.

When implementing automation, distinguish `ssh -T` from `ssh -n`, verify the real remote shell and startup environment, check host keys and executable/path/permissions, capture exit status before pipelines, and reconcile state after timeouts before retrying. Test all quoting logic offline using harmless data first, connecting only to authorized hosts when necessary. **The fewer layers that convert data into command source, the safer, more testable, and more maintainable your remote workflows will be.**
