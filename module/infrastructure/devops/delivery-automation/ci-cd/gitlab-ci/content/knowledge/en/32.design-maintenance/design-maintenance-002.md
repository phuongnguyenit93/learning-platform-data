# Separate Long Business Logic Scripts from YAML and Test Independently

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD** module, learners build GitLab CI/CD pipelines using `.gitlab-ci.yml` to orchestrate jobs, stages, rules, runners, builds, testing, packaging, and deployment. As a pipeline grows, a job's `script` section can expand with numerous shell commands, conditionals, loops, and error handling. Keeping all of this logic inside YAML makes the configuration hard to read, hard to reuse, and difficult to test outside of a runner.

This lesson explains how to move business logic into script files managed alongside the source code. YAML keeps the orchestration role, while scripts handle the concrete work. This organization enables the development team to check syntax, analyze shell quality, and test logic before running the pipeline.

## 1. Recognizing When to Extract Scripts

A short job with a few direct commands is usually easy to understand:

~~~yaml
unit_tests:
  stage: test
  image: node:22
  script:
    - npm ci
    - npm test
~~~

When a job must perform multiple steps such as validating input variables, preparing directories, generating versions, invoking multiple tools, processing results, and cleaning up resources, the YAML section can easily turn into a hard-to-follow shell program. Signs that you should extract scripts include:

- Multiple jobs repeat the same group of commands.
- A command block has many nested conditionals or error-handling branches.
- The same workflow needs to run both on developer machines and in CI.
- You need to write tests for functions or business rules inside the script.
- Maintainers have to read a long YAML block just to understand the job's purpose.
- Frequent logic edits increase the risk of indentation, quoting, or YAML syntax errors.

Extracting scripts is especially useful when logic can be expressed as an operation with clear inputs, outputs, and exit codes—such as validating configuration, building packages, running migrations, or publishing releases.

## 2. Dividing Responsibilities Between YAML and Scripts

`.gitlab-ci.yml` should describe when the pipeline runs, which stage a job belongs to, which environment it uses, and which jobs it depends on. Scripts should describe how to perform a specific task.

| Component | Appropriate Responsibility |
|---|---|
| `.gitlab-ci.yml` | Stages, jobs, images, services, rules, needs, cache, artifacts, variables, and script invocations |
| Business scripts | Input validation, command orchestration, error handling, producing outputs, and returning exit codes |
| Script libraries | Shared functions that can be called from multiple scripts |
| Script tests | Testing functions, conditional branches, invalid inputs, and behavior when tools fail |

YAML does not need to know every internal step. For example, a test job can simply call `bash scripts/ci/test.sh`. Pipeline readers still clearly see what the job does, while detailed logic lives in a file that can be opened, reviewed, and executed independently.

Do not move every short command into a separate file. Keeping simple, orchestration-oriented commands directly in YAML keeps the pipeline readable. Extract scripts when the logic is substantial, reused, or needs dedicated testing.

## 3. Organizing the Script Directory

A small structure can start as follows:

~~~text
project/
├── .gitlab-ci.yml
├── scripts/
│   └── ci/
│       ├── lib.sh
│       └── test.sh
└── tests/
    └── ci/
        └── lib.bats
~~~

`scripts/ci/test.sh` is the entry point for the test job. `scripts/ci/lib.sh` contains shared functions. `tests/ci/lib.bats` tests the functions in the library. For larger projects, you can split directories by task, such as `build/`, `release/`, `deploy/`, or `database/`.

File names should reflect the action or purpose. Avoid generic names like `run.sh` or `common2.sh` once the project has many scripts. Each script should have one primary task and avoid performing multiple unrelated operations.

## 4. Defining the Script Contract

Before writing a script, clearly document the following:

1. **Inputs:** Which command-line arguments, environment variables, and configuration files are required?
2. **Environment:** Does it require Bash or POSIX shell, which tools must be present, and which directory does the script run in?
3. **Outputs:** Which files, directories, images, or reports does the script produce?
4. **Exit codes:** Which values indicate success, and which values indicate errors?
5. **Side effects:** Does the script modify environments, push images, deploy, or delete data?

A clear contract helps the script run on both developer machines and runners. Scripts should not implicitly depend on the current working directory, a variable that only exists in GitLab, or an undeclared tool.

## 5. Example: Moving Test Logic Out of YAML

Suppose a job needs to select a runtime environment, validate input variables, install dependencies, and run a test suite. We extract the variable validation function into a shared library.

**File `scripts/ci/lib.sh`:**

~~~bash
require_env() {
  local variable_name="${1:?Environment variable name is required}"

  if [[ -z "${!variable_name:-}" ]]; then
    printf 'Missing required environment variable: %s\n' "$variable_name" >&2
    return 1
  fi
}
~~~

The `require_env` function takes a variable name, checks its current value, and returns an error code if the variable is unset or empty. It writes the message to stderr so error logs are separated from normal output data. Because the function does not call npm, Docker, or the GitLab API, it can be tested quickly without spinning up a CI environment.

**File `scripts/ci/test.sh`:**

~~~bash
#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/../.." && pwd)"

# shellcheck source=lib.sh
source "${SCRIPT_DIR}/lib.sh"

cd "${PROJECT_ROOT}"
require_env APP_ENV

npm ci
npm test
~~~

The script determines the root directory from its own file location, so it does not depend on which directory the job was invoked from. The `APP_ENV` variable is explicitly required before running tests. `npm ci` and `npm test` still return their exit codes to the shell; when a command fails, `set -e` causes the script to stop with an error status in normal execution flow.

**File `tests/ci/lib.bats`:**

~~~bash
#!/usr/bin/env bats

setup() {
  local project_root
  project_root="$(cd -- "${BATS_TEST_DIRNAME}/../.." && pwd)"
  # shellcheck disable=SC1091
  source "${project_root}/scripts/ci/lib.sh"
}

@test "require_env succeeds when the variable has a value" {
  APP_ENV="test"
  run require_env APP_ENV
  [ "$status" -eq 0 ]
}

@test "require_env reports a missing variable" {
  unset APP_ENV
  run require_env APP_ENV
  [ "$status" -eq 1 ]
  [[ "$output" == *"APP_ENV"* ]]
}
~~~

The two test cases verify that the function accepts a variable with a value and rejects an unset variable. Bats runs the function in an isolated shell environment and provides `status` and `output` to assert the results. You can add cases for variables that exist but are empty, invalid variable names, or missing arguments.

## 6. Calling Scripts from `.gitlab-ci.yml`

After extracting the logic, the YAML becomes concise and clearly shows the order of script validation and application testing:

~~~yaml
stages:
  - validate
  - test

validate_ci_scripts:
  stage: validate
  image: alpine:3.21
  before_script:
    - apk add --no-cache bash bats shellcheck
  script:
    - bash -n scripts/ci/*.sh
    - shellcheck scripts/ci/*.sh
    - bats tests/ci

test_app:
  stage: test
  image: node:22
  variables:
    APP_ENV: test
  script:
    - bash scripts/ci/test.sh
~~~

The `validate_ci_scripts` job installs the checking tools, verifies Bash syntax, runs ShellCheck, and executes unit tests with Bats. The `test_app` job provides the Node.js environment along with the `APP_ENV` variable and invokes the business script. Because the script-checking job is in an earlier stage, syntax errors or unit test failures are caught before running application tests.

In this example, the runner must support container images and be able to pull the corresponding images/packages. If your organization uses an internal image pre-packaged with Bash, Bats, and ShellCheck, use that image to reduce installation time on every pipeline. You can use `needs` if you want to model direct dependencies between jobs; with a simple stage order, the pipeline already ensures that jobs in the `test` stage wait for the `validate` stage to finish.

## 7. Testing Scripts Independently on a Developer Machine

You do not need to run the full pipeline to catch every error. From the project root directory, you can run the following steps:

~~~bash
# Check Bash syntax without executing the script
bash -n scripts/ci/lib.sh scripts/ci/test.sh

# Analyze common shell bugs
shellcheck scripts/ci/lib.sh scripts/ci/test.sh

# Run unit tests for the script library
bats tests/ci

# Dry-run the application test workflow
APP_ENV=test bash scripts/ci/test.sh
~~~

`bash -n` only parses syntax without running commands inside the script. ShellCheck catches common mistakes such as unquoted variables, unsafe variable expansion, and error-prone command usage. Bats tests function behavior. The final command runs the actual integration flow and requires a Node.js environment with appropriate dependency access.

Tests should be separated by scope:

- **Static checks:** shell syntax, ShellCheck, formatting, and required file checks.
- **Unit tests:** string-handling functions, variable validation, environment selection, tag naming, and branch decisions.
- **Integration tests:** invoking real tools in an environment with dependencies, verifying output files or reports.
- **CI smoke tests:** running script entry points in an image and runner close to the actual production usage environment.

When a script has external side effects such as pushing images, creating releases, or deploying, unit tests should replace external commands with mocks or stubs. Only integration tests should call real services, and they must use a controlled test environment.

## 8. Writing Maintainable and Safe Scripts

### Choose the Shell and Handle Errors Explicitly

The shebang must match the script syntax. If you use Bash arrays, `[[ ... ]]`, or `BASH_SOURCE`, declare Bash with `#!/usr/bin/env bash` and invoke it with Bash. If you need a POSIX shell, use `#!/bin/sh` and avoid Bash-specific syntax.

`set -euo pipefail` is generally useful for Bash scripts:

- `-e` stops when a command fails in normal execution contexts. Keep in mind that `-e` has exceptions in `if`, `while`, certain tests, and `&&`/`||` lists; handle expected errors explicitly.
- `-u` raises an error when referencing an unset variable.
- `pipefail` causes a command pipeline to return an error if any component command fails, rather than only taking the exit status of the last command.

Do not use `|| true` to mask all errors. If a command can legitimately fail, handle it separately and record the reason clearly:

~~~bash
if ! command -v optional-tool >/dev/null 2>&1; then
  printf 'Skipping optional step: optional-tool is not installed\n'
else
  optional-tool --check
fi
~~~

### Manage Paths, Variables, and Arguments

- Quote variables when passing paths or values that may contain spaces: `"$PROJECT_ROOT"`.
- Resolve paths relative to the script location if you need to access files in the repository.
- Pass arguments as individual elements; avoid string concatenation followed by `eval`.
- Validate required variables at the beginning of the script and provide helpful error messages.
- Do not rely on accidental job execution order or leftover workspace contents.

### Protect Secrets

Tokens, passwords, and access keys must be stored in CI/CD variables or an appropriate secret manager with least-privilege scope and access. Do not hardcode secrets directly into scripts, publicly logged arguments, or artifact files. Avoid enabling `set -x` in sections that process sensitive information because shell tracing can print variable values and expanded commands. Marking variables as masked/protected reduces log exposure risk but does not replace controlling where scripts use secrets.

### Ensure Scripts Can Run on Runners

If invoked directly via `./scripts/ci/test.sh`, the file needs execute permissions and a valid shebang. You can set permissions with `chmod +x` and commit the file mode change. If invoked via `bash scripts/ci/test.sh`, Bash reads the file so execute permissions are not required, though the shebang remains useful when the script is run directly elsewhere.

Keep line endings consistent, usually LF for scripts running on Linux. Files using CRLF can cause the shebang to be misinterpreted on Unix runners. You can configure `.gitattributes` to normalize line endings for `.sh` files and inspect mode/line-ending changes during review.

## 9. Common Pitfalls When Extracting Scripts

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Works locally, but CI reports file not found | Script assumes the current working directory | Compute root path from script location or set an explicit working directory |
| `Permission denied` | Direct invocation of a script without execute permissions | Commit the executable bit or invoke with the right interpreter |
| `bad interpreter` or error on line 1 | Wrong shebang, Bash missing, or CRLF line endings | Check shebang, runner image, and normalize to LF |
| Variable has a value locally, but is empty in CI | Variable not declared in job/project/group or wrong protected scope | Check name, scope, and CI/CD variable configuration |
| Script reports success even when an intermediate step fails | Shell pipeline hides error code or uses `|| true` | Enable `pipefail`, check exit codes, and handle expected errors |
| Cannot unit-test a function in isolation | Function is tightly coupled to deploy commands or global variables | Extract pure functions into a library, pass explicit inputs, and mock dependencies |
| Two jobs produce different results | Each job uses a different image, tool version, or variable | Declare environments and dependencies consistently |

When moving a command block from YAML to a script, preserve existing behavior first, then refactor the structure. Compare environment variables, working directory, exit codes, artifacts, and logs to avoid unintentionally changing job behavior.

## 10. Hands-On Exercise

A release job currently holds many commands in `.gitlab-ci.yml`: checking the tag, building the image name, building the image, logging into the registry, and pushing the image. Refactor it following these steps:

1. List required inputs, tools, outputs, and external side effects of the release process.
2. Create an entry-point script such as `scripts/ci/release.sh` and move the processing out of YAML.
3. Extract pure rules such as tag format validation or image name generation into functions in a separate library.
4. Write unit tests for valid cases, empty inputs, and malformed inputs.
5. Run `bash -n`, ShellCheck, and Bats on a developer machine.
6. Update the release job to only set up the environment and invoke the script.
7. Run integration tests against a test registry, verifying exit codes and the created image.

Do not use real credentials in unit tests. You can replace login/push commands with mocks to verify that the script calls the right commands and passes the right arguments. Only perform real pushes in jobs with appropriate permissions and release conditions.

## 11. Pre-Merge Checklist

- [ ] YAML focuses on job orchestration and invoking task-specific scripts.
- [ ] Scripts have a clear shebang, interpreter, and input/output contract.
- [ ] Scripts do not implicitly depend on the current working directory.
- [ ] Required variables are validated with clear error messages.
- [ ] Exit codes of critical commands are preserved and handled properly.
- [ ] Secrets are retrieved from an appropriate management mechanism and never written to logs or artifacts.
- [ ] Business functions have unit tests; tool/service interactions have appropriate integration tests.
- [ ] Bash syntax checks, ShellCheck, and independent test suites all pass.
- [ ] Runners have the right interpreter, tools, permissions, and line endings.
- [ ] CI jobs still produce the expected artifacts and behave equivalently to before the refactor.

When YAML handles orchestration and scripts handle execution, pipelines become easier to read, logic becomes reusable, and bugs are caught early through independent testing. This is the foundation for scaling GitLab CI/CD pipelines while maintaining quality and maintainability.
