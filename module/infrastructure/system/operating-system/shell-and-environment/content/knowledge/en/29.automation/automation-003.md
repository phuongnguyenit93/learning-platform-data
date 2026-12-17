# Environment of a CI Step and the Processes It Spawns

A CI pipeline has two consecutive steps. The first step runs:

~~~bash
export APP_MODE=test
echo "APP_MODE=$APP_MODE"
~~~

and prints `APP_MODE=test`. Yet the second step sees `APP_MODE` as unset. Conversely, within the same step, a Python program launched by Bash receives that value. There is no contradiction: **the environment belongs to the process**, supplied to a child process at creation time, whereas runners typically execute each step in its own separate process/shell.

This is the lesson **"Environment of a CI Step and the Processes It Spawns"**, belonging to the **Automation** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. The module scope covers the shell, paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripting, process control, `PATH` configuration, and distinguishing Bash from PowerShell. This lesson connects those fundamentals to CI/CD (continuous integration/continuous delivery) practice: when a runner spawns commands, which variables exist where, which are inherited by children, and through which mechanisms configuration should pass across steps/jobs.

> **Foundational rule:** `export`, `$env:NAME = ...`, or `set NAME=...` alters the environment in the **currently running process** and can affect **subsequently spawned child processes**; they do not automatically update the parent runner's environment, independent CI steps, or other jobs. To pass data across those boundaries, use the **official CI provider interfaces**, such as step outputs, environment-file commands, job artifacts, or workflow variables at the proper scope.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish between workflow/pipeline, job, step, runner, shell process, and child process.
- Understand that environment is passed as a **snapshot at process creation time** and can be modified independently inside a child.
- Explain why `export APP_MODE=test` affects child processes in the same step but does not necessarily affect later steps.
- Read the exact scope of variables declared at the workflow, job, step, and command levels.
- Distinguish **shell variable**, **exported environment variable**, **CI expression/context**, **step output**, and **artifact**.
- Diagnose variables overwritten by shell setup, build tools, containers, or runtimes.
- Understand the scope of `env:`, `GITHUB_ENV`, `GITHUB_PATH`, and `GITHUB_OUTPUT` in GitHub Actions and the limits of each mechanism.
- Distinguish CI providers' variable-passing mechanisms without copying syntax blindly across GitHub Actions, GitLab CI, Azure Pipelines, and Jenkins.
- Use `PATH`, working directory, and executable paths intentionally inside steps.
- Explain how Python `subprocess`, Node.js `spawn`, and PowerShell create child processes with environments.
- Know the differences between runner host, container process, service container, build process, and deployment target.
- Recognize that variables arrive as strings: `"false"` does not automatically become Boolean false.
- Identify whether a variable originates from a `.env` file, runner environment, CI secrets, or a step producing outputs.
- Avoid leaking secrets when inspecting environments, running debug commands, or saving artifacts.
- Understand injection risks when embedding user/PR-supplied values directly into shell source code.
- Design state and data propagation between steps/jobs using explicit mechanisms rather than implicit side effects.
- Practice examples using dummy values only and establish a reproducible CI environment diagnostic model.

## 2. Four Objects Commonly Lumped Together as "CI Environment"

| Object | Meaning | Example |
| --- | --- | --- |
| **Runner/agent** | Software orchestrating execution of jobs/steps | GitHub Actions runner, GitLab Runner, Azure agent |
| **Job** | Pipeline unit of work scheduled inside an execution context | Build/test job, possibly on a VM or container |
| **Step** | An action, script, or tool run per job configuration | One `run:` or `script:` item |
| **Process environment** | Name–value pairs passed to an OS process | `PATH`, `APP_MODE`, `CI` |

In addition, there is **shell state** such as current directory, aliases, functions, non-exported variables, traps, and shell options. These can exist in a step's shell, yet they are **not environment variables**.

### Do Not Equate "Same Job" With "Same Shell"

A job may contain multiple steps:

~~~text
job: build-and-test
  step A: shell process A
  step B: shell process B
  step C: shell process C
~~~

Steps in the same job can share a workspace and certain filesystem state, yet usually **do not share the in-memory state of a single shell process**.

### Same Variable Name, Different Sources

`APP_MODE=test` could come from workflow config, step config, shell assignment, a `.env` parser, container runtime, or application code. Asking "What is `APP_MODE`?" must always include **in which process, set by whom, and at what time**.

## 3. Parent–Child Process Model in CI

~~~mermaid
flowchart TD
    A["Runner/agent process"] --> B["Step 1 shell process"]
    A --> C["Step 2 shell process"]
    B --> D["Build command process"]
    B --> E["Python test process"]
    E --> F["Python child subprocess"]
    C --> G["Deploy/verify command"]
    B -. "Environment changes do not propagate back" .-> A
    A --> H["CI provider state, env files, outputs"]
    H --> C
~~~

A runner constructs the environment for each step from multiple sources: the runner host, workflow/job/step configs, authorized secrets, and previously recorded outputs. Subsequent steps receive the environment **built by the runner at launch time**, rather than directly picking up arbitrary in-memory changes from a prior Bash step.

### One-Way Inheritance by Default

On many operating systems, when creating a child process, the parent/launcher provides a set of environment strings. Once created:

- The parent changing its own variables **does not automatically modify** the environment inside a running child.
- The child can modify its own environment variables.
- The child has no universal API to update the environment of **a live parent**.
- If the child spawns further processes, it can pass a new environment to grandchild processes.
- A CI runner may **actively read** data from files/APIs after a step finishes to construct the next step's environment—that is a **runner mechanism**, not the child "writing back" to the parent environment.

## 4. A CI Step Is Not Necessarily a Single Process

Within one step:

~~~bash
export APP_MODE=test
python -c 'import os; print(os.getenv("APP_MODE"))'
node -e 'console.log(process.env.APP_MODE)'
~~~

If both `python` and `node` are installed and on `PATH`, these child processes typically see `APP_MODE=test` because Bash **exported** the variable before launching them.

### Unexported Shell Variables

~~~bash
APP_MODE=test
printf 'shell=%s\n' "$APP_MODE"
python -c 'import os; print(os.getenv("APP_MODE"))'
~~~

If `APP_MODE` did not already carry the export attribute, Python normally **will not** receive the new value merely because the shell variable exists. Be careful when demonstrating this, however: if the variable was previously **exported** in the shell, subsequent assignments usually preserve the export attribute. To test cleanly, use a distinct variable name and a clean subshell per test policy.

### Assignment Attached Directly to a Command

~~~bash
APP_MODE=test python -c 'import os; print(os.getenv("APP_MODE"))'
~~~

This form puts `APP_MODE=test` in the environment for that single command invocation in POSIX-like shells without modifying the variable's value in the parent shell. This is a useful option for short tests with dummy values.

## 5. Changing Environment in a Child Does Not Alter the Step's Shell

Example of a Bash step calling Python:

~~~bash
export APP_MODE=test

python -c '
import os
os.environ["APP_MODE"] = "changed-inside-python"
print("child:", os.getenv("APP_MODE"))
'

printf 'parent shell: %s\n' "$APP_MODE"
~~~

Python prints `changed-inside-python`, while the Bash shell after the child exits still holds `test`. Python modified only its own process environment.

### Why This Matters for Tools

An SDK installer might print "run this command to configure your environment" or suggest modifying PATH. If it only modifies the environment of **the installer process**, an already-running shell step does not automatically receive those values after the installer exits. Check whether the tool creates a config file, writes to a CI provider-specific env file, or requires the shell to source a trusted setup script.

### Reading Output Does Not Mean Importing Environment

~~~bash
setup-tool
build-tool
~~~

If `setup-tool` prints `PATH=...` to stdout, Bash **does not automatically interpret stdout as environment variables**. You need an explicit parser/contract; avoid `eval "$(setup-tool)"` unless the output is trusted, intentionally designed, and reviewed shell source.

## 6. Separate CI Steps: export in Step A Does Not Automatically Persist in Step B

In a workflow with two `run` steps, each step typically runs in its **own shell process**:

~~~yaml
steps:
  - name: Step A
    run: |
      export APP_MODE=test
      echo "value in A: $APP_MODE"

  - name: Step B
    run: |
      echo "value in B: ${APP_MODE-<unset>}"
~~~

This is a **GitHub Actions–style configuration snippet**, not a standalone workflow. Step B may see the variable as unset unless another configuration sets `APP_MODE`. Exporting from A's shell **does not modify the runner's environment**.

### Things That Can Persist Between Steps in the Same Job

- Files written to the workspace may persist, depending on executor and mounts.
- The CI provider may support **environment files/runner commands** to set variables for later steps.
- Job/workflow env and secrets are injected by the runner into both if configured.
- Step outputs can be exposed to later steps via provider expressions/APIs.

Things that normally **do not persist**: shell-local variables, `cd`, aliases, functions, traps, and working shell options from the previous step. Do not treat "same job" as "same Bash session".

## 7. Workflow-Level, Job-Level, Step-Level, and Command-Level Variables

A variable can be declared at different scopes:

1. **Workflow/pipeline**: broad configuration scope covering multiple jobs/steps.
2. **Job**: specific to one job, typically injected into that job's steps.
3. **Step**: specific to one step.
4. **Command**: only the child process invoked with a temporary environment.

### GitHub Actions Example

~~~yaml
name: Environment scopes
on: [push]

env:
  APP_MODE: workflow

jobs:
  sample:
    runs-on: ubuntu-latest
    env:
      APP_MODE: job
    steps:
      - name: Step override
        env:
          APP_MODE: step
        run: |
          printf 'APP_MODE=%s\n' "$APP_MODE"

      - name: Job value again
        run: |
          printf 'APP_MODE=%s\n' "$APP_MODE"
~~~

The first step receives `step`; the second step receives `job` according to GitHub Actions scoping rules. This is a **step-level configuration override**, not a permanent mutation of the job environment.

Other CI systems have their own precedence rules; never copy GitHub Actions' precedence table onto GitLab CI, Jenkins, or Azure Pipelines without checking documentation for the exact version.

## 8. CI Expressions and Shell Expansion Are Two Different Languages

GitHub Actions has expressions:

~~~yaml
env:
  BUILD_LABEL: ${{ github.ref_name }}
~~~

`${{ github.ref_name }}` is **workflow expression engine** syntax. In Bash:

~~~bash
printf 'label=%s\n' "$BUILD_LABEL"
~~~

`$BUILD_LABEL` is **shell expansion**. In PowerShell:

~~~powershell
Write-Output "label=$env:BUILD_LABEL"
~~~

In CMD:

~~~bat
echo label=%BUILD_LABEL%
~~~

using the corresponding CMD syntax. Three interpreters have different syntaxes even though they read the same environment variable.

### Two-Stage Parsing Can Create Injection Vulnerabilities

If the workflow engine inserts PR title/branch name content directly into the **source code** of `run:`, the shell can interpret quotes, command substitutions, or operators inside that data as syntax. The safer pattern: map untrusted sources into `env:`, then reference the quoted shell variable as an **argument/data**.

### Not Every Context Automatically Becomes an Environment Variable

A GitHub expression like `${{ steps.build.outputs.version }}` lives in the **runner expression namespace**. It does not automatically become a process environment key `version` unless configuration maps the value into `env:` or a shell script handles the expression safely.

## 9. Pipeline Environment Comes From Multiple Sources

~~~text
Workflow/job/step configuration
            +
Runner host / image / inherited environment
            +
Provider secrets / variables / outputs
            |
            v
    Runner resolves step configuration
            |
            v
   Starts shell process for step
            |
            +----> shell uses variables
            +----> starts Python/Node/native tool
                          |
                          +----> child receives environment at creation
                          +----> child may change its own environment
~~~

A variable existing in GitHub, GitLab, or a secret store does not mean the application received it. Depending on the CI provider, you must map the context, job variable, or secret to the right scope and execution permissions.

### Eight Diagnostic Questions

- Is the variable in CI metadata or in the OS process environment?
- Did the runner inject it into **the current step**?
- Did the step shell reassign or unset the variable?
- Was the shell variable exported to children?
- Was the child invoked via an API with a **custom environment map** that omitted the key?
- Is it running on a host runner, container job, or service container?
- Does the `.env` loader mutate the environment or only return a config object?
- If the variable was written in a previous step, did it go through the inter-step propagation protocol?

## 10. GitHub Actions: `GITHUB_ENV` for Subsequent Steps in the Same Job

The GitHub Actions runner provides a path to an environment file via `GITHUB_ENV`. A step can **write `NAME=value` lines** for the runner to process **after the step finishes**.

~~~yaml
name: Passing environment between steps
on: [push]

jobs:
  example:
    runs-on: ubuntu-latest
    steps:
      - name: Produce dummy value
        shell: bash
        run: |
          printf 'APP_MODE=test\n' >> "$GITHUB_ENV"
          printf 'value in current shell: %s\n' "${APP_MODE-<unset>}"

      - name: Consume in next step
        shell: bash
        run: |
          printf 'next-step value: %s\n' "$APP_MODE"
~~~

The step **writing** `GITHUB_ENV` does not automatically receive the `APP_MODE` it just wrote in its own process environment. The next step receives the parsed variable from the runner.

### If Needed Immediately in the Current Step

~~~bash
export APP_MODE=test
printf 'APP_MODE=%s\n' "$APP_MODE"
printf 'APP_MODE=%s\n' "$APP_MODE" >> "$GITHUB_ENV"
~~~

These two operations serve two scopes:

- `export`: the current shell and child processes spawned afterward.
- Appending to `GITHUB_ENV`: subsequent steps of the job per runner rules.

### Not Every Variable Name Can Be Overridden

GitHub Actions protects `GITHUB_*`/`RUNNER_*` variables and imposes specific restrictions on `NODE_OPTIONS` when set through `GITHUB_ENV`. Do not treat the environment file as permission to alter every provider-defined variable.

## 11. Writing `GITHUB_ENV` With Valid Format, Encoding, and Safety

Common line:

~~~bash
printf 'BUILD_CHANNEL=canary\n' >> "$GITHUB_ENV"
~~~

This is a **runner file-command protocol**, not the shell sourcing `GITHUB_ENV` as Bash code.

### Common Mistakes

- Values containing newlines get written as unintended multiple key/value lines.
- Writing text with an encoding rejected by the runner; on Windows PowerShell 5.1 pay special attention to `UTF-8`.
- Writing keys from untrusted input without validating variable names.
- Accidentally including `\r` when generating files with CRLF that confuse the parser.
- Writing `APP_MODE` to `GITHUB_ENV` and expecting the currently running step to see it immediately.
- Printing sensitive data to stdout before appending, leaking secrets.

### Multiline Values

GitHub Actions supports a delimiter syntax of the form:

~~~text
NAME<<DELIMITER
multiple
lines
DELIMITER
~~~

However, the delimiter must **never appear alone on a line inside the content**; if arbitrary unpredictable data is involved, prefer saving to a separate file and passing its path/artifact appropriately. Never concatenate raw PR/user input into file commands that could contain unexpected newlines.

### On PowerShell

For PowerShell 7+ in GitHub Actions, a common single-line pattern is:

~~~powershell
"BUILD_CHANNEL=canary" >> $env:GITHUB_ENV
~~~

In Windows PowerShell 5.1, specify UTF-8 encoding explicitly per runner guidance:

~~~powershell
"BUILD_CHANNEL=canary" |
    Out-File -FilePath $env:GITHUB_ENV -Encoding utf8 -Append
~~~

Check encoding/BOM semantics against the PowerShell version and GitHub Actions documentation in use. Do not copy Bash `>> "$GITHUB_ENV"` syntax verbatim into PowerShell.

## 12. `GITHUB_OUTPUT`: Step Outputs Differ From Process Environment

If a step needs to produce an output for another step to reference:

~~~yaml
jobs:
  version:
    runs-on: ubuntu-latest
    steps:
      - name: Produce version
        id: buildmeta
        shell: bash
        run: |
          printf 'version=1.2.3-demo\n' >> "$GITHUB_OUTPUT"

      - name: Consume output
        env:
          BUILD_VERSION: ${{ steps.buildmeta.outputs.version }}
        shell: bash
        run: |
          printf 'version=%s\n' "$BUILD_VERSION"
~~~

`$GITHUB_OUTPUT` is the path to the **producer step's** command file. `steps.buildmeta.outputs.version` is a value in the **GitHub Actions expression context**. `BUILD_VERSION` exists in the consumer step's environment only because the YAML mapped the output via `env:`.

### Passing Outputs to Another Job

In GitHub Actions, you must map **step output → job output**, and then the downstream job declares `needs` and reads `needs.<job>.outputs.<name>`. `GITHUB_ENV` does not work across jobs via that mechanism.

### Do Not Use Outputs as a Secret Store

Outputs have size limits, can appear in metadata/logs, and GitHub Actions enforces rules for outputs suspected of containing secrets. Use official secret management/permission flows instead of turning secrets into ordinary outputs passed throughout the workflow.

## 13. `GITHUB_PATH`: Updating PATH for Later Steps

To ask the runner to prepend an executable directory for **subsequent steps in the job**:

~~~bash
printf '%s\n' "$HOME/.local/bin" >> "$GITHUB_PATH"
~~~

However, this file command **does not automatically alter `PATH` in the current shell**. If you need to run the tool immediately in the same step, add it to that shell's PATH:

~~~bash
export PATH="$HOME/.local/bin:$PATH"
mytool --version
printf '%s\n' "$HOME/.local/bin" >> "$GITHUB_PATH"
~~~

This assumes `mytool` actually exists, is trusted, and resides in the chosen directory. Never add world-writable directories or directories containing uncontrolled executables to PATH in jobs that hold secrets.

| Mechanism | Scope |
| --- | --- |
| `export PATH=...` | Current shell and child processes spawned afterward |
| `GITHUB_PATH` | PATH setting applied by the runner to subsequent steps |
| `GITHUB_ENV` | General environment variables for subsequent steps |
| `GITHUB_OUTPUT` | Step output referenced in the workflow via contexts |

`GITHUB_ENV`, `GITHUB_PATH`, and `GITHUB_OUTPUT` are all **paths to runner-provided command files**, not variables holding the literal values you intend to pass.

## 14. GitHub Actions: Job Outputs and Boundaries Between Jobs

Here is a standalone workflow using dummy values:

~~~yaml
name: Job output example
on: [push]

jobs:
  produce:
    runs-on: ubuntu-latest
    outputs:
      release_label: ${{ steps.calc.outputs.label }}
    steps:
      - name: Produce
        id: calc
        shell: bash
        run: |
          printf 'label=demo-001\n' >> "$GITHUB_OUTPUT"

  consume:
    needs: produce
    runs-on: ubuntu-latest
    steps:
      - name: Consume
        env:
          RELEASE_LABEL: ${{ needs.produce.outputs.release_label }}
        shell: bash
        run: |
          printf 'release label=%s\n' "$RELEASE_LABEL"
~~~

### Why Map Twice?

1. Step `calc` emits `label` via `GITHUB_OUTPUT`.
2. Job `produce` maps `steps.calc.outputs.label` to `release_label`.
3. Job `consume` declares the dependency `needs: produce`.
4. The consumer step maps the job output into process environment variable `RELEASE_LABEL`.

Two jobs can run on **two different runner hosts**, so neither `export` nor regular workspace files from the `produce` job can transfer data directly to `consume`.

### File Artifacts Are a Separate Mechanism

If you need to transfer a large file or binary (such as a compiled package), use artifact upload/download or a storage system with proper permissions. Step/job outputs are for **small, well-typed values, not secrets or raw binaries**.

## 15. Workspace Files May Persist; `cd` and Shell Functions Usually Do Not

In a GitHub Actions job with two shell steps:

~~~yaml
steps:
  - name: First
    shell: bash
    run: |
      mkdir -p ./tmp-demo
      printf 'ready\n' > ./tmp-demo/status.txt
      cd ./tmp-demo
      local_note=hello

  - name: Second
    shell: bash
    run: |
      pwd
      cat ./tmp-demo/status.txt
      printf '%s\n' "${local_note-<unset>}"
~~~

In a typical runner model, `tmp-demo/status.txt` remains in the job workspace and step 2 can read it. However, **`cd` in step 1 does not change step 2's working directory**, and `local_note` does not carry over automatically.

### Warning About Files Being Overwritten

A file remaining in the workspace does not make it immutable: another step or parallel tool can modify it. If a workflow needs reliable data, define ownership, paths, permissions, and validate content/format.

### Cases Where Workspace Is Not Preserved

Some providers/executors run steps inside isolated containers, or run jobs on completely separate machines. Do not transfer the assumption of workspace continuity across **same-job same-runner steps** to every CI platform.

## 16. `working-directory` and Paths in CI

A step can run from a directory different from where scripts live:

~~~yaml
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - name: Run from project subdir
        working-directory: ./service
        shell: bash
        run: |
          pwd
          ./scripts/test.sh
~~~

If the repository is checked out and `service` exists, `./scripts/test.sh` is resolved **relative to the step's working directory**.

### Path Errors Often Mistaken for PATH Errors

- Tool `./build.sh` is not found because the step cwd is not the project root.
- A script looks for `.env` in cwd while the file sits next to the script.
- Python/Node resolve relative filenames from the process cwd.
- A container uses a different working directory than the host.
- A shell script runs `cd` inside a step and later commands resolve relative paths differently.
- Windows path separators/drive letters differ from Unix paths.

**Proper fix:** identify the absolute path, repo root, current working directory, and the actual path the tool uses. Do not add a directory to `PATH` to fix a wrong **input file argument**.

## 17. Python `subprocess`: Inherit by Default or Supply Explicit Environment?

A Python process spawned in CI can launch a child program using `subprocess.run`:

~~~python
import os
import subprocess
import sys

os.environ["APP_MODE"] = "test"

subprocess.run(
    [sys.executable, "-c", "import os; print(os.getenv('APP_MODE'))"],
    check=True,
)
~~~

When `env` is not specified, Python normally passes the parent process's environment to the child. Hence the child Python process prints `test`.

### Passing a Controlled Environment

~~~python
child_env = os.environ.copy()
child_env["APP_MODE"] = "integration-test"

subprocess.run(
    [sys.executable, "-c", "import os; print(os.getenv('APP_MODE'))"],
    env=child_env,
    check=True,
)
~~~

Here, `env=child_env` specifies the child's environment. Modifying `child_env` does not alter `os.environ` or the CI runner's environment.

### When a Custom Env Map Drops Variables

~~~python
subprocess.run(
    [sys.executable, "-c", "import os; print(os.getenv('APP_MODE'))"],
    env={"APP_MODE": "isolated"},
    check=True,
)
~~~

The child may **lose `PATH`, `HOME`, and other variables** if you replace the entire environment with a minimal map; on some OSes/runtimes, missing these variables even changes runtime or subprocess launch behavior. Choose **copy then override** to preserve needed variables, or build an explicit allowlist when isolation is the goal.

### Do Not Enable `shell=True` to Fix Env Errors

`shell=True` adds a shell parsing layer, which can introduce command injection if untrusted input is concatenated. Instead of building command strings, prefer argument lists and validated environment maps.

## 18. Node.js `spawn` and `execFile`: Passing Env at the Right Scope

In Node.js:

~~~javascript
const { spawnSync } = require("node:child_process");

const result = spawnSync(
  process.execPath,
  ["-e", "console.log(process.env.APP_MODE)"],
  {
    env: { ...process.env, APP_MODE: "test" },
    encoding: "utf8"
  }
);

if (result.error) throw result.error;
if (result.status !== 0) throw new Error("Child process failed");
console.log(result.stdout.trim());
~~~

This example uses the current Node executable (`process.execPath`), avoiding guessing `node` on PATH. The environment is constructed by copying `process.env` and overriding `APP_MODE` **for the child**.

### Common Points of Confusion

- The parent's `process.env.APP_MODE` does not change when the child modifies its `process.env`.
- If you pass `env: { APP_MODE: "test" }` without `PATH`, the child program may fail to locate dependent tools.
- `spawn` does not require a shell by default; shell invocation is a separate option carrying parsing risks.
- An `ENOENT` error when spawning can mean **the executable path was not found**, not a missing environment variable.
- Logging just one demo variable in the child is far safer than printing `JSON.stringify(process.env)` into public CI logs.

### Avoid Forcing Sensitive Data Into argv

Secrets placed directly in command-line arguments can appear in process listings/logging/diagnostics. Pass sensitive data through provider-recommended channels and restrict process access rather than printing into logs or arguments.

## 19. PowerShell: Process Variables and Child Processes

In PowerShell:

~~~powershell
$env:APP_MODE = 'test'
& python -c 'import os; print(os.getenv("APP_MODE"))'
~~~

If `python` is on PATH, the Python child normally inherits `APP_MODE`. Assigning `$env:APP_MODE` affects the **current PowerShell process** and new child processes; it does not modify the runner or later CI steps.

### A Test Distinguishing Parent and Child

~~~powershell
$env:APP_MODE = 'test'
& python -c 'import os; os.environ["APP_MODE"]="child"; print(os.getenv("APP_MODE"))'
Write-Output "parent=$env:APP_MODE"
~~~

Python prints `child`, while the PowerShell parent still holds `test`.

### `Start-Process` Depends on Version

PowerShell has different APIs and parameters across versions. For instance, the `Start-Process -Environment` parameter was added in PowerShell 7.4+ and **cannot be assumed available on Windows PowerShell 5.1**.

In automation needing control over a child's env without modifying the current PowerShell process, you can use `System.Diagnostics.ProcessStartInfo` or APIs supported by your runtime. However, handle quoting, redirected streams, exit status, and executable names carefully.

## 20. CMD: `SET` and `SETLOCAL` When Spawning Child Processes

In CMD/batch:

~~~bat
@echo off
setlocal
set "APP_MODE=test"
where.exe python >NUL 2>&1
if errorlevel 1 (
    echo Python not found in PATH 1>&2
    exit /b 2
)
python -c "import os; print(os.getenv('APP_MODE'))"
endlocal
~~~

`SETLOCAL` scopes environment changes to the batch block; the `python` command spawns a child receiving `APP_MODE=test` if the executable is found. `ENDLOCAL` restores the CMD parent/scope environment per batch rules.

### An Important Warning

Inside `(...)` blocks, CMD `%VAR%` can expand **when the entire block is parsed**, before statements inside modify the variable. When updating variables inside loops/blocks, understand delayed expansion `!VAR!` and its risk with data containing `!`.

### Do Not Mix Bash and CMD

~~~bash
export APP_MODE=test
~~~

is not a CMD variable-setting command. Likewise:

~~~bat
set APP_MODE=test
~~~

is not the syntax to export variables to child processes in Bash.

## 21. Runner Shell and How Workflows Select a Shell

A job on Windows does not mean every step runs in CMD. For example, GitHub Actions can run PowerShell/Pwsh or Bash when specified, and quoting/variable syntax must match the selected interpreter.

~~~yaml
jobs:
  windows-demo:
    runs-on: windows-latest
    steps:
      - name: PowerShell step
        shell: pwsh
        env:
          APP_MODE: test
        run: |
          Write-Output "mode=$env:APP_MODE"

      - name: CMD step
        shell: cmd
        env:
          APP_MODE: test
        run: |
          echo mode=%APP_MODE%
~~~

### Do Not Confuse Shell With OS

- `runs-on: windows-latest` selects the runner image family, while `shell: pwsh` uses PowerShell.
- `shell: bash` on Windows (when available) still uses Bash syntax, though Windows paths/process environments have differences.
- `shell: cmd` uses the CMD parser, including `%VAR%` and its quoting rules.
- `shell: powershell` may be Windows PowerShell 5.1; `pwsh` is PowerShell 7+ if present on the runner.

### Shells Have Different Default Flags

CI runners may add strict/error flags, such as enabling `-e` or `pipefail` for Bash under provider defaults. During local development, an interactive shell might lack those flags. Check the runner's exact shell invocation, version, and flags if exit statuses differ.

## 22. Environment Is Inherited, Yet Differs Across Operating Systems

Key differences:

| Aspect | Linux/Unix-like | Windows |
| --- | --- | --- |
| Variable name casing convention | Typically case-sensitive | Environment variable names are generally case-insensitive per Windows APIs |
| PATH delimiter | `:` | `;` |
| Path separator | `/` | `\` common |
| Shell env access | `$NAME`/`export` in Bash | `$env:NAME` in PowerShell; `%NAME%` in CMD |
| Script permissions | Execute bits/interpreter, mount policy | ACLs, script policy/launchers, file types |
| Locale/encoding | UTF-8 locale common, distro-dependent | Windows console/API/PowerShell encoding varies by version |
| Child process | exec/spawn with env | CreateProcess and env block, wrapper-specific semantics |

### Do Not Design Tests Around Variable Names Differing Only by Case

On POSIX, `APP_MODE` and `app_mode` are normally two distinct environment keys. On Windows APIs, that distinction can behave differently. Use consistent uppercase variable names per project naming policy.

### Binary Data Does Not Belong Directly in Environment Variables

Environment variables are passed via OS APIs as strings, with character and size limits. Never stuff a binary artifact or megabytes of data into a CI variable; use files/artifacts/storage with appropriate contracts.

## 23. CI Runner Host, Job Container, and Service Container

A workflow may involve multiple execution environments:

~~~mermaid
flowchart TD
    A["Runner host"] --> B["Job shell/process"]
    A --> C["Job container"]
    C --> D["Build/test process inside container"]
    A --> E["Service container"]
    D --> F["Client connects over network"]
    E --> F
~~~

Depending on the CI provider/executor, job steps may run on the host or inside a container, while a service container runs a separate process and normally does not automatically share environment with the job.

### Problem Example

A job step sets:

~~~bash
export DATABASE_HOST=127.0.0.1
~~~

A child test process in **the same execution context** receives that variable, yet a database service container does not automatically get it. If the job itself runs **inside a container**, `127.0.0.1` is the job container's loopback, not necessarily pointing to the service container.

### Right Mental Model

- Identify where the app/test process runs.
- Identify where the database/service process runs.
- Use hostnames/network aliases per CI orchestration.
- Declare each service's environment in that service's configuration.
- Do not assume `export` in a Bash step modifies service container env or image `ENV`.

## 24. Docker `-e`, `--env-file`, and Runner Variables

When a CI step runs:

~~~bash
export APP_MODE=test
docker run --rm -e APP_MODE example.invalid/team/app:demo
~~~

this is a **syntax example**, not a request to run an image. In Docker CLI, `-e APP_MODE` reads the value from the Docker-invoking process's environment and passes it into the container per Docker semantics.

However, if a container is started without `-e`/`--env-file` or matching image config, **having the variable on the runner host does not ensure the container sees it**.

### `.env` Files Are Not Loaded Automatically

- Docker `run --env-file` parses the file using Docker's parser.
- Docker Compose `.env` can be used for **Compose interpolation**.
- Compose service `environment`/`env_file` describes the container's environment.
- `source .env` in Bash is **executing shell code** (not a general dotenv parser).

### Secret Boundaries

Passing secrets into a container environment still exposes them to processes inside the container and users with admin/debug permissions. Use secret delivery mechanisms supported by the CI/orchestrator when appropriate.

## 25. Container Build Variables Differ From Runtime Variables

A Dockerfile has `ARG` and `ENV`, which have different semantics. Having a CI job set:

~~~text
BUILD_VERSION=1.2.3
~~~

does not automatically expose every host variable to `docker build`. If the build needs data, specify the appropriate passing mechanism, and avoid passing secrets via build arguments that can leak in image history/metadata.

### Distinguish Three Phases

1. **CI runner time**: the runner constructs the step environment.
2. **Image build time**: Docker build frontend/BuildKit has separate build arguments, environment, and secret mounts.
3. **Container runtime**: `docker run`/Compose/orchestrator determines the container process environment.

### When Variables Do Not Cross Boundaries Automatically

- Host `export` does not become `Dockerfile ENV`.
- Build arguments do not automatically become runtime environment variables.
- Container runtime env does not modify a built image.
- Files written to the CI workspace are not inside the image/container unless explicitly copied (`COPY`) or mounted.

For build-time secrets, use platform-supported secret mounts/facilities rather than serializing secrets into Dockerfile layers or image metadata.

## 26. GitLab CI: Job-Level Variables and Individual Shells in a Job

GitLab CI normally defines pipelines in `.gitlab-ci.yml`:

~~~yaml
variables:
  APP_MODE: "test"

test:
  image: python:3.12
  variables:
    TEST_LEVEL: "smoke"
  script:
    - echo "APP_MODE=$APP_MODE"
    - echo "TEST_LEVEL=$TEST_LEVEL"
~~~

This is an illustration: the runner/executor/image must support the appropriate environment and shell. `APP_MODE` at pipeline config level and `TEST_LEVEL` at job level are passed by the runner per GitLab semantics.

### Do Not Assume Every `script` Line Is a New Shell Process

In common GitLab Runner configurations, `before_script` and `script` are combined into a single shell script for execution, so an `export` on an earlier line can affect later lines **within the same job script**:

~~~yaml
test:
  script:
    - export APP_MODE=step-local
    - python -c 'import os; print(os.getenv("APP_MODE"))'
~~~

This **differs** from GitHub Actions, where each `run:` item typically runs in an independent shell process. You cannot apply the "each YAML item is an isolated shell step" rule across every provider.

### `after_script` Can Be a Separate Shell Context

In GitLab CI, `after_script` runs in a separate context from `before_script`/`script` per runner semantics; environment changes/cwd from the main script do not necessarily persist. To pass data, use files/artifacts or GitLab-supported variables rather than relying on shell memory persisting.

## 27. GitLab CI: Passing Data Across Jobs Using dotenv Report Artifacts

GitLab provides `dotenv` artifact reports to pass key/value pairs generated in one job to downstream jobs per GitLab rules.

Producer example:

~~~yaml
build_metadata:
  script:
    - printf 'BUILD_LABEL=demo-001\n' > build.env
  artifacts:
    reports:
      dotenv: build.env
~~~

Here `build.env` is an **artifact report with its own grammar/limits**, not a shell script to source. Downstream jobs receive these variables according to GitLab dependency/artifact download rules and variable precedence, depending on pipeline configuration.

### Limits to Check

- GitLab dotenv reports enforce rules on variable names, quotes, comments, multiline values, encoding, and size.
- Do not assume it supports all Python dotenv or Docker Compose syntax.
- Report artifacts and variables may be visible to authorized project members per policy.
- **Do not use dotenv reports to pass secrets**; prefer protected/masked variables or a secret manager.
- Another job may run on a different host/executor, so plain `export` from an earlier job does not transfer across.

### `needs`/`dependencies` Changes Artifact Availability

If a downstream job cannot see a dotenv report, check the dependency graph, artifact retrieval, stage/job relationships, and runner/project settings. Do not fix env files by adding `sudo` when the cause is pipeline dependencies.

## 28. Azure Pipelines: Logging Commands Create Variables for Later Tasks

Azure Pipelines supports logging commands processed by the agent. A Bash task might print:

~~~bash
echo '##vso[task.setvariable variable=BUILD_LABEL]demo-001'
~~~

The agent reads the logging command from stdout and sets a pipeline variable for **subsequent tasks** per scope/configuration; it **does not automatically modify the running shell's environment**.

### Need to Use the Variable Immediately in the Same Task?

~~~bash
export BUILD_LABEL=demo-001
echo '##vso[task.setvariable variable=BUILD_LABEL]demo-001'
printf 'current task=%s\n' "$BUILD_LABEL"
~~~

Just like GitHub Actions `GITHUB_ENV`, one operation serves the current shell, and the other serves the agent.

### Output Variables Across Jobs Have Different Scope

Azure allows marking `isOutput=true` and referencing values via task/job/stage output expressions depending on location. Producer/consumer syntax differs from GitHub `GITHUB_OUTPUT` and GitLab dotenv artifacts.

### Security

Never print logging commands containing unvalidated data from untrusted sources, especially with delimiters/control characters. For secret variables, use Azure secret handling and masking guidance; never treat a stdout string as a secure secret store.

## 29. Jenkins Pipeline: `environment`, `withEnv`, and Shell Steps

Jenkins Pipeline can use Declarative `environment`:

~~~groovy
pipeline {
  agent any
  environment {
    APP_MODE = 'test'
  }
  stages {
    stage('Inspect') {
      steps {
        sh 'printf "mode=%s\\n" "$APP_MODE"'
      }
    }
  }
}
~~~

This example assumes an agent with a compatible Unix shell. Jenkins also offers `bat` for Windows and `powershell`/`pwsh` on supporting installations.

### `withEnv` Limits Scope Inside a Pipeline Block

~~~groovy
node {
  withEnv(['APP_MODE=integration']) {
    sh 'printf "mode=%s\\n" "$APP_MODE"'
  }
}
~~~

`withEnv` supplies environment to steps inside the block per Jenkins semantics. It differs from `sh` running `export` inside one process and expecting the outer Groovy Pipeline environment to update.

### Separate Jenkins `sh` Steps

Two `sh` steps normally do not share a single shell session; `export` in the first `sh` does not automatically become exported environment in the second `sh`. To share values, use Jenkins Pipeline variables/configuration or files/artifacts with an explicit contract.

### Groovy Interpolation Requires Care

Jenkins Pipeline code may evaluate Groovy strings before the shell parses them. Never embed secrets or untrusted input directly into command source via string interpolation without quoting/validation. Separate environment, command arguments, and CI DSL in their respective languages.

## 30. CircleCI and Other Providers: Learn the Model, Do Not Copy Syntax

Some CircleCI Bash executor workflows use `$BASH_ENV`; the shell started for a step can source the designated file per CircleCI's mechanism, providing environment to later steps:

~~~bash
printf 'export APP_MODE=test\n' >> "$BASH_ENV"
~~~

However, this mechanism:

- Depends on executor, shell, and runner configuration.
- Can be **shell code that gets sourced**; never write untrusted values as shell statements.
- Is not necessarily portable to `pwsh`, `cmd`, or non-Bash executors.
- Is not equivalent to GitHub `GITHUB_ENV`, which is a runner file-command data format.
- Is not a safe default for passing values across separate jobs.

### Concept Map

| Provider/Tool | Example Variable-Passing Interface | Typical Scope |
| --- | --- | --- |
| GitHub Actions | `GITHUB_ENV` | Subsequent steps in the same job |
| GitHub Actions | `GITHUB_OUTPUT` + job outputs | Steps/jobs via contexts |
| GitLab CI | `artifacts:reports:dotenv` | Downstream jobs per artifact flow |
| Azure Pipelines | `##vso[task.setvariable ...]` | Subsequent tasks; output expressions per scope |
| Jenkins | `environment`/`withEnv` | Pipeline/job/block scope |
| CircleCI (compatible Bash) | `$BASH_ENV` | Shells/steps per executor-specific behavior |

This table **does not replace provider documentation**: exact names, restrictions, encodings, secret policies, inheritance, and dependency graphs must be verified against the real runner/version.

## 31. Runner Images and Default Environments Can Change

A job declaring:

~~~yaml
runs-on: ubuntu-latest
~~~

typically uses a provider-managed runner image updated over time. Consequently:

- PATH can change when the image updates.
- Preinstalled Python/Node/Java versions can shift.
- Locale, HOME, default shell, permissions, and tool directories can change.
- A command present on a developer's laptop may not exist on the runner.
- Self-hosted runners can have customized environments and leftover state from previous runs.

### Reproducible Design Principles

- Install/select toolchains via setup actions/steps or controlled images.
- Pin critical versions rather than relying casually on `latest` when compatibility matters.
- Verify absolute paths/tool provenance if multiple installations exist.
- Check exit statuses and expected versions using **read-only** commands.
- Never assume environment variables set in a user profile exist in a non-interactive CI shell.
- On self-hosted runners, watch for **state leakage** between jobs: lingering child processes, workspaces, and caches can retain data if isolation is weak.

## 32. `HOME`, Profiles, Login Shells, and Non-Interactive Shells

A CI shell typically does not load the same startup files as a developer's interactive terminal.

~~~bash
printf 'HOME=%s\n' "$HOME"
printf 'PATH=%s\n' "$PATH"
printf 'SHELL=%s\n' "${SHELL-<unset>}"
~~~

This is a **dummy diagnostic**, yet even printing `HOME`/`PATH` in environments with sensitive metadata should follow log policies.

### Commonly Confused Configuration Files

- `~/.bashrc`: usually associated with interactive Bash; not automatically loaded by every CI invocation.
- `~/.profile` or `~/.bash_profile`: tied to login shells depending on distro/shell.
- PowerShell `$PROFILE`: unlikely to run when the runner uses no-profile mode.
- CMD AutoRun/registry settings: not a portable contract for CI design.
- Tool virtual environments: must be activated or invoked via their explicit executable path in the proper shell.

### Good Practice

Do not tell operators "add an export to `~/.bashrc`" as the fix for CI jobs. Use **workflow-level/step-level env**, dependency setup, and explicit tool paths so the pipeline stays reproducible.

## 33. Environment Variables Can Have the Right Name Yet Wrong Expected Type

For example:

~~~yaml
env:
  FEATURE_ENABLED: "false"
  RETRY_COUNT: "3"
  SERVICE_PORT: "8080"
~~~

When a process receives environment variables, values are normally **strings**. In Python:

~~~python
import os

flag = os.getenv("FEATURE_ENABLED", "false").lower()
if flag not in {"true", "false"}:
    raise ValueError("FEATURE_ENABLED must be true or false")

feature_enabled = flag == "true"
retry_count = int(os.getenv("RETRY_COUNT", "3"))
~~~

### Common Mistake

~~~python
# WRONG if expecting False for the string "false":
feature_enabled = bool(os.getenv("FEATURE_ENABLED"))
~~~

In JavaScript:

~~~javascript
Boolean("false") // true
~~~

**Parse and validate typed config** after merging all sources: CI env, `.env`, CLI flags, and defaults. Do not assume string values `"null"`, `"false"`, or `"0"` carry JSON data-type semantics.

## 34. `.env` Files and CI Environment Are Two Distinct Sources

Having a `.env` file in the repository does not mean the CI shell loads it automatically. An application may:

- Invoke a dotenv parser itself.
- Be launched by a runtime with `--env-file` when supported.
- Receive env from Docker/Compose per container configuration.
- Receive variables injected directly by the CI job **without any file**.
- Read the file into a separate settings object without modifying the process environment.

### Override Risk

Suppose CI sets `APP_MODE=production`, while `.env` contains `development`. The outcome depends on the loader/framework's precedence; a loader configured with `override=true` can replace CI values.

### Right Decisions

- Define precedence order explicitly.
- In production, consider disabling local `.env` loading when deployment variables/secrets are provided.
- Test key conflicts using dummy values.
- Never print the full environment or config objects containing credentials.
- Identify **which process** runs the loader and whether children receive the variables.

## 35. Caches, Artifacts, and Outputs Are Different Channels From Environment

A job can produce:

- **Step output**: small metadata strings via CI expressions.
- **Environment**: key/value pairs for a process/step.
- **Artifact**: files/binaries stored and passed across jobs/runs per permissions.
- **Cache**: build-optimization data with its own keys and invalidation.
- **Workspace file**: temporary files surviving within a job per executor behavior.

### Why Not Misuse Them?

Exporting `PACKAGE_PATH=build/app.zip` in one job does not give another job **the `build/app.zip` file**. You must upload/download the artifact or share storage per contract. Conversely, downloading an artifact does not automatically create an environment variable pointing to its new path.

### Never Use Cache to Transfer Reliable Business Data

Caches suffer eviction/invalidation, key collisions, or stale data. For build outputs needing correctness, artifacts and dependency flows must have clear semantics, while cache only optimizes performance.

## 36. CI Secrets and Environment: Do Not Print All Variables to Debug

A job may receive API tokens, signing keys, or cloud credentials from the CI provider's secret store. Secrets can be injected into an authorized step's environment, e.g.:

~~~yaml
steps:
  - name: Call trusted CLI
    env:
      SERVICE_TOKEN: ${{ secrets.SERVICE_TOKEN }}
    run: |
      trusted-cli verify
~~~

This is an illustrative config snippet. Do not run an untrusted executable in the same step and assume the token is protected.

### Common Secret Exposure Paths

- `env`/`printenv` printing the entire environment into logs.
- `set -x` or shell tracing printing commands and expanded values.
- `Write-Host $env:SERVICE_TOKEN` or exceptions embedding raw input.
- Passing secrets via CLI arguments so they show up in process listings/logs.
- Unnecessary child processes inheriting the full environment.
- Third-party actions/package postinstall scripts reading secrets available in scope.
- Build artifacts, test reports, debug bundles, or crash dumps capturing environment.
- Container env metadata or inspection tools authorized to display configuration.

### Masking Is Not Absolute Security

CI providers may mask certain secret strings in logs, yet **never rely on masking as your sole security control**. Transformed values, encodings, substring truncation, or unfamiliar formats can evade masking. The best design is **not printing secrets in the first place**.

## 37. PR, Branch, or Commit Message Variables Can Be Untrusted Input

A workflow triggered by a pull request can receive contributor-controlled content such as branch names, titles, or file contents. When that content passes through a CI expression and is embedded directly into **shell source**, it can alter how the shell parses the command.

### Problematic Design

Do not embed raw PR titles directly inside a command:

~~~yaml
# Avoid direct expression interpolation inside shell source:
# run: echo "PR title: ${{ github.event.pull_request.title }}"
~~~

Data containing quotes or shell metacharacters can cause parse errors or injection.

### Use Environment to Hold Data Safely

~~~yaml
steps:
  - name: Inspect pull request title safely
    if: ${{ github.event_name == 'pull_request' }}
    env:
      PR_TITLE: ${{ github.event.pull_request.title }}
    shell: bash
    run: |
      printf 'PR title length: %s\n' "${#PR_TITLE}"
~~~

This example prints only the **length** instead of the raw title; `PR_TITLE` is environment data read by the shell inside double quotes, rather than inserting raw text into the `run:` source.

### Still Must Validate at the Point of Use

Using `env:` alone does not make everything safe. If `PR_TITLE` is concatenated into a path, URL, SQL query, or shell command string passed to `eval`, the vulnerability returns. Treat untrusted input as data, use argument arrays, API parameters, and contextual validation.

## 38. Fork Events and Secret Access Change by Policy

A workflow receiving a PR from a fork does not necessarily share the same permissions as a workflow running on a trusted branch. For example, GitHub Actions enforces special rules for:

- Whether secrets are provided to workflows from forks.
- `GITHUB_TOKEN` permissions per event, repository settings, and `permissions`.
- Approvals for external contributors.
- `pull_request` vs. `pull_request_target` context.
- Read/write access to repositories, packages, deployments, or cloud credentials.

### Risk of `pull_request_target`

A workflow running in a higher-privileged context that **checks out and executes untrusted PR source code** can leak credentials. Never switch to `pull_request_target` just to "fix missing secrets" while ignoring the threat model.

### Least Privilege

In GitHub Actions, declare only required permissions instead of giving tokens broad defaults:

~~~yaml
permissions:
  contents: read
~~~

The example workflow only needs to read metadata/code; for real deployments, scope environments, approvals, and credential identities per policy.

## 39. Custom Environment Maps Can Accidentally Drop PATH or Credentials

When a child process's environment is **completely replaced** instead of merged, critical variables can disappear:

~~~python
import os
import subprocess

# Careful: only one key; many other variables vanish in the child.
subprocess.run(["mytool"], env={"APP_MODE": "test"})
~~~

`mytool` may not be found or may fail due to missing `HOME`, `PATH`, locale, temporary directory, runtime-specific variables, or required credentials.

### Two Strategies

**Preserve environment and override one key**:

~~~python
child_env = os.environ.copy()
child_env["APP_MODE"] = "test"
~~~

**Use an allowlist** when isolation is desired:

~~~python
allowed = {"PATH", "HOME", "LANG"}
child_env = {k: os.environ[k] for k in allowed if k in os.environ}
child_env["APP_MODE"] = "test"
~~~

There is no single allowlist valid for every OS/runtime. In CI, also ensure you do not inadvertently pass secrets to children that do not need them.

### Diagnose the Exact Error

An `ENOENT` on spawn may be the executable path, PATH, or dynamic loader; a permission error may be file mode/policy. Do not automatically blame `APP_MODE`.

## 40. CI Shell Exit Status: Right Variables, Yet Job Falsely Turns "Green"

A Bash pipeline:

~~~bash
build-tool | tee build.log
~~~

without proper stage-status checking can yield a pipeline exit status reflecting only `tee`, hiding a `build-tool` failure.

In Bash:

~~~bash
set -o pipefail
build-tool | tee build.log
~~~

`pipefail` prevents pipelines from masking stage failures per Bash semantics, though it does not mean every error automatically stops the script. CI providers may invoke Bash with different default flags and handle exit codes per runner policy.

### When Capturing `PIPESTATUS`

~~~bash
build-tool | tee build.log
stage_codes=( "${PIPESTATUS[@]}" )
printf 'exit codes: %s\n' "${stage_codes[*]}"
~~~

Capture **immediately** after the pipeline before another command alters `PIPESTATUS`. This is Bash-specific; PowerShell native pipelines and CMD error propagation have different semantics.

### Do Not Lose Errors via Debug Printing

~~~bash
mytool
echo "checking result"
echo "$?"
~~~

This prints the status of the latest `echo`, not `mytool`. Capture immediately:

~~~bash
mytool
code=$?
printf 'mytool exit=%s\n' "$code"
exit "$code"
~~~

With `set -e`, a failing command may exit the shell before reaching `code=$?`; use `if mytool; then ... else ... fi` per your error-handling design.

## 41. Having a Variable Exist Does Not Mean Valid Configuration

A CI step might see:

~~~bash
APP_PORT=abc
FEATURE_ENABLED=false
~~~

That proves only that **string values** were supplied, not that the application can use them.

### A Bash Validator for Dummy Config

~~~bash
port="${APP_PORT-}"

case "$port" in
  ''|*[!0-9]*)
    printf 'APP_PORT must be decimal digits\n' >&2
    exit 2
    ;;
esac

# Avoid octal interpretation in uncontrolled arithmetic syntax.
port_num=$((10#$port))
if (( port_num < 1 || port_num > 65535 )); then
  printf 'APP_PORT out of range\n' >&2
  exit 2
fi
~~~

This illustrates the concept, yet has limits with very long inputs, leading zeros, and overflow. In real applications, parse with a language-specific numeric parser enforcing length and range checks.

### For Secrets

A validator should report the **missing/invalid key name** rather than printing the actual secret. In particular, avoid enabling `set -x` near credential-handling steps.

## 42. Diagnosing Environment Without Leaking Data

Instead of printing `env | sort` in a job holding secrets, log **minimal** facts:

~~~bash
if [[ -v APP_MODE ]]; then
  printf 'APP_MODE present\n'
else
  printf 'APP_MODE missing\n'
fi

if command -v python >/dev/null 2>&1; then
  printf 'Python command resolves\n'
else
  printf 'Python command missing\n'
fi
~~~

`[[ -v NAME ]]` is Bash syntax (and version-dependent), not portable `sh`; use other checks when the shell is not Bash.

### Checking Whether a Child Receives a Key

~~~bash
export DEMO_SCOPE=child-check
bash -c '
  if [[ -v DEMO_SCOPE ]]; then
    printf "child received DEMO_SCOPE\n"
  else
    printf "child did not receive DEMO_SCOPE\n"
  fi
'
~~~

This tests with a **dummy key**. Never log secret variables or the full environment. When verifying precedence, use dedicated dummy values rather than exposing production values.

### Avoid Writing Raw PATH to Public Logs Unnecessarily

PATH can reveal workspace layouts, usernames, or internal paths. Depending on policy, log only `command -v tool` and expected version or check membership without dumping everything.

## 43. Scenario A: Step One Exports Successfully, Step Two Lacks the Variable

### Evidence

- Both steps belong to the same GitHub Actions job.
- Step A prints `APP_MODE=test`.
- Step B receives `<unset>`.
- Step A ran only `export APP_MODE=test`.

### Analysis

Steps A and B run in **two separate shell processes**. Exporting in A does not update runner state. This is expected behavior when neither an environment-file protocol nor job env is used.

### Proper Fix

If the value is static: declare it in `job.env`/`step.env`. If computed in A and needed by B:

~~~bash
export APP_MODE=test
printf 'APP_MODE=%s\n' "$APP_MODE" >> "$GITHUB_ENV"
~~~

Step A uses `export` to run children immediately; the runner uses `GITHUB_ENV` for subsequent steps. If Job B on another runner needs it, use **job outputs**, not `GITHUB_ENV`.

## 44. Scenario B: Child Receives Wrong Variable Though Shell Sees the Right One

### Evidence

Bash in CI prints:

~~~bash
printf '%s\n' "$APP_MODE"
~~~

and gets `test`. Yet a Python child receives `None`.

### Hypotheses

- `APP_MODE` is an unexported shell variable.
- The Python process was invoked with an explicit environment map missing `APP_MODE`.
- A container launcher did not pass `APP_MODE` into the container.
- The Python module reads config in a different process or before the variable is set.
- Application code unsets/overrides the variable inside the child.
- CI is inspecting a different process/step than the observed shell.

### Diagnostic Sequence

1. Confirm exact shell, command, and process.
2. Check whether the shell variable has the export attribute, without printing secret values.
3. If using a subprocess/container API, inspect the env mapping.
4. Test with a dummy key and child key-presence check.
5. Check initialization/config-loader order.
6. Fix at **the exact environment-passing boundary**, rather than widening filesystem permissions blindly.

## 45. Scenario C: PATH Was Written Yet the Tool Still Reports Command Not Found

### Evidence

A GitHub Actions step downloads a tool into a managed directory and writes:

~~~bash
printf '%s\n' "$HOME/.local/bin" >> "$GITHUB_PATH"
mytool --version
~~~

Running `mytool` immediately in the **same step** fails with command not found.

### Explanation

`GITHUB_PATH` is applied by the runner to subsequent steps, and does not automatically modify the shell environment of the step writing the file.

### How to Fix

If the command must run immediately in the same step:

~~~bash
export PATH="$HOME/.local/bin:$PATH"
mytool --version
printf '%s\n' "$HOME/.local/bin" >> "$GITHUB_PATH"
~~~

Before doing so, verify the real executable exists, matches the architecture, has execute permission, resides in a controlled directory, and is not an untrusted binary.

If the command is only used in later steps, writing to `GITHUB_PATH` suffices per workflow semantics. Do not modify global runner PATH to fix a job that already has a scoped solution.

## 46. Scenario D: Job B Cannot See Files or Variables From Job A

### Evidence

Job A sets:

~~~bash
export PACKAGE_PATH=./build/app.zip
~~~

and writes `./build/app.zip`. Job B runs on a different runner and sees neither `PACKAGE_PATH` nor the file.

### Two Different Things Were Lost

1. **Variable** `PACKAGE_PATH` lived in Job A's shell environment.
2. **File** `./build/app.zip` lived in Job A's workspace filesystem.

### Corresponding Channels

- To pass a small filename/version string: use step output → job output/`needs`.
- To pass artifact files: upload in Job A and download in Job B, with integrity/provenance checks if critical.
- To pass credentials: use a secret manager and scoped job access; never serialize credentials into artifacts or ordinary outputs.

### Design Example

~~~text
Job A
  build archive
  upload artifact
  output artifact name/version
       |
       v
Job B (needs A)
  download artifact
  verify metadata/integrity
  deploy/inspect under scoped credential
~~~

Do not rely on CI cache as the sole source for a release artifact requiring correctness.

## 47. Scenario E: Workflow Runs on Laptop Yet Fails on Windows Runner

### Evidence

A Bash script uses:

~~~bash
export TOOL_HOME=/opt/tool
PATH="$TOOL_HOME/bin:$PATH"
~~~

Yet a PowerShell step on Windows uses `$env:TOOL_HOME` and different path separators/command lookup.

### What to Determine

- Is the actual shell `bash`, `pwsh`, or `cmd`?
- Is the process running on a Linux host, Windows host, or container?
- Was the variable key set at workflow/job/step level or inside another Bash process?
- Does `PATH` use `:` or `;` as delimiter?
- Are user profiles/virtual environments loaded?
- Is the tool compiled for the active CPU/OS?
- Do Windows `PATHEXT`, PowerShell command precedence, and file extensions apply?

### Separate PowerShell Configuration Example

~~~yaml
steps:
  - name: PowerShell process env
    shell: pwsh
    env:
      TOOL_HOME: 'C:\Tools\Example'
    run: |
      Write-Output "tool configured: $([bool]$env:TOOL_HOME)"
~~~

Do not use Bash `export` inside PowerShell, and do not assume a Bash script is parsed by another shell under identical rules.

## 48. Sample GitHub Actions Workflow: Observing Scopes Without Secrets

The complete example below uses **dummy variables**, checks out no code, and needs no external packages:

~~~yaml
name: CI Environment Scope Demo

on:
  workflow_dispatch:

permissions:
  contents: read

env:
  WORKFLOW_LABEL: demo

jobs:
  inspect:
    runs-on: ubuntu-latest
    env:
      JOB_LABEL: integration

    steps:
      - name: A - Environment in current step and its child
        shell: bash
        run: |
          set -euo pipefail
          export STEP_ONLY=visible-to-child
          bash -c 'printf "child=%s\n" "$STEP_ONLY"'
          printf 'GENERATED_LABEL=demo-001\n' >> "$GITHUB_ENV"

      - name: B - Consume runner environment and produce output
        id: prepare
        shell: bash
        run: |
          set -euo pipefail
          printf 'workflow=%s job=%s\n' "$WORKFLOW_LABEL" "$JOB_LABEL"
          printf 'generated=%s\n' "$GENERATED_LABEL"
          printf 'step-only=%s\n' "${STEP_ONLY-<unset>}"
          printf 'label=demo-001\n' >> "$GITHUB_OUTPUT"

      - name: C - Consume step output and prove new scope
        shell: bash
        env:
          LABEL_FROM_OUTPUT: ${{ steps.prepare.outputs.label }}
        run: |
          set -euo pipefail
          printf 'output=%s\n' "$LABEL_FROM_OUTPUT"
          printf 'job=%s\n' "$JOB_LABEL"
~~~

### Expected Outcomes to Understand

- `WORKFLOW_LABEL` and `JOB_LABEL` are injected by the runner into eligible steps.
- Step A exports `STEP_ONLY` to **A's** Bash child.
- Step B **does not receive** `STEP_ONLY` from shell A unless another source supplies it.
- Step A writes `GENERATED_LABEL` to `GITHUB_ENV`; the runner supplies it to B/C.
- Step B writes output `label` to `GITHUB_OUTPUT`.
- Step C maps `steps.prepare.outputs.label` to env variable `LABEL_FROM_OUTPUT`.
- The entire workflow creates no secrets and never dumps environment lists.

### Limitations of the Example

The workflow must reside in a valid repository workflows path and run under permitted privileges/events. This is **example code** for study, not a request to edit existing repositories or run real deployments.

Do not add real secret values to a demo just to observe them. GitHub Actions syntax/availability may evolve; verify repository workflow settings when applying.

## 49. Summary Diagnostic Table: Where Is the Environment, Which Layer Failed?

| Symptom | Primary Hypothesis | Check |
| --- | --- | --- |
| Exported in step A, lost in step B | Separate shell processes | Job/step config, provider env-file command |
| Shell sees var, Python child doesn't | Unexported or custom env map | Export attribute, `subprocess.run(env=...)` |
| Python child alters var, Bash unchanged | No upward environment propagation | Parent–child process boundary |
| Written to `GITHUB_ENV`, invisible in same step | Runner processes after step | Export if needed immediately |
| Written to `GITHUB_PATH`, tool still not found in step | PATH unchanged in current shell | `export PATH=...` in same step |
| Job B lacks value from A | `GITHUB_ENV` doesn't cross jobs | Job outputs/`needs` |
| Job B lacks build artifact | Workspaces isolated per job | Upload/download artifact |
| CI expression has value, process doesn't see it | Expression not mapped to env | `env:`/runner config |
| PowerShell misses `$NAME` | Wrong syntax | `$env:NAME` |
| CMD misses var after Bash export | Different process/shell | Scope and syntax of each interpreter |
| GitLab `script` sees export from previous line | Runner joins commands in one shell | Distinguish GitLab from GitHub steps |
| GitLab `after_script` loses cwd/vars | Separate shell context | Files/artifacts/explicit config |
| Azure next task sees var, current task doesn't | `task.setvariable` via agent | Set current shell env separately |
| Later Jenkins `sh` loses var from earlier `sh` | Separate shell steps | `withEnv`/Pipeline scope |
| CircleCI `BASH_ENV` has no effect | Different shell/executor/hook | Runner config, Bash loading |
| Tool runs locally yet fails in CI | Different PATH/image/version | Exact tool/runner shell/version |
| Relative file path wrong | Different working directory | `pwd`, absolute paths, checkout state |
| Service container lacks job env | Process/container boundary | Service environment config |
| Docker build lacks host env | Build/run boundary | Build args/secrets/config |
| `APP_PORT` is wrong-typed string | Unvalidated value | Schema parsing/range checks |
| Variable written yet app uses old value | Load/merge precedence or snapshot | App initialization/overrides |
| Step printing full env leaks secrets | Overly broad debug output | Minimal logs, redaction, access scope |
| PR title breaks script | Expression embedded in source | Map via env, quote, and validate |
| Pipeline green though build failed | Last-stage pipeline status | `pipefail`/stage exit codes |
| Child process cannot find executable | Custom env map dropped PATH | Copy/allowlist env, check executable |
| Var only exists in user profile | Non-interactive shell skips profile | Runner config and explicit env |
| Secret missing on fork PR | Provider trust/secret policies | Event, token permissions, approvals |

This table is for **forming hypotheses**, not replacing reading error records, stdout/stderr, process exit codes, and runner/provider documentation. The same symptom can stem from multiple layers.

## 50. Practice Exercises With Answers

The exercises below use **dummy values**, require no real secrets, and do not modify runner configurations or system permissions. YAML examples belong to the stated CI providers; Bash, PowerShell, and CMD have distinct syntaxes. When tools like Python/Node are not installed, trace variable flow rather than executing the tool.

### Exercise 1 — Runner, Job, Step, and Process

**Question:** Are "job", "step", and "process" synonymous?

**Answer:** No. A job is a CI scheduling unit; a step is an operation within a job; a process is an OS execution instance. A step typically has a shell process and may spawn multiple child processes.

### Exercise 2 — Exporting in the First Step

**Scenario:** Step A in GitHub Actions runs `export APP_MODE=test`. Does Step B in the same job automatically see that value?

**Answer:** Not necessarily; normally no, because two `run:` steps have separate shells. To pass it, declare job/step env or use `GITHUB_ENV`.

### Exercise 3 — Exporting Within the Same Step

**Task:** Set `APP_MODE=test` in Bash so a Python child spawned afterward receives it.

**Answer:**

~~~bash
export APP_MODE=test
python -c 'import os; print(os.getenv("APP_MODE"))'
~~~

Assumes `python` exists on PATH. Python receives the Bash parent's exported env.

### Exercise 4 — Unexported Shell Variable

**Scenario:** `APP_MODE=test` is assigned in the shell and Bash prints it correctly, yet a Python child sees unset.

**Answer:** If the variable lacks the export attribute, children do not receive it through the environment. Use `export APP_MODE` or a scoped assignment.

### Exercise 5 — Scoped Assignment

**Task:** Run a command in Bash with a demo variable for that single invocation only.

**Answer:**

~~~bash
APP_MODE=test python -c 'import os; print(os.getenv("APP_MODE"))'
~~~

Does not imply the runner environment or later steps were modified.

### Exercise 6 — Child Cannot Mutate Parent

**Question:** If a Python child sets `os.environ["APP_MODE"]="new"`, does the Bash parent change?

**Answer:** No. The child only mutates its own environment and can pass it to grandchildren; it cannot update the Bash parent backward.

### Exercise 7 — Workflow vs. Step Scope

**Scenario:** GitHub Actions workflow env sets `APP_MODE=workflow`; job env sets `job`, step A env sets `step`. What does A normally see?

**Answer:** `step` by step-level precedence. Step B without an override normally sees `job`.

### Exercise 8 — GitHub Expressions vs. Shell

**Question:** Are `${{ github.ref_name }}` and `$BRANCH` parsed by the same system?

**Answer:** No. The first is evaluated by the GitHub Actions expression engine; `$BRANCH` is expanded by the Bash shell if the value was passed into the environment.

### Exercise 9 — GITHUB_ENV for Later Steps

**Task:** From a GitHub Actions Bash step, set `BUILD_LABEL=demo-001` for subsequent steps in the job.

**Answer:**

~~~bash
printf 'BUILD_LABEL=demo-001\n' >> "$GITHUB_ENV"
~~~

Does not automatically make the variable appear in the **producer step's** own environment at write time.

### Exercise 10 — Available Both Now and in Later Steps

**Task:** Set a variable for the current shell/children and for subsequent steps.

**Answer:**

~~~bash
export BUILD_LABEL=demo-001
printf 'BUILD_LABEL=%s\n' "$BUILD_LABEL" >> "$GITHUB_ENV"
~~~

`export` and the environment-file command serve different scopes.

### Exercise 11 — GITHUB_OUTPUT

**Question:** Does writing `version=1.2.3` to `GITHUB_OUTPUT` immediately create a shell variable `version`?

**Answer:** No. It creates a step output consumed by the runner and referenced via `steps.<id>.outputs.version`, which can then be mapped into `env:`.

### Exercise 12 — Passing Across Jobs

**Scenario:** Job A needs to pass a build label string to Job B.

**Answer:** Emit a step output, map it to a job output, declare `needs` in B, and map `needs.A.outputs...` into the consumer step's env; do not use Job A's `GITHUB_ENV`.

### Exercise 13 — GITHUB_PATH

**Scenario:** A step writes `/home/runner/.local/bin` to `GITHUB_PATH`, then immediately runs `mytool` and gets not found.

**Answer:** `GITHUB_PATH` is processed by the runner for later steps. In the current step, update the shell's `PATH` and verify the executable:

~~~bash
export PATH="$HOME/.local/bin:$PATH"
~~~

### Exercise 14 — Do Not Confuse PATH and cwd

**Question:** `./scripts/test.sh` returns not found even though `test.sh` is in the repository. Is PATH definitely missing an entry?

**Answer:** No. A command with path prefix `./` resolves against **working directory**, not via bare-name lookup in PATH. Check cwd and file location.

### Exercise 15 — Python Custom Child Environment

**Task:** Keep the current environment and override only `APP_MODE` for a Python child.

**Answer:**

~~~python
import os
child_env = os.environ.copy()
child_env["APP_MODE"] = "integration"
~~~

Then pass `env=child_env` to `subprocess.run`. This map does not mutate the parent's `os.environ`.

### Exercise 16 — Losing PATH Due to Env Map

**Scenario:** `subprocess.run(["tool"], env={"APP_MODE":"test"})` reports executable not found.

**Answer:** A custom env map can omit `PATH` along with other variables. Use an absolute executable path or design proper environment merging/allowlisting instead of blaming `APP_MODE`.

### Exercise 17 — Node Spawn Env

**Task:** Pass a copy of the Node parent's environment with one key overridden.

**Answer:**

~~~javascript
const childEnv = { ...process.env, APP_MODE: "test" };
~~~

Pass `env: childEnv` to `spawn`/`execFile`; never embed untrusted input into shell command strings.

### Exercise 18 — PowerShell Syntax

**Task:** Inside a PowerShell step, read `APP_MODE` injected by the runner.

**Answer:**

~~~powershell
Write-Output $env:APP_MODE
~~~

`$APP_MODE` is a PowerShell variable, not equivalent to an environment variable.

### Exercise 19 — CMD Syntax

**Task:** Inside a CMD step, print `APP_MODE`.

**Answer:**

~~~bat
echo %APP_MODE%
~~~

Be careful with percent expansion inside `(...)` blocks.

### Exercise 20 — Windows Runner and Bash Step

**Question:** A job has `runs-on: windows-latest` yet `shell: bash`. Is `$env:APP_MODE` valid in the script?

**Answer:** No. `$env:...` is PowerShell syntax; Bash reads `$APP_MODE` or `${APP_MODE}`. OS and shell are two independent choices.

### Exercise 21 — GitLab Script

**Scenario:** Two consecutive lines in `script:` of the same GitLab job: the first exports a variable, the second reads it. Can it see it?

**Answer:** Possibly yes, because `before_script`/`script` are commonly combined into a single shell script by the runner. This is not GitHub Actions' separate-shell-per-`run:` model.

### Exercise 22 — GitLab after_script

**Question:** Should you assume `after_script` preserves shell-local variables and cwd from `script`?

**Answer:** No. `after_script` normally runs in a separate shell context; use files/artifacts or official configuration interfaces.

### Exercise 23 — Azure task.setvariable

**Scenario:** An Azure Bash task prints `##vso[task.setvariable variable=APP_MODE]test`. Does the variable automatically update in the current Bash shell?

**Answer:** No. The logging command is processed by the agent for subsequent tasks per scope; the current shell needs its own `export` if used immediately.

### Exercise 24 — Jenkins withEnv

**Task:** Choose the Jenkins Pipeline API that supplies scoped env to steps inside a block.

**Answer:** `withEnv(['APP_MODE=test']) { ... }`. It differs from `export` inside a single `sh` call. Do not substitute workflow syntax from another provider.

### Exercise 25 — CircleCI BASH_ENV

**Question:** Is writing `export APP_MODE=test` to `$BASH_ENV` portable to GitHub Actions or PowerShell?

**Answer:** No. That is a mechanism of CircleCI/compatible Bash executors where the shell sources the file via a hook; GitHub Actions uses runner environment files with a different grammar.

### Exercise 26 — Service Containers

**Scenario:** A job shell exports `DATABASE_PASSWORD=demo`, yet the database service container still doesn't see it.

**Answer:** A service container is a separate process/container and does not automatically inherit job shell changes. Configure the service's environment directly per CI/container orchestration; use only dummy values in labs.

### Exercise 27 — Docker Build vs. Runtime

**Question:** The host runner has `APP_MODE=test`. Do image builds and running containers automatically receive that variable?

**Answer:** Not by default. Build arguments/secrets and container runtime environments are passed through separate mechanisms; host `export` does not automatically become `Dockerfile ENV`.

### Exercise 28 — Artifacts vs. Outputs

**Scenario:** Job A sets `PACKAGE_PATH=build/a.zip` and Job B reads the name `build/a.zip` via output, yet the file is missing.

**Answer:** Outputs transfer only **metadata/path strings**; you must upload/download artifacts or use shared storage to transfer file bytes.

### Exercise 29 — Can Cache Replace Artifacts?

**Question:** Should you rely on CI cache as the sole source for a release artifact?

**Answer:** No. Caches can suffer eviction/invalidation and do not guarantee artifact distribution semantics; use artifact/release storage with integrity/provenance validation.

### Exercise 30 — Untrusted PR Titles

**Task:** In GitHub Actions, avoid inserting raw PR titles directly into Bash source.

**Answer:**

~~~yaml
env:
  PR_TITLE: ${{ github.event.pull_request.title }}
run: |
  printf 'title length: %s\n' "${#PR_TITLE}"
~~~

Data arrives through the environment and is read only via a quoted shell variable; if later used in paths/commands, validate for context.

### Exercise 31 — Secret Logs

**Question:** Why shouldn't you debug using `env | sort` in a job holding credentials?

**Answer:** It can print secrets and internal details into logs, artifacts, or support tickets. CI masking is imperfect; check **presence/status** on dummy keys rather than dumping the whole environment.

### Exercise 32 — Fork PR Secrets

**Scenario:** A pull request from a fork lacks secrets configured on the repository. Should you switch to a higher-privilege event to get secrets while still running untrusted code?

**Answer:** No. Secrets/tokens enforce trust/permission policies; design workflows that separate untrusted validation from privileged operations rather than exposing credentials to untrusted PR code.

### Exercise 33 — Bash Pipeline Exit Codes

**Question:** Can `build-tool | tee build.log` return status 0 even though `build-tool` failed?

**Answer:** Yes. If the shell takes status from the last command `tee`, `build-tool`'s failure can be masked. In Bash, use `pipefail` or capture `PIPESTATUS` right after the pipeline.

### Exercise 34 — Overwritten Exit Codes

**Scenario:** After `mytool` fails, a script runs `echo "done"` and then prints `$?` as 0.

**Answer:** `$?` holds the status of the most recent command. Capture it immediately after `mytool` or use `if mytool; then ... else ... fi` per your shell error policy.

### Exercise 35 — Environment Booleans

**Scenario:** `FEATURE_ENABLED=false` is injected by CI, and Node's `Boolean(process.env.FEATURE_ENABLED)` returns `true`.

**Answer:** Environment values are strings, and `"false"` is non-empty. Use a typed parser accepting `true`/`false` and rejecting invalid values.

### Exercise 36 — Minimum Diagnostics

**Task:** List six questions to ask before concluding "the CI step did not receive the variable".

**Answer:** You need to know **the provider and runner/executor**, **job/step/shell**, **source/scope of the key**, **which process is reading it**, **propagation across step/job/container boundaries**, **initialization/override timing**, plus **error/exit status**. Use dummy values and avoid logging raw secrets.

## 51. Checklist for Controlling CI Step and Child Process Environments

- [ ] I know that runner/agent, job, step, shell process, and child process are distinct entities.
- [ ] I identified the CI provider, runner/executor, and actual step shell.
- [ ] I understand each GitHub Actions `run:` step is normally a separate shell process.
- [ ] I do not assume every YAML line in GitLab `script:` is an independent shell.
- [ ] I know parents pass environments to children at process creation time.
- [ ] I do not expect a child to alter an already-existing parent's environment.
- [ ] I distinguish shell-local variables from exported environment variables.
- [ ] I verify whether variables are exported before spawning children.
- [ ] I know `NAME=value command` has a different scope than `export NAME=value`.
- [ ] I distinguish workflow/job/step-level `env:` from shell `export`.
- [ ] I do not treat GitHub CI contexts as synonymous with process environment variables.
- [ ] I understand GitHub expressions `${{ ... }}` differ from Bash `$VAR`.
- [ ] I use `env:` to map untrusted data into shell data instead of interpolating into source code.
- [ ] I quote shell variables when passing them as arguments and validate per context.
- [ ] I never `eval` or `Invoke-Expression` data coming from PRs/titles/branches.
- [ ] I know `GITHUB_ENV` tells the runner to set variables for **subsequent** steps.
- [ ] I do not expect `GITHUB_ENV` to modify the current shell immediately.
- [ ] I use `export` separately when the same step also needs the variable for children.
- [ ] I respect GitHub Actions' reserved variable restrictions.
- [ ] I control UTF-8 encoding when writing runner environment files.
- [ ] I prevent newline injection into file-command protocols and multiline delimiters.
- [ ] I know `GITHUB_OUTPUT` creates step outputs, not automatic shell variables.
- [ ] I use job outputs and `needs` when passing metadata across GitHub jobs.
- [ ] I use artifacts/storage when transferring file bytes across jobs.
- [ ] I never use CI cache as the sole source for a release artifact.
- [ ] I understand `GITHUB_PATH` affects later steps, not automatically the current shell's PATH.
- [ ] I verify executable paths/permissions before modifying PATH.
- [ ] I never prepend untrusted or world-writable directories to PATH.
- [ ] I know `working-directory` determines relative path resolution inside a step.
- [ ] I distinguish workspace continuity from shell memory continuity.
- [ ] I do not apply "same job, same filesystem" assumptions to every executor.
- [ ] I understand Python `subprocess.run(env=...)` can replace the entire environment.
- [ ] I know how to copy/override environment maps when spawning children.
- [ ] I avoid `shell=True` and command-string concatenation with untrusted input.
- [ ] I distinguish Node.js `process.env` from `spawn` child `env`.
- [ ] I use `$env:NAME` in PowerShell, `%NAME%` in CMD, and `$NAME` in Bash.
- [ ] I check PowerShell version before using `Start-Process -Environment`.
- [ ] I know CMD `SETLOCAL`/`ENDLOCAL` and parse-time block expansion.
- [ ] I understand Windows and Linux differ in PATH delimiters and env name casing.
- [ ] I distinguish runner host, job container, and service container environments.
- [ ] I do not assume host `export` passes variables into every container.
- [ ] I distinguish Docker build args/secrets from container runtime environment.
- [ ] I know GitLab dotenv report artifacts use their own grammar/scope.
- [ ] I distinguish Azure `task.setvariable` from current shell variables.
- [ ] I use Jenkins `environment`/`withEnv` per proper Pipeline scope.
- [ ] I do not treat CircleCI `$BASH_ENV` as portable dotenv grammar.
- [ ] I do not rely on a developer's interactive user profile for CI.
- [ ] I control runner/toolchain versions and do not rely casually on `latest`.
- [ ] I distinguish `.env` files, CI environment, step outputs, and application config objects.
- [ ] I validate env values as strings before parsing Booleans/numbers.
- [ ] I control precedence and prevent local dotenv from unexpectedly overriding CI credentials.
- [ ] I supply secrets only to the specific jobs/steps/processes that need them.
- [ ] I never print full `env`/`printenv`/`process.env`/`os.environ` into logs.
- [ ] I do not rely on secret masking as the sole security barrier.
- [ ] I distinguish fork pull requests from privileged workflows.
- [ ] I never run untrusted PR code with secrets from a privileged context.
- [ ] I verify exit statuses of each critical step, including pipeline stages.
- [ ] I use `pipefail`/`PIPESTATUS` per Bash semantics when needed.
- [ ] I capture exit codes before a debug command overwrites them.
- [ ] I document the real root cause at the exact boundary instead of tweaking permissions/PATH blindly.
- [ ] I have a dummy-key test demonstrating parent → child → next step → next job.
- [ ] I can explain where a variable originated, who received it, and when.

## 52. Key Takeaways

**Environment belongs to processes, while CI has its own orchestration layers.** The runner builds a step's environment when launching that step's process. The shell can export variables to child processes it spawns, yet **cannot update the runner backward**. Thus a variable exported in one Bash step normally does not exist in the next GitHub Actions step. Workspace files may survive; `cd`, aliases, shell-local variables, and process memory do not automatically carry over.

**Use the right channel for each boundary.** In GitHub Actions, `env:` declares scoped variables; `GITHUB_ENV` sets variables for subsequent steps in the same job; `GITHUB_PATH` updates PATH for later steps; `GITHUB_OUTPUT` creates step outputs; job outputs with `needs` pass metadata across jobs; artifacts transfer file bytes. GitLab dotenv artifacts, Azure `task.setvariable`, Jenkins `withEnv`, and CircleCI `BASH_ENV` each have distinct syntaxes and limits. **Never copy a mechanism from one CI provider to another** without reviewing its shell/executor model.

**Spawning a child process creates a new boundary.** Python `subprocess` and Node.js `spawn` can copy the environment or supply a custom map; if a replacement map drops `PATH`, the child program may fail to locate executables. PowerShell uses `$env:NAME`, CMD uses `%NAME%`, and Bash uses `$NAME`. Host runners, container builds, job containers, and service containers are also independent environments; a variable in a host shell does not automatically exist in every container process.

**Security and correctness must go together.** Secrets in CI environments can still be observed by children/third-party actions, logs, and artifacts. Never dump raw environments to debug, never embed untrusted PR data directly into shell source, and never run privileged workflows on untrusted code. For pipeline errors, inspect the status of the exact command/stage and use `pipefail` or equivalent mechanisms when appropriate. Environment strings must undergo **type/range validation** rather than assuming `"false"` evaluates to Boolean false.

A trustworthy pipeline can answer clearly: **where did the variable originate; which runner and step received it; which shell read it; which child process inherited it; was the value overridden in between; and if passed to another step/job, which contract was used?** Only when that path is explicit can automation be reproducible, easy to diagnose, and safe for data and credentials.