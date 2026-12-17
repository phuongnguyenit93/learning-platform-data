# Testing Missing Variables, Empty Variables, and Invalid Configurations

A script runs fine on a laptop because `APP_PORT` was declared in a shell profile. When executed via cron or CI, that variable does not exist and the script falls back to an unsuitable default. In another environment, `API_TOKEN` is present as an empty string; the program only checks "was the variable declared", proceeds anyway, and fails later with a cryptic authentication error. In yet another deployment, `WORKERS=08` breaks Bash arithmetic due to octal interpretation rules. These are not three unrelated bugs: they stem from **failing to define and test the configuration contract at the launch boundary**.

Environment variables are process inputs. Shells, schedulers, container runtimes, PowerShell, CMD, and applications can all supply or alter these values. Therefore, a solid configuration test suite must distinguish **absent (unset)**, **present-empty**, **whitespace-only**, **wrong type**, **out-of-range**, **conflicting with another variable**, and **valid**; while observing failures through exit codes and stderr without leaking secrets.

This lesson belongs to the **Testing** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module: mastering shells, paths, quoting, environment variables, pipelines, exit codes, scripting, process management, and safe automation; comparing Bash/POSIX shells with PowerShell/CMD. The content spans from configuration contracts and variable reading in each shell to building test matrices, testing isolated processes, failing fast, simulating CI/SSH/containers, and protecting secrets.

> **Safety:** Examples use dummy values (`demo-only`, `example.invalid`) and require no real tokens. Never dump the entire environment, never modify system `PATH`, User/Machine environments, registry, or profiles, and never test against production services. Sections with file-creation commands apply only to test workspaces you own; no network connections or real secret access are needed in this lesson.

## 1. Why must `unset` and `empty` be treated as two separate cases?

For a variable named `APP_PORT`, examine this table:

| State | Example representation | Business question |
| --- | --- | --- |
| **Absent (unset/missing)** | Process has no `APP_PORT` key. | Is a default allowed, or must missing be reported? |
| **Present-empty** | Key `APP_PORT` has value `""`. | Did the operator intentionally disable it or mistype? |
| **Whitespace-only (blank)** | `"   "` or tabs only. | Should it trim, or reject as invalid format? |
| **Wrong-type value** | `"eight"` for a port number. | How is it caught before opening a socket? |
| **Out-of-range value** | `"70000"` for a TCP port. | At which configuration layer must it be rejected? |
| **Ambiguous value** | `"08"`, `"true "`, `"yes"` | Normalize or require exact syntax? |
| **Valid value** | `"8080"` | Test actual usage, not just parsing. |
| **Conflicting** | `USE_TLS=true` without cert path. | How are cross-field constraints checked? |

For many settings, **missing permits a default while empty must trigger an error**. However, that is a **design decision**, not a universal rule for every variable. For instance, an optional `HTTP_PROXY` might use an empty string to disable proxying intentionally, whereas an empty `API_TOKEN` must be rejected.

### 1.1. "Key exists" does not mean "usable"

A system may provide `API_TOKEN=`, which is not a valid token. `APP_PORT=0` might be valid if an app requests an ephemeral OS-assigned port, yet invalid if the app mandates a fixed port in `1–65535`.

**Tests must derive from each variable's specific contract**, rather than forcing one generic `if value` check onto all configuration fields.

## 2. Separating tests from config reading to execution

```mermaid
flowchart TD
    A["Launcher / CI / scheduler / container"] --> B["Process environment + CLI args + config files"]
    B --> C["Presence: does key exist?"]
    C --> D["Required / optional / default policy"]
    D --> E["Parse type, normalize per rules"]
    E --> F["Check domain range, paths, cross-field constraints"]
    F --> G["Produce validated config, immutable if possible"]
    G --> H["Application invokes native tools, I/O, network"]
    I["Test matrix + exit code + stderr"] --> C
    I --> F
```

Layers to separate:

1. **Sources**: environment, file, command line, secret store, defaults.
2. **Precedence**: which source wins when multiple supply the same key.
3. **Presence**: whether the key exists.
4. **Syntax**: does the string match the expected shape (number, boolean, enum, URL...)?
5. **Semantics**: is the value within range and consistent with other variables?
6. **Validation effect**: are errors reported before any side effects occur?
7. **Runtime outcome**: exit code, stdout/stderr, artifacts, resource lifecycle.

String-comparison unit tests alone do not replace running the application in a sandbox with real configuration. Conversely, end-to-end tests cannot pinpoint causes cleanly without unit tests for the config parser.

## 3. Write the "contract" before writing `if` statements

Consider a hypothetical job with these variables:

| Variable | Requirement | Missing policy | Empty/blank policy | Type and domain |
| --- | --- | --- | --- | --- |
| `APP_PORT` | Required | Error `missing`. | Error `invalid`. | ASCII decimal integer from 1 to 65535; no leading zeros. |
| `APP_TOKEN` | Required | Error `missing`. | Error `invalid`. | String with at least one non-whitespace char; never log value. |
| `APP_MODE` | Optional | Defaults to `dev`. | Defaults to `dev` per **this design**. | One of `dev`, `test`, `prod`. |
| `APP_DEBUG` | Optional | Defaults to `false`. | **Error**, not equated with missing. | Strictly lowercase `true` or `false`. |
| `TLS_CERT` | Conditional | Valid when TLS is off. | Error if TLS is enabled. | Path to a file from a trusted source. |
| `USE_TLS` | Optional | Defaults to `false`. | Error. | `true`/`false`. |

Other policies are equally valid if defined consistently. For instance, an API may accept `"TRUE"` after case normalization; tests must then verify `"TRUE"` succeeds. Never write a spec saying "lowercase only" while the implementation silently accepts `"TRUE"`.

### 3.1. Schemas should describe more than data types

For each variable, document:

- Canonical name, source, and who is authorized to set it.
- Required vs. optional.
- How unset, empty, and whitespace are distinguished.
- Default value: **when** it applies, not just what it is.
- Under which locale parsing, normalization, and validation occur.
- Ranges and constraints relative to other variables.
- Error handling, exit codes, and non-leaking messages.
- Whether it can reload mid-session or applies only at startup.
- Override rules across CLI/config/env/secret providers.

**The test matrix is the executable representation of this policy.**

## 4. POSIX shell: checking variable presence with parameter expansion

In POSIX-compatible shells, parameter expansion forms distinguish unset from present-empty.

```sh
# Example for a test shell only; do not modify outside environments.
unset DEMO_VALUE
printf 'unset flag=%s\n' "${DEMO_VALUE+x}"
DEMO_VALUE=
printf 'empty flag=%s\n' "${DEMO_VALUE+x}"
```

Logical result:

```text
Unset:       ${DEMO_VALUE+x} -> ""
Present:     ${DEMO_VALUE+x} -> "x"
```

In `${VAR+word}`, `word` is substituted if the variable is **set**, even when empty. `word` is simply a marker chosen by the test.

### 4.1. Table of the four key expansion forms

| Expansion | Variable unset | Variable set but empty | Variable set nonempty |
| --- | --- | --- | --- |
| `${VAR-word}` | `word` | `""` | Value |
| `${VAR:-word}` | `word` | `word` | Value |
| `${VAR+word}` | `""` | `word` | `word` |
| `${VAR:+word}` | `""` | `""` | `word` |

The colon `:` determines whether **empty** is treated like **unset** when applying the operation. That is a major contractual difference, not decorative syntax.

### 4.2. A usable `if` check in POSIX shell

```sh
if [ "${APP_PORT+x}" != x ]; then
    printf '%s\n' 'APP_PORT is missing' >&2
elif [ -z "$APP_PORT" ]; then
    printf '%s\n' 'APP_PORT is present but empty' >&2
else
    printf '%s\n' 'APP_PORT has a value' >&2
fi
```

Once the first branch confirms presence, `"$APP_PORT"` can be referenced without accidentally expanding an unset variable. When `set -u` is active, this check order becomes critical.

## 5. Bash and POSIX `set -u`: helpful, but not validation

In supporting Bash/POSIX shells, `set -u` (`nounset`) flags expansion of undeclared variables in certain contexts.

```sh
set -u

# Avoid when VAR might be unset:
# printf '%s\n' "$APP_PORT"

# Safe reads for classification:
printf 'value or empty=%s\n' "${APP_PORT-}"
printf 'present marker=%s\n' "${APP_PORT+x}"
```

`set -u` only catches **certain accesses to unset variables**. It does not validate:

- Empty string values.
- Whitespace-only strings.
- Numeric validity.
- Boolean `"false"` vs. `"true"`.
- Path existence or permissions.
- Whether secrets leak in logs.

### 5.1. `${VAR:?message}` can abort the script

In noninteractive shell scripts, an expansion like:

```sh
# DO NOT run in a session carrying important data:
# : "${APP_PORT:?APP_PORT is required and must not be empty}"
```

prints diagnostics and forces a noninteractive shell to exit immediately if unset/empty. This is a valid fail-fast choice in a **script entrypoint** designed for it; avoid putting it arbitrarily inside library files `source`d by other shells.

### 5.2. `${VAR?message}` vs. `${VAR:?message}`

- `${VAR?message}` errors when the variable is **unset**.
- `${VAR:?message}` errors when the variable is **unset or empty**.

Neither replaces domain validation. `APP_PORT=abc` still passes both if you only check non-emptiness.

## 6. Empty and whitespace are distinct states

POSIX shell test:

```sh
value='   '
[ -z "$value" ] && printf '%s\n' empty || printf '%s\n' nonempty
```

Result: `nonempty`, because `"   "` has length greater than zero.

### 6.1. Checking whitespace-only per policy

In POSIX `case`, you can check whether a string contains at least one character outside the current locale's whitespace class:

```sh
case "$value" in
    *[![:space:]]*)
        printf '%s\n' 'Contains non-whitespace'
        ;;
    *)
        printf '%s\n' 'Empty or only locale whitespace'
        ;;
esac
```

`[:space:]` depends on locale/implementation: **do not assume** it recognizes all Unicode whitespace identically to .NET. When strictness matters, define an explicit policy (ASCII spaces/tabs/newlines or Unicode whitespace) and test those exact code points.

### 6.2. Do not trim every variable by default

For `APP_TOKEN`, a space could be a **significant** character in a specific credential format; the same applies to URLs/paths. A system may need to reject leading/trailing spaces rather than silently deleting them.

Trimming is a **data transformation**: it must live in the contract, not act as a blanket error-hiding step.

## 7. String booleans: `"false"` is still a non-empty string

A classic Bash trap:

```sh
APP_DEBUG=false

if [ -n "$APP_DEBUG" ]; then
    printf '%s\n' 'This branch runs: value is nonempty'
fi
```

`[ -n "$APP_DEBUG" ]` checks string length only, not boolean meaning. `"false"` is a **nonempty value**, not script-level logical false.

Better:

```sh
case "${APP_DEBUG-false}" in
    true)  debug_enabled=yes ;;
    false) debug_enabled=no ;;
    *) printf '%s\n' 'Invalid APP_DEBUG' >&2; exit 64 ;;
esac
```

Here `${APP_DEBUG-false}` defaults **only when unset**, so `APP_DEBUG=` enters the invalid branch. Exit code 64 is simply **this sample application's convention** for usage/config errors, not a mandatory code for all shells.

### 7.1. Should `0`/`1`/`yes`/`no` be accepted?

It depends on the contract. If `"TRUE"`, `"1"`, or `"yes"` are permitted, normalize and test all of them. Avoid having different components parse booleans against different string sets, especially for security settings like `ALLOW_INSECURE=false`.

## 8. Numeric checks: validate digits before arithmetic

The shell environment supplies **strings**, not typed integers. For `APP_PORT`, possible inputs include:

```text
8080
0
00080
-1
+8080
65536
1e3
 8080
"8080 "
very long value
```

### 8.1. Why is `$(( APP_PORT ))` dangerous on unvalidated input?

In many shells, arithmetic expansion has its own grammar; in Bash, numbers starting with `0` are normally parsed as octal in arithmetic context. `08` can trigger an error instead of evaluating to eight.

Untrusted input should never go straight into an arithmetic expression capable of complex evaluation.

### 8.2. Safer validation flow for ports

1. Distinguish missing/empty.
2. Verify **ASCII digits only**.
3. Enforce leading-zero rules.
4. Bound string length before conversion/comparison.
5. Check range `1–65535`.
6. Only then use it as a numeric/port value.

`case` example:

```sh
case "$APP_PORT" in
    '' | *[!0-9]* | 0*)
        printf '%s\n' 'APP_PORT must be decimal ASCII without leading zero' >&2
        exit 64
        ;;
esac

if [ "${#APP_PORT}" -gt 5 ]; then
    printf '%s\n' 'APP_PORT too long' >&2
    exit 64
fi

if [ "$APP_PORT" -gt 65535 ]; then
    printf '%s\n' 'APP_PORT out of range' >&2
    exit 64
fi
```

Because empty, zero/leading-zero, non-digits, and strings longer than five characters were already excluded, decimal comparison in this small domain avoids many data-interpretation bugs.

### 8.3. "Port 0" may be valid in other systems

Some test servers use port 0 to ask the OS to pick an ephemeral port. However, our sample contract **rejects 0** because the job requires an explicit port. Never copy this range blindly without checking the use case.

## 9. Enums and invalid values

For `APP_MODE`, assume the contract:

```text
dev
test
prod
```

A POSIX shell validator:

```sh
mode=${APP_MODE:-dev}

case "$mode" in
    dev | test | prod)
        ;;
    *)
        printf '%s\n' 'APP_MODE must be dev, test, or prod' >&2
        exit 64
        ;;
esac
```

In this example, missing and empty **both become `dev`**, because `:-` is used. However, `"DEV"`, `"dev "`, or `"staging"` must be rejected.

### 9.1. Do not silently fall back on invalid values

Flawed design:

```sh
# Avoid if invalid config must report an error:
# case "$APP_MODE" in dev|test|prod) ;; *) APP_MODE=dev ;; esac
```

That turns a production config typo into the `dev` environment, potentially causing dangerous side effects. **Defaulting on missing** is different from **masking invalid values**.

## 10. Complete POSIX shell validator example

The example below only **checks the environment and prints non-sensitive metadata**, opening no network ports, writing no files, and using no real tokens. Learners may save it as `validate-config.sh` in their test workspace.

```sh
#!/bin/sh
set -eu

fail() {
    category=$1
    message=$2
    printf 'CONFIG_ERROR[%s]: %s\n' "$category" "$message" >&2
    exit 64
}

# 1. Required APP_PORT: distinguish missing from empty.
if [ "${APP_PORT+x}" != x ]; then
    fail missing 'APP_PORT is required'
fi

case "$APP_PORT" in
    '' | *[!0-9]* | 0*)
        fail invalid 'APP_PORT must be decimal ASCII without a leading zero'
        ;;
esac

if [ "${#APP_PORT}" -gt 5 ]; then
    fail invalid 'APP_PORT must have at most five digits'
fi

if [ "$APP_PORT" -gt 65535 ]; then
    fail invalid 'APP_PORT must be between 1 and 65535'
fi

# 2. APP_MODE: missing/empty => default dev.
mode=${APP_MODE:-dev}

case "$mode" in
    dev | test | prod) ;;
    *) fail invalid 'APP_MODE must be dev, test, or prod' ;;
esac

# 3. APP_DEBUG: only missing uses default.
debug=${APP_DEBUG-false}

case "$debug" in
    true | false) ;;
    *) fail invalid 'APP_DEBUG must be true or false' ;;
esac

# 4. Required APP_TOKEN: never print value in error or success.
if [ "${APP_TOKEN+x}" != x ]; then
    fail missing 'APP_TOKEN is required'
fi

case "$APP_TOKEN" in
    *[![:space:]]*) ;;
    *) fail invalid 'APP_TOKEN must not be empty or blank' ;;
esac

# Only reach here once configuration is valid.
printf 'CONFIG_OK mode=%s port=%s debug=%s\n' "$mode" "$APP_PORT" "$debug"
```

### 10.1. Key organizational points

- `set -u` catches unexpected unset references; every access to required variables happens **after presence checks**.
- `set -e` is an aid, **not a substitute** for checking return codes across all control-flow contexts.
- `fail` writes to **stderr**, exits with 64 per the lesson contract, and never prints the token.
- The validator never calls `eval`, `source` on user files, or network I/O.
- Invalid cases fail **before** the application creates resources.
- `APP_MODE` and `APP_DEBUG` deliberately have different empty policies to practice distinguishing `:-` from `-`.

### 10.2. Limitations and additions for real production

- `[:space:]` is locale-dependent; define Unicode whitespace explicitly if required.
- Tokens with newlines or other control characters may require dedicated rules.
- Exit code 64 should be documented in CLI docs; not every app chooses that code.
- Do not test this validator with real secrets on shared CI runners; examples use `APP_TOKEN=demo-only`.
- After validation, values can still be mutated if the script overwrites variables; keep config state clear and avoid mixing sources.
- Integration tests are still needed for real port binding, permissions, and side effects.

## 11. Test matrix for the POSIX sample

| Case | `APP_PORT` | `APP_TOKEN` | `APP_MODE` | `APP_DEBUG` | Expected |
| --- | --- | --- | --- | --- | --- |
| T01 | Unset | Unset | Unset | Unset | Code 64, missing `APP_PORT`. |
| T02 | `""` | `demo-only` | Unset | Unset | Code 64, invalid `APP_PORT`. |
| T03 | `"   "` | `demo-only` | Unset | Unset | Code 64, invalid `APP_PORT`. |
| T04 | `"08"` | `demo-only` | Unset | Unset | Code 64, leading zero. |
| T05 | `"65536"` | `demo-only` | Unset | Unset | Code 64, out of range. |
| T06 | `"1e3"` | `demo-only` | Unset | Unset | Code 64, not decimal ASCII. |
| T07 | `"8080"` | Unset | Unset | Unset | Code 64, missing token. |
| T08 | `"8080"` | `""` | Unset | Unset | Code 64, invalid token. |
| T09 | `"8080"` | `"   "` | Unset | Unset | Code 64, blank token. |
| T10 | `"8080"` | `demo-only` | `""` | Unset | Code 0, mode `dev`. |
| T11 | `"8080"` | `demo-only` | `"staging"` | Unset | Code 64, invalid mode. |
| T12 | `"8080"` | `demo-only` | Unset | `""` | Code 64, invalid debug. |
| T13 | `"8080"` | `demo-only` | `prod` | `false` | Code 0. |
| T14 | `"1"` | `demo-only` | `test` | `true` | Code 0, lower boundary. |
| T15 | `"65535"` | `demo-only` | `prod` | `false` | Code 0, upper boundary. |

**Why test both T10 and T12?** Because optional variables do not mean all empty strings behave alike. The contract defaults `APP_MODE` when empty, while `APP_DEBUG` defaults only when missing.

### 11.1. The matrix needs negative tests

Testing only the happy path `APP_PORT=8080` misses common bugs like missing secrets in cron, empties from YAML interpolation, or port `"08"`. For validation code, **invalid input coverage is central**.

## 12. Test environments in child processes to keep the parent shell clean

Environment variables belong to the **process environment**; children normally receive a snapshot from the parent per launcher/OS semantics. Therefore, good tests spawn children with an intentional environment.

On a Linux sandbox with `/usr/bin/env`, `/bin/sh`, and the demo script, an illustrative command:

```sh
# Run in a test workspace; makes no calls to real services.
# "demo-only" is not a secret.
# /usr/bin/env -i PATH=/usr/bin:/bin \
#   APP_PORT=8080 APP_TOKEN=demo-only APP_MODE=test \
#   /bin/sh ./validate-config.sh
```

`env -i` is widespread on GNU/BSD systems, yet **do not assume every POSIX image supports it**. `/usr/bin/env` and `/bin/sh` are simply examples for a suitable Linux test image; verify paths before running.

### 12.1. What does `env -i` help with?

It launches the child with a specified environment instead of inheriting variables like `BASH_ENV`, `PYTHONPATH`, proxies, tokens, or the terminal's `PATH`.

However, it does not change UID, filesystem permissions, CWD, kernel namespaces, network access, or script contents. **An empty environment is not a sandbox.**

### 12.2. Why pass a minimal `PATH` in tests?

Some tools/helpers look up executables via `PATH`. If `env -i` wipes `PATH` and the script invokes a utility by bare name, tests fail because the environment differs too much from production.

Use a **trusted, minimal `PATH` fitting the test image**, rather than copying the entire host `PATH` blindly into tests.

### 12.3. To test missing, genuinely omit the key

Writing `APP_PORT=` creates a **present-empty** variable in `env` on supporting platforms. Do not treat that as an unset test.

## 13. Minimal POSIX test runner checking exit codes

Once `validate-config.sh` is saved in a Linux test workspace, a runner can spawn child processes and check exit statuses:

```sh
#!/bin/sh
set -u

script=./validate-config.sh
env_bin=/usr/bin/env
shell_bin=/bin/sh

run_case() {
    name=$1
    expected=$2
    shift 2

    if output=$("$@" 2>&1); then
        actual=0
    else
        actual=$?
    fi

    if [ "$actual" -ne "$expected" ]; then
        printf 'FAIL %s expected=%s got=%s\n' \
            "$name" "$expected" "$actual" >&2
        return 1
    fi

    printf 'PASS %s exit=%s\n' "$name" "$actual"
}

run_case 'missing-port' 64 \
    "$env_bin" -i PATH=/usr/bin:/bin \
    "$shell_bin" "$script"

run_case 'empty-port' 64 \
    "$env_bin" -i PATH=/usr/bin:/bin \
    APP_PORT= APP_TOKEN=demo-only \
    "$shell_bin" "$script"

run_case 'blank-token' 64 \
    "$env_bin" -i PATH=/usr/bin:/bin \
    APP_PORT=8080 'APP_TOKEN=   ' \
    "$shell_bin" "$script"

run_case 'bad-mode' 64 \
    "$env_bin" -i PATH=/usr/bin:/bin \
    APP_PORT=8080 APP_TOKEN=demo-only APP_MODE=staging \
    "$shell_bin" "$script"

run_case 'empty-debug' 64 \
    "$env_bin" -i PATH=/usr/bin:/bin \
    APP_PORT=8080 APP_TOKEN=demo-only APP_DEBUG= \
    "$shell_bin" "$script"

run_case 'valid-defaults' 0 \
    "$env_bin" -i PATH=/usr/bin:/bin \
    APP_PORT=8080 APP_TOKEN=demo-only \
    "$shell_bin" "$script"

run_case 'valid-boundary' 0 \
    "$env_bin" -i PATH=/usr/bin:/bin \
    APP_PORT=65535 APP_TOKEN=demo-only APP_MODE=prod APP_DEBUG=false \
    "$shell_bin" "$script"
```

### 13.1. Understanding and limits of the runner

- The runner uses dummy values and does not mutate the parent environment.
- `if output=$(...)` captures status **without `set -e` aborting the test** when the child intentionally returns nonzero.
- The `output` variable captures text temporarily without printing it by default, preventing token/config leaks.
- This minimal version checks only **exit status**; production suites must also assert stderr/stdout/error codes and zero side effects.
- If a case fails, `return 1` from a function does not automatically fail the whole runner in every shell context when `-e` is off: track a failure counter or exit explicitly.

### 13.2. Runner results are not a security certificate

`env -i` still executes the script from CWD on the filesystem you granted. Never use it as a "sandbox for untrusted PR code". The process still has network/file access per its UID. For untrusted inputs, use an isolated runner/container with least privilege.

## 14. Designing the runner to return the right status without hiding FAILs

Add a failure accumulator in the **parent shell**:

```sh
failures=0

if run_case 'missing-port' 64 \
    "$env_bin" -i PATH=/usr/bin:/bin "$shell_bin" "$script"
then
    :
else
    failures=$((failures + 1))
fi

if run_case 'valid-defaults' 0 \
    "$env_bin" -i PATH=/usr/bin:/bin \
    APP_PORT=8080 APP_TOKEN=demo-only "$shell_bin" "$script"
then
    :
else
    failures=$((failures + 1))
fi

if [ "$failures" -ne 0 ]; then
    printf 'Test failures: %s\n' "$failures" >&2
    exit 1
fi

printf '%s\n' 'All selected tests passed'
```

This is a **snippet extending the runner in Section 13**, not a standalone file because it uses `run_case`, `env_bin`, `shell_bin`, and `script` defined there. In a complete runner, every case must increment the failure count.

### 14.1. Do not equate exit code 64 with the right error

A script could fail with code 64 for **the wrong reason** and still make a status-only test PASS. A rigorous suite also verifies:

- Code 64 **and** exact `CONFIG_ERROR[missing]` or `CONFIG_ERROR[invalid]`.
- Stderr names the variable **without printing the token**.
- Stdout is empty when validation fails.
- No network connections, artifacts, or external tool calls occur after validation fails.
- Success paths return 0 with the exact output schema.

In CI, use a test framework or helper capable of capturing **stdout and stderr separately** when this distinction matters.

## 15. Testing validation order and side effects

A program might emit the right `CONFIG_ERROR` yet **already have created files or made network calls** beforehand. That is still a bug.

```mermaid
flowchart TD
    A["Receive environment"] --> B["Parse + validate all inputs"]
    B --> C{"Valid?"}
    C -->|"No"| D["Stderr: safe error code, exit nonzero"]
    C -->|"Yes"| E["Prepare resources"]
    E --> F["Execute work"]
    F --> G["Cleanup and exit status"]
```

### 15.1. Testing "fail before side effects"

In a demo environment, design a stub executable that records **whether it was called**. Invalid cases must never invoke that stub.

Never test by actually deleting files, sending emails, or touching production databases. Use a temporary directory/fixture or fake service and assert **the invocation count**.

### 15.2. Do not test values alone

An invalid config might cause a script to hang waiting for a prompt, switch to debug mode, or silently fall back. The contract must cover **time to fail, exit status, and scope of actions**.

## 16. `set -e`, pipelines, and expected-failure tests

Bash/POSIX `set -e` does not simply mean "every nonzero command exits immediately" in all contexts. `if`, `while`, `&&`, `||`, pipelines, and command substitutions all have specific rules and exceptions.

Example negative test:

```sh
if /bin/sh ./validate-config.sh; then
    printf '%s\n' 'Unexpected success' >&2
    exit 1
else
    status=$?
    printf 'Received expected failure? status=%s\n' "$status"
fi
```

This is right for **control flow**: nonzero is expected for invalid tests. However, if the parent environment happens to hold valid `APP_PORT`/`APP_TOKEN`, the child may unexpectedly succeed. Always supply an isolated environment in tests.

### 16.1. Pipelines can mask error codes

```sh
# DO NOT use to verify a script's exit code:
# sh ./validate-config.sh | cat
```

In a standard POSIX pipeline, the pipeline status normally reflects the last command, so `cat` succeeding masks child validation failures. Bash provides `pipefail`, though POSIX `sh` is not required to have it.

**Capture the command under test's status first**, then format output; or use a framework with built-in stream capture.

### 16.2. Never use `|| true` in assertions

```sh
# Bad pattern if errors are not checked:
# sh ./validate-config.sh || true
```

It can turn CI green even when validation fails. For negative tests, **compare against the expected status** instead of forcing zero.

## 17. Testing stdout, stderr, and structured error messages

An example output contract:

| Outcome | Stdout | Stderr | Exit |
| --- | --- | --- | --- |
| Valid config | `CONFIG_OK ...` or business output. | No config errors. | 0. |
| Missing variable | Empty. | `CONFIG_ERROR[missing]: APP_PORT ...` | 64. |
| Invalid format | Empty. | `CONFIG_ERROR[invalid]: APP_PORT ...` | 64. |
| Missing dependency | Empty or per policy. | `DEPENDENCY_ERROR ...` | Distinct defined code. |
| Runtime app error | Per protocol. | `RUNTIME_ERROR ...` | Distinct nonzero. |

### 17.1. Never print secrets in errors

Wrong:

```sh
# DO NOT do this:
# printf 'Invalid API_TOKEN=%s\n' "$API_TOKEN" >&2
```

Better:

```sh
printf '%s\n' 'CONFIG_ERROR[invalid]: APP_TOKEN format invalid' >&2
```

Do not habitually log hashes of secrets either: hashes allow offline guessing for weak or low-entropy tokens and remain sensitive under most policies. Log only **field name, category, and non-sensitive context IDs**.

### 17.2. Same error class should emit a stable identifier

If CI parsers rely on error codes, separate the **machine-readable identifier** from human-readable prose. Localization may change descriptive text without breaking `CONFIG_ERROR[invalid]`.

## 18. Testing missing variables is not testing empty strings

How to create a missing-variable test in a test shell:

```sh
(
    unset APP_PORT
    printf 'APP_PORT present marker=<%s>\n' "${APP_PORT+x}"
)
```

How to create a present-empty test:

```sh
(
    APP_PORT=
    export APP_PORT
    printf 'APP_PORT present marker=<%s> length=%s\n' \
        "${APP_PORT+x}" "${#APP_PORT}"
)
```

Parentheses `(...)` run a subshell in POSIX shells, avoiding directly mutating the parent environment. Still, **a subshell inherits much state** from the parent; when you need strict isolation from dangerous variables, spawn a child process with a minimal environment.

### 18.1. `unset` is not equivalent to `$null` across all platforms

In Unix process environments, a key can be absent or hold an empty string. Windows environment APIs, CMD, and PowerShell editions handle empty assignments differently. Tests must reflect **what the target launcher/OS can actually represent**, not assume identical syntax means identical behavior.

## 19. Bash `${VAR-}` vs. `${VAR:-}` when testing defaults

A quick test table:

```sh
unset X
printf 'unset with minus: <%s>\n' "${X-default}"
printf 'unset with colon-minus: <%s>\n' "${X:-default}"

X=
printf 'empty with minus: <%s>\n' "${X-default}"
printf 'empty with colon-minus: <%s>\n' "${X:-default}"

X=value
printf 'value with minus: <%s>\n' "${X-default}"
printf 'value with colon-minus: <%s>\n' "${X:-default}"
```

Expected:

```text
unset:   minus=default, colon-minus=default
empty:   minus="",      colon-minus=default
value:   minus=value,   colon-minus=value
```

### 19.1. Let the contract decide

- Optional mode: if policy says empty means default, `${APP_MODE:-dev}`.
- Optional debug: if empty must error, `${APP_DEBUG-false}` then validate.
- Required token: no default; classify missing vs. invalid.
- Required path: may need to distinguish empty ("disable path") from error.

If you apply defaults before validating, you **lose the signal that the user explicitly supplied an empty value**. Apply defaults only per the defined policy.

## 20. PowerShell: checking `$null`, `''`, and whitespace

PowerShell uses .NET strings; common checks include:

```powershell
$missingLike = $null
$emptyValue = ''
$blankValue = '   '
$normalValue = 'ok'

[string]::IsNullOrEmpty($missingLike)       # True
[string]::IsNullOrEmpty($emptyValue)        # True
[string]::IsNullOrEmpty($blankValue)        # False

[string]::IsNullOrWhiteSpace($missingLike)  # True
[string]::IsNullOrWhiteSpace($emptyValue)   # True
[string]::IsNullOrWhiteSpace($blankValue)   # True
[string]::IsNullOrWhiteSpace($normalValue)  # False
```

### 20.1. The string `"false"` is not Boolean False

In PowerShell, casting a non-empty string to `[bool]` normally yields `True`, including `"false"`:

```powershell
[bool]'false'  # True
```

**Never use** `if ($env:APP_DEBUG) { ... }` to evaluate a text-based boolean environment variable. Parse exact values per policy.

### 20.2. PowerShell 5.1/7 and empty environment variables

In older PowerShell versions, assigning `$env:NAME = ''` can remove the variable. PowerShell 7.5 added updated behavior supporting empty values via the environment provider/assignment.

Therefore, if tests must distinguish **env key absent** from **env key present-empty**, document **the PowerShell version, OS, and launcher**, and inspect the actual state inside a child process. Never claim an empty-assignment snippet runs identically on Windows PowerShell 5.1 and PowerShell 7.5.

## 21. PowerShell environment provider: having a key does not mean a valid value

Reading in PowerShell:

```powershell
Get-Item -LiteralPath 'Env:APP_PORT' -ErrorAction SilentlyContinue
```

can inspect an environment item in supporting engines/contexts. Never log the `APP_TOKEN` value in CI.

### 21.1. When strict presence detection is required

`Get-Item Env:NAME` results depend on PowerShell edition/version when a variable is set to empty. When tests require strict presence detection, use an API with clear semantics on **the target runtime** (such as `[Environment]::GetEnvironmentVariables('Process')` and checking keys), then verify in a **child process**; never assume one read method behaves identically across every version/OS.

### 21.2. `Get-Item` is observation, not validation

A variable with key `APP_PORT` and value `70000` is still invalid. Perform parsing and domain checks at the configuration layer.

## 22. PowerShell 7+ validation script

The sample below can be saved as `Validate-Config.ps1` in a test workspace. It performs no network or file operations, uses a dummy token, and prints only non-sensitive fields. PowerShell 7+ is chosen as the baseline to avoid Windows PowerShell 5.1 ambiguities.

```powershell
#requires -Version 7.0

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

try {
    $portText = $env:APP_PORT

    if ([string]::IsNullOrWhiteSpace($portText)) {
        throw 'APP_PORT is required and must not be blank'
    }

    # Accept only ASCII decimal, 1..5 digits, no leading zero.
    if ($portText -cnotmatch '\A[1-9][0-9]{0,4}\z') {
        throw 'APP_PORT must be decimal ASCII without a leading zero'
    }

    $port = [int]::Parse(
        $portText,
        [Globalization.CultureInfo]::InvariantCulture
    )

    if ($port -gt 65535) {
        throw 'APP_PORT must not exceed 65535'
    }

    $mode = $env:APP_MODE
    if ([string]::IsNullOrEmpty($mode)) {
        $mode = 'dev'
    }

    if ($mode -cnotin @('dev', 'test', 'prod')) {
        throw 'APP_MODE must be dev, test, or prod'
    }

    $debugText = $env:APP_DEBUG
    if ($null -eq $debugText) {
        $debugText = 'false'
    }

    if ($debugText -cnotin @('true', 'false')) {
        throw 'APP_DEBUG must be true or false'
    }

    if ([string]::IsNullOrWhiteSpace($env:APP_TOKEN)) {
        throw 'APP_TOKEN is required and must not be blank'
    }

    # Never log token or print the entire environment.
    'CONFIG_OK mode={0} port={1} debug={2}' -f `
        $mode, $port, $debugText

    exit 0
}
catch {
    # Avoid Write-Error inside catch when ErrorActionPreference='Stop',
    # so a second terminating error does not mask the exit status.
    [Console]::Error.WriteLine('CONFIG_ERROR[invalid]: ' + $_.Exception.Message)
    exit 64
}
```

### 22.1. Differences from the POSIX version

- The PowerShell sample **collapses missing/empty/blank** `APP_PORT` into an invalid error; the POSIX sample separates `missing` and `invalid`.
- The PowerShell sample defaults `APP_DEBUG` only if `$null`; PowerShell versions represent empty variables differently, so tests must specify the engine.
- .NET `[string]::IsNullOrWhiteSpace` uses broader Unicode whitespace semantics than locale-dependent POSIX `[:space:]`.
- The code uses ASCII `[0-9]` regex rather than `\d`, which can match Unicode digits.

The two implementations share the **core business contract**, yet are not guaranteed identical across every error category. If a system requires a unified error schema, standardize both the validator and contract.

### 22.2. Why use `-cnotin`?

PowerShell string comparisons are case-insensitive by default. Because our example policy requires lowercase `dev`/`test`/`prod`, use case-sensitive operators.

### 22.3. Test both stdout and stderr

`[Console]::Error.WriteLine` does not print the token. When testing with Pester or another framework, assert exit code, error category, and **the absence of the dummy token string** across both stdout and stderr.

## 23. PowerShell: isolating environment changes with child processes

In an interactive PowerShell session, you can set and restore variables in a scope; however, if tests must distinguish absent vs. present-empty keys, the parent environment can taint tests and some versions do not preserve empties.

Preferred design:

1. Spawn a **child `pwsh`** with an explicitly constructed environment.
2. The child runs the validator and reports status.
3. The parent verifies status and outputs.
4. Never use real tokens.
5. Separate `unset` and `''` cases only on platforms/runtimes capable of representing both states cleanly.

### 23.1. .NET `ProcessStartInfo.Environment` in PowerShell 7+

An application or test harness can spawn processes via `.NET ProcessStartInfo`, using a dedicated environment dictionary and proper argument APIs. Test Windows vs. Unix runtimes, `ArgumentList` quoting, and empty key/value support on each target version.

**Do not build a command string and run `Invoke-Expression` just to pass `APP_PORT=`.**

### 23.2. Testing one child session does not prove parent parity

Depending on process creation, `PATH`, working directory, profile loading, `PSModulePath`, and modules can differ. If the real job runs from Task Scheduler/CI, replicate that exact launcher instead of running `pwsh` only from a personal terminal.

## 24. Pester: structuring PowerShell test cases deliberately

Pester is a widely used PowerShell testing framework, though **not guaranteed preinstalled in every image/version**. When a trusted Pester installation is available, organize cases like:

```powershell
# Pseudocode test spec, not a complete copy-and-run Pester suite.
Describe 'configuration validation' {
    It 'rejects missing APP_PORT' {
        # Spawn child with APP_PORT omitted.
        # Assert nonzero status and safe stderr.
    }

    It 'rejects blank APP_TOKEN without printing its value' {
        # Spawn child with dummy whitespace token.
        # Assert error category.
    }

    It 'accepts boundary APP_PORT=65535' {
        # Spawn child with all required values supplied.
        # Assert exit 0 and CONFIG_OK.
    }
}
```

### 24.1. Why spawn children instead of mutating `$env:` in the same runspace?

- Prevents state leakage between cases.
- Tests actual startup and CLI invocation.
- Observes real process exit codes and streams.
- Avoids full dependence on environment provider behavior during empty assignments.
- Eliminates the risk of one test altering `PATH`/`PSModulePath` for the entire suite.

Pure parser functions can still be unit-tested inside the same runspace; however, **environment-boundary integration tests** must exercise real process environments.

## 25. CMD: `if defined` and limits on distinguishing empty

In CMD, people often write:

```bat
if defined APP_PORT (
    echo APP_PORT exists as a nonempty variable in this CMD context
) else (
    echo APP_PORT missing or empty
)
```

Traditional CMD lacks a portable syntax equivalent to Unix `NAME=` for keeping `NAME` bound to an empty string: `set "NAME="` typically **deletes the variable**.

### 25.1. Why CMD tests should not be equated with POSIX tests

POSIX environments can hold present-empty keys; CMD's `if defined` effectively collapses missing and empty to false in that CMD process context.

If a pipeline must strictly distinguish them, use a **launcher/API and test runner** that supports those states or document that CMD collapses both at its boundary.

### 25.2. `setlocal` scopes batch environment changes

```bat
@echo off
setlocal DisableDelayedExpansion

if not defined APP_PORT (
    1>&2 echo CONFIG_ERROR: APP_PORT missing or empty
    exit /b 64
)

if not defined APP_TOKEN (
    1>&2 echo CONFIG_ERROR: APP_TOKEN missing or empty
    exit /b 64
)

echo Required keys are present; value validation still required
exit /b 0
```

This snippet **performs no value validation**. Before declaring pass, the application or another trusted validator must verify numeric ranges, whitespace, enums, and token contracts.

### 25.3. Never expand `%APP_TOKEN%` in messages

Never log raw `%APP_TOKEN%`. Beyond leaking secrets, when the batch parser handles values containing `"`, `&`, `|`, `%`, or `!`, interpolated strings can alter syntax depending on context.

## 26. CMD expansion in `(...)` blocks and delayed expansion

In CMD, `%VAR%` inside parenthesized blocks is typically expanded when CMD parses the block; when a variable changes inside the block, reads can still yield **the old value**.

```bat
rem Illustrative example of the phenomenon; no need to run on a real machine.
set "X=old"
(
    set "X=new"
    echo %X%
)
```

Using `!X!` with delayed expansion reads variables at execution time in appropriate contexts, yet `!` inside data can be stripped or interpreted by the parser. That creates both security and data-integrity hazards when handling arbitrary secrets or filenames.

### 26.1. When should validation move to another program?

When values contain quotes, metacharacters, Unicode, large numbers, or untrusted data, pure batch struggles to pass and parse them safely. CMD can act as a thin launcher with `if defined`, delegating validation to PowerShell or a trusted native binary.

**Never assemble a `cmd /c` command string from untrusted input** just to check variables.

## 27. `PATH` and `PSModulePath`: configuration that also needs testing

An empty `PATH` prevents scripts from locating executables. Yet a syntactically valid `PATH` can still contain an **untrusted directory** first, empty path elements, or relative entries.

Tests should cover:

- Missing vs. empty.
- Presence of required directories.
- OS-appropriate separators (`:` Unix, `;` Windows).
- Untrusted writable directory ahead of system tools?
- `.` or empty components causing CWD lookups in POSIX-like shells?
- Candidate executable resolving to the right trusted file?
- `PATH` differences between terminal and scheduler?

PowerShell `PSModulePath` locates **PowerShell modules**, not executable `PATH`. Finding a module does not guarantee it loads on Linux/macOS.

### 27.1. Never alter system-wide `PATH` in tests

Use process-scoped child environments. Tests may **intentionally drop `PATH`** to verify good error messages, but never do so in production jobs carrying secrets or side effects.

## 28. Testing file paths and config paths

A `DATA_DIR` variable set to `"./data"` may work on a laptop yet fail when cron runs from another CWD. `DATA_DIR=""` might accidentally point to CWD if the program joins paths poorly.

Cases to test:

| Input | What to test |
| --- | --- |
| Missing | Is there a trusted default directory? |
| Empty | Could it accidentally resolve to CWD? |
| `"   "` | Is it a three-space folder name or invalid? |
| Relative | Who controls CWD? |
| Absolute | Valid symlinks/reparse points and permissions? |
| Nonexistent | Is the app allowed to create it, and with what permissions? |
| File instead of directory | Does it report an accurate error? |
| Permission denied | Is it misreported as missing? |
| Unicode/case | How do Windows/Linux/macOS differ? |
| Path with `[` `]` `*` `?` | Does PowerShell use `-LiteralPath` when literal paths are intended? |

### 28.1. `Test-Path` is not a security boundary

Checking path existence before reopening invites races. For sensitive files, consider directory permissions, symbolic links, atomic open APIs, and ownership. Unit tests on path parsers do not prove files cannot be swapped between steps.

## 29. Negative numbers, huge numbers, and integer overflow

A validator that "just calls `int()`" can fail in uncontrolled ways:

- Negative numbers.
- Decimal fractions.
- Scientific notation.
- Strings with hundreds of thousands of digits.
- Numbers exceeding runtime integer bounds.
- Unicode digits when regex uses `\d`.
- Leading zeros triggering octal parsing in Bash arithmetic.
- Locale-specific digit separators.

Good tests cover **lower bound, upper bound, below bound, above bound, type mismatch, and resource-bounded oversized inputs**.

### 29.1. Do not run extreme load tests on shared runners

A multi-gigabyte string can exhaust RAM/logs and stall CI. Pick realistic bounds (e.g., 100 or 1,000 characters) matching max config limits, and measure time to fail inside a sandbox.

### 29.2. ASCII digit regexes

If the port contract specifies ASCII decimal, use `[0-9]` with `\A...\z` anchors in .NET regex rather than `\d`, which can accept Unicode digits.

## 30. Booleans, whitespace, and Unicode: avoid silent normalization

A `"true"` setting might arrive as:

```text
TRUE
true
 true
"true "
true<TAB>
tr​ue (contains zero-width space)
```

A strict parser rejects everything except `"true"`. A user-facing parser might trim, lowercase, and normalize. Both are valid if specified, but **tests must never guess**.

### 30.1. Diagnosing Unicode whitespace

In PowerShell:

```powershell
$value = " true "
[string]::IsNullOrWhiteSpace($value)
$value.Length
```

`IsNullOrWhiteSpace(" true ")` is `False` due to the letters, yet extra spaces remain. If policy forbids leading/trailing whitespace, the validator must check the raw value or compare against a contracted normalized form.

### 30.2. Secrets should not automatically be trimmed

A token with valid whitespace in its format must not have characters stripped. If whitespace-only tokens are invalid, **check that explicitly** instead of mutating every secret prior to authentication.

## 31. Testing cross-variable constraints

Settings valid individually can still **conflict**.

Example:

| `USE_TLS` | `TLS_CERT` | `TLS_KEY` | Outcome |
| --- | --- | --- | --- |
| Unset/`false` | Unset | Unset | Valid if HTTP is permitted. |
| `true` | Unset | Unset | Invalid: missing both. |
| `true` | Present valid file | Unset | Invalid: missing key. |
| `true` | Present valid file | Present valid file | Potentially valid after checking permissions/contents. |
| `false` | Present | Present | Per policy: ignore, warn, or reject redundant config. |
| `"TRUE"` | Present | Present | Invalid if lowercase-only. |

### 31.1. Phased validation

1. Parse all inputs into explicit types.
2. Check required/optional fields.
3. Check ranges and interdependencies.
4. Check file/certificate availability per permissions and policy.
5. Only then open network listeners or begin transactions.

Never write `if [ "$USE_TLS" ]` to parse booleans, because `"false"` is non-empty.

### 31.2. Unknown or extra config can also be a bug

A misspelled `USE_TSL=true` will not be read by the app; without unknown-key checks, the job might run plain HTTP unintentionally. For schema-backed config files, test rejecting **unknown fields** when appropriate; general process environments carry many OS keys, so you cannot blindly reject all unfamiliar environment keys.

## 32. Precedence across CLI, environment, and config files

An application may specify:

```text
CLI flag > environment > config file > built-in default
```

However, **presence semantics** govern what happens when a CLI flag or env key is supplied with value `""`.

### 32.1. Two contrasting models

**Model A — Explicit empty overrides:**

```text
config file: API_ENDPOINT=https://service.example.invalid
environment: API_ENDPOINT=
effective:   ""
=> validator reports invalid
```

**Model B — Empty means not supplied:**

```text
config file: API_ENDPOINT=https://service.example.invalid
environment: API_ENDPOINT=
effective:   https://service.example.invalid
```

There is no universal answer for every system. What matters is that **the rule is documented and covered by regression tests**.

### 32.2. Do not apply defaults too early

Reading an env variable via `${VAR:-default}` at the lowest layer collapses **unset and explicit empty**. When debugging precedence bugs, you lose the trace that an operator explicitly set empty to clear a file-based value.

It is cleaner to parse each source into a structure with `is_present`, `raw_value`, and `source`, then apply explicit precedence and validation rules before constructing the effective config.

## 33. `.env`, YAML, and JSON have distinct semantics

`.env` is not a single standardized format: dotenv libraries differ on quoting, expansion, comments, and empty values. **Never assume `source .env` is safe** on untrusted files: that executes arbitrary shell code.

YAML/JSON can represent multiple states:

```yaml
# Illustrates config intent; does not deploy.
service:
  port: null
  mode: ""
  workers: 4
```

- Missing key.
- Key with `null`.
- Key with `""`.
- Key with numeric value `4`.
- Key with string `"4"`.

These states are not equivalent. When mapping into a process environment that **supports only strings or absent keys**, the application/launcher must define how types and `null` convert.

### 33.1. Interpolation in Compose/CI can blur distinctions

Environment interpolation expressions default when unset, or when unset **and empty**, depending on syntax/engine. Never assume Compose/YAML `${VAR:-default}` behaves 100% identically to POSIX shell.

After interpolation, test **the effective container/job environment** in an isolated context rather than reading only the source YAML.

### 33.2. Do not concatenate strings to build config files

Values containing newlines, `:`, `#`, or quotes can break YAML/JSON if concatenated straight into text. Use a schema-aware serializer instead of string concatenation and manual escaping.

## 34. Secret stores and environments: having a secret does not make it valid

A secret provider can return:

- Secret not found.
- Secret version disabled/expired.
- File mount not ready yet.
- Empty value or trailing newline from read mechanics.
- Valid value belonging to the wrong target environment.
- Permission denied.
- API timeout.

**Do not lump all of these into "secret missing"** when accurate operations matter. Distinguish:

1. Missing key/reference.
2. Unreachable provider.
3. Secret present yet invalid per format/policy.
4. Credential rejected by the target service.

### 34.1. Never log tokens to "confirm they were passed"

You may log boolean statuses such as `token_present=true`, `token_valid_format=true` without printing values, exact lengths, or hashes if policy forbids them. For short or guessable secrets, even length or hash leaks sensitive information.

### 34.2. Test with dummies, not real credentials

Fixtures use only `demo-only` and make no network calls. For integration tests needing real auth, use dedicated sandbox secrets with minimal scope, short lifetimes, and rotation policies.

## 35. Variable name case sensitivity between Windows and Unix-like systems

On Unix-like systems, the OS process environment normally distinguishes `APP_PORT` from `app_port`. On Windows, standard environment variable APIs typically perform case-insensitive key lookups.

### 35.1. Run case tests on the target OS

A test setting both `Path` and `PATH` to verify precedence behaves differently on Linux vs. Windows; some APIs/frameworks also normalize keys per their own policies.

**Standardize on uppercase ASCII variable names** and avoid names differing only by case when designing portable configs.

### 35.2. `$env:NAME` in PowerShell does not alter POSIX semantics

PowerShell's environment provider on Windows/Linux/macOS interacts with OS-specific behavior. Never write a unit test on Windows alone and claim Linux treats `APP_PORT` and `app_port` identically.

## 36. Testing inherited environments from schedulers and shell startup

A variable valid on a laptop might **not be forwarded** by cron, Task Scheduler, systemd services, SSH remote commands, or CI runners.

Diagnostics:

- Launcher executable and arguments.
- Interactive/login/non-interactive shell mode.
- Are startup files/profiles loaded?
- Which environment variables does the parent forward?
- CWD and account.
- `PATH`, `PSModulePath`, locale.
- Container entrypoint and secret mounts.
- Which config source wins last.

### 36.1. Do not `source ~/.bashrc` to fix CI

`.bashrc` is shell code that can contain aliases/functions, prompts, or sensitive data. Use **deterministic job configuration** and an environment allowlist instead of creating dependencies on developer profiles.

### 36.2. Check CMD AutoRun and PowerShell profiles too

A Windows Task Scheduler job might invoke `cmd.exe`, `powershell.exe`, or `pwsh`. CMD's AutoRun registry key and PowerShell's `$PROFILE` are separate mechanisms; `-NoProfile` does not undo code executed by a parent launcher.

Test startup config along **the exact process chain**.

## 37. Testing Unicode, newlines, and control characters in configs

Environment variables can hold Unicode and **newlines** depending on OS/runtime, yet **cannot store NUL bytes inside environment strings** under standard process environment APIs.

Cases to consider:

| Case | Purpose |
| --- | --- |
| `"Tiếng Việt"` | Preserves Unicode across launcher/decoder |
| `"a b"` | Preserves spaces in `argv` |
| `"a\nb"` | Are newlines permitted in tokens/paths/configs? |
| `"a\rb"` | Are carriage returns significant in the protocol? |
| `"a\tb"` | Are tabs trimmed or misformatted? |
| `"a\"b"` | Do quotes become syntax inside command strings? |
| `"a&b"` | Do CMD/Bash parser boundaries split commands? |
| Non-breaking space | Whitespace/Unicode normalization policy |

Do not print values with control characters straight into CI logs: they can corrupt log formatting or mask lines. Assert in memory or serialize escaped text with secrets redacted.

## 38. Option injection differs from shell injection

Even when using argument arrays, a user-supplied filename starting with `-` can be read as an option by **the target program**.

Example:

```text
filename = -output
```

If a native CLI supports `--` to end options, the launcher can insert it before filenames. Not every tool supports `--`; check the CLI's documentation.

### 38.1. Separate test cases

- Empty filename.
- Filename with spaces.
- Filename starting with `-`.
- Filename with quotes, brackets, and Unicode.
- Filename with newlines where filesystem permits.
- Absolute/relative paths and symlinks.

**Proper quoting** stops many shell parser bugs, yet does not prevent option injection or executable hijacking via `PATH`.

## 39. Controlled property-based / fuzz testing

For config parsers, generate inputs across categories:

- Missing/empty/whitespace.
- Printable ASCII.
- Accented Unicode.
- Unicode combining marks.
- Shell metacharacters.
- In-bounds and out-of-bounds numeric strings.
- Very long strings within test bounds.
- Control characters permitted by the transport.

### 39.1. Invariants worth checking

1. Invalid input **never** triggers side effects.
2. Parser never crashes or hangs outside contract.
3. Every error returns a controlled status or exception.
4. Secret values never appear on stdout/stderr.
5. Parsing is deterministic under pinned locale and version.
6. Validated configs hold proper types and ranges.
7. Never build command strings from untrusted input.
8. Valid configs apply defaults and precedence consistently.

Fuzz testing does not replace code review and integration tests; it uncovers inputs outside manual matrices.

## 40. Test reproducibility in CI

A trustworthy CI suite tracks:

- OS image and architecture.
- Bash/dash/zsh/PowerShell versions.
- Provisioned `PATH` and executables.
- Appropriate locale/timezone.
- CWD/permissions.
- Are `env`, `mktemp`, Pester/Bats actually installed?
- Which secrets are exposed to tests?
- Timeouts and log artifacts.
- Which process runs it, and are profiles loaded?

### 40.1. Do not abuse production runners for fuzzing

If a test job receives secrets from a production context, **never** feed fuzzed or untrusted config inputs into that same context. Use secret-free, low-privilege runners with explicit fixtures and CPU/memory limits.

### 40.2. Test the matrix, not just the developer's Bash

| Test target | What to confirm |
| --- | --- |
| Linux POSIX `sh` | No Bash arrays/`[[ ... ]]` in portable code. |
| Bash on Linux | `set -u`, expansions, octal/number parsing. |
| macOS shell | BSD tools/locale, differing shell startup. |
| PowerShell 7 Windows | Case/empty environments and native `argv`. |
| PowerShell 7 Linux/macOS | Environment casing, paths/locales. |
| Windows PowerShell 5.1 | Empty assignments and legacy modules/encodings. |
| CMD batch | `if defined`, `%`/`!`, `/D`/`/C`, `ERRORLEVEL`. |
| Container/SSH/cron | Launcher forwards config accurately and fails before side effects. |

## 41. Testing when configuration changes between validation and use

An application might:

1. Read a variable or config file.
2. Validate it.
3. Have a child or later call re-read config from another source.
4. Hit a race or differing precedence, yielding inconsistent state.

### 41.1. Take a config snapshot

At startup, read config sources, parse, and validate **once** into a validated object/map. Components consume that snapshot rather than re-reading `$env:...` at multiple points in time.

If hot reload is supported, each reload builds **a new snapshot** and publishes it only if full validation succeeds.

### 41.2. Testing mid-flight config changes

Tests can modify a config file inside a sandbox after the parser reads it, verifying the app safely keeps the old snapshot or retries per policy. Never stage races by modifying production secrets.

## 42. Negative tests for conflicting configs and dangerous fallbacks

Easy-to-miss cases:

| Case | Reasonable contract expectation |
| --- | --- |
| `APP_MODE=prdo` | Report invalid; never silently fall back to `dev`. |
| `ALLOW_INSECURE=false` | Parse as Boolean False, not just nonempty check. |
| TLS enabled, cert missing | Report invalid before opening listener. |
| Production mode using `example.invalid` endpoint | Report policy violation if schema specifies. |
| `APP_DEBUG=''` | Invalid if only missing defaults to false. |
| `APP_TOKEN` missing when auth feature is on | Report missing; do not run unauthenticated. |
| Log directory unwritable | Controlled path/permission error. |
| Port `"08"` | Rejected under no-leading-zero policy, not parsed as octal. |
| Unknown key in config file | Reject under strict schema; do not ignore sensitive typos. |

**Fail closed** on options that could weaken security. Still, check each system's policy: not every default is a hazard.

## 43. Testing errors without altering `PATH`, profiles, or system configs

A safe testing workflow:

1. Choose a test workspace you own.
2. Save the sample validator script and dummy fixtures.
3. Spawn child processes via a trusted launcher with no secrets.
4. Set matrix variables on **the child environment**.
5. Capture exit status, stdout, and stderr.
6. Assert categories and zero side effects.
7. Reset simply by letting the child exit without editing machine-wide environments.
8. Compare across supported OS/shell versions.
9. Only after passing should real changes follow the release process.

For networked applications, use a fake server/loopback sandbox or stub API; never send tokens to real endpoints just to "see if validation fails".

## 44. Scenario A: cron missing `APP_PORT`

**Symptom:** Works in interactive terminal; cron fails or picks the wrong default port.

Diagnostics:

- Which shell and account does cron run under?
- Is `APP_PORT` present in cron's environment, or only exported in interactive profiles?
- Which CWD does cron start in?
- Does the app distinguish missing from empty?
- Is a fallback masking the error?
- Do logs/exit status record a config error before opening any socket?

Solution: declare environment variables explicitly in job configuration, validate before side effects, and test using a **cron-equivalent process environment**. Never `source ~/.bashrc` in cron as a quick fix.

## 45. Scenario B: CI passes an empty token yet the test passes

**Symptom:** A job receives the `APP_TOKEN` key, yet the API returns unauthorized. The test only verified the key existed.

Requirements:

1. Test missing and present-empty separately when the launcher supports both.
2. Test whitespace-only and token format.
3. Never log values in CI.
4. Separate secret-provider errors (unreachable) from invalid-token errors.
5. Mock the auth service when testing the real app.
6. Force the job to fail before performing privileged actions.
7. Audit secret scope in pull-request workflows.

Never replace an empty secret with a default token holding real privileges.

## 46. Scenario C: `APP_PORT=08` fails in Bash

**Symptom:** Bash arithmetic reports an invalid number or produces an unexpected value.

Passing `08` straight into arithmetic hits octal syntax. Our solution:

1. Validate the input string contains ASCII decimal digits only.
2. Decide whether leading zeros are allowed.
3. Bound length before numeric conversion.
4. If leading zeros are disallowed, reject `08`.
5. Test `8`, `08`, `0`, `65535`, `65536`, `999999999999...`.
6. Return a safe error with an explicit code.

Never use `eval` to "convert strings to numbers".

## 47. Scenario D: PowerShell `APP_DEBUG=false` still enables debug

**Symptom:**

```powershell
if ($env:APP_DEBUG) {
    # debug path
}
```

Because `"false"` is non-empty, the branch executes. Replace with explicit parsing:

```powershell
switch -CaseSensitive ($env:APP_DEBUG) {
    'true'  { $debugEnabled = $true; break }
    'false' { $debugEnabled = $false; break }
    default { throw 'APP_DEBUG must be true or false' }
}
```

This handles a required variable; if optional, apply the missing default before `switch` per policy. Test `"TRUE"`, `"1"`, `""`, `$null`, and whitespace.

## 48. Scenario E: CMD reads the stale value inside a block

**Symptom:** A batch file sets `APP_MODE=prod` inside `(...)`, yet `echo %APP_MODE%` prints the old value.

Diagnostics:

- CMD parse-time expansion timing.
- Is delayed expansion `!APP_MODE!` active?
- Do config values contain `!` or `%` from untrusted sources?
- Does the batch file cross multiple `cmd /c` layers?
- Can complex validation move to PowerShell or a native binary?

**Do not blindly enable delayed expansion script-wide** if data contains `!`; that can corrupt secret or path values.

## 49. Scenario F: YAML config contains `null`, `""`, and missing keys

A pipeline reads:

```yaml
port: null
mode: ""
workers: 4
```

and maps them into environment strings.

Define explicitly:

- Does `port: null` become unset, empty, or literal `"null"`?
- Does `mode: ""` receive a default or count as an explicit disable?
- Does `workers: 4` become `"4"` or stay numeric in a config object?
- If a key is missing, which layer supplies the default?
- Does interpolation interpret `:-` differently from `-`?

Never test only the source YAML file: test both **the effective application config** after merging/parsing and the child process environment from the launcher.

## 50. Systematic workflow for diagnosing config bugs

```mermaid
flowchart TD
    A["Script/app fails or behaves strangely"] --> B["Verify launcher + source precedence"]
    B --> C["Measure state: absent/empty/blank/invalid"]
    C --> D["Read contract schema and default policy"]
    D --> E["Reproduce in secret-free child process"]
    E --> F["Assert error category, exit code, stdout/stderr"]
    F --> G["Verify fail-before-side-effects"]
    G --> H["Fix parser/launcher/config at the right layer"]
    H --> I["CI regression matrix by OS and shell"]
```

### 50.1. Minimum investigation sequence

1. Log the failing **field name**, never its value if secret.
2. Identify the winning source and whether the key was missing/empty.
3. Verify the exact shell/engine version.
4. Compare the parser and default policy against the spec.
5. Check types, ranges, and conditional dependencies.
6. Build a small isolated test case with dummy data.
7. Assert status/stderr and zero side effects.
8. Fix the right source, validator, or precedence layer.
9. Test valid and invalid cases across all relevant environments.
10. Add regressions to CI without mutating machine-wide profiles.

## 51. Shell behavior comparison table

| Issue | POSIX/Bash | PowerShell | CMD |
| --- | --- | --- | --- |
| Missing vs. empty | `${V+x}` or `${V-word}` vs. `${V:-word}`. | `$env:V`, provider/API; empty behavior varies by version. | `if defined` typically merges missing/empty. |
| Default when unset | `${V-default}`. | Check presence/`$null` per runtime. | `if not defined ... set "V=..."`. |
| Default when unset/empty | `${V:-default}`. | `IsNullOrEmpty` + policy. | Usually combined via `if not defined`. |
| Whitespace check | `case`/`[:space:]` locale-dependent. | `IsNullOrWhiteSpace` per .NET. | Needs custom logic or external validator. |
| Boolean `"false"` | Nonempty string. | `[bool]'false'` is normally `True`. | Text; does not auto-evaluate to False. |
| Integer parsing | Test/`case` before arithmetic. | ASCII regex + invariant `TryParse`/`Parse`. | Needs robust validation beyond `if defined`. |
| Isolated test process | `env -i` when supported. | Child `pwsh`/.NET `ProcessStartInfo`. | CMD launcher/child env; empty limitations. |
| Exit codes | `$?`, `exit n`. | `exit n`, `$LASTEXITCODE` for native. | `exit /b n`, `ERRORLEVEL`. |
| Script startup | `.profile`, `.bashrc`, `BASH_ENV` by mode. | `$PROFILE`, `-NoProfile`. | CMD AutoRun, `/D`. |

No single command creates **identical semantics across all three shells**. The truly portable piece is **the configuration contract + runtime-specific tests**.

## 52. Checklist before accepting a configuration change

- [ ] Know the final config source: CLI/env/file/secret/default?
- [ ] Documented policy for absent variables?
- [ ] Separate tests for present-empty variables where platform supports?
- [ ] Tested whitespace-only against locale/Unicode policy?
- [ ] Distinguished invalid strings from out-of-range values?
- [ ] Tested negatives, zero, leading zeros, Unicode digits, and very long numbers?
- [ ] Tested enum wrong-case, typos, and trailing whitespace?
- [ ] Parsed string booleans explicitly instead of relying on truthiness?
- [ ] Validated cross-field constraints like `USE_TLS`/`TLS_CERT`/`TLS_KEY`?
- [ ] Rejected unknown keys/typos when schema allows?
- [ ] Stable error messages that never leak secrets?
- [ ] Nonzero exit status when validation fails?
- [ ] Separated stdout and stderr when needed?
- [ ] Verified fail-before-side-effects?
- [ ] Tested defaults applying properly on unset vs. empty?
- [ ] Tested precedence across CLI/env/config files?
- [ ] Isolated each case's environment in a child process?
- [ ] Avoided `eval`, `Invoke-Expression`, and `source` on untrusted files?
- [ ] Used trusted executables/paths instead of uncontrolled `PATH`?
- [ ] Tested PowerShell 5.1 vs. 7.5 for empty environments?
- [ ] Tested CMD `if defined` and `%VAR%` inside blocks?
- [ ] Tested on the exact shells, OSes, schedulers, and CI runners supported?
- [ ] Avoided logging tokens, env dumps, and `argv` containing secrets?
- [ ] Bounded resources for fuzz/long-string tests?
- [ ] Added regression tests and clear diagnostics for operators?

## 53. Hands-on exercises

### Exercise A — Distinguish three states

`APP_PORT` has three cases: unset, `""`, `"   "`. Write an explicit expected contract for a required port and explain why `-z` does not treat three spaces as empty.

### Exercise B — Parameter expansion table

Fill in `${X-default}`, `${X:-default}`, `${X+present}`, `${X:+present}` when `X` is unset, set empty, and set to `"hello"`. Which policy does the colon `:` change?

### Exercise C — `set -u`

A script enables `set -u` and immediately reads `"$API_TOKEN"`. If the token is unset, what happens? Write a presence check that avoids referencing an unset variable.

### Exercise D — Required vs. optional

`APP_MODE` defaults to `dev` when empty, while empty `APP_DEBUG` is invalid. Why not use `${VAR:-default}` for both?

### Exercise E — Whitespace-only

Write a POSIX `case` rejecting whitespace-only tokens without printing the token. Note the difference between locale `[:space:]` and .NET Unicode whitespace.

### Exercise F — `"false"` is text

Explain why both `[ -n "$APP_DEBUG" ]` in shell and `[bool]'false'` in PowerShell fail to parse booleans properly. Design a parser over an explicit set of values.

### Exercise G — Ports with leading zeros

Explain why Bash arithmetic can reject `08`. Write ASCII decimal validation before numeric comparison and specify the leading-zero policy.

### Exercise H — Upper/lower boundaries

Test `APP_PORT=1`, `65535`, `0`, `65536`, `-1`, `1e3`. Classify each per Section 3's contract. Why test both valid boundaries and one unit outside each boundary?

### Exercise I — Very long input

A port value is 1,000 digits long. How should the validator reject it before numeric conversion to avoid overflow and overloading shared runners?

### Exercise J — No bad fallbacks

`APP_MODE=prdo` has a typo. Why must it not silently switch to `dev`? Under what circumstances is a default valid?

### Exercise K — POSIX validator

Using `validate-config.sh` from Section 10, state the output and exit code for missing port, empty debug, blank token, valid mode, and max port.

### Exercise L — Negative test runner

Write `run_case` to spawn a child and compare exit codes without `set -e` swallowing failures. Why is checking exit code 64 alone still insufficient?

### Exercise M — Fail-before-side-effects

Design a stub for an artifact-writing step. If `APP_PORT` is invalid, should the stub be invoked? How do you assert call count inside a sandbox?

### Exercise N — Pipeline masking exit status

A test runs `validate-config.sh | cat` and checks only `$?`. Why can it report a false PASS? Show how to capture the validator's status directly.

### Exercise O — stdout/stderr

Design a contract using `CONFIG_ERROR[missing]`, empty stdout on failure, and exit code 64. How do tests ensure the dummy token never leaks into logs?

### Exercise P — PowerShell empty environments

Why might `$env:NAME = ''` fail to produce a present-empty variable in Windows PowerShell 5.1 while behavior was updated in PowerShell 7.5? What should verify the actual state?

### Exercise Q — PowerShell regexes

Why use `[0-9]` instead of `\d` when allowing only ASCII decimals? Why is `-cnotin` helpful when an enum requires lowercase?

### Exercise R — Pester and process isolation

A Pester test mutates `$env:APP_PORT` in the shared runspace and forgets to restore it. What happens to the next test case? When should a child process be spawned?

### Exercise S — CMD `if defined`

A batch script uses `if defined APP_TOKEN` and assumes the token is valid. Name at least three invalid forms that this check misses. Does CMD easily preserve present-empty?

### Exercise T — CMD delayed expansion

A config value contains `!` and `%`. Why can enabling delayed expansion to read updated variables inside a block corrupt data? Should values be concatenated into a `cmd /c` string?

### Exercise U — File path configs

`DATA_DIR=""` makes an app write into the current directory. Write tests for empty, relative, nonexistent, and permission-denied cases, and explain why path validation is more than `Test-Path`.

### Exercise V — YAML `null`/empty

A file contains `port: null`, `mode: ""`, `workers: 4`. After mapping into environment strings, where are distinctions lost? Design effective-config assertions.

### Exercise W — Coupled variables

With `USE_TLS=true`, missing `TLS_CERT`, present `TLS_KEY`: why is it still invalid? Build a truth table to test all combinations.

### Exercise X — Case sensitivity

A Linux job has `APP_PORT` and `app_port`, while a Windows job treats key lookups case-insensitively. Propose a naming policy and a portable test matrix.

### Exercise Y — CI missing secrets

A pull-request pipeline gets an empty token yet passes due to a fallback. Design an isolated job without deploy secrets, a fail-closed validator, and tests that never log sensitive values.

### Exercise Z — Capstone runbook

A system runs Bash Linux cron, PowerShell 7 Windows Task Scheduler, and a CMD wrapper. Config comes from CLI, env, YAML, and a secret provider. Bugs include `APP_PORT=08`, `APP_MODE=prdo`, `APP_DEBUG=false` parsed as `True`, `API_TOKEN=`, and `USE_TLS=true` without a certificate.

Build a plan:

1. Identify launchers, shell/engine versions, and source precedence.
2. Record absent, present-empty, whitespace, and invalid states.
3. Write required/default/validation contracts for every field.
4. Create dummy fixtures without production credentials.
5. Use child processes with deterministic environments per test.
6. Validate decimal/boolean/enum/conditional dependencies.
7. Never print tokens or dump entire environments.
8. Assert exit codes, stderr categories, stdout, and zero side effects.
9. Test Windows/Linux and CMD/PowerShell/Bash semantics separately.
10. Fix the right launcher/parser/config layer without altering system `PATH` or profiles.
11. Add a regression matrix, bound fuzz resources, and verify after the next deployment.

Explain why **merely adding `set -u`**, **checking only whether a variable exists**, or **defaulting on errors** is insufficient to build a safe and testable configuration system.

**Target outcome:** Learners can distinguish **missing / empty / whitespace / invalid / out-of-range / conflict**, properly apply `${VAR-word}`, `${VAR:-word}`, `${VAR+x}`, `${VAR:+word}`, and `set -u` in POSIX/Bash; write non-leaking validation for string booleans, enums, decimal ports, and secrets; understand PowerShell/CMD limits in representing empty environments; spawn isolated test processes verifying exit codes, stdout/stderr, and fail-before-side-effects; enforce clear CLI/env/file/secret precedence; run regressions across CI/schedulers/containers; and diagnose misconfigurations with evidence instead of guesswork.
