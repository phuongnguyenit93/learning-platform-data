# Find shell invocation: locating every shell and OS process invocation in code review

## Learning objectives

After this lesson, learners will be able to:

1. Explain why **finding shell/process invocations** is a mandatory step when reviewing risks of **OS command injection**, argument injection, path traversal, and execution privilege abuse.
2. Distinguish **shell invocation** from **direct process execution**, as well as application-controlled commands from executables, arguments, and environments influenced by clients.
3. List direct and indirect **sinks** in Node.js, Python, Java, Go, PHP, Ruby, .NET, scripts, build tooling, containers, and CI/CD.
4. Apply the methodology **broad search → classify results → trace dataflow backwards → confirm behavior** without jumping to conclusions from a single keyword.
5. Detect shell invocations obscured through **wrappers/helpers, framework plugins, build commands, workers/queues, dependencies, fallback paths, or platform-specific behavior**.
6. Analyze untrusted sources: HTTP input, message queues, database fields, filenames, webhooks, environment, configuration, and tenant-admin-supplied data.
7. Understand why **`shell: false` or `shell=False` is insufficient** when executables, options, paths, or tool capabilities are uncontrolled.
8. Evaluate **argv arrays, executable allowlists, `--` option terminators, path ownership, least privilege, cwd/env, timeouts, output handling**, and authorization.
9. Document review evidence including **call site, input provenance, target program, shell behavior, command/argument control, privileges, and mitigation**.
10. Design unit/integration tests so a regression suite catches changes that accidentally reintroduce untrusted data into a shell.

## 1. Why must we “Find shell invocation”?

In an application, an OS command invocation is a point where the program **spawns another process** or asks **a shell to interpret a command**. This is a privileged **execution boundary**: the child process can read/write files, access the network, invoke system utilities, spawn further processes, or print sensitive data.

An injection-prevention effort needs to identify **precisely** where this boundary exists, because relevant code often lives outside HTTP controllers:

```text
HTTP request
  -> service
      -> helper: convertDocument(...)
          -> process runner
              -> /bin/sh -c "converter ..."

Queue consumer
  -> notification job
      -> shared CommandRunner.run(...)
          -> spawned process

Scheduled task
  -> build/export adapter
      -> third-party library
          -> image or archive utility
```

If you only search for `exec(` inside controllers, you may miss a helper invoking a shell via `spawn(..., {shell:true})`, a Windows fallback, or a `Makefile` invoked from CI.

**Goal of this lesson:** design a discovery workflow with **sufficient coverage and verification**, rather than merely memorizing a list of dangerous APIs.

## 2. Definitions: shell invocation, process invocation, and command sink

**Shell invocation:** a shell such as `sh`, `bash`, `zsh`, `cmd.exe`, or `powershell.exe` receives and interprets a command string/script. A shell has its own grammar for quoting, pipelines, redirection, substitutions, variables, and separators.

**Direct process invocation:** the application invokes an executable with argv directly via a process-creation API, without asking a shell to parse the entire command line. For example, Python `subprocess.run(["/usr/bin/tool", "--input", path], shell=False)`.

**Command sink:** an execution point where data becomes an executable path, command text, option, argument, stdin protocol, environment, or config/script file read by the child process.

| Call path | Does a shell interpret the string? | Primary risk to review |
| --- | --- | --- |
| `exec("tool " + value)` in Node.js | Normally uses a shell | Shell syntax injection |
| `spawn("tool", [value], {shell:false})` | Normally no shell | Argument/option injection, program semantics |
| `spawn("sh", ["-c", command])` | Yes, explicitly invokes shell | Shell syntax injection |
| `subprocess.run(argv, shell=False)` in Python | Normally no | Executable/argv/path/environment control |
| `subprocess.run(command, shell=True)` | Yes | Shell syntax injection |
| `ProcessBuilder("sh","-c", command)` | Yes, via `sh` | Shell syntax injection |
| `exec.Command("tool", value)` in Go | Does not open a shell automatically | Argument semantics and executable control |
| `docker run ... sh -c ...` | Has a shell inside the container | Container command, quoting, privilege boundaries |

**Do not label every direct process call as command injection.** A call site with a fixed executable, fixed argv, least privilege, and no external input can be a legitimate operation. However, every process-creation path is a **sink worth inventorying** to prove the scope of control.

## 3. Two questions a reviewer must keep separate

**Question A — Is there shell interpretation?**

- Does the caller pass a command string to a shell API?
- Is there `sh -c`, `bash -lc`, `cmd /c`, `powershell -Command`, or equivalent?
- Does the API implicitly launch a shell due to `shell=true` or a default?
- Is there a shell script/Makefile/CI script acting as an intermediary?

**Question B — Even without a shell, what capabilities does input still control?**

- Executable path or subcommand?
- Options starting with `-`, `--`, or slashes depending on tool/OS?
- Input/output file path, directory, URL scheme, or network destination?
- Environment variables, config files, working directory?
- Arguments causing the tool to execute scripts, access files, upload, or delete data?

A reviewer who only checks `shell:false` might overlook a client sending `"--output=/etc/..."` to a utility with file-write permissions.

**Conclusion:** having no shell parser substantially reduces the **shell metacharacter injection** surface, but is not proof that **every command invocation is safe**.

## 4. Trust boundary model when reviewing command execution

```mermaid
flowchart TD
    A["Untrusted source: HTTP, DB, queue, file, env"] --> B["Application validation + authorization"]
    B --> C{"Command-building path"}
    C --> D["Shell command string"]
    C --> E["Executable + typed argv"]
    D --> F["Shell parser: substitutions, pipelines, redirection"]
    F --> G["Target executable"]
    E --> G
    G --> H["Option parser / file paths / network / side effects"]
    H --> I["stdout, stderr, files, logs, artifacts"]
    J["Code review"] -.-> C
    J -.-> F
    J -.-> H
    J -.-> I
```

You must identify the **source** of each component and the **subsequent interpretation point**. For example, the same filename string might:

1. Be HTTP data in a controller.
2. Be decoded/normalized into a path.
3. Be concatenated into a command string.
4. Be interpreted by the shell as syntax.
5. Or, if argv is used, be interpreted by the child program as an **option**.

**Taint analysis** should mark data from untrusted sources to the sink, while recording **intermediate transformations** such as validation, mapping, escaping, and authorization.

## 5. Source map: where does untrusted data appear?

Do not search only for `req.body`. Common sources include:

| Source | Examples | Why trace it |
| --- | --- | --- |
| **HTTP** | body/query/path/header/cookie | User directly chooses values |
| **GraphQL** | arguments/variables/nested input | Resolvers may call execution helpers |
| **WebSocket/SSE** | messages, job commands | Bypasses traditional REST controllers |
| **Queue** | import/export/render tasks | Payload may originate from an earlier request |
| **Database** | saved filename/template/URL | Second-order command injection |
| **File upload** | filename, archive entry, document metadata | Parsers/tools may process content-dependent paths |
| **Environment** | `PATH`, `HOME`, locale, search paths | Can be altered by deployment/job config |
| **Config/feature flags** | executable name, flags, script path | Editable by admins or external providers |
| **Webhook** | URLs, repository refs, file names | Third-party content crosses trust boundary |
| **CI variables** | branch/tag/commit message | Originates from VCS or contributors |
| **LLM/agent output** | tool request arguments | Untrusted text fed into actions |
| **Support/admin UI** | custom report/filter | Has permissions, yet should not arbitrarily choose commands |

**“Stored in the DB” does not make data trusted.** If a user entered a filename and hours later a worker concatenates that filename into a shell script, the risk is **second-order injection**.

Conversely, constants written in organization-controlled source code do not automatically become attacker-controlled just because they are strings. Reviewers need evidence of provenance, not arbitrary labeling.

## 6. Step 1: scope the code review before searching

Starting from a change request or audit:

1. Identify **service/repository, commit range, languages, and runtimes**.
2. List **entrypoints**: HTTP/API, queue workers, cron jobs, CLI commands, build/deploy pipelines.
3. Inspect **shared libraries** and wrappers used by those entrypoints.
4. Separate **production code** from test fixtures, mocks, generated docs, and vendor dependencies.
5. Check the **OS/container runtime** and supported platforms (Linux/Windows/macOS).
6. Identify **execution identities**: user/container UID, service account, permissions, mounts, egress.
7. Document access limits: code or dependencies whose source is unavailable for review.
8. Establish alternative verification methods for binary-only or third-party API components.

In a small PR, focus on changed files, yet still trace into **command runners** that may live in an unchanged shared library. In a full-module audit, inventory all sinks and owners.

**Do not conclude “no shell invocations” from a search run on only a few changed files.** Any accurate conclusion must be bounded to the inspected scope.

## 7. Step 2: find process-creation APIs via static search

An initial strategy is searching by **API family**, not just the word `exec`. The example `rg` commands below are **to illustrate review techniques in an authorized repository**, not instructions to run directly against unauthorized systems:

```bash
# Search broad candidates; review results manually.
rg -n --glob '!node_modules/**' --glob '!vendor/**' \
  'child_process|subprocess|ProcessBuilder|Runtime\.getRuntime|os/exec|ProcessStartInfo' .

rg -n --glob '!node_modules/**' --glob '!vendor/**' \
  '\b(exec|execFile|spawn|spawnSync|popen|system|shell_exec|passthru)\b' .

rg -n --glob '!node_modules/**' --glob '!vendor/**' \
  'sh -c|bash -c|bash -lc|cmd /c|powershell.*-Command|shell\s*[:=]\s*true' .
```

`rg` results are only **candidate locations**. Matches may be in comments/documentation, or an `exec` method may be a database API rather than an OS command.

**Caveat:** The regex searches above cannot cover aliases, reflection, dynamic imports, generated code, function wrappers, or specialized syntax. Globs excluding `vendor` or dependencies are only to raise initial signal; **they do not mean dependencies are excluded from the threat model**. A separate dependency review pass is still required.

## 8. Additional search passes to reduce false negatives

After a broad search, reviewers should also:

- Search **imports** and **aliases**, e.g., `const { exec: run } = require("node:child_process")`.
- Search internal wrapper names: `CommandRunner`, `ProcessExecutor`, `runTool`, `executeProgram`.
- Search **command strings**: `"sh"`, `"/bin/bash"`, `"cmd.exe"`, `"powershell.exe"`.
- Search `-c`, `-Command`, `/c` **in the context of** process APIs.
- Search `package.json scripts`, `Makefile`, `Taskfile`, pipeline files, `Dockerfile`.
- Search `shell:true`, `shell=True`, `UseShellExecute`, and process-start options.
- Search library methods that may invoke external tools: image converters, archive helpers, Git wrappers, PDF renderers.
- Search custom configuration for binary/tool paths, per-tenant scripts, command templates.
- Search **error paths/retry paths**, since fallbacks may invoke a shell when the primary safe API fails.
- Search test mocks named after the target wrapper to trace back to the implementation.

**Priority strategy:** start from imports/call sites that are definitely process APIs → trace helpers calling them → inspect dataflow from untrusted sources. Avoid reading 10,000 unclassified matches of the word `run`.

## 9. Node.js: identifying child_process APIs

In Node.js, the API group typically needing inspection:

```javascript
import {
  exec,
  execSync,
  execFile,
  execFileSync,
  spawn,
  spawnSync,
  fork,
} from "node:child_process";
```

| API | Review point |
| --- | --- |
| `exec(command)` / `execSync(command)` | Command string executed by a shell |
| `execFile(file,args)` | Usually no shell by default; check `file`, `args`, options |
| `execFileSync(file,args)` | Like `execFile`, also blocks the event loop |
| `spawn(file,args)` | No shell by default; check `shell` option and argv |
| `spawnSync(file,args)` | Like `spawn`, synchronous |
| `fork(modulePath,args)` | Creates a Node child process; not a shell by default, yet module path, IPC, and permissions matter |
| `promisify(exec)` | Async wrapper around base API; check import/alias |
| External helpers like `execa` | Read exact version and options; do not assume all methods share semantics |

**Shell injection risk example:**

```javascript
import { exec } from "node:child_process";

// Unsafe if filename from user can affect shell grammar.
exec("convert-tool --input " + req.body.filename, callback);
```

**Direct process example with clearer argv structure:**

```javascript
import { execFile } from "node:child_process";

// approvedPath must be authorized, resolved, and checked against path policy.
execFile(
  "/opt/app/bin/convert-tool",
  ["--input", approvedPath],
  { shell: false, timeout: 5000, maxBuffer: 8192 },
  callback
);
```

`execFile` does not make `approvedPath` safe by itself. The tool can still accept URLs/paths/options with side effects, and output/stderr can be sensitive.

## 10. Node.js: shell flags, aliases, and wrappers

All of these snippets must be flagged:

```javascript
// Explicit shell:
spawn("convert-tool", [userValue], { shell: true });

// Explicit shell via executable:
spawn("/bin/sh", ["-c", "convert-tool " + userValue]);

// Alias obscuring call site:
import { exec as runCommand } from "node:child_process";
runCommand(buildCommand(input));

// Promisify does not change semantics:
import { promisify } from "node:util";
const execAsync = promisify(exec);
await execAsync("convert-tool " + input);
```

Verify:

1. Where does `buildCommand` get raw input?
2. Can the `shell` option be passed through from client/config?
3. Are `cwd` and `env` controllable?
4. Is the executable path fixed and trustable?
5. On Windows, is the tool a `.bat`/`.cmd` batch script requiring a shell path per API/platform contract?
6. Is there a retry/fallback from `execFile` to `exec` after an error?
7. Are `maxBuffer`, timeout, and output redaction appropriate?
8. Is the caller authorized to run that tool?

**Do not assume Linux and Windows behavior are identical.** On Windows, executing batch files and command-line quoting follow different rules. Reviewers must test on **the actual target OS supported**.

## 11. Python: `subprocess`, `os.system`, and the `popen` family

Python code can spawn processes via:

```python
import subprocess
import os

# Shell source; review tightly when command comes from input.
subprocess.run("tool --name " + name, shell=True)

# Shell source handled by os.system.
os.system("tool --name " + name)

# Direct argv: better for shell grammar, still need to check arguments.
subprocess.run(
    ["/usr/bin/tool", "--name", name],
    shell=False,
    check=True,
)

# Another helper creating a process:
subprocess.Popen(
    ["/usr/bin/tool", "--name", name],
    shell=False,
)
```

Besides `run` and `Popen`, search for:

- `subprocess.call`, `subprocess.check_call`, `subprocess.check_output`.
- `os.popen`, `os.system`.
- `asyncio.create_subprocess_shell` and `asyncio.create_subprocess_exec`.
- Legacy helpers or custom wrappers.
- Tools such as `pexpect` and process managers if used by the application.
- Test/packaging scripts invoking a shell during app deployment.

**`shell=False` + an argument list is the right direction**, but if `argv[0]` is chosen by the user or `argv` contains a dangerous option, risk remains. Also do not infer from a string `subprocess.run("tool", shell=False)` that Python will invoke a shell — semantics depend on platform, API, and argument form.

## 12. Java: `Runtime.exec` and `ProcessBuilder`

In Java, `Runtime.getRuntime().exec(...)` and `ProcessBuilder` spawn child processes.

```java
// Direct process call; does not invoke a shell to parse command strings by default.
Runtime.getRuntime().exec(
    new String[] {"/usr/bin/tool", "--name", name}
);

// ProcessBuilder with argv:
new ProcessBuilder("/usr/bin/tool", "--name", name)
    .start();

// Explicit shell invocation:
new ProcessBuilder(
    "/bin/sh", "-c", "tool --name " + name
).start();
```

**Easily misunderstood point:** `Runtime.exec(String)` is not generally equivalent to `sh -c` on Unix; it splits the command per Java's API without applying all shell expansion/redirection. Still, risks exist around **argument splitting**, executable control, and tool-specific option semantics.

Inspect:

- Where does `ProcessBuilder.command(...)` come from?
- Is there a wrapper using `"sh","-c"`?
- Is `pb.environment()` modified by untrusted input?
- Does `pb.directory(...)` contain an unauthorized path?
- Does `inheritIO()` leak stdout/stderr into logs?
- Do `redirectOutput/redirectError` point to a client-chosen file?
- Are `waitFor`/timeout/cancellation and descendant processes managed?

**Do not search only for `Runtime.exec`.** Many modern codebases use `ProcessBuilder` inside a dependency or helper class whose name does not mention shell.

## 13. Go: `os/exec` and when it still opens a shell

In Go, `os/exec` provides `exec.Command`/`exec.CommandContext`:

```go
package tools

import (
    "context"
    "os/exec"
)

// Direct executable + argv.
func Verify(ctx context.Context, approvedPath string) error {
    cmd := exec.CommandContext(
        ctx,
        "/usr/bin/file",
        "--",
        approvedPath,
    )
    return cmd.Run()
}
```

The `--` here **depends on the specific tool**; reviewers must confirm the executable supports the option terminator and behaves as expected.

A shell invocation **explicitly requested by code**:

```go
cmd := exec.Command(
    "/bin/sh",
    "-c",
    "file " + rawInput,
)
err := cmd.Run()
```

Review points:

- `exec.Command` by itself **does not run a shell to parse metacharacters**.
- `CommandContext` binds cancellation, but process cleanup must be tested, especially for descendants.
- Executable path should not be chosen by the client.
- `cmd.Env`, `cmd.Dir`, `cmd.Stdin`, `cmd.Stdout`, `cmd.Stderr` need explicit contracts.
- Do not invoke a shell via `"bash"` with fixed args and assume safety if the command string still contains raw values.
- Output from `CombinedOutput` or errors must be classified rather than sent straight to HTTP/logs.

## 14. Ruby, PHP, and .NET: expanding the sink inventory

**Ruby:**

```ruby
# Needs review if input controls command string.
system("tool --name " + user_name)
output = `tool --name dynamic`
IO.popen(["/usr/bin/tool", "--name", user_name]) { |io| io.read }
```

The line `output = ...` illustrates **Ruby backtick command execution**, rendered in Markdown using inline execution syntax as Ruby syntax. When reviewing Ruby, also search for `Kernel.system`, `exec`, `spawn`, `Open3.capture3`, `IO.popen`, `%x`, and wrappers.

**PHP:**

```php
<?php
// APIs related to command execution:
$output = shell_exec("tool --name " . $input);
system("tool --name " . $input);
exec("tool --name " . $input, $lines, $status);
passthru("tool --name " . $input);
$proc = proc_open($command, $descriptors, $pipes);
?>
```

Several PHP APIs process commands via a shell; with `proc_open`, behavior can vary by **string vs. array command** and runtime/platform. Review the actual version, `escapeshellarg`/`escapeshellcmd` limitations, executable control, and argument semantics.

**.NET:**

```csharp
using System.Diagnostics;

var start = new ProcessStartInfo {
    FileName = "/usr/bin/tool",
    UseShellExecute = false
};
start.ArgumentList.Add("--name");
start.ArgumentList.Add(name);
Process.Start(start);
```

In .NET, `UseShellExecute` controls startup/OS shell integration, but **you should not infer from a boolean alone whether a command string is parsed by a shell like `sh -c` across every platform**. Search for `cmd.exe /c`, `powershell -Command`, `Process.Start`, `ProcessStartInfo.Arguments` vs. `ArgumentList`, and wrappers.

**Note:** Each language has different quoting/splitting rules. A scanner whitelist cannot replace reading **the exact documentation for the deployed API/version**.

## 15. JavaScript/Python/Ruby aliases: search by dataflow, not function name

A sink can be masked by an arbitrary name:

```javascript
import { execFile as launch } from "node:child_process";

export function makeThumbnail(path) {
  return new Promise((resolve, reject) => {
    launch("/usr/local/bin/thumb", ["--input", path], (err) => {
      if (err) reject(err);
      else resolve();
    });
  });
}
```

A search looking only for `execFile(` **will not detect `launch(`**. Workflow:

1. Find `child_process` imports.
2. Record the alias `execFile → launch`.
3. Find call sites of `launch`.
4. Find exports and services calling `makeThumbnail`.
5. Trace input `path` to route/queue/DB.
6. Check path ownership, option semantics, working directory, output location.
7. Check runtime privileges and resource limits.
8. Record the sink in the inventory for regression tests.

**Call-graph-level code review** matters more than raw hit counts from `rg`. For reflection/dynamic dispatch, additional instrumentation or testing along actual code paths may be needed.

## 16. Shell scripts, Makefiles, and build systems

An invocation can live inside a **script file**, not a controller:

```text
HTTP/queue handler
  -> npm script or Make target
  -> .sh/.bat/.ps1 script
  -> /bin/sh, cmd.exe, PowerShell
  -> utility executed
```

Locations to check:

- `package.json` scripts and lifecycle hooks; npm/yarn/pnpm task runners.
- `Makefile`/`GNUmakefile`/`Taskfile`/`justfile`.
- Shell scripts `.sh`, `.bash`, `.zsh`; Windows `.bat`/`.cmd`; PowerShell `.ps1`.
- Gradle/Maven/Ant tasks that have process-execution APIs.
- Git hooks, deployment/provisioning scripts.
- Container entrypoints, scheduled jobs, CI/CD workflows.

**A file under `tools/` or `scripts/` is still in the threat model** if a production worker invokes it with external data. Conversely, a static script run at build time taking no untrusted input carries a different risk. Reviewers must determine **who supplies the data and what privileges the process holds**.

## 17. Dockerfile: shell form vs. exec form

```dockerfile
# Shell form:
RUN echo "building..."
CMD some-tool --input /data/file

# Exec form:
ENTRYPOINT ["/usr/local/bin/some-tool"]
CMD ["--mode", "safe"]
```

- `RUN` typically executes at build time; `CMD`/`ENTRYPOINT` typically define the container run command.
- Shell form can be passed to a default shell, depending on platform/instruction.
- Exec form does not inherently require a shell, yet the binary or entrypoint script can still invoke `sh -c` at a later layer.
- `SHELL` can change the default shell.
- CI build args and copied files may originate from PRs or untrusted sources.
- Container privileges depend on mounts, secrets, user/capabilities, network, and runtime security configuration.

**`ENTRYPOINT ["sh","-c","..."]` is a shell invocation**, even when written as a JSON array. A container does not guarantee safety on its own if the process has host mounts, secrets, or overly broad privileges.

## 18. Kubernetes `command` and `args`

In a Pod spec, `command`/`args` usually map to executable and argv:

```yaml
containers:
  - name: worker
    image: example/worker:fixed
    command: ["/app/worker"]
    args: ["--mode", "process"]
```

It can also explicitly invoke a shell:

```yaml
containers:
  - name: worker
    image: example/worker:fixed
    command: ["/bin/sh", "-c"]
    args:
      - 'echo "starting"; /app/worker'
```

Reviewers must examine manifest sources: Helm values, configs, CI variables, custom resources, tenant-specified job payloads. A controller accepting a raw `command` from a client and creating a Pod may have granted **general-purpose execution capability**, not merely simple shell injection.

Also evaluate the Pod service account, mounts, secret access, namespace, security context, egress, and log/artifact scope. Do not read `command` alone and declare it safe.

## 19. CI/CD: template interpolation happens before shell parsing

A CI `run:` step can be turned into shell source. Illustrative example with GitHub Actions:

```yaml
# UNSAFE if branch name from contributor is
# inserted directly into shell source before execution.
steps:
  - name: Print branch
    run: echo "${{ github.head_ref }}"
```

The value of `${{ github.head_ref }}` can come from an untrusted PR branch. For **printing a string as data**, pass it through the environment instead of interpolating directly into the shell script:

```yaml
steps:
  - name: Print branch as data
    env:
      BRANCH_NAME: ${{ github.head_ref }}
    run: |
      printf '%s\n' "$BRANCH_NAME"
```

However, this is **not** safe if the script subsequently runs `eval "$BRANCH_NAME"` or uses the variable as an executable path, subcommand, or output path. Windows and POSIX runners have different shells/quoting. Code review must also verify whether untrusted PR workflows are permitted to access **production secrets**.

**Search both places:** expressions interpolated into shell source and places where values are reused inside scripts/commands.

## 20. Makefile: multiple expansion layers

```makefile
# UNSAFE if NAME is controlled by user/CI.
generate:
	echo Generating $(NAME)
```

`$(NAME)` is Make variable expansion; the value appears in the recipe **before shell parsing**. GNU Make also has `$(shell ...)` and many other functions.

Review questions:

1. Does `NAME` come from the command line, environment, or a file?
2. Does the value become shell source or an option?
3. Did a template/Make layer expand **before** shell quoting takes effect?
4. Which targets is the caller allowed to run?
5. Does the recipe invoke another script with higher credentials/permissions?
6. Is there an included file editable by untrusted contributors?

**Do not look only at pairs of quotes in the recipe source.** Determine the processing order of each parser to know whether data stays within its proper boundary.

## 21. Multiple parser layers on one dataflow path

```text
JSON/YAML/JS string
  -> template interpolation / Make expansion
  -> process API
  -> shell parser
  -> executable option parser
  -> path/URL/config parser
  -> output
```

Example:

```javascript
// UNSAFE: untrusted filename becomes shell source.
const cmd = "image-tool --input " + uploadedFilename;
exec(cmd);
```

**HTML escaping, URL encoding, and JSON serialization are not shell quoting.** Even when a shell is removed from the execution path, the program can still interpret argv as options or network/file capabilities.

The key question: **“Who is the next parser, and can data dictate its syntax?”**

## 22. Shell constructs to watch for

| Group | Abstract examples | Impact |
| --- | --- | --- |
| Separator | `;`, newline | Can separate commands |
| Pipeline | `\|` | Connects streams/processes |
| Redirection | `>`, `<`, `2>` | Reads/writes files |
| Substitution | `$(...)`, backticks | Executes/retrieves command output |
| Variables | `$VAR`, `${VAR}` | Expansion alters arguments |
| Globbing | `*`, `?` | Expands paths |
| Quoting | Single/double quotes, backslash | Alters how shell splits words |
| Control flow | `&&`, `\|\|` | Conditional execution |
| Windows syntax | `&`, `%VAR%` and operators | Depends on `cmd`/PowerShell |

This is a **checklist**, not an exhaustive blacklisting guide. An input containing `;` does not prove exploitation by itself; however, **concatenating raw input into a shell string** is a code pattern that needs fixing.

## 23. Argument injection can still happen without a shell

```javascript
import { execFile } from "node:child_process";

// Still dangerous if userArg is interpreted as an option by the tool.
execFile("/usr/bin/tool", [userArg], { shell: false });
```

If input starts with `-`, `--`, or option prefixes understood by the tool, it can change behavior.

Required controls:

- Fixed executable and flag names.
- Typed values and allowlisted subcommands.
- `--` to end option parsing **only when the tool actually supports it**.
- Path/input ownership checks before passing argv.
- Do not let the client choose arbitrary flags/output paths.
- Test generated argv, including filenames starting with a hyphen.
- Do not fall back to a shell because an argument was rejected.

**`shell:false` only addresses one parser boundary**, not the entire capability of the child program.

## 24. Executable path injection and hijacking

```javascript
// UNSAFE: caller chooses an arbitrary executable.
execFile(req.body.tool, ["--help"], { shell: false });
```

An executable name can be controlled directly or via `PATH`, working directory, symlinks, Windows search order, writable binary directories, or plugin install paths.

Defenses:

1. Use an approved executable registry and absolute paths.
2. Ensure binaries/scripts are not writable by untrusted principals.
3. Pin dependencies/versions/integrity per threat model.
4. Minimal `PATH`/environment.
5. Check permission to run the tool based on action and tenant.
6. Verify binary target after symlink resolution and mitigate path races.
7. Do not treat `shell:false` as safe if `argv[0]` is still chosen by the client.

**An absolute path does not help if the executable at that path can be modified by an attacker.**

## 25. Working directory and environment are process inputs

```javascript
spawn("/opt/app/bin/tool", fixedArgs, {
  cwd: workingDirectory,
  env: customEnv,
  shell: false,
});
```

Fields to check:

- `cwd` determines relative paths/config discovery.
- `PATH` determines executable lookup.
- `HOME`, temporary directories, proxy vars, locale.
- Runtime module/library loading paths and startup hooks.
- Credentials inherited from the parent process.
- Tool-specific env vars altering output paths and features.
- Is env from tenant/admin merged into the full `process.env`?

Use a **minimal explicit environment**, isolated per-job/tenant workspaces, and filesystem/network limits. **Code review must not stop at `args`.**

## 26. File paths: canonicalization is not authorization

A tool might accept a caller-chosen path:

```python
subprocess.run(
    ["/opt/app/bin/converter", "--input", file_path],
    shell=False,
    check=True,
)
```

Even without a shell, the tool can read files outside authorized scope or write results to unintended locations. Checklist:

- Is the file ID resolved by the server from an authorized object/tenant, or is a raw path accepted?
- Does the path contain `..`, absolute paths, symlinks, hardlinks, archive entries?
- Is canonicalization applied to **the exact same resource** that will be opened?
- Is there **TOCTOU** when a symlink/path target changes between check and use?
- Does the tool interpret secondary files, includes, or URL references inside file contents?
- Can the output file be specified from client input or overwrite other files?
- Are workspaces, temp files, and storage artifacts partitioned by tenant/job?
- Do runtime permissions reduce blast radius if path validation fails?

**`path.resolve` or `os.path.normpath` does not prove access rights.** They handle representation; you still need object authorization and filesystem access control.

## 27. URLs and network destinations in command arguments

A utility might accept a URL:

```text
Fixed downloader executable
  + "--source"
  + clientControlledUrl
  -> outbound network request
```

If the program supports fetching `file://`, accessing metadata endpoints, internal IPs, or following redirects, that can be **SSRF/capability abuse** even with `shell:false` and a perfect argv array.

Review:

1. Is the caller authorized to use the feature?
2. Are URL scheme, host, port, and IP/resolved destination approved by policy?
3. Are DNS rebinding and redirects handled?
4. Does the tool send credentials/headers to the destination?
5. Are network egress/egress proxies restricted?
6. Where are request timeout, response bytes, and download size capped?
7. Are there runtime sandboxes and path/file output controls?

**Do not lump all process risks under the command injection label.** Accurate classification fixes the right boundary: shell parsing, argument semantics, or network authorization.

## 28. stdout, stderr, and output artifacts also need inspection

After locating the process sink, continue tracing **outputs**:

- Are stdout/stderr sent directly in HTTP/GraphQL responses?
- Do exceptions include `cmd`, `args`, `stdout`, `stderr`, stack traces?
- Does `stdio: "inherit"` or `inheritIO` push secrets into logs/CI?
- Is output fed back into HTML/CSV/SQL/templates/LLMs?
- Are there `maxBuffer`/stream length caps, timeouts, retries, cancellation?
- Do temp/result files have ACLs, retention, and cleanup?
- Do job status/download APIs check object-level authorization?
- When the child fails, does a fallback run a shell or log raw errors?

**Hiding stderr does not fix command injection**: the process can write/delete files or make network calls without printing anything. Conversely, proper argv can still print secrets to logs if the output policy is wrong.

## 29. Each command invocation has multiple independent inputs

A process runner might receive:

```typescript
type CommandSpec = {
  program: string;
  args: string[];
  env: Record<string, string>;
  cwd: string;
};
```

| Component | Allowed source | Anti-pattern |
| --- | --- | --- |
| `program` | Server's executable registry | `req.body.program` |
| `args` | Fixed flags and validated values | Unbounded raw `req.body.args` |
| `env` | Minimal env/approved keys | Merging raw client env |
| `cwd` | Server-owned workspace | Raw path from client |
| `stdin` | Bounded protocol data | Arbitrary script forwarded to interpreter |
| `stdout/stderr` | Suppress or bounded parser/logging | Forwarding diagnostics straight to HTTP |
| `result path` | Authorized object storage namespace | Client chooses arbitrary output file |

**A schema with `program: string` is not an executable allowlist.** If the product intentionally grants permission to run arbitrary programs, it needs a dedicated threat model and sandboxing, not a typical upload API.

## 30. Tracing source to sink across queues and helpers

Controller example:

```typescript
router.post("/api/export", async (req, res) => {
  const job = await exportService.enqueue({
    reportId: req.body.reportId,
    format: req.body.format,
    destination: req.body.destination,
  });
  res.status(202).json({ jobId: job.id });
});
```

Worker:

```typescript
async function handleExportJob(job) {
  await renderService.makeReport(
    job.reportId,
    job.format,
    job.destination
  );
}
```

Wrapper:

```javascript
// UNSAFE: raw values concatenated into command string.
function makeReport(reportId, format, destination) {
  const cmd =
    "/opt/app/bin/render " + reportId +
    " --format " + format +
    " --output " + destination;
  return execAsync(cmd);
}
```

Dataflow:

```text
req.body.reportId    -> queue.reportId    -> shell string
req.body.format      -> queue.format      -> command option
req.body.destination -> queue.destination -> file destination
execAsync(cmd)       -> Node exec         -> shell
```

**This is a second-order command injection candidate**: data is stored in a queue and later parsed by a shell. Beyond injection, export authorization and output file permissions must be checked.

Fix: authenticated principal, tenant-owned report ID, format enum, server-generated output path, fixed executable/argv array, least-privilege worker, and scoped result artifacts.

## 31. Reviewing helpers/wrappers with explicit contracts

A good wrapper needs a **narrow API**:

```typescript
type ConversionFormat = "pdf" | "png";

type ConvertRequest = {
  inputArtifactId: string;
  format: ConversionFormat;
};

interface DocumentConverter {
  convertAuthorized(
    principal: Principal,
    request: ConvertRequest
  ): Promise<ConversionResult>;
}
```

Rather than:

```typescript
// Overly broad API; any caller can bypass controls:
interface GeneralCommandRunner {
  run(commandText: string): Promise<string>;
}
```

Wrapper checklist:

1. Fixed executable or chosen from an approved enum.
2. Arguments built via typed builder, never accepting raw shell fragments.
3. Object/file/tenant authorization before execution.
4. Option terminator and path policy for the specific executable.
5. Explicit env/cwd/privilege settings.
6. Timeout, output cap, CPU/RAM/disk/network budgets.
7. Generic public error; never leak `stderr`/`cmd`.
8. Tests actually verify **argv and no shell**.
9. No fallback to `exec(command)`.
10. Callers cannot bypass the wrapper to spawn processes directly.

**When you find a safe wrapper, you must still inspect its call sites.** If a wrapper takes `approvedPath` yet the caller actually passes raw `req.body.path`, the contract is not enforced.

## 32. Static search is not enough: semantic scan, AST, and call graphs

A grep/rg pattern commonly yields:

- **False positives:** `db.exec`, comments, test strings, security documentation.
- **False negatives:** import aliases, wrapper indirection, reflection, dynamic imports, generated code, dependency tool invocations, command templates.

Complementary methods:

- **Language-aware AST queries** for import/call expressions.
- **Static taint analysis** from request/queue/config sources to process sinks.
- **Interprocedural call graph** to trace wrappers.
- **CodeQL/Semgrep/linters** with rules for the appropriate language/framework version.
- **Dependency/SBOM review** when libraries invoke external tools.
- **Targeted instrumentation** in process runners to observe actual code paths during tests.
- **Manual review** for dynamic dispatch, scripts, CI YAML, and plugin integrations.

**Never claim “proven free of shell invocations” simply because a static tool found no issues.** Explicitly report coverage, exclusions, and unanalyzed regions.

## 33. Triaging a search result before concluding

For each candidate:

1. **Is it truly a process execution API?** `exec` might be a SQL engine method.
2. **Is it invoked in the runtime under review?** Test-only, migration-only, or production?
3. **Who can reach the execution path?** Public, authenticated, admin, background?
4. **Is a shell used?** Check API/options/executable.
5. **What can input influence?** Program, command source, flags, path, env, stdin?
6. **Is there prior validation/authorization?** Can it be bypassed?
7. **What are runtime privileges and side effects?** Files/network/secrets.
8. **Are there tests confirming the contract?** Not just a “safe” comment.
9. **Do outputs and errors leak data?**
10. **Fixability and priority?** Remove shell or introduce typed wrapper?

Record status as **confirmed risk / bounded risk / false positive with evidence / needs investigation**, avoiding binary “safe/unsafe” labels when data is missing.

## 34. Reading a line of code: accurate classification examples

| Example | Preliminary assessment | Follow-up checks |
| --- | --- | --- |
| `exec("date")` | Shell invocation, no external input at call site | Env, runtime, need for shell |
| `exec("date " + input)` | Shell injection candidate | Source, reachability, side effects |
| `execFile("/bin/date", [])` | Direct process invocation | Binary integrity, options/env |
| `spawn("sh", ["-c", command])` | Explicit shell invocation | Source of `command` |
| `subprocess.run(argv,shell=False)` | Direct argv call | `argv[0]`, flags, paths |
| `ProcessBuilder("sh","-c",str)` | Shell invocation | Provenance of `str` |
| `exec.Command("git", args...)` | Direct process invocation | Untrusted subcommands/options and repo |
| `db.exec(sql)` | Not an OS process sink just because of `exec` | Separate SQLi review |
| `eval(template)` | Code/template execution, not necessarily shell | Separate injection context |
| `docker exec container tool` | Process inside container | Authorization, container privileges |
| `npm run build` | Runs package script; may open shell | package script, lifecycle hooks, CI |
| `Process.Start(startInfo)` | OS process creation | `FileName`, arguments, shell behavior |
| `fork(modulePath)` | Node child process | Module path/IPC/capabilities |
| `subprocess.run(["sh","-c",cmd])` | Shell despite `shell=False` | Source of `cmd` |

**Do not infer severity from an API name alone.** A hardcoded process call may be acceptable, yet it still needs inventory tracking and an owner.

## 35. Risk assessment by source, sink, and privileges

Evidence-based prioritization:

| Condition | Investigation priority |
| --- | --- |
| Public untrusted input → shell command string → privileged worker | Very high |
| Stored tenant data → scheduled task → `sh -c` | High, second-order risk |
| Authenticated user → arbitrary executable/args API | High, depending on isolation/authorization |
| Fixed argv direct process, client-provided output path | High if path can write out of scope |
| Fixed executable + typed enum + scoped workspace + least privilege | Lower, yet still needs tests |
| Test-only process command in isolated CI without secrets | Assess per CI permissions |
| Generated documentation merely containing `exec` | False positive if not runtime-reachable |

Assessment should include:

- Trust boundary and attacker reachability to the sink.
- Attack surface availability, privileges, and exposure.
- Command side effects: file read/write, network, service management.
- Tenant separation and shared worker resources.
- Existing controls: typed argv, OS ACLs, file sandbox, network egress, quotas.
- Detection/monitoring can alert, yet **does not replace prevention**.

**Just because a function requires an admin role does not make arbitrary shell commands acceptable.** The role must be authorized for the specific action/resource, and the runtime must follow the principle of least privilege.

## 36. Safe refactoring: moving from shell string to typed argv

Old code:

```javascript
import { exec } from "node:child_process";

function inspectUpload(rawPath) {
  return new Promise((resolve, reject) => {
    exec("file --mime-type " + rawPath, (error, stdout) => {
      if (error) reject(error);
      else resolve(stdout);
    });
  });
}
```

Target direction (for architectural review, not copy-paste across all environments):

```javascript
import { execFile } from "node:child_process";

const FILE_TOOL = "/usr/bin/file";

function inspectAuthorizedUpload(approvedAbsolutePath) {
  return new Promise((resolve, reject) => {
    execFile(
      FILE_TOOL,
      ["--mime-type", "--", approvedAbsolutePath],
      {
        shell: false,
        timeout: 5000,
        maxBuffer: 4096,
        cwd: "/opt/app",
        env: { PATH: "/usr/bin:/bin", LANG: "C" },
      },
      (error, stdout) => {
        if (error) {
          // Do not return exceptions containing cmd/stderr to client.
          reject(new Error("INSPECTION_FAILED"));
          return;
        }
        // Parse per output protocol; do not forward raw stdout.
        resolve(stdout);
      }
    );
  });
}
```

**Insufficient if `approvedAbsolutePath` is just a reassuring name:** the caller must still authorize file ID/tenant, prevent symlink/path races, and confirm the executable supports `--`. `stdout` is not parsed/validated in the example: the caller must convert it into a typed result (e.g., MIME enum) before publishing. Extract and test a dedicated parser.

**Key review point:** eliminate user data becoming shell grammar, then continue restricting option semantics, file scope, output, and privileges.

## 37. Anti-patterns when “quick-patching” shell injection

- Using `value.replace(";", "")` and continuing with `exec("tool " + value)`.
- HTML-escaping or URL-encoding an argument and trusting it to be shell-safe.
- Calling `sh -c` with a string whose special characters were regex-blacklisted.
- Changing `exec` to `spawn(...,{shell:true})` and claiming argv is used.
- Using `escapeShellArg` without understanding dialect/argument semantics, while still letting users choose options/subcommands.
- Accepting `../`/absolute paths after normalization just because `;` is absent.
- Passing secrets on the command line and then logging raw exceptions.
- Treating a container/sandbox as sufficient while the worker runs privileged.
- Skipping timeouts/stream caps because the tool runs fast on small samples.
- Concluding “no shell injection” and therefore skipping tenant/object authorization checks.

**Prefer removing the shell interpreter from the data path when unnecessary**, rather than trying to polish quoting on a complex command string.

## 38. You cannot always remove the shell

Some business cases genuinely require running shell scripts: build runners, automation agents, or deployment systems. Those require an **explicit capability model**:

1. Only authorized principals may invoke the action.
2. Do not accept command strings from public input if the feature is not remote execution.
3. If arbitrary commands are truly permitted, use an **isolated execution environment** with UID, namespaces/sandbox, filesystem mounts, network policy, and time/resource caps.
4. Do not pass unnecessary production secrets.
5. Maintain an allowlist of commands/jobs or a DSL instead of full shell when feasible.
6. Do not concatenate untrusted values into script source.
7. Separate approved code/scripts from data inputs.
8. Audit who ran what action, result, and correlation ID with retention/access controls.
9. Prohibit dangerous cross-tenant runtime reuse.
10. Design cancellation, process-tree termination, and artifact cleanup.

An internal developer tool may intentionally run scripts as a feature, but public APIs must never inherit that capability accidentally.

## 39. Running approved scripts still requires an input contract

Example API allowing only specific jobs:

```typescript
type ApprovedJob =
  | { kind: "generatePdf"; documentId: string }
  | { kind: "resizeImage"; imageId: string; width: number };

function toWorkerCommand(job: ApprovedJob) {
  switch (job.kind) {
    case "generatePdf":
      return {
        program: "/opt/app/bin/render-pdf",
        args: ["--document-id", job.documentId],
      };
    case "resizeImage":
      return {
        program: "/opt/app/bin/resize-image",
        args: ["--image-id", job.imageId, "--width", String(job.width)],
      };
  }
}
```

**Typed mapping example only.** Before execution, ensure:

- Authorize `documentId/imageId` per tenant and action.
- Validate `width` as an integer within an appropriate range.
- Prevent `documentId` from becoming an option/path in downstream parsers.
- The worker resolves the ID to a server-owned scoped artifact.
- Tool path is pinned and not writable by untrusted users.
- Job timeout, cancellation, resource limits, and output policy.

This is **capability narrowing**: replacing a general shell runner with two explicit business actions.

## 40. Code review finding: concrete evidence template

A quality finding should record:

```text
Finding ID: CR-OS-001
Category: Potential OS command injection

Source:
  HTTP request.body.filename, tenant ownership unverified

Propagation:
  controller -> conversionService -> queue payload
  -> renderWorker -> buildCommand

Sink:
  Node child_process.exec(commandText)

Evidence:
  raw filename concatenated into command string before shell parse

Execution context:
  worker uses shared service identity with access to file workspace

Possible impact:
  command syntax change; file/network side effects;
  potential cross-tenant resource exposure

Existing controls:
  API length validation; no typed argv; no scoped path resolution

Recommendation:
  authorize artifact ID, fixed executable,
  typed arguments, controlled workspace,
  least privilege + output/time limits

Validation plan:
  unit test argv/shell usage;
  integration test with fake tool;
  tenant A/B negative test;
  ensure no unsafe fallback
```

**Do not put potentially harmful payloads or real secrets in PR comments** to prove risk. Dataflow paths and call sites are more useful technical evidence.

If you cannot confirm source/reachability at a call site, mark **“needs investigation”** with the reason rather than marking “confirmed exploitable” based solely on a function name.

## 41. Unit test: assert execution contract, not just output

A pure command-builder function makes it easy to check **program + argv + options** without actually spawning a process:

```javascript
function createFileInspectSpec(approvedPath) {
  if (typeof approvedPath !== "string" ||
      !approvedPath.startsWith("/srv/jobs/")) {
    throw new TypeError("Path outside approved namespace");
  }

  return {
    program: "/usr/bin/file",
    args: ["--mime-type", "--", approvedPath],
    options: {
      shell: false,
      timeout: 5000,
      maxBuffer: 4096,
      cwd: "/srv/jobs",
      env: { PATH: "/usr/bin:/bin", LANG: "C" },
    },
  };
}
```

**Example limitation:** `startsWith("/srv/jobs/")` is only a **format guard**, **insufficient** against symlink traversal, races, or filesystem permission verification. Production must use server-owned artifact IDs, OS permissions, and path/ownership policies.

Unit test:

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("file inspector uses a direct process", () => {
  const approvedPath = "/srv/jobs/job-a/upload file.txt";
  const spec = createFileInspectSpec(approvedPath);

  assert.equal(spec.program, "/usr/bin/file");
  assert.deepEqual(spec.args,
    ["--mime-type", "--", approvedPath]);
  assert.equal(spec.options.shell, false);
  assert.equal(spec.options.timeout, 5000);
  assert.equal(spec.options.cwd, "/srv/jobs");
});

test("unexpected path does not build a command", () => {
  assert.throws(
    () => createFileInspectSpec("/etc/secret.txt"),
    TypeError
  );
});
```

Unit tests prove the **shape of the command spec**, not authorization, OS behavior, or that an alternate code path does not call `exec`. Additional integration/authorization tests are needed.

## 42. Python mock test: catching regressions from argv to shell

Helper using dependency injection:

```python
import subprocess


def inspect_file(approved_path: str, run=subprocess.run):
    result = run(
        ["/usr/bin/file", "--mime-type", "--", approved_path],
        shell=False,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        timeout=5,
        env={"PATH": "/usr/bin:/bin", "LANG": "C"},
    )
    if result.returncode != 0:
        raise RuntimeError("INSPECTION_FAILED")
    return result.stdout
```

Mock test, **spawning no OS process**:

```python
import subprocess
from unittest.mock import Mock


def test_argv_is_not_shell_command():
    run = Mock(return_value=subprocess.CompletedProcess(
        args=[], returncode=0, stdout=b"text/plain\n"
    ))

    result = inspect_file(
        "/srv/jobs/authorized-file.txt",
        run=run,
    )

    assert result == b"text/plain\n"
    args, kwargs = run.call_args

    assert args[0] == [
        "/usr/bin/file", "--mime-type", "--",
        "/srv/jobs/authorized-file.txt"
    ]
    assert kwargs["shell"] is False
    assert kwargs["timeout"] == 5
    assert kwargs["stderr"] is subprocess.DEVNULL
```

This only checks **fixed executable, argv array, shell disabled, and runtime options**. The helper does not yet perform file authorization, stdout size caps, or DTO parsing; those steps belong in the domain/production adapter. Any PR switching `shell=False` to `shell=True` must fail this test.

## 43. Integration testing with a fake executable

Unit tests can pass even if the production wrapper takes another branch. An integration test should use a **test-owned fake CLI** with deterministic output and exit code:

```text
Authorized API request
  -> domain service
  -> command adapter
  -> fake executable
       records argv/env/cwd
       emits bounded known data
       exits with known status
  -> assert public DTO, audit, cleanup
```

What to assert:

1. The program is spawned the exact expected number of times.
2. No unintended shell layer appears.
3. Values with spaces/quotes remain **a single argv item** when required by the contract.
4. No extra options originate from input.
5. No client-chosen executable path is used.
6. Runtime env contains no production secrets.
7. Working directory matches workspace and file ownership.
8. Deadlines, output caps, cancellation, and cleanup work.
9. Unauthorized requests spawn no process.
10. Tenant A cannot read/write artifacts belonging to B.

**Do not use a shell to build the fake tool if the test goal is ensuring no-shell execution.** Use a small test executable matching the target OS, or mock process creation at the adapter alongside platform integration tests.

## 44. Shell/process boundary test matrix

| ID | Scenario | Expected |
| --- | --- | --- |
| S01 | Valid action | Approved program and argv |
| S02 | Invalid input type | Reject before process creation |
| S03 | Empty argument | Per business contract |
| S04 | Spaces/newlines in data | Does not become shell grammar |
| S05 | Quote characters | Does not alter argv splitting |
| S06 | Semicolon/pipe-looking text | Does not become shell operators |
| S07 | Command-substitution-looking data | Does not become command source |
| S08 | Argument starting with hyphen | Does not become unauthorized option |
| S09 | User chooses program path | Reject outside allowlist |
| S10 | User chooses subcommand | Map enum or reject |
| S11 | Arbitrary env keys | Do not merge raw env |
| S12 | CWD outside workspace | Reject |
| S13 | Path traversal | Does not open paths out of scope |
| S14 | Symlink to external file | Filesystem ownership/race controls |
| S15 | Output path overwrite | Does not write files out of scope |
| S16 | User A requests file B | No process spawned |
| S17 | Stored queue payload | Worker still validates/authorizes |
| S18 | CI branch from PR | Does not inject shell source |
| S19 | Make variable from CI | No arbitrary command |
| S20 | Container shell wrapper | Inventoried and reviewed |
| S21 | npm lifecycle hook | Privileges/inputs match policy |
| S22 | Windows batch/PowerShell | Platform semantics tested |
| S23 | `shell:true` after refactor | Security test fails |
| S24 | Retry fallback via `exec` | Does not occur |
| S25 | Unknown executable | Safe error, no raw details |
| S26 | Large stdout/stderr | Buffer cap and no leak |
| S27 | Timeout | Termination/cleanup |
| S28 | Client cancellation | Worker cancels per policy |
| S29 | Tool writes temporary file | Scoped storage/cleanup |
| S30 | Tool accepts URL | Destination/SSRF policy |
| S31 | Writable binary path | Integrity/OS permissions |
| S32 | Unsafe `PATH` | No binary hijacking |
| S33 | HTML-like output | Rendered as text |
| S34 | Prompt-instruction-like output | Not promoted to instruction |
| S35 | Errors containing `cmd`/`stderr` | Not made public |
| S36 | Log collector | Does not collect secrets out of policy |
| S37 | Untrusted CI job | No prod secrets available |
| S38 | Admin using normal feature | Action/resource authorization |
| S39 | Child spawns descendants | Process-tree limits |
| S40 | Process output → second parser | Contextual defense |
| S41 | Dynamic import/helper alias | Sink included in inventory |
| S42 | Dependency upgrade | Regression test |
| S43 | Queue retry after revocation | Does not run out of scope |
| S44 | Unicode/path normalization | Matches OS/locale semantics |
| S45 | Concurrent tenants | Does not exceed shared resource budget |
| S46 | Modified runtime script | Script integrity policy |
| S47 | Tool accepts stdin protocol | Data does not become script |
| S48 | Underprivileged role | No elevated retry |
| S49 | Endpoint with multiple sinks | All branches tested |
| S50 | Feature flag enabling shell path | Covered by review/tests |

Do not use this table to run destructive commands on real systems. **Fake executables and synthetic fixtures** are sufficient to evaluate data/argv separation and process bounds in authorized test environments.

## 45. Case study: multi-tenant SaaS document conversion app

A SaaS lets users upload documents and convert them to PDF. The API creates a queue job, and a worker invokes the conversion tool.

### 45.1. Risky version

```javascript
// UNSAFE:
const cmd =
  "/opt/bin/convert-doc " + job.sourcePath +
  " --format " + job.format +
  " --out " + job.destination;

await execAsync(cmd);
```

Independent issues:

1. `execAsync` executes a **shell command string**.
2. File path may not belong to the caller's tenant.
3. `format` can become option/command syntax.
4. `destination` can overwrite files out of scope.
5. Worker may run with overly broad credentials.
6. No timeout/output/CPU/disk limits.
7. Raw stderr/errors can reach job status or logs.
8. Queue payloads may come from multiple entrypoints with inconsistent validation contracts.

**Easily missed bug** if the reviewer only searches inside controllers: the `child_process` import sits in a shared conversion library.

### 45.2. How to review

```text
1. Inventory API + scripts + wrappers.
2. Trace controller -> queue -> worker -> process sink.
3. Map reportId/format/destination provenance.
4. Verify shell behavior, argv, cwd, env, privileges.
5. Check tenant authorization and file ownership.
6. Check errors, stdout/stderr, output artifacts.
7. Inspect fallback/retry and platform-specific paths.
8. Build negative tests and agree remediation.
```

### 45.3. Target design

```text
Authenticate and authorize tenant/document/action
  -> validate input schema + size
  -> server resolves scoped artifact IDs
  -> queue typed job with requester, expiry, budget
  -> worker rechecks permissions
  -> fixed executable + typed argv
  -> low-privilege isolated process
  -> timeout/CPU/RAM/output/network limits
  -> private result artifact + retention
  -> safe public status/error code
```

A skeleton:

```javascript
import { execFile } from "node:child_process";

const FORMATS = new Set(["pdf", "png"]);

function runConversion(approvedInput, approvedOutput, format) {
  if (!FORMATS.has(format)) {
    throw new TypeError("Unsupported format");
  }

  return new Promise((resolve, reject) => {
    execFile(
      "/opt/bin/convert-doc",
      [
        "--input", approvedInput,
        "--format", format,
        "--output", approvedOutput,
      ],
      {
        shell: false,
        timeout: 10000,
        maxBuffer: 4096,
        env: { PATH: "/usr/bin:/bin", LANG: "C" },
        cwd: "/srv/conversion-work",
      },
      (error) => {
        if (error) reject(new Error("CONVERSION_FAILED"));
        else resolve({ status: "completed" });
      }
    );
  });
}
```

This is a **skeleton**: `approvedInput/approvedOutput` must come from a trusted artifact service and filesystem authorization; flag/argument boundaries depend on the executable. A timeout does not necessarily terminate all descendants; production needs OS-specific resource supervision.

### 45.4. Acceptance criteria

- User A cannot convert tenant B's data.
- No-shell contract is verified at the process adapter.
- No raw options/executables/paths from the client.
- Worker does not run as root/admin when unnecessary.
- Paths and artifacts are scoped, preventing out-of-scope overwrites.
- stdout/stderr/exceptions are not leaked through the API.
- Processes have quotas/timeouts/cancellation.
- Fake CLI tests verify argv/env/cwd.
- Retries/fallbacks do not invoke an uncontrolled shell.
- Dependency/runtime upgrades re-run the regression suite.

## 46. Second-order injection: stored data can still reach a shell

A string stored in a database, queue, or config file does not become trusted just because it was serialized:

```text
User enters filename/report title
  -> database stores data
  -> scheduled export reads field
  -> script generator concatenates field into command
  -> shell runs in high-privilege worker
```

What reviewers must trace:

- Who is allowed to create/edit the original data?
- Which jobs consume that data?
- Does initial input validation match the **later command context**?
- Does the worker revalidate/re-authorize under current policy?
- Is data decoded/normalized before being concatenated into a shell?
- Is there a fallback path turning typed data into raw command text?
- Do job logs/artifacts contain sensitive command output?

**Database storage/JSON serialization is not sanitization.** A script template, cron job, or ETL worker reading legacy data must still enforce the data-versus-syntax boundary.

## 47. Dependencies and SDKs may invoke processes under the hood

Libraries for image, video, PDF, archive, Git/VCS, antivirus, OCR, test tooling, or code generation may call external CLI tools.

Questions to answer before trusting a dependency:

1. Does the specific package/version invoke any executable?
2. Does it use a shell wrapper or direct argv?
3. Can user data become a command string, URL, input/output path, or flags?
4. Are stdout/stderr, timeout, memory, and process count bounded?
5. Does it support worker sandboxes/isolated temp directories?
6. Do errors/callbacks contain raw tool output or command lines?
7. Are there OS-specific fallbacks to a shell or batch scripts?
8. Do package hooks/install scripts run in CI with secrets?
9. Are there relevant security advisories and fixes?
10. Can it be replaced by a library/API requiring no external process?

**Do not assign vulnerabilities to a dependency solely from its library name.** If source/behavior is unverified, record a **verification gap**, owner, and test plan in an authorized adapter/test environment.

## 48. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “Searching for `exec(` is enough” | There are also spawn, wrappers, aliases, scripts, CI, dependencies |
| “`shell:false` is completely safe” | Option/path/executable/env/capability risks still exist |
| “Java `Runtime.exec(String)` is literally `sh -c`” | Java API semantics differ from an explicit shell |
| “Go `exec.Command` always invokes a shell” | Does not invoke a shell unless the executable is a shell |
| “A `;` character proves successful exploitation” | Must verify source, shell parsing, and reachability |
| “No weird characters means no command injection” | Argument/path/privilege abuse still exists |
| “HTML escape is enough for shell” | Context-specific encodings differ |
| “Only shell quoting can fix the bug” | Direct argv/typed APIs usually reduce risk more effectively |
| “Using `--` is safe for every tool” | Depends on the CLI parser and position of the option terminator |
| “An absolute executable path is enough” | Binary integrity, permissions, and runtime restrictions are needed |
| “Normalized path means authorized access” | Canonicalization does not replace authorization |
| “CI is internal so there is no untrusted data” | Branches, PRs, commits, imported files can be untrusted |
| “Docker/Kubernetes always run strings through a shell” | Depends on shell/exec form and explicit interpreters |
| “Inside a container there are no dangerous side effects” | Mounts, secrets, egress, and privileges decide |
| “Parameterized SQL makes shell invocations safe too” | Each interpreter/sink has its own grammar |
| “Not logging output means the command has no impact” | Processes have file/network/mutation side effects |
| “Admins use the app so they can run arbitrary commands” | Action/resource authorization is still required |
| “Testing the controller alone is enough” | Shared workers/retries/scheduled tasks also hold sinks |
| “Static scanner found nothing so code never invokes shell” | Scanners have coverage/alias/dynamic limitations |
| “Dependency not imported in controller is harmless” | Internal SDKs/tools can spawn processes |
| “Changing `exec` to `spawn` fixes it” | `spawn(...,{shell:true})` still invokes a shell |
| “DB records are always trusted values” | Second-order command injection still exists |

## 49. Comprehensive “Find shell invocation” checklist

1. Have you identified repo/scope/commit range/runtime platforms and entrypoints?
2. Have you searched imports/calls to process APIs across all in-scope languages?
3. Have you searched for `sh -c`, `bash -lc`, `cmd /c`, and PowerShell execution flags?
4. Have you inspected Node `exec/execFile/spawn/fork`, Python `subprocess/os.system`, Java `ProcessBuilder/Runtime.exec`, Go `os/exec`?
5. Have you checked PHP/Ruby/.NET if present in the codebase?
6. Have you traced helpers, aliases, wrappers, and call graphs to sinks?
7. Have you scanned scripts, Makefiles, package scripts, Dockerfiles, entrypoints, and CI jobs?
8. Have you assessed dependencies that may spawn internal processes?
9. Have you distinguished production, migration, CI-only, and test fixtures with evidence?
10. Have you traced HTTP/queue/DB/file/config/env sources to executables and argv?
11. Is a shell parser invoked directly or via `shell:true`?
12. Is untrusted data concatenated into command source?
13. Does the executable path have a server-owned registry, integrity, and OS permissions?
14. Do CLI arguments have fixed flags, typed values, and an option policy?
15. Is `--` used where supported by the tool, in the right position?
16. Can callers choose subcommands/programs outside the contract?
17. Are `cwd`, `PATH`, env, and runtime load paths restricted?
18. Do input/output files have object authorization, path safety, and race controls?
19. Do network destinations have SSRF protections and egress restrictions?
20. Does the process identity have least privilege, minimal filesystem mounts, and minimal secrets?
21. Are stdout/stderr/exceptions sent to HTTP/logs/APM?
22. Do output artifacts/download APIs enforce tenant/field permissions?
23. Are there timeout, CPU/RAM/disk/output/concurrency budgets?
24. Do cancellation and descendant cleanup match the target OS?
25. Can retries/fallbacks switch from argv to a shell?
26. Are there unverified reflection/dynamic plugin/executable configs?
27. Does CI inject PR/branch/commit text directly into shell source?
28. Are untrusted CI jobs isolated from production secrets?
29. Do unit tests assert program, argv, and shell options?
30. Are there integration tests with a fake CLI and target OS?
31. Are there negative tests for option-like data, paths, and cross-tenant files?
32. Does authorization denial prove **no process is spawned**?
33. Do timeout/output/error paths test no-leak and cleanup?
34. Do dependency/OS/runtime upgrades trigger regression tests?
35. Do findings include evidence of source → propagation → sink → privilege → impact?
36. Are false positives/gaps lacking data recorded separately?
37. If output flows into HTML/SQL/CSV/LLM, is the secondary sink reviewed?
38. Are appropriate logging/privacy policies and retention applied?
39. Is an owner assigned for every command runner and accepted risk?
40. Does the report state **the exact verified scope**, without claiming “everything was scanned”?

## 50. Self-assessment exercise

A development team has the function:

```javascript
import { spawn } from "node:child_process";

function exportReport(input) {
  return spawn(
    "sh",
    ["-c", "report-tool --id " + input.reportId],
    {
      env: { PATH: process.env.PATH },
      cwd: input.directory,
    }
  );
}
```

### Questions

1. Why does `spawn` not make this code automatically safe?
2. Which input becomes shell source?
3. Which input controls the working directory?
4. How can `PATH` affect the executable found?
5. How do process permissions increase/decrease blast radius?
6. If `reportId` comes from a queue, is it a trusted source?
7. Why is merely stripping `;` and quotes insufficient?
8. Propose a refactor to fixed executable/typed argv.
9. Name three test assertions that catch reverting to a shell.
10. If `report-tool` accesses the network/writes files, what additional policies are needed?

### Hints

`spawn("sh", ["-c", ...])` **explicitly invokes a shell**. `reportId` is concatenated into command source; `directory` controls `cwd`; `PATH` affects executable lookup. Queue data is not inherently trusted. The fix is authorizing report ID/action/tenant, server-owned workspace, fixed executable + typed argv, minimal env, timeout/output limits, and least privilege. Unit tests must verify **the program is not a shell**, argv is exact, and unauthorized requests spawn no process; integration tests should use a fake tool and check output artifacts.

## 51. Key takeaways

**Find shell invocation** is the process of inventorying and verifying **every point that opens a shell or spawns a process**, not a one-off search for `exec(`.

```text
1. Inventory sources, languages, runtime entrypoints
2. Search APIs, imports, aliases, shell binaries, scripts
3. Trace wrappers, call graph, queues, DB and dependencies
4. Confirm shell behavior under actual OS/runtime
5. Map untrusted values to program/argv/cwd/env/stdin/files
6. Assess authorization, privileges, side effects, outputs
7. Refactor to approved executable + typed argv/DSL
8. Add isolation, time/resource limits and safe error handling
9. Test with mocks/fake CLI and cross-tenant negative cases
10. Record evidence, residual risk and regression owner
```

**Shell injection** occurs when untrusted data is interpreted as **shell syntax**. **Argument injection** can still occur without a shell. **Executable hijacking, path traversal, SSRF, missing authorization, and output leakage** are separate risks requiring independent controls.

Prefer **safe process APIs, fixed executables, typed arguments, action/object/tenant authorization, least privilege, and resource limits**. An empty grep result does not prove all process sinks are gone.

A successful code review must answer: **Who controls the data? Which parser does it pass through? What process actually runs? With what privileges? What impact does it create? And which test will fail if that boundary is broken in the future?**
