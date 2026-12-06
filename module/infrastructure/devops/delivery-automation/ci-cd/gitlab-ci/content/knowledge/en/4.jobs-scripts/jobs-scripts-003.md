# Environment Variables, Shell Commands, and String Quoting Rules

A job in GitLab CI/CD receives its configuration from `.gitlab-ci.yml`, has variables prepared by GitLab, and is handed to GitLab Runner for execution. Errors that appear to be shell command issues sometimes begin with YAML misparsing a string; other errors stem from overridden variables, quotes altering how the shell expands values, or syntax incompatible with the runner's shell.

In the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, learners use jobs and scripts to build, test, package, and deploy software. Understanding environment variables and string quoting rules helps jobs receive accurate configuration, pass arguments safely, preserve paths containing spaces, and report errors reliably.

## 1. Distinguishing YAML, GitLab, and the Shell

A single line in `.gitlab-ci.yml` can pass through multiple processing layers. You need to know which layer interprets quotes, colons, or variable symbols.

```mermaid
flowchart LR
  A[".gitlab-ci.yml"] --> B["YAML parser"]
  B --> C["GitLab creates job and supplies variables"]
  C --> D["GitLab Runner selects shell"]
  D --> E["Shell expands variables and runs command"]
  E --> F["Exit code and job status"]
```

**The YAML parser** reads structure, data types, strings, and block scalars. It is not a shell. For example, outer single quotes around a `script` item may simply protect the YAML string; inner double quotes inside that same item are the quotes the shell will process.

**GitLab** combines the job configuration with CI/CD variables, UI-defined variables, and predefined variables. Some keywords such as `rules:if` are evaluated by GitLab when creating the pipeline, before the runner invokes a shell.

**GitLab Runner** generates scripts according to the configured shell, such as Bash, sh, or PowerShell. Only then does the shell expand `$VARIABLE`, process quotes, invoke programs, and return exit codes.

For example, in the command:

```yaml
script:
  - 'printf "Project: %s\n" "$CI_PROJECT_PATH"'
```

YAML reads everything between the single quotes as a single string. When the job runs on Bash or sh, the shell processes `"$CI_PROJECT_PATH"` and passes the variable's value as a single argument to `printf`.

Therefore, when fixing a command, identify which step produced the error: invalid YAML, GitLab not supplying a variable, the shell misparsing syntax, or the program receiving incorrect arguments.

## 2. Declaring and Using CI/CD Variables

CI/CD variables are values injected into a job's environment to control command behavior. Variables can be used for environment names, build directories, feature flags, service addresses, and non-sensitive configuration details.

### Pipeline-Level and Job-Level Variables

Declare `variables` at the top of the file to set default values for jobs. You can redeclare a variable inside a job to override its value within that job's scope.

```yaml
variables:
  APP_ENV: "test"
  OUTPUT_DIR: "build output"
  FEATURE_FLAG: "false"

unit_test:
  stage: test
  variables:
    APP_ENV: "ci"
  script:
    - 'printf "Environment: %s\n" "$APP_ENV"'
    - 'printf "Output directory: %s\n" "$OUTPUT_DIR"'
```

In this example, `APP_ENV` defaults to `test`, while the `unit_test` job uses `ci`. `OUTPUT_DIR` and `FEATURE_FLAG` retain their default values.

Always enclose variable values in YAML single or double quotes to ensure they are read as strings. GitLab uses the Psych YAML parser; unquoted values may be interpreted as numbers or other data types. For instance, `012345` can be parsed as an octal number and become `5349`. Writing `"012345"` preserves the string `012345`. Values like `"false"`, `"0"`, versions, postal codes, and strings with special characters should also be quoted.

### Variable Sources and Precedence

Variables can come from multiple sources:

| Source | Scope of Use |
| --- | --- |
| Predefined variables | Automatically provided by GitLab, such as `CI_PROJECT_PATH`, `CI_COMMIT_REF_SLUG`, `CI_JOB_ID`. |
| Top-level `variables` in YAML | Default values used for jobs in the pipeline. |
| Job-level `variables` in YAML | Overrides a default value of the same name at the file level within that job. |
| Project, group, or instance variables | Configured in Settings > CI/CD; scope depends on where declared and environment scope. |
| Pipeline variables | Passed when triggering a pipeline manually, via schedules, or via API; typically have high precedence. |
| Dotenv report | Passes certain values generated in an earlier job to a later job when appropriate dependencies are configured. |

If the same variable name appears in multiple sources, GitLab applies CI/CD variable precedence. Variables passed to the pipeline and variables configured at the project/group level can override values in YAML. Among variables declared in YAML, job-level variables take precedence over top-level defaults. Thus, when the runtime value differs from what is in the repository, check Settings > CI/CD > Variables, variables passed at pipeline launch, and declarations in `rules:variables`, `workflow:rules:variables`, or job-level variables.

Do not override predefined variables such as `CI_PROJECT_PATH` or `CI_COMMIT_SHA`. Variable names should be clear, free of spaces, and typically use uppercase letters, digits, and underscores; avoid names colliding with predefined variables or shell-reserved names.

### Environment Variables in Shell Commands

In Bash and sh, read variables using the `$` symbol:

```sh
printf 'Project: %s\n' "$CI_PROJECT_PATH"
printf 'Branch: %s\n' "$CI_COMMIT_REF_NAME"
```

You can create shell variables inside a script:

```sh
BUILD_LABEL="build-$CI_PIPELINE_IID"
export BUILD_LABEL
./scripts/package.sh --label "$BUILD_LABEL"
```

The `export` command places the shell variable into the environment of child processes launched from the current shell. Variables created inside one job do not automatically become variables in another job, because each job has its own execution environment. To pass generated values between jobs, use an appropriate artifact—such as `artifacts:reports:dotenv` for non-sensitive values—and configure `needs` or `dependencies` according to the pipeline flow.

Do not use environment variables to pass secrets via dotenv files or standard artifacts. Secrets should be managed using protected CI/CD variables or a dedicated secrets management system.

### File-Type Variables

Project, group, and instance variables can be declared with the `File` type. With this type, GitLab writes the variable's contents to a temporary file and sets the environment variable's value to **the path to that file**. The program must read the file contents via that path.

For example, if `KUBECONFIG_FILE` is a File-type CI/CD variable, a command can use:

```sh
kubectl --kubeconfig "$KUBECONFIG_FILE" get namespaces
```

Do not pass a File-type variable as if it were the raw kubeconfig content. Check the tool's input requirements to see whether it expects a file path or direct content.

## 3. Shell Quoting Rules

Quotes in the shell determine whether variables are expanded, whether spaces split arguments, and whether wildcards are interpreted.

| Syntax in Bash/sh | Meaning |
| --- | --- |
| `'$APP_ENV'` | Literal string; the shell does not expand variables inside single quotes. |
| `"$APP_ENV"` | Expands the variable while keeping the entire value as a single argument, even if it contains spaces. |
| `$APP_ENV` | Unquoted expansion; the shell may perform word splitting on whitespace and expand glob characters like `*`. |
| `\$` | Escapes `$` so it is protected from expansion in the corresponding shell context. |

Suppose `OUTPUT_DIR` has the value `build output`:

```sh
mkdir -p $OUTPUT_DIR
```

The shell can interpret this as two arguments, `build` and `output`, unintentionally creating two directories. The correct way is:

```sh
mkdir -p "$OUTPUT_DIR"
```

The variable's value is preserved as a single argument. This rule also applies to paths, filenames, branch names, and parameters passed to scripts.

**Single quotes** preserve their contents literally. In Bash/sh, `'$APP_ENV'` prints the literal text `$APP_ENV`, not the variable's value. Use single quotes for fixed strings, such as the format string in `printf`:

```sh
printf 'Deploying to %s\n' "$APP_ENV"
```

**Double quotes** allow the shell to expand variables and certain expressions such as command substitution while preserving spaces within a single argument:

```sh
MESSAGE="Deploying to $APP_ENV"
printf '%s\n' "$MESSAGE"
```

Double quotes do not make every character literal: `$`, backticks in Bash, and certain uses of backslashes still carry special meaning. If you need to pass a fixed string containing special characters, choose appropriate quoting and test with the runner's actual shell.

When forwarding a list of arguments to a Bash or POSIX shell script, use `"$@"` to keep each original parameter as a separate argument:

```sh
#!/bin/sh
./tool "$@"
```

Avoid `eval` or concatenating a command into a string and re-executing it. When variable data contains special characters, `eval` can cause data to be interpreted as shell syntax. Pass values through quoted arguments or environment variables instead.

Use `printf` to print cleanly formatted data. Option and escape-sequence handling in `echo` can vary across shells; `printf '%s\n' "$VALUE"` produces more consistent behavior.

## 4. YAML Quoting Rules in the `script` Field

An element under `script` is a YAML string before it becomes a shell command. Therefore, quotes protecting the YAML string and quotes processed by the shell are two separate layers.

### Quoting the Entire Command When Special Characters Appear

An unquoted YAML string can be misparsed if it contains a colon followed by a space, `#` preceded by a space, or other characters with special meaning. GitLab recommends quoting the entire command when needed, especially with `:`, `#`, `{`, `}`, `[`, `]`, `&`, `*`, `?`, `|`, `-`, `<`, `>`, `=`, `!`, and `%`.

For example, write a command containing a colon in its format string as follows:

```yaml
show_status:
  script:
    - 'printf "Status: %s\n" "$CI_JOB_STATUS"'
```

The outer single quotes belong to YAML syntax. The double quotes around the format string and around the variable belong to shell syntax. If the command needs single quotes inside a YAML string wrapped in single quotes, you can switch the shell quotes to double quotes or use a block scalar to avoid multi-layer quote nesting.

In YAML, if a YAML string enclosed in single quotes needs to contain a single quote, write it as two consecutive single quotes. For a YAML string enclosed in double quotes, inner double quotes must be escaped according to YAML syntax. When commands get complex, block scalars are usually easier to read and less error-prone.

### Using Block Scalars for Multi-Line Commands

YAML supports two common forms of block scalars:

- `|` is a literal block scalar: preserves newline characters in the content.
- `>` is a folded block scalar: folds regular lines into spaces, useful for wrapping a long command across multiple lines for readability.

Example using `|` for a shell control structure:

```yaml
check_release:
  script:
    - |
      if [ -n "$CI_COMMIT_TAG" ]; then
        printf 'Release tag: %s\n' "$CI_COMMIT_TAG"
      else
        printf 'This pipeline is not a tag release.\n'
      fi
```

Example using `>` to format a long tool invocation across multiple lines:

```yaml
package:
  script:
    - >
      ./scripts/package.sh
      --environment "$APP_ENV"
      --output "$OUTPUT_DIR"
```

With folded scalars, lines are joined into one command; ensure the command remains valid once lines are joined. Blank lines can start a new command section. You can add a `-` chomping indicator such as `|-` or `>-` to strip trailing newlines from the scalar when exact content control is needed.

For independent operations, write each command as a separate `script` item. GitLab documentation notes that when multiple commands are combined into a single script string, the reported success/failure status may reflect only the final command due to a known issue. For multi-line blocks, explicitly check exit codes and use `exit 1` when a mandatory step fails.

## 5. Choosing the Right GitLab Runner Shell

GitLab Runner supports Bash, sh, PowerShell, and PowerShell Core (pwsh). The actual shell depends on the operating system, executor, and `config.toml` configuration. On Unix systems, Bash or sh is commonly used; on Windows, PowerShell or pwsh may be the default depending on the executor and runner configuration.

| Shell | How to Reference Environment Variables | Print Variable Example |
| --- | --- | --- |
| Bash / sh | `$APP_ENV` or `${APP_ENV}` | `printf '%s\n' "$APP_ENV"` |
| PowerShell / pwsh | `$env:APP_ENV` | `Write-Output $env:APP_ENV` |

Example PowerShell commands in YAML:

```yaml
windows_test:
  script:
    - '$env:APP_ENV = "test"'
    - 'Write-Output "Environment: $env:APP_ENV"'
    - '& .\scripts\test.ps1 -OutputDir "$env:OUTPUT_DIR"'
```

Do not mix Bash syntax with PowerShell syntax. For instance, `export APP_ENV=test` is not valid PowerShell syntax; conversely, `$env:APP_ENV` is not Bash environment variable syntax. Before writing scripts, check which shell is selected in the runner and how the executor launches it. If specific shell syntax is needed, specify the appropriate shell in the runner configuration according to GitLab's guidelines.

## 6. Error Handling and Keeping Script Behavior Predictable

A job typically fails when a command returns a non-zero exit code. When writing scripts, avoid masking errors or letting the final command succeed even though an important earlier step failed.

**Prefer one command per script item** when operations are independent:

```yaml
verify:
  script:
    - 'test -n "$APP_ENV"'
    - 'mkdir -p "$OUTPUT_DIR"'
    - './scripts/lint.sh'
    - './scripts/test.sh'
```

Each command is displayed separately, making logs and failure statuses easier to read. If a multi-line control structure is needed, use a block scalar and handle errors explicitly:

```yaml
build:
  script:
    - |
      if ! ./scripts/build.sh; then
        printf 'Build failed.\n' >&2
        exit 1
      fi
      ./scripts/package.sh
```

`exit 1` fails the job if the build does not succeed. Do not append `|| true` to a critical command merely to turn the pipeline green; doing so can hide real failures. Only ignore an error when it is an intentional, well-defined case with explicit handling.

If using `&&` to chain multiple commands on one line, verify how the chained commands return exit codes and consult GitLab's script troubleshooting guide. GitLab documents cases where chained commands can report inaccurate statuses; documented workarounds include grouping chains in parentheses or splitting them into separate script items.

In Bash/sh, `set -e` is commonly used to exit the script when a command fails, though it has contextual exceptions such as `if` conditions, `while` conditions, `&&`/`||` lists, and pipelines. If using `set -o pipefail`, confirm that the shell is Bash or a shell supporting that option; do not assume every `sh` environment supports `pipefail`.

## 7. Protecting Secrets When Using Variables

Variables such as tokens, passwords, private keys, and registry credentials should be managed in Settings > CI/CD > Variables or an integrated secrets system. Do not write secrets into `.gitlab-ci.yml`, source code, artifacts, error messages, or commands printed to logs.

When configuring sensitive variables, consider these attributes:

- **Masked:** GitLab masks the value when it appears verbatim in job logs. Masking imposes format constraints on the value.
- **Hidden:** in addition to masking, the value is not displayed again in the UI after creation where the feature and version support it.
- **Protected:** exposes the variable only to pipelines running on protected branches or protected tags, per GitLab's rules.
- **Environment scope:** restricts the variable to specific environments where supported by scope and plan.
- **File type:** stores the content in a temporary file and provides the file path to the job.

Masking reduces the risk of accidentally printing secrets, but it does not stop a malicious script from reading and exfiltrating a secret. Reviewers must inspect all changes to `.gitlab-ci.yml`, especially when running pipelines for merge requests from forks or untrusted code.

Do not use `echo "$TOKEN"`, `env`, `printenv`, or `set -x` to inspect secrets. Debug tracing can expose values in logs. Instead, check whether a variable is set without printing its contents:

```sh
if [ -n "$DEPLOY_TOKEN" ]; then
  printf 'Deploy token is configured.\n'
else
  printf 'Deploy token is missing.\n' >&2
  exit 1
fi
```

If a tool requires a secret as a file, prefer a File-type CI/CD variable or a secrets manager rather than manually writing the secret to a file in the script.

## 8. Integrated Example: Testing with Configuration Variables and Paths Containing Spaces

Suppose a team wants to reuse the same test job across multiple environments. The output directory contains spaces; the job needs file-level defaults and a job-level variable override.

```yaml
stages:
  - test

variables:
  APP_ENV: "test"
  OUTPUT_DIR: "build output"

verify_application:
  stage: test
  variables:
    APP_ENV: "ci"
  script:
    - 'test -n "$APP_ENV"'
    - 'mkdir -p "$OUTPUT_DIR"'
    - 'printf "Project: %s\n" "$CI_PROJECT_PATH"'
    - 'printf "Environment: %s\n" "$APP_ENV"'
    - './scripts/test.sh --output "$OUTPUT_DIR"'
```

When the job runs on Bash or sh, it uses `APP_ENV=ci` due to the job-level declaration. The value `OUTPUT_DIR=build output` is still used; double quotes ensure the path is passed as a single argument. `CI_PROJECT_PATH` is a predefined variable supplied by GitLab.

A deployment job can use a token configured in the UI:

```yaml
deploy_staging:
  stage: deploy
  environment:
    name: staging
  script:
    - 'test -n "$DEPLOY_TOKEN"'
    - './scripts/deploy.sh --environment "staging"'
```

In this example, `DEPLOY_TOKEN` must be configured in Settings > CI/CD > Variables with the proper permissions and scope. The deployment script reads the token from the process environment; YAML contains no secret value and the log does not print the token.

If `DEPLOY_TOKEN` is configured as File type, the environment variable holds a file path. In that case, the deployment script must read the file from the supplied path or accept the path via an argument, depending on the deployment tool's interface.

## 9. Troubleshooting Common Errors

| Symptom | Possible Cause | How to Check and Fix |
| --- | --- | --- |
| Pipeline reports invalid YAML | Script string contains `:`, `#`, or special characters that confuse the YAML parser | Quote the entire script item or switch to a block scalar; run CI Lint. |
| Variable prints empty or differs from YAML value | A variable with the same name is defined at the project, group, pipeline, or another job level | Check precedence, scope, and variable declarations in job/workflow/rules. Do not print secret values while debugging. |
| Command receives two arguments instead of one | Variable contains spaces and was expanded unquoted | Use `"$VARIABLE"` in Bash/sh or the appropriate quoting syntax for the active shell. |
| Script works on Linux but fails on Windows | Command uses Bash syntax while the runner uses PowerShell, or vice versa | Check the shell in the runner configuration and rewrite the script for that shell. |
| Job passes even though a step in a block failed | Multiple commands were combined into one string and only the last command's status was reported | Split independent commands into separate script items; in control blocks, check exit codes and call `exit 1` when a required step fails. |
| Secret variable does not appear in job | Protected variable on an unprotected ref, mismatched environment scope, or unauthorized pipeline source | Check protected branches/tags, environment scope, pipeline source, and access permissions. |
| Script fails when handling paths with special characters | String is not properly quoted at either the YAML or shell layer | Inspect each quoting layer; use quoted variables and `printf` to diagnose non-sensitive values. |

Use CI Lint or Pipeline Editor to validate YAML structure before running. When investigating shell errors, verify whether the runner uses Bash, sh, or PowerShell; test with non-sensitive values containing spaces or special characters to uncover quoting bugs. Do not enable debug tracing or dump the entire environment when a job has access to secrets.

## 10. Checklist Before Finalizing a Job Script

- [ ] Values in `variables` are quoted so YAML preserves string types.
- [ ] Variable names do not collide with predefined variables or shell-reserved names.
- [ ] Sources and precedence are verified if the same variable name appears in multiple places.
- [ ] Variables are referenced using syntax appropriate for Bash/sh or PowerShell.
- [ ] Any variable that might contain spaces or special characters is properly quoted when passed to commands.
- [ ] Commands with special YAML characters are quoted as a whole or placed inside a block scalar.
- [ ] Independent commands are split into separate script items; multi-line blocks handle errors explicitly.
- [ ] Secrets are stored in CI/CD variables or a secrets manager, never appearing in YAML or logs.
- [ ] The runner's shell and executor have been verified before using shell-specific syntax.
- [ ] CI Lint has been run and the pipeline tested on a safe branch before production release use.

## 11. References

- [CI/CD variables](https://docs.gitlab.com/ci/variables/) — variable declarations, predefined variables, scopes, precedence, File-type variables, and security.
- [Scripts and job logs](https://docs.gitlab.com/ci/yaml/script/) — special characters, quoting, block scalars, multi-line commands, and exit code handling.
- [CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — keyword syntax in `.gitlab-ci.yml`.
- [Types of shells supported by GitLab Runner](https://docs.gitlab.com/runner/shells/) — Bash, sh, PowerShell, and PowerShell Core.
- [Troubleshooting scripts and job logs](https://docs.gitlab.com/ci/yaml/script_troubleshooting/) — issues with combining commands, folded scalars, and job status.
