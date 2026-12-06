# Preventing Command Injection via Variables, Branch Names, and External Inputs

GitLab CI/CD pipelines execute commands on Runners. Many values used by jobs come from external sources: branch or tag names, variables entered by whoever starts a pipeline, parameters from triggers/APIs/schedules, merge request metadata, and files produced by other jobs. If those values are concatenated directly into a command string and passed through a shell, data that should remain inert can be interpreted as command syntax.

**Command injection** occurs when untrusted data alters the commands a program or shell executes. In a pipeline, consequences can include reading secret variables, tampering with artifacts, accessing Runner credentials, exfiltrating data, or altering deployment environments.

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. This lesson focuses on safely handling CI/CD variables, branch/ref names, and external inputs so data cannot be turned into executable commands.

## 1. What Is Command Injection in a Pipeline?

Suppose a job needs to run a deployment tool with the current branch:

~~~yaml
deploy_preview:
  script:
    - deploy-tool --ref "$CI_COMMIT_REF_NAME"
~~~

In this case, the variable is inside double quotes and passed by the shell as a single argument. The variable's value is not re-parsed into semicolons, pipes, or command substitution merely because it contains those characters.

Risk arises when a script actively turns data into command code, such as using `eval`, `sh -c`, `bash -c`, or building a string and executing it:

~~~yaml
deploy_preview:
  script:
    - eval "deploy-tool --ref $CI_COMMIT_REF_NAME"
~~~

If the branch name contains a command separator, `eval` parses the string after variable substitution. Git forbids certain characters in ref names, yet semicolons can still appear in branch names. For example:

~~~text
feature/demo;id
~~~

can cause `eval` to parse the command into two commands: the deploy command and `id`. Branch data has now become shell syntax.

Not every special character in a variable value automatically causes command injection. The shell parses command syntax before expanding variables; a semicolon inside a double-quoted variable expansion does not spontaneously become a command separator. Danger spikes when scripts use `eval`, subshells, omit quotes, or place data where the shell parses it as code.

## 2. Three Parsing Layers to Distinguish

A single line in `.gitlab-ci.yml` can pass through multiple processing layers:

1. **YAML parser:** reads file structure and determines the values of `script`, `variables`, `rules`, and other keywords.
2. **GitLab Runner and shell:** the Runner prepares the script; a shell such as Bash or PowerShell expands variables, processes quotes, and executes commands.
3. **Target program:** the tool receives arguments and interprets them under its own syntax, such as options, paths, expressions, or queries.

A value may be safe at one layer yet cause errors or risks at another. For example, valid YAML does not prove a shell command is safe; proper shell quoting does not prevent a target program from interpreting an argument as a dangerous option.

| Layer | Risk example | Control |
| --- | --- | --- |
| YAML | Characters `:`, `#`, `&`, `*` cause the parser to misread commands | Quote commands according to YAML syntax |
| Shell | `eval "$VALUE"`, `bash -c "$VALUE"`, unquoted expansion | Pass data via quoted arguments; avoid dynamic shells |
| Target program | Value starting with `-` interpreted as an option or unexpected path | Validate with allowlists and use `--` if supported by the tool |
| Execution privilege | Untrusted job has overly broad Runner/secret access | Segregate Runners, protected refs, least privilege |

Do not confuse YAML quotes with shell quotes. YAML quotes only control how the parser reads the file; quotes inside the script affect how the shell handles arguments at runtime.

## 3. Identifying Untrusted Data Sources

Treat the following values as untrusted inputs until validated for their intended use:

| Source | Examples | Risk |
| --- | --- | --- |
| Branch or tag | `CI_COMMIT_REF_NAME`, `CI_COMMIT_TAG` | Special characters, paths, options, or non-standard ref names |
| Merge request | Title, source branch, description, author name | External contributors may create or edit content |
| Pipeline variables | Values entered via UI, API, or triggers | No default type validation; can be overridden |
| Pipeline inputs | `spec:inputs` | Can be injected into configuration if used in the wrong place |
| Schedule variables | Parameters configured by schedule maintainers | Can change outside source code review |
| Trigger/API payloads | Variables passed by external systems | May originate from other systems or users |
| Artifacts/dotenv | Values written by an earlier job | Artifact-producing jobs may process untrusted data |
| Externally downloaded files | Filenames, URLs, manifest contents | May contain malicious paths, options, or input syntax |

Even variables prefixed with `CI_` should not be trusted solely based on their names. GitLab warns that pipeline variables can override predefined variables in certain configurations. Control who can pass pipeline variables and avoid relying on overridable values to make production access decisions.

## 4. Branch and Ref Names Are Not Shell-Safe Strings

Git restricts some characters in ref names, but those restrictions are designed for Git's internal structure, not for protecting shell scripts. Certain characters meaningful to shells can still appear in valid branch names.

Related variables:

- `CI_COMMIT_REF_NAME`: current branch or tag name.
- `CI_COMMIT_REF_SLUG`: normalized version of the ref, often used for hostnames or environment names.
- `CI_COMMIT_BRANCH`: branch name for branch pipelines; absent in other pipeline types.
- `CI_COMMIT_TAG`: tag name when a pipeline runs on a tag.
- `CI_COMMIT_REF_PROTECTED`: indicates whether the current ref is protected.

Unsafe example:

~~~yaml
show_ref:
  script:
    - eval "printf 'Current ref: %s\\n' $CI_COMMIT_REF_NAME"
~~~

Safer example:

~~~yaml
show_ref:
  script:
    - 'printf "Current ref: %s\\n" "$CI_COMMIT_REF_NAME"'
~~~

The second command passes the ref as a data argument. There is no re-parsing step via `eval`.

### Using CI_COMMIT_REF_SLUG Appropriately

`CI_COMMIT_REF_SLUG` converts the ref to lowercase, replaces non-alphanumeric characters with hyphens, and caps length. It is helpful for environment names, hostnames, or artifact labels.

However:

- A slug is a normalized value, not proof that a ref is trustworthy.
- Multiple distinct refs can produce the same slug.
- A slug does not confirm the branch creator has deploy permissions.
- Never substitute a slug for protected branch/tag checks or approvals.

Example using a slug to name a review environment:

~~~yaml
review_app:
  environment:
    name: "review/$CI_COMMIT_REF_SLUG"
    url: "https://$CI_COMMIT_REF_SLUG.review.example.com"
  script:
    - ./scripts/deploy-review.sh "$CI_COMMIT_REF_SLUG"
~~~

The real job still needs permission limits and input validation inside the deployment script.

## 5. Avoiding eval and Dynamically Built Shell Commands

`eval` instructs the shell to parse a string a second time as command code. This is a frequent source of command injection.

Unsafe example:

~~~bash
COMMAND="deploy-tool --environment $DEPLOY_ENV --ref $CI_COMMIT_REF_NAME"
eval "$COMMAND"
~~~

If `DEPLOY_ENV` or the branch name contains user-controlled content, shell characters in the value can be interpreted when `eval` runs.

The safe approach is to invoke a fixed executable and pass each argument separately:

~~~bash
deploy-tool --environment "$DEPLOY_ENV" --ref "$CI_COMMIT_REF_NAME"
~~~

Avoid similar variants:

~~~bash
sh -c "$USER_COMMAND"
bash -c "$USER_COMMAND"
source "$USER_FILE"
. "$USER_FILE"
~~~

If input data determines which script or file is sourced, the input sender can control what code runs. Load scripts only from the repository or verified, reviewed sources.

### Do Not Store Whole Commands in Variables

The following configuration is hard to control because `LS_CMD` holds command syntax:

~~~yaml
variables:
  FLAGS: "-al"
  LS_CMD: 'ls "$FLAGS"'

list_files:
  script:
    - eval "$LS_CMD"
~~~

Store controlled data or choices instead, and call fixed commands:

~~~yaml
list_files:
  variables:
    SHOW_HIDDEN: "true"
  script:
    - |
      set -eu
      if [ "$SHOW_HIDDEN" = "true" ]; then
        ls -al
      else
        ls -l
      fi
~~~

In this example, the variable value merely selects a predefined logic branch. It does not supply an arbitrary command to the shell.

## 6. Quoting Variables Properly and Preserving Argument Boundaries

In Bash/POSIX shells, wrap variables in double quotes to keep values as a single argument:

~~~bash
./deploy-tool --ref "$CI_COMMIT_REF_NAME"
printf '%s\n' "$RELEASE_VERSION"
cp -- "$SOURCE_FILE" "$DESTINATION_FILE"
~~~

When quotes are omitted:

~~~bash
./deploy-tool --ref $CI_COMMIT_REF_NAME
~~~

the shell can perform word splitting and pathname expansion. A value with spaces can split into multiple arguments; wildcard characters can match files in the workspace. This can cause bugs or change the targets passed to the program.

Double quotes protect argument boundaries in the shell, but do not replace business validation. For example, a value `--delete-all` can still be treated as an option by the target program if placed in an option position. For tools supporting the `--` end-of-options marker, place it before positional arguments:

~~~bash
git branch --list -- "$BRANCH_PATTERN"
rm -- "$GENERATED_FILE"
~~~

Not all programs support `--`, and separator placement depends on the tool's syntax. Read the tool's documentation before relying on it.

## 7. Using Bash Arrays When Building Dynamic Argument Lists

If you need to conditionally add or omit options, never concatenate options into a string. Use an array to keep each argument separate:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

args=(--ref "$CI_COMMIT_REF_NAME" --environment "$DEPLOY_ENV")

if [[ "$VERBOSE" == "true" ]]; then
  args+=(--verbose)
fi

./deploy-tool "${args[@]}"
~~~

`"${args[@]}"` passes each array element as an individual argument. Never use `eval` to expand an array or build commands from array contents.

Example inside a GitLab job:

~~~yaml
deploy:
  image: bash:5.2
  script:
    - |
      set -euo pipefail
      args=(--ref "$CI_COMMIT_REF_NAME" --environment "$DEPLOY_ENV")
      if [[ "$VERBOSE" == "true" ]]; then
        args+=(--verbose)
      fi
      ./deploy-tool "${args[@]}"
~~~

This example requires Bash. If the Runner uses another shell such as PowerShell or Windows Command Prompt, apply argument-passing mechanisms suited to that shell; never copy Bash syntax directly to another shell.

## 8. Validating Against Allowlists Before Use

Quoting makes the shell preserve arguments; validation verifies values match business expectations. Both layers complement each other.

Example where deployment environments are only staging and production:

~~~bash
case "$DEPLOY_ENV" in
  staging|production)
    ;;
  *)
    printf 'Unsupported environment: %s\n' "$DEPLOY_ENV" >&2
    exit 1
    ;;
esac
~~~

If production deployments are permitted only from protected tags:

~~~yaml
deploy_production:
  script:
    - ./scripts/deploy.sh production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
    - when: never
  environment:
    name: production
  allow_failure: false
~~~

Here:

- `rules` controls when the job appears.
- Protected tags restrict who can create or update release refs.
- Manual jobs and protected environments help control who executes deployments.
- The script must still validate data before using it.

Do not use substring checks like `contains("main")` to determine permissions. A ref name can contain that substring in an unintended position. Use exact comparisons, defined release patterns, or protected-ref metadata.

## 9. Validating Branch Names According to Purpose

If a script permits only the default branch and release branches, validate using an allowlist:

~~~bash
case "$CI_COMMIT_REF_NAME" in
  main)
    ;;
  release/*)
    ;;
  *)
    printf 'Ref is not permitted for this operation\n' >&2
    exit 1
    ;;
esac
~~~

This is a business policy check. If the script also needs to check ref syntax, it can run:

~~~bash
git check-ref-format "$CI_COMMIT_REF_NAME"
~~~

This command validates Git ref syntax; it does not confirm the user has deploy permissions and does not replace an allowlist. A branch with valid Git syntax can still be untrusted input.

If using a ref as a filename or directory name:

- Do not concatenate the ref directly into paths with broad write access.
- Use a slug for naming when appropriate.
- Verify the path after canonicalization to ensure it stays inside the target directory.
- Do not allow inputs to pick paths holding config files, scripts, or secrets.
- Use the commit SHA or pipeline ID to create unique identifiers when needed.

## 10. Using CI/CD Inputs Instead of Pipeline Variables for Parameters

GitLab CI/CD inputs provide a clearer parameter contract than pipeline variables. Inputs support types, defaults, options, and regexes to validate immediately when a pipeline is created.

Example:

~~~yaml
spec:
  inputs:
    deploy_environment:
      description: "Deployment environment"
      options:
        - staging
        - production
      default: staging
    release_version:
      description: "Version in major.minor.patch format"
      type: string
      regex: '^[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}$'
      default: "1.0.0"
---
stages:
  - deploy

deploy_release:
  stage: deploy
  variables:
    DEPLOY_ENV: "$[[ inputs.deploy_environment ]]"
    RELEASE_VERSION: "$[[ inputs.release_version ]]"
  script:
    - ./scripts/deploy.sh --environment "$DEPLOY_ENV" --version "$RELEASE_VERSION"
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
    - when: never
  environment:
    name: "$DEPLOY_ENV"
  allow_failure: false
~~~

In this example:

- `deploy_environment` accepts only one of two defined values.
- `release_version` must match the version pattern.
- Inputs are placed into runtime variables; the shell script treats variables as data inside double quotes.
- The deploy job appears only on protected tags and requires manual action.

When declaring pipeline inputs, set defaults so automatic push, tag, or merge request pipelines do not fail due to missing values. Check your instance's GitLab version because input features and syntax can vary by version.

### Why Not Interpolate Inputs Directly into Scripts?

Unsafe:

~~~yaml
spec:
  inputs:
    command:
      description: "Command to run"
      default: "echo hello"
---
run_command:
  script:
    - $[[ inputs.command ]]
~~~

Here the input is interpolated into the script configuration before the Runner runs. If the sender controls the input content, they can inject shell syntax into a command position.

A safer approach is accepting only predefined choices:

~~~yaml
spec:
  inputs:
    task:
      options: [lint, test, build]
      default: test
---
run_task:
  variables:
    TASK_NAME: "$[[ inputs.task ]]"
  script:
    - |
      case "$TASK_NAME" in
        lint) ./scripts/lint.sh ;;
        test) ./scripts/test.sh ;;
        build) ./scripts/build.sh ;;
        *) echo "Unsupported task"; exit 1 ;;
      esac
~~~

The input picks a branch from a fixed script list. It cannot supply arbitrary shell commands.

## 11. Do Not Rely on posix_escape to Secure Untrusted Input

GitLab provides the `posix_escape` interpolation function for certain cases needing POSIX shell string escaping. However, GitLab documentation warns against relying on this function as a security measure for untrusted data.

Certain character combinations can still:

- Escape surrounding quotes.
- Contain executable shell code.
- Reference environment variables or secret variables.
- Cause input/output redirection.
- Make the shell split a string into multiple arguments.

Therefore:

1. Prefer number or boolean input types when business logic allows.
2. Use `options` for fixed sets of choices.
3. Use anchored `regex` patterns with length limits for strings.
4. Pass values through runtime variables and quoted arguments.
5. Never use inputs to construct command strings or executable names.
6. If an API/library requires no shell, prefer that API.

Escaping does not replace validation and proper data/code boundary design.

## 12. Restricting Pipeline Variables and Preventing Predefined Variable Overrides

Pipeline variables can be entered via UI, API, triggers, or schedules. They are flexible but have less type validation than inputs and can be passed with high precedence.

GitLab warns that pipeline variables can override predefined variables. If a user can set a variable with the same name as a system variable, a job may read a different value than the pipeline author expected.

Recommended practices:

- Use inputs to pass pipeline parameters with explicit contracts.
- Restrict roles allowed to pass pipeline variables or disable them when unneeded.
- Do not allow untrusted users to override variables used for ref, environment, or project checks.
- Namespace application variables, e.g., `APP_DEPLOY_ENV`, rather than reusing system variable names.
- Never use API/trigger variables as script paths or executable names.
- Validate critical values inside the job right before execution.

Example runtime variable check:

~~~bash
: "${APP_DEPLOY_ENV:?APP_DEPLOY_ENV is required}"

case "$APP_DEPLOY_ENV" in
  staging|production) ;;
  *)
    echo "Invalid deployment environment" >&2
    exit 1
    ;;
esac
~~~

If a pipeline accepts only inputs, configure the project to restrict or disable pipeline variables per team policy. Never assume masked variables will by themselves stop malicious scripts.

## 13. Controlling Data from Merge Requests and Forks

Merge requests can come from branches created by external contributors. They can modify not just source code, but also `.gitlab-ci.yml`, build scripts, Dockerfiles, and include files.

If running a fork pipeline in the parent project, untrusted CI code can attempt to read or exfiltrate secrets. GitLab warns that masked variables do not protect against malicious scripts; scripts can transmit secrets to another server without ever printing them to logs.

Before running a pipeline in the parent project or merging CI changes from a fork:

- Review `.gitlab-ci.yml` and every added/modified include file.
- Inspect scripts, Dockerfiles, Makefiles, and package lifecycle scripts.
- Never grant production secrets to jobs running untrusted code.
- Use dedicated, least-privilege Runners without mounting shared credentials.
- Never use privileged Runners or the Docker socket for fork pipelines unless necessary.
- Place deploy jobs only in pipelines on protected branches/tags.
- Use protected environments and approvals for production.

Example verification job for merge requests:

~~~yaml
untrusted_mr_checks:
  stage: test
  tags:
    - untrusted-docker
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  variables:
    GIT_STRATEGY: fetch
  script:
    - ./scripts/lint.sh
    - ./scripts/unit-test.sh
~~~

Runner tag `untrusted-docker` must be separately configured with low privileges and contain no production credentials. A tag in YAML does not guarantee safety if anyone can alter Runner configurations or use other runners; Runner administration is part of the trust boundary.

## 14. Separating Testing Jobs from High-Privilege Deployment Jobs

Do not give every job the same access permissions. Lint or unit test jobs generally do not need production credentials. Production deploy jobs are the ones needing write access to target environments.

You can separate them:

~~~yaml
stages:
  - validate
  - test
  - deploy

lint:
  stage: validate
  script:
    - ./scripts/lint.sh

unit_tests:
  stage: test
  script:
    - ./scripts/test.sh

deploy_staging:
  stage: deploy
  environment:
    name: staging
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
  script:
    - ./scripts/deploy.sh staging

deploy_production:
  stage: deploy
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
    - when: never
  script:
    - ./scripts/deploy.sh production
  allow_failure: false
~~~

Combine with protected environments, protected variables, or an external secrets manager so only authorized jobs obtain credentials. Merge request test jobs should have no path to production secrets.

## 15. Handling Inputs from Files, Artifacts, and External Systems

Untrusted data does not come solely from variables. A job may download JSON, YAML, manifests, or user-controlled artifacts. If a script extracts a field from a file and concatenates it into a command, the same risk remains.

Unsafe example:

~~~bash
TARGET="$(jq -r '.target' request.json)"
eval "deploy-tool --target $TARGET"
~~~

Better approach:

~~~bash
TARGET="$(jq -er '.target' request.json)"

case "$TARGET" in
  staging|production) ;;
  *)
    echo "Unsupported target" >&2
    exit 1
    ;;
esac

deploy-tool --target "$TARGET"
~~~

Items to verify:

- JSON/YAML parses cleanly and required fields exist.
- Values have the expected type and belong to an allowlist.
- Strings have reasonable length limits.
- Paths are canonicalized before reading/writing.
- URLs have host/scheme validated if scripts make network calls.
- Files are not sourced or executed merely because they came from artifacts.
- Downstream jobs do not trust artifacts/dotenv reports from jobs running on untrusted source code.

Dotenv reports can inject values from an earlier job into a downstream job's environment. Treat dotenv values as input data, not commands or inherently trusted configuration.

## 16. Passing Data to Separate Scripts via Positional Arguments

For easier review and testing, place logic in separate scripts and pass data via positional arguments:

~~~yaml
deploy:
  script:
    - ./scripts/deploy.sh "$CI_COMMIT_REF_NAME" "$APP_DEPLOY_ENV"
~~~

In `scripts/deploy.sh`:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

REF_NAME="${1:?ref name is required}"
DEPLOY_ENV="${2:?deployment environment is required}"

case "$DEPLOY_ENV" in
  staging|production) ;;
  *)
    printf 'Unsupported environment: %s\n' "$DEPLOY_ENV" >&2
    exit 1
    ;;
esac

case "$REF_NAME" in
  main|release/*) ;;
  *)
    printf 'Ref is not allowed: %s\n' "$REF_NAME" >&2
    exit 1
    ;;
esac

exec ./deploy-tool --ref "$REF_NAME" --environment "$DEPLOY_ENV"
~~~

Separate scripts decouple validation logic from YAML, yet do not automatically make inputs safe. You must still quote, validate, and control permissions before execution.

## 17. Using Non-Shell Process APIs When Possible

If a programming language provides an API that spawns processes with an argument list, use that API instead of building shell strings.

Python example:

~~~python
import subprocess
import sys

allowed_envs = {"staging", "production"}

environment = sys.argv[1]
ref_name = sys.argv[2]

if environment not in allowed_envs:
    raise SystemExit("Unsupported environment")

subprocess.run(
    [
        "./deploy-tool",
        "--environment",
        environment,
        "--ref",
        ref_name,
    ],
    check=True,
    shell=False,
)
~~~

With `shell=False`, Python passes the executable and each separate argument directly to the process; the ref string is never parsed as shell syntax. You still need to validate values against business rules and understand `deploy-tool`'s option syntax.

Similarly, Java can use `ProcessBuilder(List<String>)`. Avoid `Runtime.exec(String)` or shell-spawning APIs with strings concatenated from external data.

## 18. Being Careful with YAML and Rules Expressions

YAML has its own rules. Script lines containing colons or special characters can be misparsed if not properly quoted.

Example:

~~~yaml
print_status:
  script:
    - 'printf "Status: %s\\n" "$STATUS"'
~~~

The outer single quotes are YAML syntax; the inner double quotes are shell syntax. Both layers must be closed properly.

In `rules:if`, expressions are evaluated by GitLab, not the shell. Use GitLab variable syntax and quote literals:

~~~yaml
deploy:
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/deploy.sh
~~~

Do not inject external data into `rules:if` expressions via dynamic string concatenation. Compare against predefined variables or validated inputs using GitLab syntax.

After editing YAML, use CI Lint or Pipeline Editor to validate configuration. CI Lint verifies syntax and structure; it does not prove scripts are free of command injection. Review code and test behavior with boundary inputs.

## 19. Testing with Malicious Input Test Cases

You can test scripts using non-destructive test values:

| Input | What it tests |
| --- | --- |
| `feature/demo; printf INJECTED` | Command separators are not executed |
| `value with spaces` | Preserved as a single argument |
| `--help` | Not misinterpreted by the target program as an unintended option |
| `$(printf INJECTED)` | Command substitution is not executed from data |
| `value'"; printf INJECTED; #` | Quotes do not escape the data context |
| Very long string | Length limits and error handling |
| Out-of-allowlist value | Script rejects before running commands |

Script testing example:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

for value in \
  'feature/demo; printf INJECTED' \
  'value with spaces' \
  '--help' \
  '$(printf INJECTED)' \
  'value'\''"; printf INJECTED; #'
do
  printf 'Testing input: %s\n' "$value"
  ./scripts/validate-ref.sh "$value"
done
~~~

Check that logs do not show an `INJECTED` line outside the printed data portion. When intentionally testing command substitution strings, use a sandbox environment and scripts without credentials.

Do not use injection tests to run destructive payloads or access systems outside testing scope.

## 20. Checklist for Protecting Pipelines Against Command Injection

- [ ] Identify all external input sources: branches, tags, MRs, UI, API, triggers, schedules, artifacts.
- [ ] Treat all external values as untrusted data until validated.
- [ ] Never use `eval`, `sh -c`, or `bash -c` with dynamic data.
- [ ] Never concatenate commands into strings inside variables.
- [ ] Quote variables in the shell to preserve a single argument.
- [ ] Use Bash arrays or process APIs with argument lists when dynamic construction is needed.
- [ ] Use allowlists for environments, tasks, executables, and ref names permitted to deploy.
- [ ] Use `--` when supported by the target program to end option parsing.
- [ ] Use `spec:inputs` with appropriate types, options, regexes, and defaults.
- [ ] Never treat `posix_escape` as a security control for untrusted input.
- [ ] Restrict pipeline variables and prevent untrusted users from overriding critical system variables.
- [ ] Review CI config, includes, scripts, and Dockerfiles in merge requests from forks.
- [ ] Never grant production secrets to jobs running untrusted code.
- [ ] Use protected refs, protected environments, and least-privilege Runners.
- [ ] Never source or execute downloaded files/artifacts merely because they parse cleanly.
- [ ] Validate paths, URLs, versions, and filenames according to usage context.
- [ ] Use CI Lint and test with inputs containing special characters.
- [ ] Inspect logs, artifacts, and dotenv reports to ensure secrets are not leaked.

## 21. References

- [GitLab Pipeline Security](https://docs.gitlab.com/ci/pipeline_security/) — protecting pipelines, CI/CD variables, inputs, shell scripts, dependencies, and trust boundaries.
- [GitLab CI/CD Inputs](https://docs.gitlab.com/ci/inputs/) — declaring inputs with types, options, regexes, and defaults; warnings about `posix_escape`.
- [GitLab CI/CD Variables](https://docs.gitlab.com/ci/variables/) — variable precedence, pipeline variable restrictions, masked/protected variables, and CI configuration risks.
- [Use CI/CD variables in job scripts](https://docs.gitlab.com/ci/variables/job_scripts/) — using and quoting variables in scripts.
- [GitLab Scripts and Job Logs](https://docs.gitlab.com/ci/yaml/script/) — script syntax, special characters, and YAML quoting.
- [OWASP OS Command Injection Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html) — parameterization, allowlist validation, and reducing execution privileges.
- [OWASP Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Injection_Prevention_Cheat_Sheet.html) — preferring safe APIs, data validation, and context-appropriate escaping.
