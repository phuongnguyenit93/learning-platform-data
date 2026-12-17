# Reviewing Paths and the Actual Program Executed

A pull request changes only two lines:

~~~bash
tool=reporter
"$tool" --input "$file"
~~~

The author explains: "Quoted the paths, so it's safe." Yet the reviewer still needs to ask: Which directory is `reporter` located in? Does the shell have an alias or function with the same name? Does `PATH` include a directory writable by others? Which working directory is `$file` relative to? Is `reporter` an executable, a shell script, a symlink, or a shim? When it runs, does it invoke an unintended interpreter or plugin? And if `$file` begins with `-`, will the tool interpret it as a filename or an option?

The lesson **"Reviewing Paths and the Actual Program Executed"** belongs to the **Script Review** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module aims to master the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; write scripts, control processes, configure PATH, and distinguish Bash from PowerShell for safe, testable automation. This lesson turns that knowledge into a **code review workflow usable in pull requests**, catching wrong paths, wrong binaries, wrong execution contexts, and security risks.

**After this lesson, you can:**

- Trace a command in a script from **source text → shell command resolution → executable path → actual process/runtime**.
- Distinguish executables resolved via `PATH`, aliases, functions, builtins, cmdlets, batch wrappers, symlinks, or version-manager shims.
- Audit **program paths**, **data paths**, **working directory**, and **process identity/permissions** together rather than lumping everything into a single "path" variable.
- Evaluate argument passing in Bash, POSIX `sh`, PowerShell, CMD/batch, Python, and build/CI tools.
- Spot common pitfalls: unquoted expansions, `eval`/`Invoke-Expression`, option injection, globbing, PATH hijacking, path traversal, symlink races, and false environment assumptions.
- Write review comments with **evidence, impact, reproduction conditions, minimal proposed fix, and regression tests**.
- Distinguish what is knowable from **static code review** from what must be verified in the **runtime/deployment environment**.
- Design safe sandbox tests and pre-merge checklists without requiring execution of suspect files or altering system configuration.

**Practice rule:** "Before" snippets illustrate **error-prone patterns for reading and commenting**, not instructions to run on real systems. "After" snippets are only solutions under stated assumptions; reviewers must still verify CLI contracts, shell versions, file permissions, and deployment environments. Never run an untrusted executable merely to query `--version`.

## 1. Goal of the review: verify *what* will run and *where*

Code review does not stop at proving a script line is syntactically valid. The goal is to answer at least four questions in the **exact intended deployment context**:

1. **How does the shell interpret the command word?** Alias/function/builtin/cmdlet/script/native executable?
2. **When resolving files, which path takes precedence?** Search path, current directory, file extension, cache, launcher rules?
3. **What does that file do next?** Native binary, script with shebang, wrapper, symlink, shim, runtime launcher, or plugin-loading tool?
4. **What is the effect of the call?** Are arguments preserved, which resources can the app read/write, and are status and output checked?

### 1.1. "A file with the same name exists" is not enough

Seeing `/usr/bin/reporter` on a reviewer's personal machine does not prove the CI job has that path, or that Bash in CI picks it when another executable appears earlier in PATH.

### 1.2. "The name is quoted" is not enough

`"$tool"` keeps the command word from Bash word splitting/globbing; yet if `tool=reporter`, Bash still has to resolve `reporter`, possibly via PATH or shell mechanisms. Quoting does not make a binary trustworthy.

### 1.3. "The version is right" is not enough

A shim can print the right version while picking a different runtime/plugin per project; two different executables can share the same version string. Collect path, provenance, and runtime/process evidence when required by the use case.

### 1.4. "Process exited 0" is not enough

A program can succeed yet write the wrong file due to cwd, globs, symlinks, or mistaken flags. Reviews must require **assertions on business outcomes**, not exit codes alone.

### 1.5. "It works on my machine" is not enough

Interactive shells can load profiles, aliases, and venvs, whereas services or CI run non-interactively with different environments. Verify target environments via authorized deployment sources rather than inferring from a workstation.

### 1.6. Review conclusions should state confidence levels

Distinguish `OBSERVED` (verified evidence), `INFERRED` (consequence of parser semantics), `NEEDS_RUNTIME_VERIFICATION` (must be run in an authorized environment), and `BLOCKED` (missing permissions/docs/source). Never present guesses as facts.

## 2. Seven-layer diagram of a script invocation

~~~text
  1. Code source / input data
             |
             v
  2. Shell parser + quoting + expansion
             |
             v
  3. Command discovery: alias/function/builtin/file?
             |
             v
  4. PATH search / PATHEXT / hash / launcher
             |
             v
  5. File identity: executable/script/shim/link
             |
             v
  6. OS process + interpreter + argv + environment
             |
             v
  7. Application I/O + permissions + actual side effects
~~~

This is an **inspection model**, not a single universal algorithm across all shells. Bash, POSIX `sh`, PowerShell, CMD, and process launch APIs resolve commands differently.

### 2.1. Layer 1: command source and data

Reviewing a literal command differs from reviewing a string built from a pull-request title, user filename, or untrusted environment. If data enters `eval`, `bash -c`, or `Invoke-Expression`, the code/data boundary shifts.

### 2.2. Layer 2: shell parsing

Spaces, quotes, `*`, `?`, `$`, `%`, `!`, `&`, or `|` have semantics dependent on the shell and source position. Tests must use the exact shell required by the script rather than applying Bash escape rules to CMD.

### 2.3. Layer 3: command type

`type` in Bash may report a function/alias, while PowerShell `Get-Command` may report a cmdlet/module. Static review should not jump straight from command word to PATH lookup.

### 2.4. Layer 4: environment-based lookup

PATH belongs to the process and is ordered; some shells cache lookups; Windows uses PATHEXT and launcher-specific rules. Never assume PATH in a reviewer's terminal matches CI/service PATH.

### 2.5. Layer 5: candidate file

The resolved file might be a symlink to another version, a script with shebang `#!/usr/bin/env python3`, a batch wrapper, or a shim selecting based on project cwd. Inspect file provenance and chain whenever it affects the outcome.

### 2.6. Layer 6: executing process

Python `sys.executable`, Node `process.execPath`, JVM executable, process image, and interpreter arguments provide runtime evidence. Collect this only after the executable is verified and authorized to run; already-running processes may not pick up a new PATH.

### 2.7. Layer 7: file access and business logic

Preserving an argument does not prevent option injection, path traversal, or unauthorized file access. Reviews must separate **argument boundaries**, **CLI semantics**, **filesystem identity**, and **authorization**.

### 2.8. Expected output table for each layer

| Layer | Review question | Suggested evidence |
| --- | --- | --- |
| Source | Who controls the value? | Diff, input contract, schema |
| Shell parser | Is data reparsed as code? | Script syntax, flags, interpolation |
| Command type | Alias/function/builtin/file? | `type`/`Get-Command` in the right shell |
| Lookup | Which PATH, which order, any cache? | Process environment, tool discovery |
| File | Real path, owner, symlink, version? | Metadata/provenance/package manifest |
| Process | Which interpreter/argv/env? | Approved runtime diagnostics |
| Side effect | Which file read/written, what result? | Sandbox test, exit status, output assertions |

## 3. Workflow for reading a pull request: from diff to evidence

Do not start by running the script. **Read the data flow** and list the author's assumptions.

### 3.1. Identify the entrypoint

A script may be invoked via `bash script.sh`, `./script.sh`, `sh script.sh`, `pwsh -File ...`, `cmd /c ...`, a CI job, an IDE task, or a service unit. The entry point determines shell, cwd, environment, and user.

### 3.2. Highlight every external command

Examine each call to `git`, `python`, `tar`, `curl`, `docker`, `kubectl`, `node`, or internal tools. For each name, note: fixed or input-derived, explicit path or bare name, shadowable or not, and what side effects the command has.

### 3.3. Highlight every value treated as a path

Identify `input`, `output`, `config`, `working_dir`, `cache_dir`, `temp_dir`, `log_path`, and `executable`. Distinguish **binary paths** from **user data paths**: trust constraints, permissions, and validation strategies differ.

### 3.4. Trace backward to path origin

A path may come from CLI args, env, config, hardcoded literals, command substitution, globs, repo root, current directory, or tool-generated output. Find where paths are normalized, trimmed, split, or concatenated into shell source.

### 3.5. Trace forward to actual operations

A path passed to `stat` differs from `rm`, `cp`, `chmod`, or a CLI with `--output`. Write/delete operations demand stricter review, especially under elevated privileges.

### 3.6. Turn assumptions into verifiable checks

For instance, if the author writes "`git` is the installed system Git", ask whether the binary resolved in CI matches. "`$PWD` is always the project root": test running from a different cwd. "`$file` is quoted so the CLI will open it": test a filename starting with `-`.

### 3.7. Tie severity to impact, not syntax strangeness

A missing quote in a script merely printing test filenames may be low severity; the same bug in a job deleting production backups can be critical. Consider trust boundaries, process privileges, exploitability, and scale of side effects.

### 3.8. Reviewer note template

~~~text
File/line: <path:line>
Observation: <current code and verified facts>
Risk: <specific condition causing wrong file/binary/argv/permissions>
Proposed change: <correct interface or minimal scoped fix>
Regression test: <scenario proving the bug does not recur>
Open question: <item needing CI/runtime verification>
~~~

Do not vaguely ask the author to "escape all characters". Recommendations must name **which parser**, **which boundary**, and **which test case**.

## 4. Threat model: who controls PATH, executables, and paths?

Reviewers must understand input flows and privilege levels rather than judging safety by quotes alone.

### 4.1. Sources controlling command names

- **Reviewed code:** a literal `/usr/bin/python3` has a narrower selection surface than a request-derived name.
- **Process environment:** `PATH` can be shaped by parents, profiles, container images, CI runners, and operators.
- **Working directory:** the current directory can be chosen by users or build systems; do not assume it is trusted.
- **User input:** external command names, paths, or filenames must never directly act as executable selectors.
- **Third-party tool output:** file lists, JSON, env, or command substitution remain untrusted data when sourced externally.

### 4.2. Privileges determine consequence severity

A read-only report task running as a normal user has a different impact from a backup job running as root, a Windows service account, a build agent holding deploy keys, or a CI workflow with write tokens. If external input can alter the executable of a privileged process, that is a top review priority.

### 4.3. Path hijacking is a condition, not an automatic label

~~~text
PATH=/home/shared/bin:/usr/bin:/bin
Command=backup
Candidate #1=/home/shared/bin/backup
Candidate #2=/usr/bin/backup
~~~

This is a hypothetical situation. Risk arises if the leading directory is writable by an untrusted party and the lookup actually picks the file there. Verify permissions, owner, and process identity; do not conclude a system is compromised just from seeing the name "shared".

### 4.4. User-chosen filenames carry other risks

`../../private/config` can cause path traversal even when passed via filesystem APIs without a shell. `-o` can be parsed by the target CLI as an option; `*.json` can be globbed by shell or tool. A name containing a semicolon inside a properly quoted Bash variable **does not automatically** become a shell control operator.

### 4.5. Trust limits of absolute paths

An absolute path to a binary eliminates one form of PATH search ambiguity, yet still requires checking symlink targets, writable parent directories, file replacement, and dynamic library searches. It does not prove publisher or integrity on its own.

### 4.6. Avoid "fixing" by raising privileges

If a script fails to open a file, reviews should never casually suggest `chmod 777`, `sudo`, running as Administrator, or loosening service permissions. Check identity, file ownership, execute bits, mounts/ACLs, and required business permissions first.

### 4.7. Identify the boundary before/after each layer

| Input | Next parser/authority | Risk to evaluate |
| --- | --- | --- |
| User-supplied command name | Shell lookup | Arbitrary program selection |
| User-supplied path inside `bash -c` | Bash source parser | Code injection/reparse |
| Filename `-config` | CLI option parser | Option injection |
| Filename `../other` | Filesystem resolver | Root escape/traversal |
| Path to symlink | Filesystem target resolution | Integrity/TOCTOU |
| Path to shebang script | Interpreter launcher | Second PATH search |
| Executable from trusted directory | Dynamic loader/plugin system | Dependency/config trust |
| CLI stdout turned into shell command | `eval`/`Invoke-Expression` | Output-to-code injection |

### 4.8. Defense-in-depth review

Select trusted executables, pass structured arguments, validate root/authorization, constrain privileges, verify output/status, and log safely. One control does not replace all other layers.

## 5. Paths: do not review them as plain text strings

A path is interpreted by the OS, cwd, filesystem, symlinks, permissions, and sometimes custom providers/runtimes.

### 5.1. Absolute, relative, and working-directory paths

~~~text
/workspace/reports/weekly.csv     absolute POSIX path
./reports/weekly.csv              relative to process cwd
../secrets.txt                    parent-relative path
C:\Workspace\reports\weekly.csv   Windows drive-absolute
C:reports\weekly.csv              Windows drive-relative
\\server\share\reports\weekly.csv Windows UNC
~~~

You cannot verify `./reports/weekly.csv` while ignoring the exact process's cwd. Windows `C:foo` is not the drive-absolute form `C:\foo`.

### 5.2. Paths that look alike can point to different files

Two processes with different cwds both open `report.csv` yet receive different files; containers have different mounts from hosts; WSL has a different filesystem namespace from Windows. Reviews should demand an explicit base directory, especially for writes/deletes.

### 5.3. Safe path joining is an API question

Python `Path(root) / name` and PowerShell `Join-Path` reduce separator/concatenation mistakes, yet **do not prevent** `..` inputs or symlinks pointing outside the trusted root. Check business rules and filesystem boundaries.

### 5.4. Paths with spaces in every component

Quoting only the basename `"Q1 Report.csv"` is insufficient if the parent directory `"My Workspace"` is expanded unquoted. Reviews should test full paths with spaces in parent, basename, and executable directories.

### 5.5. Leading-hyphen names are a CLI issue

`-draft.csv` is a valid filename on many filesystems. Passed as a positional argv element, a CLI may treat it as an option. `--` often ends options depending on the tool; some tools need explicit `--input=...` or `./-draft.csv`.

### 5.6. Globs and literal files need separate contracts

In Bash, unquoted filenames with `*`/`?`/`[` can glob; in PowerShell, many cmdlets treat `-Path` as a pattern. When **one literal file** is desired, quote in Bash and use `-LiteralPath` in PowerShell where supported. When globbing is desired, use dedicated pattern APIs/flags and verify the matched file count.

### 5.7. Do not parse filenames from newline-delimited output

On POSIX, filenames can contain newlines; listings from `ls` or non-NUL `find` can lose boundaries. Use filesystem APIs or `find -print0`/`xargs -0`/Bash NUL reading on supporting platforms. NUL is invalid in POSIX filenames, making it a suitable delimiter.

### 5.8. Unicode and case sensitivity are not uniform

`é.txt` can be NFC or NFD; `Report.txt` can collide with `report.txt` on case-insensitive filesystems. Reviews must require tests on real supported filesystems; do not arbitrarily normalize or lowercase paths unless specified by the app.

### 5.9. Distinguish existence from permission to open

`Path.exists()` or `Test-Path` does not guarantee the file still exists at `open()`; permissions, symlinks, and races can change between checks. Error handling must guard the **actual operation**, not just preflight checks.

### 5.10. Files and directories differ

A path ending in a separator or pointing to a directory when a file is expected should be rejected/reported clearly. "Path exists" alone does not prove file contents can be read properly.

## 6. Bash source vs data: find where scripts reparse input

Bash quotes preserve argument boundaries, yet reviewers must check whether data gets fed back into a **shell source parser**.

### 6.1. Anti-pattern: building commands by string concatenation

~~~bash
# DO NOT run with untrusted input.
input='Q1 Report.csv'
# command="reporter --input $input"
# eval "$command"
~~~

`eval` makes Bash parse the string as source. A filename with quotes/metacharacters can alter syntax. Fix by keeping executable + arguments separate rather than trying to "escape the whole string".

### 6.2. Proper Bash pattern: arrays

~~~bash
# Illustrative; reporter must be verified and have a CLI contract.
tool='/opt/approved/bin/reporter'
input='Q1 Report.csv'
args=(--input "$input" --format json)

# Execute only after verifying executable and scope:
# "$tool" "${args[@]}"
~~~

`"${args[@]}"` preserves each argument. `"$tool"` preserves an executable path containing spaces. Still verify how `--input` handles filenames starting with `-` and whether the output directory is safe.

### 6.3. Distinguish unquoted expansion from reparsing

~~~bash
name='a; echo SECOND'
printf '%s\n' "$name"
~~~

Bash does not execute `echo SECOND` from the variable's value in this call; `;` is data. Removing quotes allows Bash word splitting/globbing, yet does not turn a semicolon from expansion into a control separator. Turning data into syntax happens if the script uses `eval`, `bash -c`, `source`, or command string templates.

### 6.4. Quoting rules for literal path variables

~~~bash
root='/tmp/My Workspace'
file='Report [final].csv'
path="$root/$file"

printf 'Candidate: %s\n' "$path"
~~~

`printf` here is purely observation, not reading a file. An external CLI in real code should receive `"$path"` as one argument and check errors/status.

### 6.5. Do not embed quotes inside values to fix source

~~~bash
value='Q1 Report.csv'
wrong='"Q1 Report.csv"'

printf 'good=<%s>\n' "$value"
printf 'wrong=<%s>\n' "$wrong"
~~~

`wrong` holds literal quote characters, which Bash does not reparse as quotes. Never pass it to `eval` to "fix" it; keep data clean and quote at the expansion site in source.

### 6.6. Review command substitution and arrays

`files=$(find ...)` can lose filename list boundaries. `for f in $files` adds word splitting/globbing. For file lists from APIs, use Bash arrays, NUL-delimited streams, or a language with filesystem APIs rather than a single string.

### 6.7. Review argument forwarding statements

In Bash wrappers, `"$@"` preserves each positional argument (including empty strings), whereas unquoted `$*` or `"$*"` merges or expands differently. Reviewers should require `"$@"` when forwarding individual argv elements.

### 6.8. Review executable paths separately from input paths

A `tool` variable from the environment differs from a user-supplied `input` filename. Never let users choose `tool` by passing arbitrary executable names; map operation IDs to approved executable paths when action control is needed.

## 7. Bash: inspecting how commands resolve from PATH

In Bash, a command name without a slash can resolve to an alias, function, builtin, or external executable. Reviewers should not assume `which` always reflects the behavior of the shell running the script.

### 7.1. Questions for every external command

- Is `tool` a fixed name, config variable, or request-selected?
- Is the target shell Bash, POSIX sh, or another command processor?
- If an alias/function with that name exists, does a non-interactive script load it?
- Which entries appear in the runner's PATH before the trusted tool?
- Has the shell hashed a path earlier; does startup/process Bash differ from the test terminal?

### 7.2. Read-only diagnostics in the exact Bash process

~~~bash
type reporter
type -a reporter
command -v reporter
command -V reporter
~~~

`type -a` can display multiple matches, while `command -v` can return an alias/function/builtin description, **not guaranteed to be an absolute path**. Do not execute `reporter` just to check where it lives.

### 7.3. Do not trust external `which` over shell-aware lookup

~~~bash
# If the which utility exists:
which reporter
~~~

External `which` typically searches PATH files and has no knowledge of Bash functions/aliases in the parent shell. If `type which` is itself an alias/function, invoking `which` is affected by shell resolution too.

### 7.4. Check the Bash hash table without jumping to conclusions

~~~bash
hash -t reporter 2>/dev/null || :
~~~

No hash-table entry does not mean `reporter` is uninstalled. If a cached path differs from the current candidate, that is a clue to examine PATH and session history. Bash normally clears its hash when `PATH` is reassigned; other shells follow different rules.

### 7.5. Avoid resetting the cache before recording evidence

~~~bash
# Only after capturing evidence in a test session:
# hash -r
~~~

`hash -r` mutates lookup state in the current Bash process and can mask the root cause. Nor does it update already-running processes or internal caches of a version manager.

### 7.6. Names containing slashes normally bypass PATH search

~~~bash
# Explicit path chosen: no need for PATH filename lookup.
tool='/opt/approved/bin/reporter'
# "$tool" --version
~~~

Even so, the file at that path can still be a symlink, script, or wrapper. Record **candidate file** and **actual runtime** as two distinct fields.

### 7.7. Review command names colliding with builtins/keywords

Names like `printf`, `test`, `cd`, or `export` can be Bash builtins; `type` distinguishes their kind. External `/usr/bin/printf` and builtin `printf` can differ in behavior; verify which one the script's contract relies on.

### 7.8. Shell functions loaded only in interactive terminals

In Bash, aliases/functions are often defined by startup files or interactive code; a non-interactive script does not necessarily load them. Reviewers must test the **real entrypoint** rather than checking in an interactive shell and assuming parity.

## 8. Bash: reviewing cwd, base paths, and file-opening commands

A properly quoted line can still read or write the wrong file if executed in a different directory.

### 8.1. Anti-pattern relying on an incidental cwd

~~~bash
#!/usr/bin/env bash
input='./data/report.csv'
# /opt/approved/bin/reporter --input "$input"
~~~

If the caller runs from `/tmp`, the script looks for `/tmp/data/report.csv` instead of the project file. Reviews should require an **explicit cwd contract** or an explicit root.

### 8.2. Finding the script's path is not finding cwd

In a Bash script, `$PWD` is cwd; `$0` can be the name/path used to invoke the script, not necessarily absolute or symlink-canonical. `BASH_SOURCE` is Bash-specific and still requires handling symlinks and relative contexts. Never copy a root-discovery recipe without knowing deployment mechanics.

### 8.3. Use a base path from a controlled source

~~~bash
# Example when caller supplies a verified absolute project root.
project_root='/workspace/My Project'
input="$project_root/data/Q1 Report.csv"
printf 'Input path: %s\n' "$input"
~~~

Reviewers must verify the source of truth for the root, not merely directory existence. If the script runs in containers/CI, a developer machine's absolute root will not match.

### 8.4. Paths with spaces must be quoted as a whole

~~~bash
root='/tmp/My Workspace'
name='Report Q1.csv'
path="$root/$name"

printf '<%s>\n' "$path"
~~~

Splitting `$root/"$name"` can leave `$root` unquoted and trigger splitting. At call sites, pass `"$path"` or an array element, never a concatenated command string.

### 8.5. Prevent literal wildcards from becoming patterns

If a user supplies `[final]*.csv` as a literal filename on POSIX, `"$path"` preserves the data, whereas unquoted `$path` can trigger pathname expansion. In PowerShell, the parallel issue is `-Path` vs `-LiteralPath` on cmdlets.

### 8.6. Watch out for option-like filenames

~~~bash
file='-draft.csv'

# If the CLI supports --, options can be separated from positional paths:
# /opt/approved/bin/reporter -- "$file"
~~~

Many tools support `--`, yet you must verify `reporter`'s exact grammar; a tool expecting `--input "$file"` may not treat `-- "$file"` equivalently. Never add `--` blindly without checking the contract.

### 8.7. Output paths are also review targets

`--output "$output"` can create or overwrite files. Reviewers should check overwrite policies, allowed roots, link resolution, directory permissions, atomic writes, and rollback. Read-only input paths generally carry different severity than output paths in a high-privilege task.

### 8.8. Verify cwd in integration tests

In a sandbox test, create a project root with spaces, run the script from a different cwd, and confirm the intended file contents are read/written. Production data is unnecessary to prove cwd independence.

## 9. Bash: evaluating executables, arguments, and child process lifecycles

### 9.1. Anti-pattern: untrusted command selector

~~~bash
#!/usr/bin/env bash
# command_name comes from request:
# "$command_name" --input "$file"
~~~

Quoting keeps the command word as one string, yet does not stop the requester from choosing which program executes under the script's privileges. Map operation IDs to a fixed allowlist of trusted executable paths.

### 9.2. Reviewing argument arrays for multi-parameter calls

~~~bash
tool='/opt/approved/bin/reporter'
input='/work/My Project/report.csv'
output='/work/My Project/out.json'
args=(--input "$input" --output "$output" --format json)

# "$tool" "${args[@]}"
~~~

Values containing spaces stay one argument per element. Reviewers must still verify `reporter` is a trusted file, `--output` targets an allowed path, and it does not autoload plugins from cwd.

### 9.3. Arrays do not replace option authorization

If a user can supply flag names, such as `--plugin` or `--config` instead of a data value, an array still lets the tool alter behavior. Fix flag names in source, validate values, and consider `--` where supported by the CLI.

### 9.4. Capture exit status immediately after the child

~~~bash
# Status example using Bash builtin only, no external files.
false
rc=$?
printf 'status=%d\n' "$rc"
~~~

Do not run `echo` or `printf` before saving `$?`, because intermediate commands overwrite status. In production scripts, choose handling suited to expected failures, retry policies, and cleanup.

### 9.5. Do not confuse the shell's PID with the target executable

A shell process may fork/exec or spawn children, and a wrapper may launch further processes. To verify the actual runtime, use app-specific diagnostics or OS process metadata in the target context; a single command lookup is insufficient.

### 9.6. Review command substitutions for side effects

`version=$(tool --version)` actually runs `tool` even though the code treats the output as data. If the tool path is untrusted, this is an execution sink. Never run it during review just to verify trust; start with metadata and provenance.

### 9.7. Redirections belong to the shell, not program argv

`tool > "$out"` causes the shell to open/truncate the output file **before** the child runs. Reviewers must inspect write permissions, path containment, and symlink risks. Even if the program fails to launch, the file may already be truncated by redirection.

### 9.8. Remember stdout, stderr, and status are three channels

A tool can write errors to stderr and still return 0 (or vice versa). Reviews should require explicit contracts for parsing stdout, redacting stored stderr, and distrusting output when subprocesses fail.

### 9.9. Test exact argv count

A command string that "looks quoted" in a log does not prove the child received the intended arguments. Use a sandbox inspector/stub printing JSON args or a language's test API with space, empty, quote, leading-dash, and Unicode cases.

## 10. POSIX sh, pipelines, and exit codes: review for the real interpreter

A script with `#!/bin/sh` must be evaluated against the shell that actually runs it, without assuming Bash-specific syntax or behavior.

### 10.1. `sh` is not required to support Bash arrays

~~~sh
#!/bin/sh
input='Q1 Report.csv'
printf '%s\n' "$input"
~~~

Bash arrays, `[[ ... ]]`, `read -d`, and `PIPESTATUS` are not POSIX sh features. Reviewers must verify the entrypoint launches the right interpreter and CI tests under it.

### 10.2. Use `"$@"` to preserve positional arguments

~~~sh
#!/bin/sh
# Once the wrapper has verified the approved executable:
# exec /opt/approved/bin/reporter "$@"
~~~

`"$@"` keeps positional arguments separate. `"$*"` normally joins into one argument when quoted; unquoted `$@`/`$*` can split/glob. Test empty strings and filenames with spaces.

### 10.3. Do not let pipelines mask upstream exit codes

~~~bash
# Status demo only, reading no external files.
bash -c 'exit 7' | cat >/dev/null
statuses=("${PIPESTATUS[@]}")
printf 'producer=%s consumer=%s\n' "${statuses[0]}" "${statuses[1]}"
~~~

In Bash, default pipeline status is normally the last command's status; `pipefail` changes overall status rules. `PIPESTATUS` must be captured immediately after the pipeline. POSIX sh lacks standard `PIPESTATUS`, requiring an alternate design when per-stage status is needed.

### 10.4. Read `set -e` under real conditions

`set -e`/`errexit` has exceptions inside `if`, `while`, pipelines, and compound expressions; it is not an automatic catch-all for errors. Reviewers must trace code paths and require tests for expected/unexpected failures rather than approving simply on seeing `set -e` at the top.

### 10.5. Inspect signal handling when scripts spawn children

A job using `trap` cleanup can catch SIGTERM/SIGINT, yet cannot catch SIGKILL or guarantee cleanup in every scenario. When a script moves files or updates symlinks, idempotence, atomicity, and rollback are needed—not traps alone.

### 10.6. Redirections can occur even when launch fails

~~~sh
# Illustrative anti-pattern: opening output via shell before process runs.
# /opt/approved/bin/tool > /critical/path/output.txt
~~~

If the output path is a symlink or overwrites a critical resource, redirection causes side effects even if the executable fails to start. Inspect output paths, permissions, temp writes, and overwrite contracts.

### 10.7. Static checks cannot replace exit-behavior tests

`shellcheck` or syntax parsers catch certain bugs, yet cannot know what exit code the tool runtime returns or which output file gets written. Sandbox integration tests with approved commands are required.

## 11. Symlinks, wrappers, and TOCTOU: a resolved path is not the final file

### 11.1. A common symlink chain

~~~text
/usr/local/bin/reporter
        -> /opt/reporter/current/bin/reporter
        -> /opt/reporter/2.4/bin/reporter
~~~

`type -P reporter` may return the initial path without describing the full link chain. An update changing `current` can swap the actual executable between runs.

### 11.2. Read-only metadata helps understand candidates

~~~bash
# When candidate path exists and inspection is authorized:
# ls -l -- /usr/local/bin/reporter
# readlink -- /usr/local/bin/reporter
~~~

`readlink -f`/`stat` options vary across GNU/BSD/macOS; choose the appropriate tool. File metadata does not prove code is non-malicious, yet helps assess owner, ACLs, symlinks, and package origin.

### 11.3. Scripts with a shebang select another interpreter

~~~text
#!/usr/bin/env python3
~~~

When the OS runs a script via shebang, `env` looks up `python3` in the launching process's PATH. That is a second executable lookup **after** selecting the script path. Reviewers must inspect interpreter, version, and runtime PATH.

### 11.4. Wrappers can call another command by bare name

~~~bash
#!/usr/bin/env bash
# Illustrative wrapper logic, do not execute:
# exec reporter-core "$@"
~~~

Even a wrapper invoked by absolute path can still resolve `reporter-core` from PATH. Never stop reviewing at the wrapper file; trace command resolution in the **forwarding step**.

### 11.5. Version-manager shims can select by cwd

Pyenv, asdf, rbenv, Volta, and similar tools may use shims or functions that pick a tool version per project config. The same shim path across two workspaces can legitimately run different runtimes. In code reviews, check version pins and test the effective runtime rather than demanding one global version everywhere.

### 11.6. Checking a file then running it opens a race window

If a script uses `stat` or `readlink` to validate a path before executing it, the file/symlink can be swapped between the two operations (TOCTOU). When an attacker can write to a directory, preflight hash/metadata checks are insufficient; deployment immutability, permissions, OS primitives, or artifact pinning are required.

### 11.7. Executable dependencies have their own lookups

A native binary at the right path can still load DLLs/shared objects, configs, or plugins from the environment. Inspect library search paths, rpath, `LD_LIBRARY_PATH`, Windows DLL search rules, or plugin directories when matching versions behave differently.

### 11.8. Do not rely on `--version` of an untrusted file

`--version` and `--help` execute the binary's code. When suspecting tampering or PATH hijacking, inspect metadata, package origin, and signatures and escalate to security review first; never run the file just to check if it is "the right version".

## 12. Option injection: a valid argument can still trigger wrong behavior

### 12.1. A filename starting with `-`

~~~bash
file='-config'
tool='/opt/approved/bin/reporter'

# Passes one argument, yet the tool may treat it as a flag:
# "$tool" "$file"
~~~

Bash quoting does not change `reporter`'s parser. Reviewers must ask what positional path rules the CLI has; `--` is a common convention but not universal.

### 12.2. Use `--` when supported by the tool

~~~bash
# Only when reporter docs state -- ends options:
# "$tool" -- "$file"
~~~

If `reporter` requires `--input "$file"`, use that explicit flag per the CLI contract. Test `-draft.csv` and names starting with `--` to ensure the intended file opens.

### 12.3. Do not let users choose option names

A wrapper like `tool "$user_flag" "$value"` still lets users choose `--plugin`, `--config`, `--output`, or behavior-changing flags even when quoted. Select operations/flags from an allowlist; let input supply only valid data values.

### 12.4. Path traversal differs from option injection

`../private/key` is a valid argv argument yet can escape the allowed root. Filesystem path authorization/containment is needed, not just an end-of-options delimiter.

### 12.5. Tool globs can differ from shell globs

A CLI can evaluate `*.csv` as a pattern even when quoted by Bash. Reviewers must read the target tool contract to see whether a value is `LiteralPath`, `Glob`, `Regex`, or source expression.

### 12.6. Output paths can carry greater impact than input paths

An `--output` flag pointing to a high-privilege writable location can overwrite configs, scripts, or credentials. Reviews should restrict destinations, forbid or control symlinks per threat model, and test existing-file and permission-denied cases.

### 12.7. Minimum test cases for a CLI parser

| Input value | What to verify |
| --- | --- |
| `Q1 Report.csv` | One argv element, opens right file |
| `-draft.csv` | Not parsed as an option |
| `[final].csv` | Not mis-globbed |
| `a; b.csv` | Not reparsed as shell source |
| `../outside.csv` | Per policy: reject or restrict |
| `""` | Empty differs from missing field |
| `Report_vn_Báo cáo.csv` | Unicode handled accurately |

## 13. PowerShell: reviewers must distinguish command types

In PowerShell, a command name can be an alias, function, cmdlet, script, or native application. Inspecting `PATH` alone does not capture command discovery.

### 13.1. Use `Get-Command -All` to spot name collisions

~~~powershell
Get-Command reporter -All |
    Select-Object Name, CommandType, Definition, Path, Source
~~~

`CommandType` is key. `Path` is not an absolute executable path for every command type; `Definition` for an alias/function differs from a native file path, and `Source` may be a module.

### 13.2. Do not assume every alias is harmless

~~~powershell
Get-Command where
Get-Command where.exe -ErrorAction SilentlyContinue
~~~

In many Windows PowerShell/PowerShell sessions, `where` is an alias for `Where-Object`, not the Windows locator utility `where.exe`. Reviewing a script that writes `where python` requires checking whether the author meant pipeline filtering or file discovery.

### 13.3. Listing only applications is not conclusive

~~~powershell
Get-Command reporter -All -CommandType Application |
    Select-Object Name, Path
~~~

This omits functions/aliases of the same name that PowerShell prioritizes when running `reporter`. Reviewers should record both full discovery and application candidates.

### 13.4. Cmdlets/scripts differ from native executables

`Get-ChildItem`, `Copy-Item`, and `Remove-Item` are PowerShell cmdlets with parameter binding, provider paths, and error records. `reporter.exe` is a native process with argv and an exit code. Never apply one set of quoting/path/exit rules to both.

### 13.5. Functions can invoke other native tools internally

A function imported from a profile/module may wrap `git`, `python`, or `reporter`. Reviews must inspect its definition and parameter handling rather than merely checking file existence with `where.exe`.

### 13.6. Module auto-loading is another layer

PowerShell supports command discovery and module auto-loading where applicable; scripts can resolve commands from modules rather than PATH files. Evaluate module provenance/trusted sources, versions, and CI/service profile assumptions.

### 13.7. PowerShell on Unix lacks Windows conventions

PowerShell 7 is cross-platform: PATH separators, filesystem case sensitivity, executable suffixes, `where.exe` availability, and profiles differ across platforms. Reviews must know whether the script runs under Windows `pwsh` or Linux/macOS `pwsh`, not just inspect the `.ps1` extension.

### 13.8. Prefer explicit dependencies

In automation requiring a specific binary, define the executable path and use the call operator instead of relying on bare names. Still, that path must come from trusted config/allowlist, and the review must verify file, shim, and permissions at that path.

## 14. PowerShell: `-LiteralPath` and native argument boundaries

### 14.1. A file containing square brackets

~~~powershell
$path = '.\reports\[draft].csv'

# -Path may treat [draft] as a wildcard:
# Get-Item -Path $path

# If the file exists and reading is authorized:
# Get-Item -LiteralPath $path
~~~

When the contract specifies **a literal pathname**, require `-LiteralPath` on supporting cmdlets. Do not claim `-LiteralPath` prevents path traversal, symlinks, or unauthorized access.

### 14.2. Use the call operator instead of dynamic parsing

~~~powershell
$exe = 'C:\Approved Tools\reporter.exe'
$inputPath = 'Q1 Report.csv'

# Execute only a verified executable:
# & $exe --input $inputPath
~~~

`&` invokes the executable named by a path/string/command info without reparsing a composite command string as source code like `Invoke-Expression`. Avoid `Invoke-Expression` on external input.

### 14.3. An argument array does not replace user authorization

~~~powershell
$arguments = @('--input', 'Q1 Report.csv', '--format', 'json')
# & $exe @arguments
~~~

Reviews must check which parameter names are fixed, the app's CLI contract, and whether users can control flags. Never let users supply arbitrary executable paths simply because `&` is used.

### 14.4. Native arguments depend on PowerShell version

PowerShell 7.3+ includes native argument passing modes such as `Standard`, `Windows`, and `Legacy` depending on runtime/OS; Windows PowerShell 5.1 behaves differently, particularly with empty strings, quotes, and native executables/batch scripts. Reviewers must test **actual argv** on the target PowerShell version.

### 14.5. `Start-Process -ArgumentList` does not guarantee each element

~~~powershell
# Illustrative only, do not run:
# Start-Process -FilePath $exe -ArgumentList @('--input', 'Q1 Report.csv')
~~~

Do not assume an array passed to `-ArgumentList` is always preserved as separate OS argv strings; the API can join them into a command line that the target parses itself. When precision matters, pick a runtime-appropriate API and test the native child.

### 14.6. `ProcessStartInfo.ArgumentList` on modern .NET

~~~powershell
# Configuration object construction only; does not start a process.
$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = 'C:\Approved Tools\reporter.exe'
$psi.UseShellExecute = $false
$psi.ArgumentList.Add('--input')
$psi.ArgumentList.Add('Q1 Report.csv')
~~~

`ArgumentList` passes individual arguments per the .NET API; it is not always available in Windows PowerShell 5.1/.NET Framework. Also verify trusted `FileName`, `WorkingDirectory`, environment, output, and exit status.

### 14.7. Write operations should use `-LiteralPath` where available

~~~powershell
# Illustrates an operation needing approval, do not run in lab:
# Set-Content -LiteralPath $approvedOutput -Value $payload -Encoding UTF8
~~~

Output paths can also be symlinks/reparse points, out-of-scope roots, or existing files. Reviewers must verify overwrite policies, permissions, and transactions/rollback for critical data.

### 14.8. `--%` is not universal escaping

The stop-parsing token `--%` has Windows-specific behavior for native commands. It does not make untrusted data safe in all contexts and is not portable to PowerShell on Unix.

### 14.9. Exit status of native commands

After a native executable, `$LASTEXITCODE` typically records the latest numeric exit code, while `$?` is a Boolean status. Cmdlets have terminating/non-terminating errors distinct from native processes. Reviews must not rely on a single mechanism for all command types.

## 15. PowerShell: process PATH, profiles, and runtime context

### 15.1. Process, User, and Machine are separate scopes

~~~powershell
$env:PATH
[Environment]::GetEnvironmentVariable('Path', 'Process')
[Environment]::GetEnvironmentVariable('Path', 'User')
[Environment]::GetEnvironmentVariable('Path', 'Machine')
~~~

On Windows, User/Machine hold persistent configuration; a process receives its own environment at launch, which profiles/launchers may modify. `$env:PATH` in a reviewer's shell does not automatically represent service/CI/IDE environments.

### 15.2. PATH separators differ by OS

~~~powershell
$separator = [Regex]::Escape([IO.Path]::PathSeparator)
$env:PATH -split $separator
~~~

Windows normally uses `;`, Unix-like systems use `:`. Never split on `:` on Windows, as it breaks drive-qualified paths.

### 15.3. Profiles might not be loaded

`$PROFILE` depends on scope/host, while `-NoProfile` or non-interactive contexts alter startup behavior. Reviewing scripts in scheduled tasks or services requires verifying the **actual host and flags** rather than relying on the reviewer's interactive profile.

### 15.4. Do not dot-source an out-of-scope profile as a read check

~~~powershell
# Mutates state; do not run merely to inspect metadata:
# . $PROFILE
~~~

Dot-sourcing executes the script in the current scope. If the profile was edited by an external source, it can cause side effects; inspect authorized contents and trust/provenance first.

### 15.5. Script paths and provider paths

The PowerShell FileSystem provider handles `C:\...`, `\\server\share\...`, and `.\foo`, whereas the registry provider uses a different grammar. Never treat `Join-Path` or `Resolve-Path` as sufficient security checks across all providers; verify resource kind and permissions.

### 15.6. Windows file launchers are not pure PATH lookup

Explorer/Run dialog, ShellExecute, App Paths registry keys, file associations, or App Execution Aliases can select different apps than `Get-Command`. If a script uses a GUI launcher or alternative API, inspect the **exact API invoked**.

### 15.7. An older process's path/version can differ from fresh lookups

A Windows service or IDE process started before User PATH changed may continue using the old interpreter. Deployment reviews must consider process restarts/recreation rather than editing the registry and expecting running processes to update automatically.

### 15.8. Avoid storing secrets in PATH/argv when better channels exist

PATH and args can appear in logs and process listings; credentials should not be passed as flags when a policy-approved secret channel exists. Reviewers must redact diagnostic output and check access control on CI/service logs.

## 16. CMD: `where.exe`, `PATHEXT`, and current directory

CMD follows different command processor rules from Bash and PowerShell. A name `tool` can be resolved via current directory, PATH, and executable extensions depending on context.

### 16.1. `where.exe` only finds file candidates

~~~bat
@echo off
where.exe reporter
echo PATH=%PATH%
echo PATHEXT=%PATHEXT%
~~~

This is a Windows observation tool; output may expose internal paths and should be redacted. `where.exe` knows nothing about PowerShell aliases/functions and does not reflect all Windows launch APIs.

### 16.2. CMD has internal commands

`dir`, `cd`, `set`, and `echo` are normally CMD internal commands. `where.exe dir` does not verify whether a builtin runs. Script reviews must distinguish CMD syntax from external executables.

### 16.3. `PATHEXT` affects extensionless commands

~~~text
C:\Tools\reporter.exe
C:\Tools\reporter.cmd
C:\Tools\reporter.bat
~~~

Depending on PATHEXT, shell/launcher, and invocation method, the selected file can vary. If automation expects native executable `reporter.exe`, verify whether an explicit path and extension should be specified.

### 16.4. Current directory can be searched

A file with the same name in cwd can be a candidate in CMD/Windows search under certain conditions, even when system PATH is unchanged. If a script runs with high privileges inside a directory writable by untrusted contributors, flag this in review.

### 16.5. WindowsApps aliases are not the final interpreter

A `python.exe` inside WindowsApps may be an App Execution Alias/launcher. `where.exe python` reporting that file does not prove which final Python interpreter executes. Inspect installation and launcher settings per policy.

### 16.6. PATHEXT is not a universal rule across all Windows APIs

`CreateProcess`, ShellExecute, CMD, and PowerShell have distinct search rules. Never assume `where.exe` lists candidates in the exact order another service launcher chooses. Identify the actual execution API.

### 16.7. Avoid global PATH/PATHEXT edits in reviews

Suggesting "put `.CMD` first in PATHEXT" can alter how unrelated commands execute. To pick the right tool, prefer an explicit, trusted path and extension inside the specific script or launcher.

### 16.8. `%PATH%` belongs to the running CMD process

A CMD child receives its environment at creation. `set` updates the current process and subsequent children, while `setx` writes future persistent settings with distinct behavior/limits; never run `setx PATH "%PATH%;..."`, as it risks writing back a merged or truncated PATH in some environments.

## 17. CMD/batch: percent expansion, delayed expansion, and reparsing

A `.cmd` or `.bat` script is interpreted by CMD and does not handle arguments like a native `.exe`.

### 17.1. Quoting spaces does not solve downstream parsers

~~~bat
@echo off
rem Illustrative only; verify target before running:
rem "C:\Approved Tools\reporter.exe" "Q1 Report.csv"
~~~

Quotes group words in some CMD contexts, yet `%`, `!`, `^`, `&`, `|`, and `CALL` can trigger expansion/reparsing depending on context. Never apply Bash escape rules to CMD.

### 17.2. `%VAR%` expands at parse time

Inside CMD parenthesized blocks, percent expansion can occur before inner commands execute. A script updating `VAR` and reading `%VAR%` inside the same block can read the stale value. Reviewers must test the exact command processor and lexical context.

### 17.3. Delayed expansion and exclamation marks

When delayed expansion is enabled, `!VAR!` carries special meaning. A valid filename containing `!` can be mangled if passed through batch source under certain patterns. Audit `setlocal EnableDelayedExpansion`/`DisableDelayedExpansion` and input characteristics.

### 17.4. `CALL` introduces another parsing layer

`CALL` can cause command text to be expanded again in certain contexts. If user input was interpolated into source and reparsed, injection/parser-confusion risks increase. Reviews should recommend separating executable/arguments via an appropriate interface or avoiding batch for complex inputs.

### 17.5. `cmd /c` is not a safe data transport

~~~bat
@echo off
rem Anti-pattern:
rem cmd /c "reporter.exe --input <untrusted-filename>"
~~~

A command string is subjected to CMD parsing; quote escaping is context-sensitive. If an app only needs to run a native executable, pick a process API separating executable and args and test on the target Windows runtime.

### 17.6. `ERRORLEVEL` and script success

In CMD, `if errorlevel N` typically tests `>= N`. A batch wrapper can mask a child exit code if another command runs afterward. Reviews must trace the final command, `exit /b`/propagation, and failure behavior.

### 17.7. `setlocal` and caller state

`setlocal` scopes environment changes to the batch file, yet does not secure the chosen executable or data parser. PATH edits in a batch file affect child processes in scope, without automatically altering other service processes.

### 17.8. Review case: CMD and PowerShell both calling a `.cmd`

A batch file invoked from PowerShell can pass through the CMD parser, whereas a native `.exe` is parsed by its target runtime. Test argv with filenames containing spaces, `%`, `!`, `^`, and Unicode on the **exact launcher chain**, rather than treating `.exe` tests as proof for `.cmd`.

## 18. Python `subprocess`: reviewing argv and executables separately

Python is frequently used as an orchestration layer in automation. Despite the `.py` extension, it still launches shell commands or OS processes and faces similar lookup bugs.

### 18.1. Anti-pattern: putting data into shell source

~~~python
import subprocess

filename = "Q1 Report.csv"

# Do not run with externally controlled filenames:
# subprocess.run(f"reporter --input {filename}", shell=True)
~~~

A value containing shell syntax can alter the command when `shell=True` parses the string. Spaces, quotes, and Unicode are also easily mishandled. Do not ask for extra manual escaping; change the API boundary.

### 18.2. Use an executable path and argument list

~~~python
from pathlib import Path
import subprocess

exe = Path("/opt/approved/bin/reporter")
input_path = Path("/workspace/My Project/Q1 Report.csv")

# Run only when exe/path are verified and permissions allow:
# result = subprocess.run(
#     [str(exe), "--input", str(input_path)],
#     shell=False,
#     check=True,
#     capture_output=True,
#     text=True,
#     encoding="utf-8",
#     timeout=30,
# )
~~~

Review rationale: `shell=False` with an argument list avoids a shell parser for **native executables**. It does not automatically prevent CLI option injection, path traversal, arbitrary executable selection, or library hijacking.

### 18.3. Watch out for bare executable names

~~~python
# Still performs lookup from child/launcher environment:
# subprocess.run(["reporter", "--input", "Q1 Report.csv"], check=True)
~~~

When `reporter` lacks an explicit path, the OS/runtime searches for the command. Caller `env` and `cwd`, Windows search rules, and executable placement determine candidates. For sensitive jobs, reviewers should require pinned/approved binary sources.

### 18.4. Set an explicit `cwd` for the child when needed

~~~python
# Illustrative, real sandbox exists:
# subprocess.run([str(exe), "--input", "Q1 Report.csv"],
#                cwd=approved_workdir, check=True)
~~~

`cwd` makes relative paths unambiguous for the child. It does not restrict access to files outside the root and is not a security sandbox if the child holds broader permissions.

### 18.5. `env` should not be a dict missing required keys

~~~python
# Illustrative env construction only, does not spawn child:
import os
clean_env = os.environ.copy()
# Consider retaining only keys needed for the job; never log the full dict.
~~~

Passing a brand-new `env` can accidentally drop HOME, locale, PATH, or tool-required variables; passing the runner's full env verbatim can leak unwanted proxy/plugin/loader variables. Reviewers must check the contract and environment trust level.

### 18.6. Windows batch scripts have nuances

A `.bat`/`.cmd` file can be executed via CMD by the system even when Python does not specify `shell=True`; evaluate CMD parsing of inputs, especially `%`, `!`, `^`, and `&`. Never assume "`shell=False` protects batch invocations identically to EXEs".

### 18.7. Review errors and timeouts

`check=True` raises when the child exits nonzero; launch errors such as `FileNotFoundError` must also be handled separately from process exit failures. `timeout` prevents hangs yet does not roll back already-performed side effects. Tests should assert output files and status accurately, not merely "no exception raised".

### 18.8. `sys.executable` is the Python runtime identity

When a Python script spawns a Python child, `sys.executable` typically uses the current interpreter instead of `python` from PATH. Reviewers still need to confirm whether the script wants that interpreter or a different target venv; never assume every job should use the same Python.

### 18.9. Do not pass secrets as ordinary args by default

`subprocess.run([exe, "--token", token])` preserves argv boundaries, yet tokens can leak via process inspection or logs. Prefer policy-approved secret mechanisms and ensure the child does not log values.

## 19. Python `pathlib`: verifying roots and file identity

### 19.1. Use structured path APIs

~~~python
from pathlib import Path

root = Path("/workspace/My Project")
name = "Q1 Report.csv"
candidate = root / "data" / name
print(candidate)
~~~

Constructing paths with `Path` reduces separator/quoting errors. This example only prints `candidate` and does not prove it stays inside `root` if `name` is user-controlled.

### 19.2. Joining paths does not prevent traversal

~~~python
from pathlib import Path

root = Path("/srv/reports")
user_value = "../private/data.csv"
candidate = root / user_value
~~~

`candidate` can carry `..`; when resolved by the filesystem, it can point outside the allowed root. Separate authorization checks are needed on path components, symlink behavior, and actual operations.

### 19.3. String prefix checks are not containment

~~~python
# Wrong way to prove candidate is under root:
# str(candidate).startswith(str(root))
~~~

`/srv/reports-old` shares the text prefix `/srv/reports`. When traversal must be blocked, use path-aware comparisons/OS mechanisms instead of string prefixes.

### 19.4. `resolve`/`relative_to` aids validation but does not eliminate races

~~~python
# Illustrates path-component check; MUST NOT be treated as a sufficient
# security boundary if an attacker can swap symlinks between check and open.
from pathlib import Path

root = Path("/srv/reports").resolve()
candidate = (root / "public/data.csv").resolve()
try:
    candidate.relative_to(root)
except ValueError:
    raise ValueError("path is outside allowed root")
~~~

This snippet is preflight logic and has not opened the file yet. In hostile writable directories, a symlink can be swapped after validation; applications need secure file handles/directory capabilities or OS-specific APIs matching the threat model.

### 19.5. Paths pointing through symlinks or mounts

A script may check a path under `/srv/reports` while a link/junction points outside the root. Reviews must distinguish **logical path policy** from **real filesystem objects** and how the system handles links.

### 19.6. Distinguish overwrite vs new file creation

If an output path already exists, a script may overwrite critical documents. Reviewers should require a policy: no-clobber, transactional temp + atomic rename where suitable, backup/rollback, and permissions. Atomic rename also has filesystem limits and does not by itself eliminate external link races.

### 19.7. Do not delete directories directly from raw input

`shutil.rmtree(user_path)` or `Remove-Item -Recurse` requires strict scoping: verified canonical allowed root, rejecting empty/root paths, caller permissions, and symlink-attack defenses. In labs, delete only test-created `TemporaryDirectory` paths.

### 19.8. Unicode/case handling must match the platform

Linux filename byte semantics differ from Windows Unicode/Win32 naming rules; macOS volumes have their own normalization/case behaviors. Never use `lower()` or `casefold()` as universal "filesystem canonicalization" across all platforms.

### 19.9. Test file contents rather than just `exists`

A glob or wrong cwd may open another file and still succeed. Give each fixture content a distinct case ID and assert bytes/results; `exists` and file size alone do not confirm the right object was opened.

## 20. Runtimes and toolchains: the chosen path is not always the final app

### 20.1. Python interpreters and pip wrappers

`python`, `python3`, `py`, and `pip` can point to different launchers/interpreters. Reviewing a script that installs packages via `pip install` and runs `python app.py` requires confirming both commands share the same interpreter/venv.

### 20.2. Tie pip to the exact interpreter

~~~bash
# Only when Python execution is authorized; do not install packages:
# /path/to/approved/python -m pip --version
~~~

`python -m pip` invokes the pip module of the called interpreter; standalone `pip` can point to another wrapper on PATH. Never recommend `sudo pip install` to paper over an environment mismatch.

### 20.3. Venv activation modifies only the current process

An activation script prepends the venv bin directory to PATH and sets variables; a different service, CI step, or IDE runner does not automatically inherit shell A's changes. Reviewers should inspect the interpreter path directly in the real runner.

### 20.4. Node.js, npm, and local executables

`npm run` typically prepends `node_modules/.bin` to PATH for scripts, so `eslint`/`tsc` can differ from global CLIs. Version managers can use shims/functions to select Node by cwd/config; inspect `process.execPath` inside an approved process to verify.

### 20.5. Do not run `npx` casually as an inspection check

Some package executors can download, install, and run a package if the local binary is missing. In code reviews, check the package lockfile/scripts and command discovery first; execute only under an allowlist and explicit permissions.

### 20.6. Java, JAVA_HOME, and build daemons

`JAVA_HOME` can point to a different JDK than `java` on PATH; Gradle daemons, IDEs, or toolchain settings can use a third Java altogether. Reviews need JVM evidence from the **build process**, not just `java -version` in a terminal.

### 20.7. Compilers/build tools and deployed artifacts are separate identities

`go`, `cargo`, `rustc`, and `gcc` on PATH govern toolchain invocation, yet deployed artifacts may have been built in another environment. Where provenance/reproducibility matters, pin versions/checksums, build metadata, and artifact identity.

### 20.8. Shebang `#!/usr/bin/env bash` performs an extra lookup

When the OS runs a script via `/usr/bin/env bash`, `env` resolves Bash from the invocation's PATH. If the threat model forbids dynamic PATH lookup, consider a platform-controlled interpreter path while weighing portability trade-offs.

### 20.9. Dependency loaders/plugins can determine behavior

Even with the right executable path and argv, unintended libraries, configs, or plugins can still be loaded. Inspect runtime environment variables such as loader paths, plugin directories, Java classpaths, Python imports, and Node module resolution when behavior diverges from the chosen binary.

## 21. CI, services, SSH, containers, and IDEs: review where code actually runs

A script that is safe on a laptop can pick the wrong interpreter or file in CI, background services, remote shells, or containers because PATH, cwd, or user differ.

### 21.1. CI steps have separate environments

A setup action or toolchain installer may modify PATH for subsequent steps. `export PATH=...` inside one step's shell does not automatically persist to the next step unless CI provides an environment-passing mechanism. Review job YAML for **setup and invocation order**, not just the script file.

### 21.2. PR/fork contexts alter trust levels

CI running code from external PRs on runners holding privileged secrets or writable deploy credentials needs strict review. If a PR can modify an executable/script earlier in PATH, that is a critical trust-boundary violation—not just a "wrong version" bug.

### 21.3. Repo checkout directories can be writable

A cwd containing a same-named script/executable can be searched by certain Windows command lookup mechanisms, or PATH may include `.`/`./bin`. Never let contributor-controlled artifacts shadow trusted system executables in high-privilege jobs.

### 21.4. Service managers differ from user terminals

Systemd, Windows Service Control Manager, cron, Task Scheduler, and launchd launch processes with distinct environments, cwds, and identities. Never evaluate a service invocation using `type`/`Get-Command` in the reviewer's terminal and declare runtime parity.

### 21.5. Running processes do not update when PATH changes

A daemon started before a PATH or image change can keep using the older binary. Deployment reviews must include rollout/restart/recreate steps and health checks, rather than assuming a fresh shell lookup proves the service updated.

### 21.6. SSH remote commands have multiple parsing layers

A remote command over SSH is typically text parsed by the remote shell, unlike passing an argv array directly to a native child. Local quoting does not prevent remote reparsing. Use trusted remote scripts/structured protocols or stdin/file channels for complex inputs.

### 21.7. Docker exec does not inspect an existing app process

`docker exec ... env` creates a new process in the container; its PATH does not prove the already-running app PID uses the same runtime. For application issues, inspect image/entrypoint, process image, command arguments, and app diagnostics inside the right container.

### 21.8. Kubernetes has Pod and container scope

A Pod can run sidecars, and each container has its own filesystem and image. When reviewing `kubectl exec` or deployments, verify Kubernetes context, namespace, Pod, container, image digest, and target process. Never equate host PATH with container PATH.

### 21.9. WSL differs from Windows command contexts

Bash inside WSL uses POSIX search paths, while Windows PowerShell uses Windows PATH, `where.exe`, and App Execution Aliases. If a script bridges systems, test path conversion, tool install domains, and `cmd.exe` interoperability explicitly.

### 21.10. IDE Run/Debug does not always use terminal PATH

IDEs can pin separate Python interpreters, JDKs, or Node runtimes. When reviewing scripts invoked by an IDE or test runner, do not rely solely on integrated terminal output; verify the launcher path and process environment of the Run/Debug task itself.

## 22. Process identity, audit logs, and sensitive data

### 22.1. Write logs for reproducibility without leaking secrets

Log structured fields: operation ID, redacted trusted executable identifier/path, scoped cwd, shell/runtime version, command type, exit code, elapsed time, and output artifact ID. Never dump the full environment, argv with secrets, or full filesystem trees.

### 22.2. stdout is not always verified data

Tool output can be controlled by the target process or input files. Never feed stdout into `eval`, `Invoke-Expression`, or unsafe YAML loaders; parse against a schema and enforce size limits.

### 22.3. stderr can also contain credentials

Tools or SDKs may print URLs/tokens, env details, or command flags on error. Review redaction across stderr, tracing, exception reports, and CI logs—not just "happy path" stdout.

### 22.4. argv can be exposed in process listings

Even though Python `subprocess.run([...])` preserves argument boundaries better than shell strings, secrets passed as flags can still be read via OS tooling, debugging, or telemetry depending on permissions. Prefer approved secret channels and least-privilege access.

### 22.5. Newlines or control chars in paths can forge log records

If raw filenames containing newlines, tabs, or ANSI controls are printed, logs can split or mislead readers. Use structured logging/JSON escaping, bound lengths, and never use input values as format strings.

### 22.6. Do not run unknown binaries just to check version

A command suspected of PATH hijacking can cause side effects even on `--help`/`--version`. Inspect source, package signatures, and permissions first; if integrity is unverified, escalate to a security owner instead of executing it.

### 22.7. Distinguish program image from script name

On Linux, `/proc/PID/exe` for `python app.py` normally points to the Python interpreter, not `app.py`. On Windows, querying process `Path` can be denied for protected processes. Record identity within OS/permission boundaries without elevating privileges.

### 22.8. PIDs can be reused

When logging process metadata by PID, include start time or container identity where needed; do not treat PID alone as a stable identifier. Processes can also fork/exec or have intermediate wrappers.

### 22.9. Audit logs must tie to operations and artifacts

When a script has an output path, record a logical artifact/case ID, checksum, or byte count where appropriate without exposing sensitive data. "Exit 0" is insufficient if the app wrote the wrong file.

## 23. Evidence contract: what should the reviewer see before approving?

A good review does not require running production code directly. It defines the minimum evidence the environment owner can safely produce.

### 23.1. Static-level evidence

| Information | Where from |
| --- | --- |
| Entry point and shell | Shebang, job config, launcher arguments |
| CWD assumption | Script source, CI config, service unit |
| Command selector | Literal/variable/function/module declaration |
| PATH source | Setup actions, environment config, profile logic |
| Input trust | API/CLI contract, schema, permission policy |
| File I/O | Redirections, file APIs, tool flags |
| Error handling | Exit status, exceptions, cleanup/rollback |

### 23.2. Runtime-level evidence

| Information | Appropriate measurement |
| --- | --- |
| Shell command resolution | Bash `type -a`, PowerShell `Get-Command -All` |
| Executable candidates | Shell-aware lookup, `where.exe` on Windows |
| Actual interpreter | Python `sys.executable`, Node `process.execPath`, or app logs |
| Child argv | Approved argv inspector in sandbox |
| File identity | File metadata/content case ID, controlled root |
| Process lifecycle | PID + start time + image/container identity |
| Result | Exit code, output schema, artifact behavior |

### 23.3. Evidence must come from the target environment

Do not ask the author for their laptop's `PATH` when the bug occurs under a Windows service account in CI. When runtime evidence is required, collect it from an authorized runner/host/container and redact it.

### 23.4. Distinguish reporting from asserting

A log saying "running `reporter`" may just be a concatenated string, not proof the OS launched that program. Assertions must observe the child argument list, process image, or expected output file contents per contract.

### 23.5. "File not found" evidence requires a specific cause

`command not found` can stem from PATH/source, shell type, execute permissions, name typos, or wrong OS. Reviews must not conclude "not installed" before checking directories, cwd, and tool version requirements.

### 23.6. Version evidence without chain details can mislead

`tool --version` shows actual output when the binary runs, yet does not replace path/provenance evidence; version-manager shims can pick different runtimes per cwd. Record both lookup source and resolved target/runtime.

### 23.7. Record timestamps and config versions

A symlink target can change after deployment. Record commit/image digests, toolchain versions, process start times, or environment versions when reproducibility matters. Do not assume two measurements taken at different times hit the exact same file instance.

### 23.8. Never fabricate execution results

Outputs in this lesson are illustrative. In real reviews, if you lack permission to inspect process metadata or CI run logs, record `NEEDS_RUNTIME_VERIFICATION`/`BLOCKED` instead of turning assumptions into evidence.

## 24. Static analysis and testing: two complementary review layers

Static checks spot potential bugs in source without executing binaries; runtime tests prove behavior in a concrete environment. A sound workflow uses both.

### 24.1. What can static checks do?

- Validate script syntax for the target shell.
- Catch unquoted expansions, undefined variables, error-prone command substitutions, and dangerous patterns.
- Check whether executable names come from untrusted inputs in source.
- Locate `eval`, `source`, `Invoke-Expression`, `cmd /c`, or dynamic calls.
- Inspect output paths, redirections, and file deletion paths.
- Compare CI/service job contracts against script entrypoints.

### 24.2. What can static checks NOT prove?

- Runtime PATH/cwd of a CI runner.
- Deployed file/symlink targets or post-review tampering.
- Whether a CLI parser actually supports `--`.
- Whether a native child receives exact argv on a given Windows/PowerShell version.
- Whether an already-running PID predates an environment change.
- Runtime filesystem/network permissions, loader/plugin behavior, and business outcomes.

### 24.3. Suggested tools for Bash

`shellcheck`, if approved by the project, helps catch shell scripting bugs; syntax checks like `bash -n` only parse and do not replace runtime tests. Reviewers must not treat "shellcheck clean" as proof of executable provenance. Tools must run on trusted source within authorized workflows.

### 24.4. Suggested tools for PowerShell

PSScriptAnalyzer catches style/correctness issues when used in a reviewed pipeline. It does not verify runtime `Get-Command`, `-LiteralPath` contracts, or ACL/Win32 command search rules.

### 24.5. Python linters and type checks

Ruff, pylint, mypy, or equivalent type checkers catch certain misuses, yet cannot prove `subprocess.run([exe, ...])` invokes the right executable in CI. Security boundary reviews and regression integration tests remain essential.

### 24.6. Separate unit tests from integration tests

Unit tests for path builders and argument lists can run without external tools. Integration tests with a trusted inspector verify exact argv. End-to-end tests with approved applications verify **the right file and business result**. Never use production datasets for evidence.

### 24.7. Use ephemeral sandboxes

Create an isolated temp directory per test/job, fixtures with unique case IDs, and lifecycle-managed cleanup. Never pass user-provided paths as cleanup roots or run `rm -rf`/`Remove-Item -Recurse` without safety checks.

### 24.8. Test the exact production entrypoint

If CI invokes `sh script.sh`, do not test only `bash script.sh` on a laptop. If a Windows batch file is called from PowerShell, test that exact chain. If an app runs via Docker ENTRYPOINT, test in an equivalent image/process context.

### 24.9. Fail tests if the wrong path is chosen despite exit 0

Place two files with different contents in the sandbox, one path containing spaces or glob-like characters; assert the output contains the right case ID. A job exiting 0 while overwriting another artifact is still a failure.

### 24.10. CI must report SKIP with a reason

Windows forbids several common POSIX filename characters like literal `?`/`*` in path components; a POSIX-only test must skip with an explicit reason on Windows. SKIP is never evidence that a case passed.

## 25. Required test matrix when reviewing paths/executables

### 25.1. Path data matrix

| Case | Example filename/path | Risk |
| --- | --- | --- |
| Baseline | `report.txt` | Baseline case |
| Space basename | `Q1 Report.txt` | Splitting/quoting |
| Space parent | `My Workspace/report.txt` | Partial path quoting |
| Two spaces | `a  b.txt` | Trim/normalization |
| Leading dash | `-draft.txt` | CLI option confusion |
| Apostrophe | `O'Brien.txt` | Nested quoting/source |
| Brackets | `[draft].txt` | Wildcard vs literal path |
| Star/question mark | `a*b?.txt` | Glob; invalid Windows filename |
| Semicolon | `a;b.txt` | Shell source vs data |
| Dollar/subexpression-like | `$(date).txt` | Source reparse injection risk |
| Percent/exclamation | `a%b!c.txt` | CMD expansion |
| Unicode Vietnamese | `Báo cáo quý 1.txt` | Encoding/console |
| Unicode CJK/emoji | `報告書📁.txt` | Unicode APIs |
| NFC/NFD | `é.txt` vs `e◌́.txt` | Normalization collision |
| Newline | `line1<LF>line2.txt` | Filename record delimiter |
| Empty path | `""` | Missing vs empty semantics |
| Parent traversal | `../private/file` | Authorization/containment |
| Output already exists | `out.json` | Overwrite policy |
| Symlink to other root | `links/report` | Real object/TOCTOU |
| Different cwd | `./data/report.csv` | Runtime context |
| Windows drive-relative | `C:report.txt` | Drive cwd semantics |
| Windows UNC | `\\server\share\report.txt` | Network/ACL/latency |
| Deep path | Many nested directories | OS/API length limits |

### 25.2. Command selection matrix

| Case | Verification |
| --- | --- |
| Same binary name in two PATH directories | Order and selected path |
| Alias/function shadows executable | Shell-aware lookup |
| Bash hash differs from candidate | Cache and reset only after evidence |
| PowerShell cmdlet/application collision | `Get-Command -All` |
| Windows `.exe` and `.cmd` same name | PATHEXT/launcher behavior |
| Symlink to versioned binary | Link chain and provenance |
| Version manager shim | Effective interpreter by cwd/config |
| venv active in one shell | Interpreter identity/prefix |
| IDE-selected interpreter vs terminal | Run/Debug process path |
| CI setup action vs earlier step | Step PATH and image |
| Service started before PATH change | Process start/image metadata |
| Container app vs exec shell | Correct PID/container |
| SSH local vs remote command | Local/remote parsing and PATH |

### 25.3. Oracle: what must tests assert?

- **Expected argv:** element count and each string (including empty, spaces, Unicode), not just logger-printed command lines.
- **Expected file:** actual file content/identity, cwd/root, file type, output path inside sandbox.
- **Expected status:** launch errors vs child nonzero exit; pipeline and shell-specific error behaviors.
- **Expected security:** no opens outside allowed root, no arbitrary binary execution, no secret leaks, no out-of-scope overwrites.
- **Expected portability:** pass/expected reject/skip on each supported OS/shell with specific rationale.
- **Expected recovery:** partial side effects, cleanup, rerun/idempotence, rollback where required.

### 25.4. Small Python inspector for verifying argv

~~~python
# inspect_argv.py - use only inside a controlled temp/test directory
import json
import sys

print(json.dumps(
    {"argc": len(sys.argv[1:]), "argv": sys.argv[1:]},
    ensure_ascii=True
))
~~~

This is an example inspector that does not execute arguments. When invoked from Bash/PowerShell/Python, compare parsed JSON against expected lists. Never feed output into shell source for `eval`.

### 25.5. Filesystem test template without touching real data

~~~python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="review-path-") as temp:
    root = Path(temp)
    path = root / "My Workspace" / "Report [final].txt"
    path.parent.mkdir()
    path.write_text("case=unicode-and-space\n", encoding="utf-8")
    assert path.read_text(encoding="utf-8") == "case=unicode-and-space\n"
~~~

The fixture is created under a test-owned temporary directory. This illustrates filesystem APIs; it does not replace testing native CLI argument parsing and does not prove root containment if an attacker controls symlinks.

### 25.6. Error tests are valid tests too

Missing files, directories passed instead of files, denied permissions, invalid output paths, unexpected symlinks, or nonzero tool exits should raise clear expected errors rather than `except Exception: pass`. For security cases, use sandboxes/mocks without probing real files out of scope.

### 25.7. Never run untrusted tools to collect test evidence

An executable of unknown origin can act maliciously even on `--version` or `--help`. When identity/provenance is unverified, reviewers can stop at metadata, check package origin, and ask the environment owner for safe evidence.

### 25.8. Keep CI test reports reproducible

Record shell/OS/version, redacted PATH sources, entrypoint, working directory, toolchain versions, test case IDs, and exit/status. Never upload artifacts containing full environments or tokens to public logs.

## 26. Sample review A — Bash job picks the wrong tool and writes the wrong file

**Hypothetical context:** a pull request adds a report-generation script scheduled in a Linux CI runner. The reviewer lacks execution rights in production. The task is to identify source bugs, propose fixes, and specify tests.

### 26.1. Code before review

~~~bash
#!/usr/bin/env bash

# CODE UNDER REVIEW — DO NOT RUN WITH EXTERNAL INPUT.
reporter=$REPORTER
root=$WORKSPACE
input=$1
output=$2

cd $root
command="$reporter --input $input --output $output"
eval "$command"
echo "Completed"
~~~

### 26.2. Comment 1 — command selector comes from environment

`reporter=$REPORTER` accepts an executable name/path from the environment. If env is controlled by a lower-trust source, the job can run an arbitrary program with CI privileges. Reviewers must ask who controls `REPORTER` and its directory, and whether artifact/version is pinned.

### 26.3. Comment 2 — `cd $root` can split/glob and lacks status check

`$root` is unquoted, so `cd` can receive multiple arguments if the directory has spaces. If `cd` fails and the script continues, relative paths resolve against the old cwd. Quote and check errors, while remembering that replacing it with `cd "$root"` still requires reviewing root origin/authorization.

### 26.4. Comment 3 — `eval` is a shell source parsing layer

Concatenating `$reporter`, `$input`, and `$output` into a string and calling `eval` can split paths with spaces or execute shell syntax in inputs. Do not patch by adding quotes to the string; switch to a fixed executable and a Bash array.

### 26.5. Comment 4 — input and output need separate policies

`input` is read; `output` can overwrite anywhere the process has permissions. Specify allowed input/output roots, overwrite policy, symlink/TOCTOU risks, and cleanup behavior. PATH does not protect the filesystem.

### 26.6. Comment 5 — success message is not evidence

`echo "Completed"` always executes if control reaches that line, regardless of whether `reporter` failed (no `set -e` and no status check). Tests must check child exit code and actual output report.

### 26.7. Code after review, illustrating a tighter contract

~~~bash
#!/usr/bin/env bash
set -u

# These paths and roots are deployed/reviewed config values.
tool='/opt/approved/bin/reporter'
allowed_input_root='/workspace/My Project/input'
allowed_output_root='/workspace/My Project/output'

# Assumes caller already validated simple filenames per schema,
# containing no slashes, traversal, or unsupported characters.
if [ "$#" -ne 2 ]; then
    printf '%s\n' 'usage: report.sh INPUT_NAME OUTPUT_NAME' >&2
    exit 2
fi

input_name=$1
output_name=$2
input="$allowed_input_root/$input_name"
output="$allowed_output_root/$output_name"

# Production code requires path-component validation, link/ACL checks,
# and output overwrite policy at operation time; this snippet omits
# full security containment logic. Do not run before completing.

# Illustrates command invocation with proper argument boundaries only:
# "$tool" --input "$input" --output "$output" --format json
# rc=$?
# if [ "$rc" -ne 0 ]; then
#     printf 'reporter failed: %d\n' "$rc" >&2
#     exit "$rc"
# fi
~~~

The "after" sample **intentionally comments out the actual call** because validation/authorization logic and a verified tool are not yet present. It illustrates the `executable + argv` boundary, not production-ready code.

### 26.8. Approval conditions

- Verify tool binary source/version, directory permissions, and CI identity.
- Implement explicit validation for `input_name`/`output_name`, covering path traversal, symlinks, and output overwrites.
- Add tests for roots with spaces, filename `-draft.csv`, existing output, nonzero reporter exit, missing input, and different cwd.
- Ensure actual code propagates status, avoids fake success prints, and causes no out-of-root side effects.
- Review deployment context, rollback, and secret exposure.

### 26.9. Specific reviewer comment sample

> "In `eval "$command"`, filenames from positional args are fed back into the Bash source parser. For `Q1 Report.csv`, argument boundaries break; input containing shell metacharacters can also alter the command. Please use an approved executable path + `args=(...)` and invoke `"$tool" "${args[@]}"`. Add exact argv tests and enforce overwrite/output root checks."

### 26.10. What not to do

Do not merely swap `eval "$command"` for `bash -c "$command"`; both add a parsing pass. Never allow `REPORTER` to be an arbitrary executable just because it lives in an environment variable. Never suggest `chmod -R 777` to resolve permission errors.

## 27. Sample review B — PowerShell/CMD picks a different file than intended

**Hypothetical context:** a Windows scheduled task runs a PowerShell script to read an uploaded report and invoke a native executable. Two distinct files exist in the workspace: `report[1].csv` and `report1.csv`.

### 27.1. Code before review

~~~powershell
# CODE UNDER REVIEW — do not run on a real system.
$inputPath = $args[0]
$toolName = $env:REPORT_TOOL

if (Test-Path -Path $inputPath) {
    $command = "$toolName --input $inputPath"
    Invoke-Expression $command
}
~~~

### 27.2. Comment 1 — Test-Path -Path can apply wildcards

In many filesystem cmdlets, `-Path` has wildcard semantics; `[1]` can match a single character rather than literal brackets. `Test-Path` returning true does not prove literal `report[1].csv` exists.

### 27.3. Comment 2 — Invoke-Expression reparses source

`$command` concatenates the input filename and tool selector into PowerShell source. With spaces, quotes, or metacharacters, behavior breaks or unintended code executes. Resolve the executable from a reviewed source and use the call operator with separate arguments.

### 27.4. Comment 3 — env REPORT_TOOL controls the program

Executable names from the environment can be influenced by launchers/parents, and command discovery spans aliases, functions, and modules. For high-privilege scheduled tasks, avoid arbitrary executable selectors; use a trusted absolute executable path or controlled allowlist.

### 27.5. Comment 4 — existence checks do not replace real opens

Right after `Test-Path`, the target file/symlink can change; the process identity may lack read permissions. Handle errors at the real native tool/cmdlet operation instead of treating preflight checks as proof of success.

### 27.6. Post-review pattern for discovery and tool invocation

~~~powershell
# Illustrative in an authorized environment; not yet production-ready.
$exe = 'C:\Approved Tools\reporter.exe'
$inputPath = 'C:\Review Sandbox\report[1].csv'

# Read metadata only, avoiding wrong wildcard candidates.
# $fileInfo = Get-Item -LiteralPath $inputPath -ErrorAction Stop

# Invoke only after executable, input root/ACLs, and tool contract
# are verified:
# & $exe --input $inputPath
# $rc = $LASTEXITCODE
# if ($rc -ne 0) { throw "Reporter failed with exit code $rc" }
~~~

This sample illustrates literal-path boundaries, explicit binaries, and exit status. For a specific PowerShell version, native argv still requires testing; for untrusted input paths, filesystem authorization/containment is needed beyond `-LiteralPath` alone.

### 27.7. CMD wrappers can break a valid PowerShell fix

If `$exe` is actually `reporter.cmd`, the process can pass through the CMD parser; Windows PowerShell 5.1 and PowerShell 7.3+ also differ in native argument handling. Test actual argv for batch targets—especially `%`, `!`, `&`, spaces/quotes, and empty args—rather than substituting `.exe` tests for `.cmd`.

### 27.8. CMD example before review

~~~bat
@echo off
rem DO NOT run with uncontrolled input:
rem set "INPUT=%~1"
rem cmd /c "reporter %INPUT%"
~~~

`%INPUT%` contents can undergo CMD source parsing/reparsing depending on lexical context. The review goal is to avoid building command strings via `cmd /c` when you only need to launch a native executable with an explicit argument interface.

### 27.9. Acceptable reviewer comment

> "`Test-Path -Path` can treat `[1]` as a wildcard, and `Invoke-Expression` reparses the filename as PowerShell code. Please use `-LiteralPath` for file operations, invoke an approved executable path with `&` or an appropriate argv API, and check `$LASTEXITCODE`. Add regression tests with `report[1].csv` and `report1.csv` having distinct contents."

### 27.10. Approval checklist for case B

- Know PowerShell edition/version, script entrypoint, and scheduled-task identity/cwd.
- Know whether the target is a native `.exe`, `.cmd`, script, or function; check `Get-Command -All` if invoked by bare name.
- Input root and permissions reviewed; `-LiteralPath` used on supporting cmdlets.
- Actual argv tested on the deployment Windows runtime, not just PowerShell string output.
- Exit code and file-content oracle present; no out-of-scope output overwrites.

## 28. Sample review C — Python subprocess in CI and containers

**Hypothetical context:** a job runs `release-report.py` inside a CI container. The code invokes `reporter` by name and reads the branch name from pull-request metadata.

### 28.1. Code before review

~~~python
import os
import subprocess

# Hypothetical code UNDER REVIEW; do not run with real data.
branch = os.getenv("PR_BRANCH", "unknown")
command = "reporter --branch " + branch + " --output report.json"

# Risks: shell parsing + PATH lookup, especially in untrusted CI.
# subprocess.run(command, shell=True)
~~~

### 28.2. Finding 1 — branch name enters shell source

Branch names can contain spaces or characters interpreted by the shell/parser when concatenated into a command string. Use a process argument list instead of `shell=True`. If the workflow runs on external PRs/forks, review the runner's token/permission threat model.

### 28.3. Finding 2 — reporter resolved via container job PATH

`reporter` is a bare name subject to runtime lookup; CI images, package managers, setup actions, or writable directories can alter it. Pin the executable/package artifact per policy and test identity in the **exact image digest**.

### 28.4. Finding 3 — output path depends on cwd

`report.json` is a relative path opened relative to the target process's cwd; a CI job may check out into another directory, and `reporter` may overwrite an unintended artifact. Pass an explicit output path under an approved workspace/sandbox root, define an overwrite policy, and verify the result.

### 28.5. Finding 4 — script does not check exit status

`subprocess.run(command, shell=True)` omits `check=True`, letting the caller continue if `reporter` exits nonzero. Beyond process status, verify the output JSON/schema/expected branch summary.

### 28.6. Pattern after review

~~~python
from pathlib import Path
import subprocess

# These values illustrate deployment-controlled configuration.
exe = Path("/opt/approved/bin/reporter")
workspace = Path("/workspace/project")
output = workspace / "artifacts" / "report.json"
branch = "feature/report-review"

# Missing checks for output root/symlinks/file permissions:
# must be added before production.
# result = subprocess.run(
#     [str(exe), "--branch", branch, "--output", str(output)],
#     cwd=str(workspace),
#     shell=False,
#     check=True,
#     capture_output=True,
#     text=True,
#     encoding="utf-8",
#     timeout=60,
# )
~~~

This sample handles the argument boundary yet does not itself prove the executable is trusted, CLI flag grammar, branch validation, filesystem containment, or secure output overwrites.

### 28.7. Docker images define the environment

Having reporter 2.4 on a host laptop while the container image ships reporter 2.1 is common. CI reviews should pin image digests and package sources instead of trusting `which reporter` on the host. If `docker exec` is used for inspection, remember it starts a new process rather than measuring the existing app process.

### 28.8. Tests separating shell quoting from tool behavior

Use a trusted argv inspector with branches like `feature/space name` or `feature/a;b` to assert one argument; then run a reporter test fixture and assert artifact path/content. A command exiting 0 while writing the report to a different cwd must still fail.

### 28.9. Threat model of branch names and CI secrets

Never let PR inputs control tool executables, option names, out-of-sandbox outputs, or elevated workflows. In CI holding credentials, apply least privilege, isolate external contributions, and review third-party actions/packages.

### 28.10. Sample review comment

> "The job concatenates `PR_BRANCH` into `shell=True`, allowing branch strings to be parsed as command source. Please pass an argument list to a pinned approved reporter path, anchor `cwd` and output under a controlled workspace, enable nonzero status checks, and verify the report artifact. Provide tests in the exact CI image, including branches with spaces and output roots with spaces."

### 28.11. Comparison table of the three cases

| Case | Primary root cause | Controls to review |
| --- | --- | --- |
| Bash A | `eval`, cwd, env executable, risky output | Fixed program + argv array + path policy |
| PowerShell/CMD B | Wildcard `-Path`, `Invoke-Expression`, CMD reparse | `-LiteralPath`, native argv, explicit exe |
| Python/CI C | `shell=True`, runner PATH/cwd | Argument list, pinned artifact, CI tests |

**Note:** These "after review" snippets are layer-by-layer technical examples, **not complete production patches** where root authorization, symlink/race controls, permission policies, and program provenance are still missing.

## 29. Code review exercises A–Z with answers

Read each scenario as a PR snippet needing evaluation. The task is to **identify the layer at fault**, write an actionable reviewer comment, and specify tests/evidence to request. Hypothetical outputs do not reflect the current machine.

### Exercise A — Bash calls a bare command name

**Prompt:** A CI script runs `reporter --version` without pinning the executable path. Can it be approved immediately because the name is constant?

**Answer:** Not yet. A constant name avoids arbitrary user-selector risks, yet still depends on PATH order, shell/runner environment, and file provenance. Require verifying binary source/version inside the exact CI image, PATH entry permissions, and whether the executable can be shadowed.

### Exercise B — Prepending to PATH

**Prompt:** A PR adds `PATH="./tools:$PATH"` to a job holding deploy credentials.

**Answer:** `./tools` is a relative entry dependent on cwd and potentially writable by PR code. This is a security concern if a tool name resolves from that entry. Use an approved absolute directory, audit ownership/permissions or pin executable paths, and test in the matching privileged CI context.

### Exercise C — `which` differs from `type`

**Prompt:** External `which reporter` reports `/usr/bin/reporter`, while Bash `type reporter` reports a function.

**Answer:** `which` searches file candidates, whereas Bash `type` reflects the shell command namespace. Inspect the function definition and how it invokes the underlying tool; never conclude the external path runs based on `which` output alone.

### Exercise D — Bash hash lacks an entry

**Prompt:** `hash -t reporter` returns nonzero, while `type -a` finds `reporter`.

**Answer:** An absent hash entry does not prove the tool is missing. Do not clear the cache or alter PATH unless a cached path actually diverges from the candidate.

### Exercise E — Quoting a variable

**Prompt:** Code changes `tool --input $file` to `tool --input "$file"`. Are all risks eliminated?

**Answer:** This only prevents Bash word splitting and globbing during expansion. Reviewers must still check where `tool` resolves from, whether `file` starts with `-` or traverses paths, cwd, permissions, and file identity.

### Exercise F — Semicolon inside a variable

**Prompt:** `file='a; echo SECOND'`, script runs `printf '%s\n' "$file"`. Is this command injection?

**Answer:** Not in this call: the semicolon inside a quoted parameter expansion is data. Injection occurs if the value enters shell source/reparsing via `eval` or `bash -c`. Do not report false positives from the character alone.

### Exercise G — Using `eval` to handle spaces

**Prompt:** The author claims `eval` is needed because filename `Q1 Report.csv` has spaces.

**Answer:** Incorrect. Use an approved executable path and separate arguments/arrays such as `"$tool" "${args[@]}"`. Require actual argv tests for filenames with spaces and quotes.

### Exercise H — Path starting with a hyphen

**Prompt:** `"$tool" "$file"` with `file=-draft.csv`. Will the tool definitely treat it as an input file?

**Answer:** No; the tool's CLI parser may interpret it as an option. Check the contract for `--` or named option/path syntax, and test reading the file in a sandbox.

### Exercise I — Relative cwd

**Prompt:** A script runs via cron and opens `./data/report.csv`, yet tests only ran from the repository root.

**Answer:** Evidence is missing for the cron process's cwd. Use a root from trusted config or control cwd at launch, and test invoking from a different directory.

### Exercise J — Script output via redirection

**Prompt:** `reporter > "$out"` where `out` may be a symlink to a critical file.

**Answer:** Shell redirection can truncate the target immediately when starting the command. Output policy, permissions/root containment, symlink handling, and atomic/recovery design are needed; quoting does not stop overwrites.

### Exercise K — Symlink chain

**Prompt:** `type -P reporter` returns `/usr/local/bin/reporter`, a symlink to `current`.

**Answer:** The final executable is not yet verified; inspect metadata/link chain, package provenance, and deployment environment. The target can change, and TOCTOU is not eliminated by a `readlink` preflight check alone.

### Exercise L — Shebang via `env`

**Prompt:** Script path is absolute, yet its shebang is `#!/usr/bin/env python3`.

**Answer:** `env` searches PATH for the interpreter when executed via shebang, adding another lookup. Reviewers must inspect interpreter/version and the launcher's PATH/trust context.

### Exercise M — Pipeline exit status

**Prompt:** Bash runs `reporter ... | tee result.log`, checks only `$?`, and sees 0.

**Answer:** By default, Bash pipeline status comes from the last command; upstream `reporter` may have failed. Use `pipefail`/`PIPESTATUS` appropriately, capture status immediately, and assert artifact validity. `tee` can write logs even when `reporter` fails.

### Exercise N — PowerShell wildcard

**Prompt:** `Get-Content -Path $file` receives literal name `[draft].txt`.

**Answer:** Many cmdlets treat `-Path` as a wildcard. Use `-LiteralPath` where supported, and add a test with two differently named/content files to prove the wrong one is not opened.

### Exercise O — PowerShell call operator

**Prompt:** Author changes `Invoke-Expression "$exe --input $file"` to `& $exe --input $file`.

**Answer:** An improvement because it avoids reparsing a code string; still verify `$exe` is a trusted path/command, check native argument behavior for the PowerShell version, and verify CLI option handling of `$file`.

### Exercise P — Start-Process ArgumentList

**Prompt:** PowerShell calls `Start-Process -ArgumentList @('--input','Q1 Report.csv')` and claims "every element is always one argv".

**Answer:** Not universally guaranteed: how the API builds the command line and how the target parses it can differ. Require an inspector test on the real runtime, or `ProcessStartInfo.ArgumentList` if supported by the .NET version, along with trusted `FileName` checks.

### Exercise Q — CMD delayed expansion

**Prompt:** Filename `a!b.csv` gets mangled in a batch file using `EnableDelayedExpansion`.

**Answer:** Audit `!VAR!` expansion and each CMD parsing layer; filenames with `!` are not inherently invalid on Windows. Test with `Enable/DisableDelayedExpansion` on the actual path instead of applying Bash escaping.

### Exercise R — PATHEXT

**Prompt:** A Windows folder holds both `reporter.cmd` and `reporter.exe`, and the task calls `reporter` without an extension.

**Answer:** Depending on shell/PATHEXT/launcher, either file may run. If the native `.exe` is required, pin path+extension and verify source. Do not edit system-wide PATHEXT to fix one job.

### Exercise S — Python `shell=False`

**Prompt:** `subprocess.run(["reporter","--input",user_file], shell=False)`. Does this prevent all abuse automatically?

**Answer:** No. It normally avoids shell reparsing for native programs, yet the executable still looks up via environment; option injection, traversal, output policy, and Windows batch nuances remain. Reviewers must allowlist programs and validate inputs.

### Exercise T — Prefix string path check

**Prompt:** Python checks `str(candidate).startswith("/srv/reports")` to block reads outside root.

**Answer:** Fails on `/srv/reports-old`. Use path-aware comparisons/OS APIs and address symlink/TOCTOU at real open time; never treat `resolve` preflight as an absolute security guarantee.

### Exercise U — Correct interpreter

**Prompt:** `python --version` and `pip --version` report different environments.

**Answer:** Verify the app's `sys.executable` and `/path/to/app/python -m pip --version`, venv configuration, and package locations. Never install global packages merely to make versions look aligned.

### Exercise V — `npm run`

**Prompt:** `eslint` inside `npm run lint` differs from `eslint` outside in the terminal.

**Answer:** The npm script runner normally prepends `node_modules/.bin` to PATH, selecting the local CLI. Reviewers should test the exact npm script context and package lockfile rather than inferring from global executables.

### Exercise W — CI secrets

**Prompt:** A PR from a fork can replace `./bin/reporter` in the PATH of a runner holding deploy keys.

**Answer:** Severe trust-boundary risk. Restrict permissions/secrets in external PR jobs, use approved binaries/paths, audit writable directories, and isolate pipelines; never execute suspect candidates.

### Exercise X — Docker exec env

**Prompt:** A reviewer runs `docker exec container env` and concludes the app process uses that identical PATH.

**Answer:** `docker exec` launches a new process and does not measure the environment of an already-running app process. Inspect the container/image/entrypoint and app process diagnostics; verify permissions and provenance too.

### Exercise Y — Newer version

**Prompt:** A reviewer sees JDK 17 in the build, has JDK 21 on their laptop, and demands an immediate upgrade.

**Answer:** Check project/toolchain compatibility requirements first. JDK 17 may be intentionally pinned; do not upgrade solely because a version is newer or to match local terminals.

### Exercise Z — When to approve?

**Prompt:** Quoting is fixed, `shellcheck` is clean, and `reporter` returns 0; yet the output path written and CI executable source are unknown.

**Answer:** Insufficient for a job with significant write impact. Require runtime executable identity/provenance, allowed output root/overwrite policy, actual argv/file-content assertions, and tests in the real CI context; if access is lacking, mark `NEEDS_RUNTIME_VERIFICATION`.

### 29.1. True/False reinforcement table

| Statement | True/False | Reason |
| --- | --- | --- |
| Quoting `"$tool"` proves the binary is trusted | False | Affects parsing only |
| Every command word is resolved via PATH | False | Builtin/alias/function/cmdlet |
| External `which` always reflects Bash aliases | False | Usually lacks shell state |
| `type -a` helps inspect multiple meanings in Bash | True | Shell-aware |
| `command -v` always returns an absolute file path | False | May be builtin/function/alias |
| An empty Bash hash table proves a tool is uninstalled | False | Merely uncached |
| Names with a slash in POSIX shell skip PATH lookup | True | Explicit path |
| Unquoted `$file` can word-split/glob in Bash | True | Expansion semantics |
| A `;` inside a quoted variable becomes a command separator | False | Not reparsed automatically |
| `eval` can reparse data as shell code | True | Data/code boundary |
| `"$@"` preserves multiple Bash positional arguments | True | When quoted |
| `--` is supported by every CLI | False | Target-dependent |
| Quoting eliminates path traversal | False | Separate filesystem policy |
| Preflight `exists` eliminates symlink races | False | TOCTOU |
| Absolute executable path guarantees no tampering | False | File/link/parent trust |
| `-LiteralPath` prevents PowerShell wildcard matching | True | On supporting cmdlets |
| `-LiteralPath` enforces authorization | False | Does not replace ACL/root policy |
| PowerShell `where` usually aliases `Where-Object` | True | Windows locator is `where.exe` |
| `Start-Process -ArgumentList` always preserves exact argv | False | API/native parsers differ |
| CMD `PATHEXT` can influence which file runs | True | Per shell/search rules |
| `.cmd` behaves identically to native `.exe` from Python | False | Can go through CMD parsing |
| Python `shell=False` removes all executable risks | False | Lookup/CLI/paths remain |
| CI processes always share the developer terminal's PATH | False | Separate environment |
| `docker exec env` is the app process environment | False | New exec process |
| A version flag is sufficient proof of provenance | False | Still executes the program |
| Exit 0 proves the right file was written | False | Needs a business oracle |
| Clean static lint replaces runtime integration tests | False | Blind to filesystem/runtime |
| Reviewers must separate facts from hypotheses | True | Avoids false conclusions |

## 30. Pre-approval script review checklist

Use this checklist in real code reviews. Not every item applies to every script; when inapplicable, record the reason rather than marking "verified" without evidence.

### 30.1. Entry point, shell, and environment

- [ ] Have I identified whether the script is invoked from Bash, POSIX sh, PowerShell, CMD, Python, CI, a service, or another launcher?
- [ ] Do I know whether shebang/extension actually determines the interpreter at this entrypoint?
- [ ] Have I distinguished interactive/login/non-interactive startup and which profiles load?
- [ ] Do I know the working directory of the **executing process**, rather than assuming the script directory?
- [ ] Have I identified local/SSH/WSL/container/IDE/CI/service context?
- [ ] Have I identified the job's user, permissions, network/filesystem mounts, and sensitive credentials?
- [ ] Did I avoid inferring service PATH from the reviewer's terminal PATH?
- [ ] Have I verified PATH/PATHEXT from managed configuration rather than a laptop?
- [ ] Have I checked whether the environment can change between setup steps and runtime steps?
- [ ] Can I state the exact version/toolchain the project actually requires?

### 30.2. Command discovery and provenance

- [ ] Are all external command names inventoried, including commands inside wrappers/functions?
- [ ] Have I distinguished aliases, functions, builtins/cmdlets, and native executables?
- [ ] For Bash, do I know when to use `type -a`, `command -v`, and `hash -t`?
- [ ] Did I avoid treating external `which` as sole ground truth?
- [ ] Did I avoid clearing the Bash hash before capturing evidence during investigation?
- [ ] For PowerShell, did I check `Get-Command -All` with `CommandType`/`Definition`/`Path`?
- [ ] For Windows, have I checked `where.exe`, current directory, and `PATHEXT` where relevant?
- [ ] Did I avoid confusing Windows PowerShell `where` with `where.exe`?
- [ ] When a specific executable is needed, is its path pinned from a trusted source or allowlist?
- [ ] Do I know whether the directory holding the binary is writable by untrusted actors?
- [ ] Have I inspected symlinks/junctions, script shebangs, wrappers, or shim chains?
- [ ] Did I avoid treating an absolute executable path as sufficient proof of integrity?
- [ ] Have I verified the target's actual interpreter/runtime where needed, not just the launcher path?
- [ ] Did I avoid running `--version`/`--help` on a binary suspected of tampering?
- [ ] Have I examined dependency/plugin/DLL/library lookups in high-provenance jobs?

### 30.3. Data, quoting, and argument boundaries

- [ ] Have I labeled the origin of every input value: user, config, env, command output, PR metadata?
- [ ] Did I confirm user-controlled paths/branches are not concatenated into source strings for `eval`/`bash -c`?
- [ ] Is `Invoke-Expression` avoided with data when only arguments are needed?
- [ ] Is `cmd /c` command string construction avoided for untrusted inputs?
- [ ] In Bash, are path literals passed via `"$var"` or array elements?
- [ ] In Bash wrappers, is `"$@"` used when forwarding every argument intact?
- [ ] In Python, do native subprocesses receive executable and argument lists where appropriate?
- [ ] Have I checked native argv behavior for the PowerShell version and target executable?
- [ ] Did I avoid assuming `Start-Process -ArgumentList` guarantees exact argv across all runtimes?
- [ ] When invoking Windows batch files, have I reviewed CMD percent/delayed expansion and reparsing?
- [ ] Have I tested filenames with spaces in both basename and parent directory?
- [ ] Have I tested leading dashes, quotes, brackets, wildcard-like names, empty strings, and Unicode?
- [ ] Have I distinguished data strings containing semicolons from actually parsed shell code?
- [ ] Have I verified whether the target CLI supports end-of-options `--`?
- [ ] Are users prevented from choosing arbitrary executable/flag names outside approved operations?
- [ ] Are both output and input paths checked against separate authorization beyond quoting?
- [ ] Is parsing `ls`/newline output as filename records avoided on POSIX?
- [ ] Is shell-specific syntax respected instead of applying Bash escaping to PowerShell/CMD?

### 30.4. Filesystem identity and side effects

- [ ] Do all relative paths have a clear base/cwd contract?
- [ ] Have I distinguished file paths from directory paths and missing/empty values?
- [ ] Did I avoid string-prefix checks for path containment?
- [ ] Have I evaluated path traversal, symlinks, reparse points, mounts, and link-target trust?
- [ ] Do I recognize preflight `exists`/`resolve` does not stop all TOCTOU races?
- [ ] Is there an overwrite/no-clobber/atomicity or rollback policy for output files?
- [ ] Did I account for shell redirections truncating files before the child launches?
- [ ] Have I inspected permissions/ownership/ACLs instead of "fixing" by raising privileges?
- [ ] Have I checked Windows drive-relative/UNC/reserved names when Windows is supported?
- [ ] Have I considered case sensitivity and Unicode normalization on target filesystems?
- [ ] Have I tested `-`-prefixed filenames at both shell and tool parser layers?
- [ ] Do I know which process actually opens/writes the file behind wrappers/launchers where needed?
- [ ] Are there tests verifying actual file content/identity rather than only file size or exit 0?
- [ ] Are tests prevented from deleting or writing outside the sandbox?
- [ ] Are cleanup/recovery paths defined for partial failures and rerun jobs?

### 30.5. Errors, logs, and reproducibility

- [ ] Are child exit codes checked and propagated properly in Bash/PowerShell/CMD/Python?
- [ ] Have I reviewed pipeline error masking (`pipefail`/`PIPESTATUS` where appropriate)?
- [ ] Do I recognize `set -e` does not guarantee every failure aborts?
- [ ] Are status, stdout, stderr, and output schema checked separately?
- [ ] Did I verify "Success" is never printed before confirming the real operation?
- [ ] Are timeouts, retry policies, and idempotence defined appropriately?
- [ ] Are full environments, argv with secrets, and credentials excluded from logs?
- [ ] Are logged filenames with newlines/control chars escaped/structured?
- [ ] Can output artifacts be traced to a shareable operation/case ID?
- [ ] Do I recognize running process runtimes can differ from lookups in a newly opened terminal?
- [ ] Have I separated facts, inferences, runtime verification gaps, and blockers?
- [ ] Was the code tested on the real OS/shell/edition and deployment launcher?
- [ ] Are regression tests included for spaces, Unicode, CLI options, wrong cwd, and failures?
- [ ] Did I avoid treating platform-limitation SKIPs as PASS?
- [ ] Did I avoid treating clean linter/static checks as a substitute for integration evidence?

### 30.6. Priority assessment rubric

| Level | When to consider | Review action |
| --- | --- | --- |
| **Critical Blocker** | Untrusted path/command can run under high privileges, write/delete outside root, or leak secrets | Block merge/execution, engage security owner and fix boundary |
| **Major** | Can select wrong binary, output file, or interpreter, or swallow errors causing data loss | Require code fix + regression test before merge |
| **Moderate** | Conditional portability/cwd/quoting bug with bounded impact | Recommend fix with tests in supported scope |
| **Minor** | Unclear diagnostic, extra test coverage, formatting issue without behavior change | Comment improvement without inflating into a security issue |
| **Needs evidence** | Lacking runtime/CI access or deployment contract unclear | Request owner-supplied evidence without guessing |

Severity depends on **privileges, data origin, reproducibility, business impact, and security conditions**, not merely whether `eval` or `PATH` appears in code. Even dangerous-looking syntax inside an isolated test must be judged under the actual threat model.

### 30.7. Five closing questions before approval

1. **Who controls the command name in source?** Could it be a different alias, function, builtin, or extension?
2. **Which file or shim is selected in the target environment?** Can it be shadowed or swapped by a lower-trust party?
3. **Which exact arguments and environment reach the real process?** Is data reparsed as shell code?
4. **Which file is actually read/written, and under what privileges?** Are there traversal, symlink, overwrite, or race risks?
5. **What evidence proves the work succeeded?** Are runtime identity, exit status, output oracle, regression tests, and rollback in place?

### 30.8. Short decision flow

~~~text
Source command / path
         |
         v
Shell/parser/launcher identified?
       /   \
     No     Yes
     |       |
 Request     v
 evidence  Command name from trusted source?
             /   \
           No     Yes
           |       |
       Block/fix   v
       allowlist  Command resolution/file identity clear?
                   /   \
                 No     Yes
                 |       |
              Verify     v
             PATH/shim  Args passed strictly as data?
                          /   \
                        No     Yes
                        |       |
                    Fix parser  v
                              Root/permissions/side effects valid?
                                  /   \
                                No     Yes
                                |       |
                             Fix policy v
                                      Runtime tests and status pass?
                                          /   \
                                        No     Yes
                                        |       |
                                     Request   Approvable
                                     evidence  within scope
~~~

**Conclusion:** In shell script reviews, the question **"which path and program will actually run"** must be answered with **layered evidence**, never merely by checking for quotes or running `--version`. Trace from source, shell parser, alias/function/cmdlet, PATH/PATHEXT/cache, file identity, and symlink/shim down to interpreter/process, argv, permissions, and accessed resources. Bash needs quoting/arrays/`"$@"` and avoiding `eval` on data; PowerShell requires distinguishing `Get-Command`, `-LiteralPath`, native args, and `Invoke-Expression`; CMD involves percent/delayed expansion and batch reparsing; Python should use process argv lists and filesystem APIs with separate authorization. Approve only when executable sources are trusted, input/output paths are controlled, failures/statuses are handled, tests run in the **real deployment environment**, and remaining assumptions are explicitly documented. Good reviews catch bugs and help authors build automation that is **safe, reproducible, verifiable, and maintainable**.