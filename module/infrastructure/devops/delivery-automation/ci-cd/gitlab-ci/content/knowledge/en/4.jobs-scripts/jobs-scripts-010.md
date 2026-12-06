# Differences Between Linux Shells, PowerShell, and Available Tools

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. A GitLab CI job executes commands in `before_script` and `script` through a shell provided by the runner. Consequently, the same command may succeed on a Linux runner yet fail on a Windows runner, or vice versa. Outcomes also depend on which tools are installed on the runner host or inside the container image.

This lesson helps learners choose the right shell, write scripts compatible with the execution environment, and verify required tools before running a pipeline. After this lesson, learners will be able to:

- Distinguish Bash/POSIX shells from PowerShell and identify which shell is running a job.
- Explain the roles of the operating system, executor, runner shell, and container image.
- Write basic commands to read environment variables, inspect files, verify tools, and handle exit codes.
- Recognize differences in syntax, quoting, paths, pipelines, and error handling.
- Use `command -v`, `Get-Command`, and version commands to verify available tools.
- Organize separate jobs for Linux and Windows when a project requires cross-platform builds or testing.

## 1. Which Shell Executes Commands in a Job?

GitLab reads `.gitlab-ci.yml` to determine the jobs and commands to run. GitLab Runner picks up a job, prepares the environment, and executes commands using the shell configured for the runner. The shell is the command interpreter and dictates script syntax.

Common environments include:

| Environment | Common Shell | Characteristics |
| --- | --- | --- |
| Linux runner | Bash or POSIX `sh` | Uses Unix syntax, environment variables like `$NAME`, and tools such as `grep`, `sed`, `awk`, `find`. |
| Windows runner | PowerShell (`pwsh` or `powershell`) | Uses cmdlets, variables like `$name`, environment variables like `$env:NAME`, and paths often using `\`. |
| Windows Command Prompt | `cmd.exe` | Uses batch syntax such as `%NAME%`, `if`, `for`, and commands like `dir`, `copy`. |

PowerShell can also run on Linux and macOS. Conversely, Windows can have Git Bash or other Unix shells installed. Therefore, operating system name and shell name are related but not synonymous. A Linux runner can use `pwsh` if PowerShell is installed and configured; a Windows runner can use PowerShell or `cmd.exe` depending on configuration.

In GitLab Runner, the shell is typically selected in the runner configuration, such as `bash`, `sh`, `pwsh`, or `powershell`. `.gitlab-ci.yml` does not have a general `shell` key to switch shells arbitrarily per command. If a different shell is required, the runner must support and be configured for it, and the job must be routed to that runner.

## 2. Executors, Images, and Installed Tools

The executor determines how the runner prepares the job execution environment. Two common cases:

- **Shell executor:** commands run directly on the machine hosting GitLab Runner. The job uses that machine's tools, environment variables, permissions, and configuration. The `image` keyword in a job does not create a container for the Shell executor.
- **Docker executor:** the runner creates a container from the image specified in `.gitlab-ci.yml` or runner configuration. Available tools depend on the image contents. A lightweight Linux image may contain only BusyBox `sh`; you cannot assume Bash, `curl`, `git`, `python`, or `jq` are preinstalled.

Example:

```yaml
linux_check:
  stage: test
  image: node:22-bookworm-slim
  script:
    - bash --version
    - node --version
    - npm --version
```

This job requires a runner with an executor supporting images, and an image containing those programs. If you switch the image to Alpine, the default shell is usually BusyBox `sh`; to use Bash-specific syntax, pick an image with Bash or install Bash before invoking it.

A Windows job can use the Windows Shell executor with PowerShell installed on the runner host:

```yaml
windows_check:
  stage: test
  tags:
    - windows
    - pwsh
  script:
    - $PSVersionTable.PSVersion
    - Get-Command git, node, npm
```

The two tags in the example are labels assigned to the runner by an administrator. A runner must possess all tags requested by the job to pick up the job. Tags only select a matching runner; tags do not install PowerShell, Node.js, or any other tool.

If using the Docker executor on Windows, the runner must be configured to run Windows containers and the image must match the host. You cannot take a Linux image and expect the job to execute as Windows simply by adding a `windows` tag.

## 3. Comparing Syntax and Workflows

Commands with the same purpose can differ in name and argument passing between Bash and PowerShell:

| Purpose | Bash / POSIX Shell | PowerShell |
| --- | --- | --- |
| Read environment variable | `echo "$CI_PROJECT_DIR"` | `Write-Output $env:CI_PROJECT_DIR` |
| Set variable for child processes | `export APP_ENV=test` | `$env:APP_ENV = 'test'` |
| List files | `ls -la` | `Get-ChildItem -Force` |
| Search string in file | `grep -n 'ERROR' app.log` | `Select-String -Path app.log -Pattern 'ERROR'` |
| Create directory | `mkdir -p dist` | `New-Item -ItemType Directory -Force -Path dist` |
| Copy file | `cp source.txt dist/` | `Copy-Item source.txt dist/` |
| Delete directory | `rm -rf dist` | `Remove-Item dist -Recurse -Force` |
| Locate program | `command -v git` | `Get-Command git` |
| Print current directory | `pwd` | `Get-Location` |

In PowerShell, familiar commands such as `ls`, `cp`, and `rm` may exist as aliases, but they map to PowerShell cmdlets and do not necessarily accept all flags of the identically named Unix commands. For example, `rm -rf` is Unix syntax; in PowerShell, use `Remove-Item -Recurse -Force`.

Paths should be constructed from variables provided by GitLab rather than hardcoded to a specific host path. `CI_PROJECT_DIR` holds the repository's working directory path on the runner:

```bash
# Bash
project_dir="$CI_PROJECT_DIR"
output_dir="$project_dir/dist"
mkdir -p "$output_dir"
```

```powershell
# PowerShell
$projectDir = $env:CI_PROJECT_DIR
$outputDir = Join-Path $projectDir 'dist'
New-Item -ItemType Directory -Force -Path $outputDir | Out-Null
```

In `.gitlab-ci.yml`, artifact paths should generally be declared relative to the project directory and use consistent names across operating systems, such as `dist/`. When a script needs an absolute path, use `CI_PROJECT_DIR`, `Join-Path`, or the shell's equivalent mechanism.

## 4. Variables, Quoting, and Data Passed Across the Pipeline

In Bash, `$NAME` expands to the variable's value. Single quotes keep contents literal; double quotes allow variable expansion and command substitution:

```bash
APP_ENV='test'
echo '$APP_ENV'   # Prints literal $APP_ENV
echo "$APP_ENV"  # Prints test
```

PowerShell also uses single quotes for literal strings and double quotes for variable expansion:

```powershell
$appEnv = 'test'
Write-Output '$appEnv'   # Prints literal $appEnv
Write-Output "$appEnv"  # Prints test
```

Even though both use `$`, environment variables are accessed differently:

```bash
export APP_ENV='test'
echo "$APP_ENV"
```

```powershell
$env:APP_ENV = 'test'
Write-Output $env:APP_ENV
```

Do not write `export APP_ENV=test` in PowerShell or `$env:APP_ENV = 'test'` in Bash. Distinguish shell variables from environment variables: only variables exported in Bash or assigned via `$env:` in PowerShell are normally passed down to child processes.

YAML also has its own quoting rules. Use the literal block scalar `|` when writing multiple lines of commands, especially for multi-statement PowerShell scripts:

```yaml
windows_check:
  tags:
    - windows
    - pwsh
  script:
    - |
      $ErrorActionPreference = 'Stop'
      Write-Output "Project: $env:CI_PROJECT_PATH"
      Get-ChildItem -Force
```

YAML only stores the script text; the shell configured on the runner parses the statements inside. YAML quotes do not automatically turn Bash into PowerShell or vice versa.

## 5. Exit Codes and Error Detection

GitLab Runner relies on execution results to determine whether a job succeeds or fails. An exit code of `0` typically indicates success; a non-zero code indicates an error per program convention.

In Bash, `$?` is the exit code of the most recent command. You can use `set -euo pipefail` to instruct the script to halt when a simple command fails, an unset variable is referenced, or a pipeline component fails:

```bash
set -euo pipefail
npm ci
npm test
```

`set -e` has contextual exceptions such as `if` conditions, `&&`/`||` branches, and certain pipeline constructs. For critical steps, inspect exit codes explicitly and do not assume every failure automatically halts the shell.

In PowerShell, `$?` is a Boolean value indicating whether the previous statement succeeded or failed. `$LASTEXITCODE` stores the exit code of the most recent native program, such as `git`, `node`, or `npm`. Therefore, when calling external programs, check `$LASTEXITCODE`:

```powershell
$ErrorActionPreference = 'Stop'

npm ci
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

npm test
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
```

`$ErrorActionPreference = 'Stop'` helps turn many cmdlet errors into terminating errors, but it should not replace checking exit codes of native programs. Native command error-handling behavior also differs across PowerShell versions; checking `$LASTEXITCODE` makes the pipeline's intent explicit.

Another major difference is that Bash pipelines pass text streams between processes, whereas PowerShell pipelines pass .NET objects. For example, `grep` filters text lines; `Where-Object` filters objects by properties. When porting a command from one shell to another, translate how data is represented, not just command names.

## 6. Available Tools and Checking Before Use

Not every runner or image has the same toolset. A job can fail before running its main logic because `git`, `bash`, `curl`, `jq`, Node.js, Java, Python, PowerShell, or a package manager is missing.

On Linux, use `command -v` to check for programs:

```bash
for tool in bash git curl jq node npm; do
  if command -v "$tool" >/dev/null 2>&1; then
    printf '%s: %s\n' "$tool" "$(command -v "$tool")"
  else
    printf 'Missing tool: %s\n' "$tool" >&2
    exit 1
  fi
done

git --version
node --version
npm --version
```

On PowerShell, use `Get-Command` to check for programs and their resolved paths:

```powershell
$requiredTools = @('git', 'node', 'npm')
$missingTools = @()

foreach ($tool in $requiredTools) {
    $command = Get-Command $tool -ErrorAction SilentlyContinue
    if ($null -eq $command) {
        $missingTools += $tool
    } else {
        Write-Output "$tool : $($command.Source)"
    }
}

if ($missingTools.Count -gt 0) {
    throw "Missing tool: $($missingTools -join ', ')"
}

git --version
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
node --version
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
npm --version
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
```

Other useful diagnostic commands:

| Question | Linux | PowerShell |
| --- | --- | --- |
| Which OS is running? | `uname -a` or `cat /etc/os-release` | `Get-CimInstance Win32_OperatingSystem` on Windows; `$PSVersionTable` for PowerShell version. |
| Which shells are available? | `command -v bash; command -v sh` | `Get-Command pwsh, powershell -ErrorAction SilentlyContinue` |
| What is the project directory? | `printf '%s\n' "$CI_PROJECT_DIR"` | `Write-Output $env:CI_PROJECT_DIR` |
| What is in PATH? | `printf '%s\n' "$PATH"` | `$env:PATH -split ';'` on Windows. |
| Git version? | `git --version` | `git --version` then check `$LASTEXITCODE`. |

`command -v` and `Get-Command` only show that a program can be found in the current environment; they do not prove the program works properly or matches the version required by the project. Also run `--version` and test actual capabilities if the job depends on a specific version.

## 7. Choosing Images and Standardizing Tools

When using the Docker executor, pick an image that already includes the right runtime and tools for the job. For example:

- Node.js image for jobs installing packages, testing, or building frontends.
- .NET SDK image for jobs building .NET applications.
- Java JDK image for jobs compiling Java applications.
- Official PowerShell image when a job requires `pwsh` in a supported container environment.
- Internal image preinstalled with security, packaging, or deployment tools used by the team.

On Debian/Ubuntu, tools are typically installed via `apt-get`; on Alpine, use `apk`. Never put `apt-get install` in an Alpine image or `apk add` in a Debian image. Installing tools in every job increases run times, creates network dependencies, and requires appropriate permissions. For frequently executed pipelines, teams should build shared CI images, pin tags or digests, and update them on a controlled schedule.

With the Shell executor, tools are managed on the runner machine. Administrators must ensure stable versions, proper PATH, appropriate permissions, and avoid letting jobs from different projects share an overly privileged account. Never assume a tool available on a developer's workstation is also present on the runner.

Runner tags should describe required capabilities, such as `linux`, `docker`, `windows`, `pwsh`, `gpu`, or `deploy-staging`. Use tags to select runners, while images or runner host configurations determine the actual tools. When a job specifies multiple tags, the runner must match all of them.

## 8. Example Pipeline Checking on Both Linux and Windows

Suppose a Node.js project must run tests on both Linux and Windows. Use separate jobs so each platform executes commands matching its runner shell:

```yaml
stages:
  - verify

linux_test:
  stage: verify
  image: node:22-bookworm-slim
  script:
    - bash -euo pipefail -c 'command -v git; git --version; node --version; npm --version; npm ci; npm test'

windows_test:
  stage: verify
  tags:
    - windows
    - pwsh
  script:
    - |
      $ErrorActionPreference = 'Stop'
      $required = @('git', 'node', 'npm')
      foreach ($tool in $required) {
          if ($null -eq (Get-Command $tool -ErrorAction SilentlyContinue)) {
              throw "Missing required tool: $tool"
          }
      }

      git --version
      if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
      node --version
      if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
      npm --version
      if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
      npm ci
      if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
      npm test
      if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
```

In this example:

- `linux_test` uses a Debian-based Node.js Docker image and invokes Bash explicitly. `-euo pipefail` ensures checks and tests report errors clearly.
- `windows_test` is routed to a runner possessing both `windows` and `pwsh` tags. The runner must be configured to use PowerShell and have Git, Node.js, and npm installed.
- Both jobs verify the presence and versions of tools before installing packages and running tests.
- If a native command in PowerShell returns a non-zero exit code, the script exits with that code so GitLab marks the job failed.

The tag names in the example are team conventions, not default tags created automatically by GitLab. If the Windows runner uses Windows PowerShell 5.1, check whether syntax and modules are compatible; prefer PowerShell 7 (`pwsh`) when the project needs a consistent PowerShell version across operating systems.

In real projects, long command blocks can be moved into `scripts/ci-linux.sh` and `scripts/ci-windows.ps1`, then invoked from the respective jobs. This allows scripts to be tested locally and reviewed independently. If the project uses npm scripts, prefer cross-platform tools or Node.js scripts rather than relying on `sed`, `grep`, `rm`, or shell-specific syntax.

## 9. Common Errors When Porting Jobs Across Shells

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| `bash: command not found` | Image or runner host lacks Bash; Alpine images typically only include BusyBox `sh`. | Pick an image with Bash, install Bash, or write POSIX `sh`-compatible scripts. |
| `export is not recognized` | Bash command ran in PowerShell or `cmd.exe`. | Use `$env:NAME = 'value'` in PowerShell or `%NAME%` in batch. |
| `rm` rejects `-rf` | PowerShell resolves `rm` to the `Remove-Item` alias. | Use `Remove-Item -Recurse -Force`. |
| Job passes despite native command error | PowerShell script does not check `$LASTEXITCODE`. | Check the exit code after each critical native command and `exit` with the error code. |
| Job cannot find file | Hardcoded OS-specific path or wrong working directory. | Use `CI_PROJECT_DIR`, `Join-Path`, and appropriate relative paths. |
| Job stays in `pending` state | No runner matches all requested tags or the runner is offline. | Check tags, executor, status, and runner access permissions. |
| Command exists locally but not in CI | Tool is not installed in the image or on the runner host. | Check with `command -v`/`Get-Command`, pin images, and standardize the toolchain. |
| Script behaves differently between Bash and PowerShell | Differences in quoting, variables, pipelines, globbing, and exit codes. | Write dedicated scripts per shell or move logic to cross-platform tools. |

When investigating, inspect the log from the start of the job to determine the image, runner, shell, and first failing command. Re-running the exact command inside the same image or runner environment reproduces issues much more reliably than testing on a developer machine with a different OS.

## 10. Principles for Writing Reliable Scripts Across Runners

- Choose shells and executors intentionally; specify required runner tags per platform.
- Do not assume `image` automatically selects a shell or installs all tools.
- Use `CI_PROJECT_DIR` and relative paths to avoid depending on host-specific directories.
- Check tools with `command -v` or `Get-Command`, then verify versions.
- Apply the appropriate exit code rules: `$?` in Bash is numeric; in PowerShell use `$LASTEXITCODE` for native programs.
- Keep Linux and Windows scripts separate when syntax or tools differ; use cross-platform scripts when doing so reduces duplication.
- Prefer standardized CI images, pin versions, and avoid reinstalling heavy tools in every job.
- Never print tokens, passwords, or sensitive data to logs during diagnostics.
- Test scripts inside the exact image and shell the runner will use before relying on CI results.

By understanding the actual shell, executor, and toolset, developers can explain why a command works on a personal machine yet fails in GitLab CI. Selecting the right runner, standardizing images, and verifying tools helps build, test, and deployment jobs run consistently across both Linux and Windows.
