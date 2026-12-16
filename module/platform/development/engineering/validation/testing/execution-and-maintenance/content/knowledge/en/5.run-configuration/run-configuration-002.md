# Precedence Order Between Configuration Files, Environment Variables, and CLI Arguments

A test run can receive settings from several places: built-in defaults in the program, configuration files, environment variables, and command-line arguments. Each source serves a different need. Defaults enable the tool to run with baseline settings; configuration files store project conventions; environment variables pass machine or pipeline details into the process; command-line arguments allow adjusting a specific run.

When the same key appears in multiple sources, the system needs to know which value takes effect. A common convention is **built-in defaults → configuration file → environment variable → command-line argument**, where sources on the right override sources on the left. Under this convention, the CLI has the highest priority. However, this is not a universal rule across all frameworks. Some tools use a different order, have dedicated profiles, or only allow certain keys to be overridden from specific sources. The team must verify and document the actual behavior of the tools they use.

In testing operations, configuration precedence rules directly affect the environment, data, test scope, and execution outcomes. If an operator assumes they are testing on staging while a stale environment variable points to production, results can be skewed and cause unintended side effects. If a CLI value does not override as expected, the team may waste time investigating a false product defect. Understanding configuration sources, merging rules, and effective values makes runs reproducible and traceable.

## Learning Outcomes

After this lesson, learners can:

- Explain the roles of built-in defaults, configuration files, environment variables, and command-line arguments.
- Describe precedence order and distinguish reading order from override order.
- Determine the effective value when multiple sources declare the same key.
- Distinguish an omitted key from an empty value, `null`, `false`, and `0`.
- Explain how nested keys, lists, and multiple configuration files are merged.
- Validate configuration before running tests and handle invalid configuration cases.
- Record the source of effective values, protect secrets, and reproduce configuration between local machines and CI/CD.

## 1. Why Does Configuration Have Multiple Sources?

A run configuration is the set of values controlling how an application or test runner behaves during an execution. Common keys include:

- Target environment such as `local`, `test`, `staging`, or a dedicated environment.
- URLs of the application, APIs, databases, and mock services.
- Timeouts, retry counts, worker counts, and parallelism levels.
- Test suite, tags, test groups, or functional scope to execute.
- Browser, device, locale, timezone, and feature flags.
- Paths for saving logs, reports, traces, screenshots, and artifacts.
- Data generation, data cleanup, and post-run state restoration behavior.

Configuration sources address different scopes:

| Source | Role | Examples |
|---|---|---|
| Built-in defaults | Provides baseline behavior when no other settings exist | Default timeout, default browser |
| Configuration file | Stores structured settings that can be reviewed | Tags to run, staging profile configuration |
| Environment variable | Passes process, machine, container, or CI details into the application | Base URL, runner worker count |
| Command-line argument | Intentional adjustments for a single run | Run only smoke, enable debug, increase timeout |

For example, the default timeout is 15 seconds. The project configuration file sets 20 seconds. The pipeline supplies an environment variable setting 30 seconds. An engineer investigating a bug passes a CLI flag setting 45 seconds. If the project follows defaults → file → environment → CLI, that run uses 45 seconds.

Having a value in a file does not mean that value is guaranteed to be used. It may be overridden by another source or rejected during validation. Therefore, three concepts must be distinguished:

- **Declared value:** a source supplied a value for the key.
- **Effective value:** the value actually passed into the application or test runner after merging and validation.
- **Winning source:** the highest-priority source that supplied a valid value for that key.

The run report should record the effective values and winning sources for important keys. This helps others understand why two runs on the same revision might use different timeouts, endpoints, or test sets.

## 2. Common Precedence Order

A common model is:

~~~text
High priority
    Command-line arguments (CLI)
              |
              v
    Environment variables (Environment)
              |
              v
    Configuration file (Configuration file)
              |
              v
    Built-in defaults (Built-in defaults)
Low priority
~~~

A higher source overrides a lower source when both declare the same key and the value is considered provided.

| Order | Source | Typical Scope | Examples |
|---:|---|---|---|
| 1 – highest | CLI | A specific run or action | Run a tag, enable trace |
| 2 | Environment variable | Process, job, container, or deployment environment | Staging URL, worker limit |
| 3 | Configuration file | Project, suite, or profile | Browser, base timeout, test tags |
| 4 – lowest | Built-in defaults | Program baseline behavior | Default timeout, default retry count |

Suppose the `target` key is declared as follows:

~~~yaml
# Configuration file
target: dev
~~~

~~~text
# Environment variable
TEST_TARGET=staging
~~~

~~~text
# Command-line argument
--target=preprod
~~~

Under the convention above, the effective value is `preprod`. The file still contains `dev` and the environment variable still contains `staging`, but neither is the winning source in this run.

### 2.1. This Is a Convention, Not a Universal Order

Do not infer precedence order merely from a framework's name or an engineer's habit. A tool may:

- Read the CLI first to know which configuration file to load, while still using file and environment sources to resolve other keys.
- Give environment variables higher priority than the CLI for certain settings.
- Not automatically map environment variables into configuration if the application does not implement the mapping.
- Have additional sources such as remote configuration, a secret manager, profiles, or pipeline parameters.
- Define separate precedence rules for different key groups.

The team must read the tool's documentation, inspect configuration initialization code if possible, and write a small test to verify behavior. Verification results must be documented in operational docs so others do not have to guess.

### 2.2. Reading Order Differs from Precedence Order

An application may read or parse sources in a different order from the override order. For example, a program parses the CLI first to find the profile name, and then loads the profile file. Even though the CLI is read first, the final value of `timeout` can still follow `file < environment < CLI`.

Therefore, when describing the process, separate:

- **Load order:** when the application reads each source.
- **Precedence order:** which source wins when multiple sources supply a key.
- **Merge rules:** how non-conflicting keys or complex structures are combined.

These three concepts are related but not synonymous.

## 3. Roles and Management of Each Source

### 3.1. Built-in Program Defaults

Built-in defaults allow the application to run with minimal setup and establish consistent behavior when users omit options. They usually live in source code, configuration schemas, or libraries.

Defaults should:

- Fit common, safe use cases.
- Not depend on an individual's machine.
- Not contain secrets or unintended production endpoints.
- Have clear data types, units, and value ranges.
- Be changed via code review and appropriate testing.

Example:

~~~yaml
target: local
timeout_seconds: 15
retry_count: 0
workers: 1
browser: chromium
headless: true
capture_trace: on-failure
~~~

This is only an example. Actual values must fit the test runner and project policy. Defaults should err on the side of safety. For instance, do not default to pointing at production or automatically enabling operations that could delete real data. If a mandatory setting is missing, the application should fail with an error instead of silently using an inappropriate endpoint.

### 3.2. Configuration Files

Configuration files are suited for structured values that need review and sharing among team members. Common formats include YAML, JSON, TOML, and INI.

Example:

~~~yaml
run:
  target: staging
  timeout_seconds: 20
  retry_count: 1
  workers: 4
  browser: chromium
  tags:
    - smoke
    - checkout
artifacts:
  report: true
  trace: on-failure
  screenshot: on-failure
~~~

Files can be split by scope:

- Base file containing common settings.
- Profile files by environment such as `test` or `staging`.
- Local file for an individual machine, if needed and containing no secrets.
- Dedicated files for a specific suite type or test campaign.

If loading multiple files, specify which file is read first, which overrides which, and what relative paths resolve against. A missing required profile file should raise a clear error rather than silently running with the base configuration.

Configuration files must undergo syntax and schema validation. Some libraries ignore unrecognized keys, causing typos such as `time_out` instead of `timeout` to go unnoticed. If the tool supports rejecting unknown keys, consider enabling it to catch errors early.

### 3.3. Environment Variables

Environment variables are name-value pairs that a process receives from the operating system, container, runner, or pipeline. They suit environment-dependent settings without editing configuration files.

Example:

~~~bash
TEST_TARGET=staging
TEST_BASE_URL=https://staging.example.test
TEST_TIMEOUT_SECONDS=30
TEST_WORKERS=4
TEST_HEADLESS=true
~~~

Use a dedicated prefix such as `TEST_` to avoid conflicts with system or other application variables. The convention mapping variable names to keys must be consistent. For example, `TEST_TIMEOUT_SECONDS` can map to `run.timeout_seconds` if the application defines it that way.

Environment variables are typically strings. The application must parse and validate them before use:

| Target Type | String Example | Handling |
|---|---|---|
| Integer | `4` | Parse as integer and validate range |
| Boolean | `true` | Only accept specified representations |
| List | `smoke,checkout` | Split by the published delimiter |
| Enum | `staging` | Check membership in allowed values |
| URL | `https://...` | Validate syntax and allowed scheme |

Do not treat every non-empty string as `true`. The string `false` is also non-empty. Use a parser with explicit rules and fail when a value is invalid.

An unset variable differs from a variable that exists with an empty value. If `TEST_TARGET` is unset, the application can inherit `target` from the file. If the variable exists with an empty string, the application may treat it as an override and reject it during validation. Handling must be defined per key.

### 3.4. Command-Line Arguments

Command-line arguments allow adjusting a single execution without editing shared files or process environments.

Example:

~~~bash
test-runner run --target staging --timeout-seconds 45 --retry-count 0 --tag checkout
~~~

The CLI is commonly suited for:

- Selecting a suite, specific test, or tag.
- Adjusting timeout, worker count, or debug mode.
- Selecting a configuration file or profile.
- Specifying output directories for reports and artifacts.
- Enabling dry-run mode or pre-run configuration checks.

The CLI should provide clear help text, data types, value ranges, and descriptions. Define behavior when a parameter appears multiple times: take the first value, last value, accumulate, or error. For boolean flags, distinguish omitting the flag from explicitly enabling or disabling it, such as `--headless` and `--no-headless` if the parser supports it.

Do not pass passwords, tokens, or private keys directly on the command line. On some operating systems, arguments can appear in process listings, terminal history, or pipeline logs. Use a secret manager or the CI/CD platform's secret provisioning mechanism.

## 4. Merging Configuration and Resolving Conflicts

Precedence specifies which source wins when both declare the same key. It does not specify how to combine different keys or nested structures. The application needs clear merge rules.

### 4.1. Key-by-Key Merging

For scalar keys such as `timeout`, `browser`, or `target`, the straightforward approach is picking the value from the highest-priority source with a valid declaration.

Suppose the sources provide:

| Key | Default | File | Environment | CLI | Effective Value |
|---|---|---|---|---|---|
| target | local | dev | staging | preprod | preprod |
| timeout_seconds | 15 | 20 | 30 | Unset | 30 |
| workers | 1 | 2 | Unset | 6 | 6 |
| browser | chromium | firefox | Unset | Unset | firefox |

Each key is resolved independently. Passing only `workers` on the CLI does not discard the rest of the configuration in the file.

### 4.2. Nested Objects

For nested configuration, determine whether the system performs a deep merge or replaces the entire object.

Configuration file:

~~~yaml
artifacts:
  report: true
  trace: on-failure
  screenshot: on-failure
~~~

Suppose an environment variable or CLI flag overrides only `artifacts.trace` to `always`.

- With deep merge, `report` and `screenshot` retain their previous values.
- With whole-object replacement, keys not re-declared may disappear or revert to defaults.

Do not leave this behavior implicitly up to a library. Documentation must specify how nested keys are merged and include tests for that rule.

### 4.3. Lists and Arrays

Lists can be handled in several ways:

- **Replace:** the higher-priority source replaces the entire list.
- **Append:** appends elements from the later source onto the previous list.
- **Unique append:** appends while deduplicating elements.
- **Merge by identifier:** combines elements with the same key, adds new elements, and overrides matching ones.

For example, the file declares tags `[smoke, api]`, while the CLI passes `[checkout]`. With replace, the result is only `[checkout]`; with append, the result is `[smoke, api, checkout]`.

For test selection, appending can make the run scope wider than intended. Replace is usually more predictable for a CLI override. Whichever approach is chosen, the team must publish the rule and test it.

### 4.4. Unset, Empty, `null`, `false`, and `0` Values

The following states are not equivalent:

| State | Meaning to Define |
|---|---|
| Unset | This source did not supply the key; usually inherits from a lower source |
| Empty string | Key was supplied with an empty value; may override the old value or be rejected by validation |
| `null` | May mean deleting the key, setting `null`, or requesting fallback depending on schema |
| `false` | Valid boolean value to override `true` |
| `0` | Actual numeric value; may be valid or rejected depending on range |

An intuitive policy is: unset means no override; `false` and `0` are real values; `null` is used only when explicitly defined by schema; empty strings are validated per key.

Avoid "value or default" expressions that treat `false`, `0`, or empty strings as missing values. For example, `retry_count: 0` means no retries; if the program replaces `0` with default `2`, behavior diverges from the operator's intent.

### 4.5. CLI Boolean Flags

A boolean flag typically requires three states:

1. Flag omitted: do not override values from lower sources.
2. `--headless` passed: explicitly set `true`.
3. `--no-headless` passed: explicitly set `false`.

If the parser assigns `false` by default when the flag is absent, the application can accidentally override `headless: true` in the file. Keep the presence of the argument separate from its boolean value.

## 5. Configuration Resolution Process

There should be one component responsible for loading, merging, validating, and publishing effective configuration. Avoid letting individual tests or modules read environment variables and apply precedence in their own ways.

A reference workflow:

1. Initialize object from built-in defaults.
2. Determine which configuration files and profile to load.
3. Read files in the published order, checking syntax and schema.
4. Read environment variables under the supported prefix.
5. Parse CLI arguments and detect which flags were actually passed.
6. Merge according to precedence and merge rules.
7. Convert data types and normalize values.
8. Validate ranges and cross-key constraints.
9. Produce the effective configuration for the run.
10. Save a sanitized snapshot and pass configuration to the test runner.

Resolving a key can be described in pseudocode:

~~~text
resolve(key):
    if CLI explicitly provides key:
        return parsed CLI value
    if supported environment variable exists:
        return parsed environment value
    if selected config contains key:
        return config value
    return built-in default
~~~

The key point is checking "key was provided" rather than merely checking truthiness. `--headless=false` must be recognized as a provided value capable of overriding `true` in a file.

The read and merge functions in the example are conceptual logic, not a mandatory API of a specific language or framework. In implementation, use the project's actual configuration library and verify real-world order.

## 6. Pre-Run Configuration Validation

Syntactically valid configuration is not necessarily semantically valid. For example, `timeout` is an integer but negative; `workers` is positive but exceeds runner capacity; `target` has a valid name format but is not in the allowed environments list.

Validate at the beginning of the run, before creating data or calling services.

### 6.1. Per-Key Checks

- `workers` is a positive integer within runner limits.
- `timeout_seconds` is a positive number within allowed range.
- `retry_count` is non-negative and within policy limits.
- `target` belongs to the supported environments list.
- `browser` belongs to the browsers installed on the runner.
- `base_url` has valid URL format and uses an allowed scheme.
- Tags must exist or follow published conventions.
- Artifact output path must be writable.

### 6.2. Cross-Key Relationship Checks

Some values are only valid when evaluated together:

- `min_timeout` is not greater than `max_timeout`.
- `workers` does not exceed resource limits or runner slot count.
- A production target may require an explicit confirmation flag and special permissions.
- A performance suite must have appropriate load configuration and environment.
- Data write mode must be compatible with how test data is created and cleaned up.

If a condition is invalid, stop before running tests and emit a message naming the key, source, and reason. Do not silently use an unclear fallback, as it may cause tests to run against the wrong environment.

### 6.3. Testing Precedence Policies

Unit tests can be written for the configuration merger, and integration tests for how the application reads real sources. Cases to cover:

1. Defaults only.
2. Configuration file overrides defaults.
3. Environment variable overrides file.
4. CLI overrides environment variable.
5. Multiple files loaded in the right order.
6. Values `0`, `false`, empty string, and `null`.
7. Lists and nested objects.
8. Misspelled keys, wrong types, or out-of-range values.
9. Unsupported environment variables or wrong prefix.
10. CLI with repeated arguments or negation flags.
11. Missing required profile file.
12. Secrets masked in error messages and logs.

A typical test sets the same key in multiple sources and asserts both the effective value and the winning source. Another test verifies that omitted keys retain values from lower-priority sources.

## 7. Recording Configuration Sources for Traceability

Recording only the final values is sometimes insufficient for investigation. Store metadata indicating where each important key came from.

Example:

~~~text
run.target             = staging  (source: environment)
run.timeout_seconds    = 45       (source: command-line)
run.retry_count        = 0        (source: command-line)
run.browser            = chromium (source: config file)
artifacts.trace        = on-failure (source: built-in default)
~~~

A useful configuration snapshot should include:

- Source code revision or commit.
- Build and test runner version.
- Profile name and loaded configuration files.
- Important effective keys and their sources.
- Selected tags or suites.
- Environment, browser, locale, and timezone.
- Execution timestamp and pipeline/job ID.

There is no need to dump the entire process environment. Only record variable names affecting the run and filtered non-sensitive values. For secrets, record only the key name or provisioned status, never the content.

## 8. Security in Configuration Management

Configuration may include database passwords, API tokens, signing keys, certificates, or connection details. Distinguish ordinary configuration from secrets:

- Non-sensitive configuration can be stored in files and version-controlled where appropriate.
- Secrets should be provisioned from a secret manager or CI/CD-supported secret store.
- Provision secrets only to the jobs and environments that require them, with least privilege.
- Do not commit secrets to the repository or write them to logs, reports, artifacts, or screenshots.
- Mask sensitive values in error messages and effective-configuration displays.
- Rotate or revoke secrets when exposure is suspected.

The CLI may have high priority, but it is not an appropriate place to pass secrets. Environment variables must also be protected because child processes, diagnostic dumps, or logs can expose values. Regardless of which configuration source is used, security requirements remain unchanged.

Beyond secrets, control flags that cause real side effects. For example, tests running on staging should not accidentally use a production endpoint due to a leftover environment variable. Use a target allowlist and require explicit confirmation for actions that can create real transactions or mutate real data.

## 9. Maintaining Consistency Between Local Machines and CI/CD

For results to be reproducible, the team must control factors affecting effective values:

- Versions of the application, test runner, and configuration library.
- Loaded configuration files, load order, and file revision or checksum.
- Environment variable names affecting the run, without storing secret values.
- CLI arguments after removing sensitive content.
- Profile, target, locale, timezone, and feature flags.
- Data version, initialization method, and environment state.
- Application merge and validation rules.

Local machines and CI should use the same merge rules. Differences between the two places should come from explicitly declared values, such as `target` or `endpoint`, rather than one place silently reading a local file while the other does not.

In CI, declare configuration per job or environment, log revisions and configuration sources, and never print all environment variables. If temporary overrides are needed, make them explicit in the command or job configuration so others can reproduce them.

## 10. Practical Example: Running Regression on Staging

Suppose the team needs to run regression for the checkout flow on staging.

Base configuration file:

~~~yaml
browser: chromium
timeout_seconds: 20
retry_count: 1
tags:
  - checkout
~~~

Staging profile file:

~~~yaml
target: staging
parallel_workers: 4
~~~

Environment variables supplied by CI:

~~~bash
TEST_BASE_URL=https://staging.example.test
TEST_TIMEOUT_SECONDS=30
~~~

Execution command triggered by the operator:

~~~bash
test-runner run --timeout-seconds 45 --retry-count 0
~~~

Under the convention `defaults < file < environment < CLI`, the effective values are:

| Key | Effective Value | Winning Source |
|---|---|---|
| browser | chromium | Base configuration file |
| target | staging | Staging profile file |
| base_url | Job-provided staging URL | Environment variable |
| timeout_seconds | 45 | CLI |
| retry_count | 0 | CLI |
| parallel_workers | 4 | Staging profile file |
| tags | checkout | Base configuration file |

Before running, the application validates that `target` is allowed, the URL belongs to staging, timeout is valid, retry count of `0` is accepted, and the browser is available on the runner. The report records build, revision, staging profile, non-sensitive effective keys, and winning sources. Tokens or credentials are masked.

If results on a personal machine differ from CI, the team can compare effective values and their sources. For instance, an old `TEST_TIMEOUT_SECONDS` variable on a local machine might override the file timeout. Without source tracking, investigators might mistakenly conclude the test is flaky.

## 11. Troubleshooting Unexpected Configuration

When the application uses a value different from what was expected, check step by step:

1. Confirm the exact process, command, working directory, and profile running.
2. Check the actual list of loaded files and their load order.
3. Check environment variables for exact name, prefix, and process scope.
4. Inspect CLI arguments after shell quoting and special character expansion.
5. Check merge rules for nested keys, lists, and `null`.
6. View effective values alongside each key's source, with secrets masked.
7. Validate data types and cross-field constraints.
8. Create a minimal test reproducing the conflict between sources to confirm the rule.

Do not immediately alter default values or delete environment variables before knowing which process relies on them. Identify the overriding source first, then fix the right file, variable, or launch command.

## 12. Common Mistakes

- **Assuming CLI always has highest priority:** frameworks may use a different order or not read CLI automatically.
- **Confusing read order with override order:** an application may parse CLI first to pick a profile while merging values under another policy.
- **Not specifying multi-file load order:** a profile may override base configuration unexpectedly.
- **Treating unset variables and empty strings the same:** valid values in lower sources may be wiped out.
- **Using truthiness to check values:** `0` or `false` gets replaced by defaults.
- **Leaving list merge behavior undefined:** suites may run too few or too many tests.
- **Not checking unrecognized keys:** typos can cause configuration to be silently ignored.
- **Leaving stale environment variables on personal machines:** run results differ from CI on the same revision.
- **Passing secrets via CLI or writing them to logs:** credentials may be exposed.
- **Using fallbacks when required configuration is missing:** the application may run against the wrong environment or endpoint.
- **Not recording configuration sources:** the team cannot explain why effective values differed from expectations.

Configuration can change test scope, data, environment, and system behavior. Therefore, configuration must be reviewed, tested, and traced as part of the run.

## Configuration Precedence Management Checklist

- [ ] Precedence order among defaults, files, environment, and CLI is documented.
- [ ] Actual framework or library behavior has been verified.
- [ ] Multi-file load order and merge rules are defined.
- [ ] Environment variable mapping and nested key naming conventions are agreed upon.
- [ ] Handling of unset, empty, `null`, `false`, and `0` values is tested.
- [ ] Data types, units, and value ranges are validated before running.
- [ ] Lists, nested objects, and repeated CLI arguments have clear rules.
- [ ] Required configuration does not silently fall back to another environment.
- [ ] Secrets are supplied through secure mechanisms and do not appear in logs.
- [ ] Effective values and sources of non-sensitive configuration are stored for traceability.
- [ ] Tests cover conflicts across sources and edge cases.
- [ ] Local machines and CI/CD use the same merge rules.
- [ ] Revision, profile, configuration files, and environment conditions are recorded for the run.

## Conclusion

Precedence order determines which source decides the final value when a key is declared in multiple places. The common model is defaults, configuration files, environment variables, and then command-line arguments, but applications must verify and publish their actual rules. Distinguishing read order, override order, and merge behavior helps prevent unexpected behavior. When configuration is validated, secrets are protected, and the sources of effective values are recorded, test runs across local machines and CI/CD become far easier to reproduce and trace.
