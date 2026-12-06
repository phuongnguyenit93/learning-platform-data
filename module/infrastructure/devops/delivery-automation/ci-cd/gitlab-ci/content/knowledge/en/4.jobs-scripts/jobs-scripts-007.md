# Designing Scripts That Can Run Outside the CI Environment

A GitLab CI/CD job merely describes how the Runner invokes commands in a specific environment. If all verification, build, or packaging logic is written directly into the **script** field of **.gitlab-ci.yml**, rerunning that same workflow on a developer's workstation is often difficult: commands become scattered across CI configuration, tied to the Runner's working directory, or reliant on environment variables supplied only by GitLab.

A more maintainable structure is to place job logic inside scripts stored in the repository. Both GitLab Runner and developers invoke the exact same command. As a result, you can reproduce failures locally, verify changes before pushing, and keep pipeline configuration concise.

## 1. Distinguishing Jobs and Scripts

A job is the unit of work that GitLab schedules and assigns to a Runner. The job specifies the stage, image, execution conditions, environment variables, artifacts, and invocation command. A script is the program or command set that performs a specific piece of work, such as installing dependencies, running tests, or creating release packages.

These two components have distinct responsibilities:

| Component | Responsibility |
|---|---|
| Job in .gitlab-ci.yml | Chooses when to run, environment, Runner, and outputs to store. |
| Script in repository | Executes verification, build, or deployment logic given defined inputs. |
| Developer | Runs the same script locally to verify and investigate failures. |

For example, a job might simply call **sh scripts/verify.sh**. The installation and test commands live inside verify.sh. When the verification procedure changes, you edit the script once and both local runs and CI use that committed version.

## 2. Principles for Scripts That Run Across Environments

A script usable outside CI needs the following characteristics:

1. **Resolve the project directory explicitly.** The script locates the repository path relative to its own file location rather than assuming the Runner or user is already in the root directory.
2. **Declare specific dependencies.** State the required runtimes and tools, verify their presence before running, and report clear errors if any are missing.
3. **Use inputs with sensible defaults.** Configuration variables should have defaults for local execution; CI can pass different values when needed.
4. **Avoid direct dependence on CI-specific variables.** A script should not require CI_PROJECT_DIR, CI_JOB_ID, or CI_COMMIT_SHA just to start running.
5. **Return accurate exit codes.** Return code 0 on success; return non-zero on failure so both the terminal and GitLab detect it.
6. **Control file side effects.** Write outputs to predictable locations, avoid arbitrary directory deletions, and prevent previous runs from corrupting subsequent runs.
7. **Do not expose secrets.** Never print tokens, passwords, or the entire environment to logs; receive secrets through appropriate management mechanisms.

A repeatable script should produce consistent results given the same inputs. For operations that mutate state, aim for idempotency: running multiple times still brings the system to the same desired state. This is especially important for deployment or resource-provisioning scripts.

## 3. Organizing Scripts in the Repository

For an example Node.js project, shared scripts can be placed in a **scripts/** directory:

~~~
my-project/
├── .gitlab-ci.yml
├── package.json
├── package-lock.json
├── scripts/
│   └── verify.sh
├── src/
└── test/
~~~

The scripts directory holds independently callable operations such as verify.sh, build.sh, or package.sh. Name files according to purpose and limit each file's responsibility. If a single script handles testing, releasing, and deploying all at once, rerunning or isolating an error in one step becomes hard to control.

The example below uses Node.js 22 and npm. If your project uses Python, Java, Go, or another stack, substitute the corresponding runtime and test commands; the script organization principles remain the same.

## 4. Writing a Standalone Verification Script

Create **scripts/verify.sh** with the following contents:

~~~sh
#!/bin/sh
set -eu

# Resolve the repository root from this script's location.
SCRIPT_DIR=$(CDPATH= cd "$(dirname "$0")" && pwd)
REPO_ROOT=$(CDPATH= cd "$SCRIPT_DIR/.." && pwd)
cd "$REPO_ROOT"

# Fail early with a useful message when prerequisites are missing.
if ! command -v node >/dev/null 2>&1; then
  printf '%s\n' "Node.js is required but was not found in PATH." >&2
  exit 127
fi

if ! command -v npm >/dev/null 2>&1; then
  printf '%s\n' "npm is required but was not found in PATH." >&2
  exit 127
fi

if [ ! -f package.json ] || [ ! -f package-lock.json ]; then
  printf '%s\n' "package.json and package-lock.json are required." >&2
  exit 2
fi

# Supply a local default while allowing callers to override it.
if [ -z "${NODE_ENV:-}" ]; then
  NODE_ENV=test
fi
export NODE_ENV

printf 'Node.js: %s\n' "$(node --version)"
printf 'Test environment: %s\n' "$NODE_ENV"

# Install exactly the dependency versions recorded in the lock file.
npm ci

# Propagate the test command's exit status to the caller.
npm test
~~~

The script uses **#!/bin/sh** to declare a POSIX-compatible shell and **set -eu** to exit when commands fail or unset variables are referenced. It avoids Bash-specific syntax such as arrays, [[ ... ]], or process substitution, so it can run across common POSIX shells.

The two lines computing **SCRIPT_DIR** and **REPO_ROOT** allow the script to locate the repository regardless of which directory the caller is in. Changing to the root before invoking npm also keeps paths to package.json and package-lock.json consistent.

The script verifies Node.js, npm, and both manifest files before installing dependencies. If a tool is missing, the caller receives a specific message and an appropriate exit code. **npm ci** installs the exact versions locked in package-lock.json and recreates the dependency directory from the lockfile; **npm test** runs the test command defined in package.json. If a command fails, the failure status is returned to the terminal or Runner.

For this example to run, package.json needs a test script. A minimal example using Node.js's built-in test runner:

~~~json
{
  "scripts": {
    "test": "node --test"
  }
}
~~~

Generate and commit package-lock.json using an npm version appropriate for the project. When the lockfile changes, review dependency changes alongside source code changes so all machines run the same set of versions.

## 5. Running the Script on a Developer Machine

Developers need Node.js and npm installed at versions compatible with the CI environment. From the repository directory, check syntax and run the script:

~~~sh
node --version
npm --version
sh -n scripts/verify.sh
sh scripts/verify.sh
~~~

You can also invoke the script using its full path while standing in a different directory:

~~~sh
sh /path/to/my-project/scripts/verify.sh
~~~

Because the script resolves the root from the file's own location, the command still locates package.json accurately. This is a useful test of working-directory assumptions. If you want to invoke it directly with **./scripts/verify.sh**, grant execute permissions to the file on Unix systems and commit the file mode to the repository. Invoking via **sh** does not require the execute bit.

## 6. Calling the Same Script from GitLab CI/CD

The job in **.gitlab-ci.yml** simply selects the Node.js environment and invokes the script:

~~~yaml
stages:
  - test

verify_project:
  stage: test
  image: node:22-alpine
  script:
    - sh -n scripts/verify.sh
    - sh scripts/verify.sh
~~~

The Runner uses the Node.js 22 image to provide Node.js, npm, and the shell. The primary execution command matches what developers run locally. GitLab adds job scheduling, log collection, and pipeline status display; the verification logic remains in the repository.

To minimize differences between the two environments, keep the following aligned:

- Same Node.js and npm versions, or versions explicitly supported by the project.
- Same lockfile and dependency installation command.
- Same test commands and options that affect outcomes.
- Same assumptions about operating system, shell, and system utilities.
- Same required configuration, while supplying secrets via each environment's respective mechanism.

If the Runner uses a different image or the project requires additional system tools, install them in a pre-built image or in a reproducible setup step. Avoid relying on a package that happens to be preinstalled on a Runner host.

## 7. Managing Parameters and Environment Variables

Portable scripts should separate application configuration variables from variables supplied by the CI platform. A variable such as NODE_ENV can have a local default of test and be overridden by the caller when needed. Developers pass variables directly:

~~~sh
NODE_ENV=test sh scripts/verify.sh
~~~

GitLab can pass the exact same variable in the job:

~~~yaml
verify_project:
  stage: test
  image: node:22-alpine
  variables:
    NODE_ENV: "test"
  script:
    - sh scripts/verify.sh
~~~

If an operation needs a commit SHA or pipeline ID, pass that value as a clearly named input to the script. For example, a job can invoke a packaging script with a BUILD_REVISION variable populated from CI_COMMIT_SHORT_SHA; on a developer machine, a user can pass a Git commit hash or a local value. That way, the script depends only on its own input contract, not on GitLab-specific variable names.

Do not pass tokens or passwords as command-line arguments if they could appear in process listings or logs. Use protected environment variables, a secret store, or the tool's authentication mechanism. In GitLab, store sensitive values in CI/CD Variables with appropriate protection and log-masking options; on a developer machine, use a secret vault or session environment variables. The script only reads the required variable and never prints its value.

## 8. Designing for Safe Reruns

Rerunning a script is normal: a job fails due to a transient error, a developer wants to retest after a fix, or a pipeline is retried from the GitLab UI. Examine every side effect of the script:

| Side Effect | Safe Rerun Practice |
|---|---|
| Installing dependencies | Use a lockfile and a consistent install command like npm ci. |
| Creating output directories | Use mkdir -p and a deterministic output path. |
| Writing result files | Write deterministic content to the target file so subsequent runs update the same output. |
| Provisioning external resources | Check existing resource state and converge to the desired state. |
| Creating temporary files or directories | Use a dedicated temporary directory and clean up with trap when the script exits. |
| Sending notifications or triggering actions | Use idempotency locks or unique identifiers if the action cannot be repeated arbitrarily. |

Do not run recursive deletion commands on paths taken directly from unchecked variables. If you need to clean a build directory, validate that the path is indeed the intended output directory before deleting it. Avoid using **rm -rf** with variables that could be empty or arbitrarily supplied by callers.

A temporary directory can be created and cleaned up as follows:

~~~sh
TMP_DIR=$(mktemp -d)
cleanup() {
  rm -rf "$TMP_DIR"
}
trap cleanup 0
trap 'exit 1' HUP INT TERM

# Use files under "$TMP_DIR" for temporary work.
~~~

**mktemp -d** creates an isolated directory for the current run. The exit trap ensures the temporary directory is cleaned up when the script exits normally or via a signal. Delete only the exact path generated by the command and stored in this variable; do not substitute an unvalidated arbitrary directory.

Idempotency means running the same operation multiple times brings the system to the same target state. Not every script can be fully idempotent: sending an email or creating a new release can create new side effects on each run. For such operations, define clear rerun conditions, inspect existing state, or use deduplication locks. For test scripts, the goal is usually not modifying source files and returning identical results for identical inputs.

## 9. Error Handling and Protecting Outputs

A good script makes it clear which command failed and returns the error to the caller. **set -e** helps stop on many cases where a command returns non-zero; **set -u** catches unset variables. In POSIX shell, avoid adding **set -o pipefail** because that option is not part of the POSIX standard and may not be supported by /bin/sh on some images. If you use a shell pipeline and need to detect failures before the | character, check exit codes in a way compatible with your chosen shell or use temporary files to separate steps.

Avoid swallowing errors by appending **|| true** to test or build commands. Only ignore an error when that behavior is intentional and paired with an explicit alternative check. If one script calls another script, preserve the child command's exit code so GitLab can mark the job failed.

Logs should state the step in progress and enough context to investigate, such as runtime version, environment name, or output path. Do not print all environment variables, secret file contents, or tokens. Artifacts must also be treated as downloadable data: do not place private keys, config files with passwords, or sensitive data in artifact directories.

## 10. Common Mistakes

| Symptom | Common Cause | How to Fix |
|---|---|---|
| Script works in CI but fails locally | Script relies on CI variables, working directories, or tools present only on the Runner. | Identify and remove CI assumptions; declare required inputs, runtimes, and tools. |
| Script works locally but fails on Runner | Different runtime version, OS, shell, or permissions. | Align versions and images; check logs, file permissions, and system dependencies. |
| Running from another directory fails to find files | Relative paths depend on the caller's working directory. | Resolve root from script location, then change to root before using project paths. |
| Second run fails | Script assumes outputs do not yet exist or fails to clean temporary data. | Design repeatable operations, overwrite deterministic outputs, or clean temporary directories. |
| Job reports success despite test failures | Exit code was ignored or masked by a succeeding final command. | Enable stop-on-error mode and inspect how the script propagates exit codes. |
| Commands fail on the Runner's shell | Uses Bash syntax while the image invokes /bin/sh. | Choose the shell explicitly and check syntax with that exact shell. |
| Logs contain sensitive information | Script prints variable values or enables inappropriate trace modes. | Remove secret logging, disable tracing when handling secrets, and use protected variables. |

When investigating errors, run the exact script with the same runtime version, configuration variables, and inputs used by the job. Compare these conditions before concluding the issue lies in GitLab or the source code.

## 11. Practice Exercise

1. Create **scripts/verify.sh** and move your project's test commands into that file.
2. Add checks for runtime, manifest, and lockfile; when a tool is missing, print a clear message and return a non-zero exit code.
3. Resolve the repository directory from the script's location, then run the script while your terminal is in a different directory.
4. Invoke the same script from a GitLab CI job using an image with the matching runtime version.
5. Intentionally make a test fail and confirm both the terminal and GitLab receive the failure status.
6. Fix the error and rerun the script to confirm consistent output unaffected by temporary files from the previous run.

## 12. Self-Check

- [ ] I can distinguish between the responsibilities of a job and a script.
- [ ] The script resolves the project directory itself without depending on the Runner's working directory.
- [ ] I know which runtime, tools, and manifest files the script requires.
- [ ] I can run the same script on a developer machine and in GitLab CI.
- [ ] I understand how environment variables pass configuration without forcing the script to rely on CI-specific variables.
- [ ] The script returns accurate exit codes, does not mask errors, and does not write secrets to logs.
- [ ] I have considered rerun side effects and handled temporary files safely.
