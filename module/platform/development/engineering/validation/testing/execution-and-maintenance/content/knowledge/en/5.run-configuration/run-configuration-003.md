# Separating Shared Configuration from Machine-Specific Configuration

A test suite can run on developer workstations, dedicated test machines, and multiple runners in CI/CD. These machines often differ in operating system, file paths, network ports, browsers, resources, and how services are accessed. If those differences are mixed into a single configuration file, tests may pass on one machine and fail on another; switching machines can also force the team to edit source code or overwrite someone else's configuration.

In testing operations, configuration describing shared suite behavior and rules must be separated from configuration describing each machine's local resources. At the same time, environment-specific configuration such as QA or staging must be identified separately. Clear layering helps the team prepare consistent runs, isolate resources across workers, protect sensitive information, and accurately record the conditions that produced a result.

## 1. Distinguishing Configuration Scopes

Not every value that changes between two runs is machine-specific configuration. Before deciding where to place a value, identify its scope and owner.

| Scope | Description | Examples | Appropriate Management Location |
|---|---|---|---|
| Shared | Rules and values applied consistently to the test suite or project. | Default timeout, retry policy, suite name, log standard, default browser. | Configuration file managed in the repository or shared configuration system. |
| Per-environment | Values that vary across QA, staging, or integration environments. | Base URL, database type, sandbox endpoint, per-environment feature flags. | Managed and approved environment configuration file or record. |
| Machine/runner-specific | Information tied to a specific execution machine or worker. | Installed browser path, temp directory, local port, device ID, available worker count. | Local file excluded from version control, runner environment variables, or resource allocation mechanism. |
| Secret | Values requiring access control and lifecycle management. | Password, token, private key, database credentials. | Secret manager or runtime platform secret provisioning mechanism. |
| Per-run | Information meaningful only for a single execution. | Run ID, build ID, timestamp, commit SHA, selected test list. | Metadata of the test run, pipeline, or execution record. |

For example: the QA API base URL is per-environment configuration, whereas the local port that a mock server binds to on a runner is runner-specific configuration. The suite's default timeout can be shared; a temporarily increased timeout to investigate a test must be recorded as an override with clear scope and rationale.

Do not place every difference into local files. If two runners both execute in the QA environment but one runner accidentally points to a different endpoint, results between the two machines are no longer comparable. Machine-specific configuration should only contain differences genuinely originating from that machine's resources or capabilities.

## 2. Design Principles for Shared Configuration

Shared configuration describes how the test suite behaves by default. It must be readable, versioned, owned, and usable across multiple machines without containing personal paths or credentials.

### 2.1. Store Only Values with Shared Meaning

Values typically suitable for shared configuration include:

- Naming conventions for suites, test groups, and default log levels.
- Default timeouts for operations or test groups, along with units.
- Approved retry policies and retry count limits.
- Logical default browser or runtime, such as `chromium`, not an executable path on a specific machine.
- Rules for capturing screenshots, saving traces, logs, and reports on test failure.
- Rules for data creation, cleanup, and test isolation.
- Non-secret test toggle flags applied uniformly.
- Configuration schema, defaults, and valid limits.

Shared values should be chosen to work under the project's officially supported conditions. Do not use the strongest personal machine's settings as defaults for all runners if other machines lack the same resources.

### 2.2. Avoid Machine-Dependent Details

Do not put the following values into shared files if they are only valid on one machine:

- Absolute paths such as `C:\Users\An\Downloads\chromedriver.exe` or `/home/dev/tools/browser`.
- Hostnames, local IP addresses, usernames, or personal home directories.
- Manually chosen local ports that might already be in use by another process.
- Device IDs, serial numbers, or device names tied to a single runner.
- CPU counts, worker counts, or memory limits derived from one machine's hardware.
- Personal log file, screenshot, or temporary directory paths.

Instead of writing a specific executable path, shared configuration can specify the logical browser and let the machine config layer or discovery mechanism locate the executable on the machine. Instead of fixing port `8080` for every process, ask the operating system to allocate a free port and pass the actual port into the test.

### 2.3. Include Schema and Input Validation

Each configuration key needs a name, data type, meaning, unit, default value, and validation rule. For example, `request_timeout_seconds` must be a positive number; `browser` only accepts values from the supported list; `parallel_workers` must fit runner capacity.

Validate configuration as soon as the test run initializes. If a required value is missing, has the wrong type, or points to a nonexistent path, fail early with the key name and configuration source. Avoid letting tests run for a long time only to fail due to an invalid configuration value.

### 2.4. Manage Changes and Versions

Shared configuration affects many people and pipelines. Therefore, review changes just like source code changes: state the reason, assess suite impact, check the schema, confirm compatibility, and record the revision. When renaming or removing keys, provide a transition period or update all call sites together.

If shared configuration is stored in a repository, the test run should record the commit/revision of that file. If retrieved from an external configuration system, store the ID or version record provided by the system.

## 3. Managing Machine- and Runner-Specific Configuration

Machine-specific configuration provides information for the test suite to use local resources. It should not alter business rules or test pass/fail criteria.

### 3.1. Values Belonging in Machine Config

Common examples:

- Installation paths for browsers, drivers, SDKs, or supporting tools.
- Cache directory, temp directory, and local artifact storage paths.
- Local ports for mock servers, proxies, web servers, or temporary databases.
- Device ID, simulator ID, device name, or capabilities of devices attached to the runner.
- Max worker count, CPU/memory limits, or concurrency limits advertised by the runner.
- Addresses of simulated services running on the machine's loopback interface.
- Local proxy information or trusted certificates provisioned specifically for the runner.

Machine config can be stored in files like `config.local.yaml`, `.env.local`, or agent configuration. This file is usually not committed if it contains paths, machine names, or personal values. Provide a template file stripped of personal values so new team members know which keys to declare.

### 3.2. Discover Resources Instead of Hardcoding Values

Prefer discovery when values can be obtained from the operating system or runner:

- Use runner-provided environment variables to determine workspace or artifact directories.
- Locate executables via `PATH` or browser manager configuration rather than hardcoding personal paths.
- Request a free port from the OS for local services, then pass the allocated port to tests.
- Derive worker count from container/agent resource limits rather than defaulting to a developer machine.
- Acquire devices from a device farm or scheduler rather than pinning serial numbers in test code.

Discovery needs clear fallback rules. If no compatible browser or device is found, the test run must report a missing capability before execution. Do not silently switch to another browser or device, as doing so alters the test scope.

### 3.3. Isolate Resources Across Machines and Workers

When multiple runners operate concurrently, do not share a temp path, fixed port, database name, or mutable account. Each worker should have its own workspace or resource names constructed from the run ID and worker ID.

Example:

```text
artifacts/
  run-2026-12-11-001/
    worker-01/
      logs/
      screenshots/
      temp/
    worker-02/
      logs/
      screenshots/
      temp/
```

Isolation prevents tests from overwriting files, reading the wrong evidence, or deleting another worker's data. After execution, artifacts should be transferred to shared storage with clear run/worker identifiers.

### 3.4. Local Files and Version Control Rules

If the project uses machine-specific files, define:

- Local file name and search locations.
- Template file is committed; file with real values is ignored.
- How to create the local file initially and update it when the schema changes.
- Permission rules and handling of sensitive data.
- How CI supplies corresponding values without manual file creation.

Example directory layout:

```text
config/
  shared.yaml             # Shared configuration, committed
  environments/
    qa.yaml               # Managed QA configuration
    staging.yaml          # Managed staging configuration
  machine.example.yaml    # Template for machine-specific configuration
  machine.local.yaml      # Local values, not committed
```

Ignore rules must target the local file specifically. Do not ignore the entire `config` directory, which could exclude shared files that need review and version control.

## 4. Separating Per-Environment Configuration from Machine-Specific Configuration

This is a common point of confusion when organizing multi-layered configuration. A QA environment is a logical scope with endpoints, data, and policies shared across the team; a runner machine is merely where tests execute against that environment.

For example:

- `api_base_url=https://qa-api.example.test` is QA configuration.
- `browser=chromium` can be shared configuration.
- `browser_binary=/opt/browser/chrome` is runner-specific configuration if it cannot be auto-discovered.
- `local_mock_port=0` can ask the OS to assign a free port on each runner.
- `payment_provider_token` is a secret provisioned by environment and job permissions.

Do not place the QA endpoint in each machine's local file if everyone needs the same endpoint. That creates divergent copies and forces newcomers to hunt for values. Likewise, do not put runner executable paths into the QA file because the same environment may be tested from multiple operating systems.

## 5. Defining Load Order and Configuration Overrides

With multiple configuration layers, the test application needs a deterministic precedence rule. If override order is unclear, two people may read the same files yet run with different effective values.

### 5.1. A Reference Precedence Order

A model from lowest to highest priority could be:

1. Defaults in schema or code.
2. Project shared configuration.
3. Selected environment configuration.
4. Machine/runner-specific configuration.
5. Explicit per-run overrides, such as CLI arguments or pipeline-passed environment variables.
6. Secrets resolved from the secret manager per job permissions.

This is an organizational example, not a mandatory order for every framework. Projects must publish their actual order, especially for secrets and platform-managed values. Some systems should not allow machine config to override environment endpoints or safety criteria.

### 5.2. Override Rules Must Be Bounded

Do not allow every layer to override every key. Keys can be grouped as follows:

- Shared keys must not be overridden locally, such as assertion rules or release gate criteria.
- Environment keys may only be selected via an approved environment profile.
- Machine-specific keys are allowed to change paths, ports, devices, and resource limits.
- Secret keys may only be resolved from an approved secret provider.
- Per-run keys may only be passed by the pipeline or authorized operators.

If a shared value needs to be overridden for investigation, record the reason, requester, test scope, expiration, and effective value. Do not leave temporary overrides indefinitely in local files.

### 5.3. Record Effective Configuration

When initializing a test run, the system should generate an effective configuration record stripped of sensitive data. The record should show which layer each value came from, which revision, and which overrides were applied.

For example, the report may log:

```text
browser = chromium                 source=shared.yaml@rev-42
api_base_url = https://qa-api...   source=environment/qa.yaml@rev-18
browser_binary = /opt/chrome       source=machine.local.yaml
parallel_workers = 4               source=runner capability
request_timeout_seconds = 20       source=run override; reason=QA-218
payment_provider_token = [REDACTED] source=secret-manager@version-7
```

It is unnecessary to store every key if irrelevant, but values capable of affecting outcomes must be traceable. Secret values should only be represented by reference name, version, or resolution status, never storing actual content.

## 6. Protecting Secrets and Sensitive Data

Excluding local files from version control does not automatically make secrets safe. Local files can be copied, synced to the cloud, attached to issues, or accidentally written to logs. Secrets need a dedicated management mechanism.

### 6.1. Do Not Store Secrets in Shared Configuration Files

Do not commit passwords, tokens, private keys, cookies, database credentials, or connection strings containing authentication details. Shared files should only declare reference names or keys to resolve, for example:

```yaml
services:
  payment_provider:
    base_url: "${PAYMENT_PROVIDER_URL}"
    token_secret_ref: "qa/payment-provider/token"
```

Tokens are supplied by a secret manager or pipeline credential-binding mechanism. Never put real token values into `${PAYMENT_PROVIDER_URL}` or any template file.

### 6.2. Provision Secrets by Environment and Job Identity

CI jobs should receive least-privilege permissions and only access secrets belonging to the corresponding environment. For example, a QA job only needs a sandbox token, not staging or production credentials. If the platform supports short-lived workload identities, prefer that mechanism over long-lived credentials stored on runners.

### 6.3. Redact Logs and Artifacts

Before saving effective configuration, logs, or reports, strip secrets and personal data. Check nested fields, HTTP headers, query parameters, and exception messages because tokens can appear outside keys named `password`.

If a secret exposure is detected, follow the organization's incident response process: revoke or rotate credentials, assess access scope, and purge storage locations within authorized boundaries. Do not merely delete visible log lines and keep using the exposed credential.

## 7. Multi-Layer Configuration Example

The example below illustrates shared configuration, QA configuration, and a machine-specific file. Key names and structures should be adapted to the project's framework.

**Shared configuration — `config/shared.yaml`:**

```yaml
test_run:
  default_timeout_seconds: 20
  retry:
    max_attempts: 1
    retry_on_infrastructure_error: false
  artifacts:
    save_screenshot_on_failure: true
    save_trace_on_failure: true

browser:
  name: "chromium"
  headless: true

execution:
  parallel_workers: 2
  log_level: "INFO"
```

**Environment configuration — `config/environments/qa.yaml`:**

```yaml
environment:
  name: "qa"
  api_base_url: "https://qa-api.example.test"
  web_base_url: "https://qa.example.test"

services:
  payment_provider:
    mode: "sandbox"
    base_url: "https://sandbox-payments.example.test"

features:
  payment_callback_v2: true
```

**Machine-specific template — `config/machine.example.yaml`:**

```yaml
machine:
  browser_binary: ""       # Leave blank if runner auto-discovers
  artifact_root: ""        # Taken from workspace if blank
  local_mock_port: 0        # 0 requests OS to assign a free port

execution:
  parallel_workers: 2       # Do not exceed runner capacity
  device_id: ""             # Declare only when test needs a fixed device
```

**Local file — `config/machine.local.yaml`:**

```yaml
machine:
  browser_binary: "/opt/chromium/chrome"
  artifact_root: "/var/tmp/test-artifacts"
  local_mock_port: 0

execution:
  parallel_workers: 4
  device_id: ""
```

In this example, machine config provides browser and artifact locations on a Linux runner, while base URLs and feature flags come from the QA profile. The effective `parallel_workers` value must obey both shared limits and runner capacity; do not blindly take the higher value just because the machine config layer can override.

## 8. Loading Configuration in the Test Program

A configuration loader should perform the following tasks in a clear order:

1. Read schema and built-in defaults.
2. Load shared configuration.
3. Load the selected environment profile.
4. Load machine config if present and permitted.
5. Accept per-run overrides from pipeline/CLI per allowlist.
6. Resolve secret references via the configured provider.
7. Validate types, valid values, required keys, and compatibility rules.
8. Generate a redacted effective configuration snapshot and initialize the test run.

If the machine config file does not exist, the loader can use discovery or defaults for optional keys. If a required key cannot be discovered, raise a clear error instead of silently using another machine's value.

### 8.1. Pseudocode for the Merging Mechanism

```python
def load_run_config(shared, environment, machine, cli_overrides, secret_provider):
    config = load_defaults_and_schema()
    config = merge_allowed(config, shared, source="shared")
    config = merge_allowed(config, environment, source="environment")
    config = merge_allowed(config, machine, source="machine")
    config = merge_allowed(config, cli_overrides, source="run")

    validate_schema(config)
    config = resolve_secret_references(config, secret_provider)
    validate_runtime_requirements(config)

    return config
```

`merge_allowed` must check the allowlist per key and record the source of the final value. Do not use unrestricted generic recursive merging, because machine config could accidentally overwrite environment keys or critical test policies.

### 8.2. Example Input Configuration Validation

```python
from pathlib import Path

def validate_machine_config(config):
    binary = config["machine"].get("browser_binary", "")
    if binary and not Path(binary).is_file():
        raise ValueError("machine.browser_binary does not exist")

    workers = config["execution"]["parallel_workers"]
    if not isinstance(workers, int) or workers < 1:
        raise ValueError("execution.parallel_workers must be a positive integer")

    port = config["machine"].get("local_mock_port", 0)
    if not isinstance(port, int) or not 0 <= port <= 65535:
        raise ValueError("machine.local_mock_port must be between 0 and 65535")
```

This illustrates structural validation. In actual implementation, verify permissions, port-binding capability, browser version, and browser-driver compatibility before running tests.

## 9. Integrating Configuration into CI/CD

CI runners are typically provisioned fresh or reused depending on platform policy. Do not rely on leftover local files from previous runs.

### 9.1. Provision Runner Configuration Deterministically

Pipelines should explicitly declare:

- Permitted environment profile.
- Runner image or type containing required browsers/runtimes.
- Non-sensitive environment variables and secret bindings.
- Platform-provided workspace/artifact directories.
- Worker, CPU, memory, and job timeout limits.
- Pre-run configuration validation steps.

For long-lived runners, include drift checks to detect browsers, drivers, SDKs, or local files altered out-of-band. For ephemeral runners, initialize from managed images and provide only the values needed for the job.

### 9.2. Do Not Reuse Unverified Local Files

A reused runner may retain `machine.local.yaml` from a previous job. If that file contains old endpoints, device IDs, or overrides, the new job may run with wrong configuration. Generate local files from templates or secret bindings per job, verify permissions, and delete temporary data per policy upon completion.

### 9.3. Store Effective Configuration Alongside Results

Each pipeline run should store:

- Shared configuration revision.
- Environment profile name and revision.
- Runner/image type and granted capabilities.
- Machine-specific keys affecting tests, after stripping sensitive data.
- Overrides passed to the run and their rationale.
- Configuration validation result, timestamp, and test run ID.

There is no need to save all runner environment variables, as they may contain secrets or unrelated internal information. Only save an allowlist of values needed for traceability and the redacted snapshot.

## 10. Handling Configuration Errors and Deviations

When tests fail, check configuration sources before blaming the product. A failure can stem from wrong shared configuration, wrong environment profile, stale machine config, missing runner capability, or an unrecorded override.

| Symptom | Possible Configuration Cause | Investigation Direction |
|---|---|---|
| Only one machine cannot find browser | Wrong machine-specific executable path or browser version. | Check machine config, `PATH`, browser discovery, and runner capabilities. |
| Multiple machines call wrong endpoint | Wrong environment profile or configuration load order. | Check environment selector and effective base URL value. |
| Parallel tests overwrite files | Shared artifact or data directory across workers. | Create isolated workspaces per run/worker ID and verify cleanup. |
| Random port bind error or port in use | Fixed local port or lingering old process. | Use OS-allocated ports, record actual port, and clean up owned processes. |
| CI differs from developer machine | Runner image, environment variables, capabilities, or local overrides differ. | Compare redacted configuration snapshots and runner versions. |
| Feature takes different branch | Inconsistent feature flags or environment profiles. | Check effective values, flag scope, and update timestamps. |
| Authentication error with external service | Wrong secret reference, permissions, or secret version. | Check bindings and permissions via secret manager; do not print secrets to logs. |
| Only one worker has anomalous results | Worker machine config or resource drift. | Cross-check runner identity, config revision, resource limits, and worker artifacts. |

If configuration must be changed to investigate, create a scoped override, record the reason and expiration, and re-run under recorded conditions. Do not silently edit shared files just to make one specific test pass.

## 11. Pre-Run Configuration Organization Checklist

Before starting a test run, confirm:

- [ ] Every key is classified as shared, per-environment, machine-specific, secret, or per-run.
- [ ] Shared configuration contains no personal paths, machine names, or secrets.
- [ ] Per-environment configuration is properly selected and has a defined revision/source.
- [ ] Machine config contains only machine/runner-dependent values and has a matching template file.
- [ ] Local files are excluded from version control with proper scope; shared files remain version-controlled.
- [ ] Load order and override allowlists are clearly defined.
- [ ] Schema validation checks required keys, types, units, and valid values.
- [ ] Browsers, drivers, SDKs, devices, and capabilities are ready.
- [ ] Ports, temp directories, workspaces, and data are isolated across workers.
- [ ] Secrets are provisioned from a secure source with least privilege and logs are redacted.
- [ ] Effective configuration snapshot includes source/revision, excludes secrets, and is tied to the test run.
- [ ] Runners do not reuse stale overrides or local files from previous jobs.

If a mandatory condition is not met, stop the tests depending on that configuration and record a blocker. Independent parts may continue if permitted by the test plan and the limitation is clearly stated in the results.

## 12. Maintaining Configuration as the Test Suite Grows

When adding a new framework, browser, environment, or runner type, update the schema and template files before asking team members to create keys manually. Review impacts on active profiles, override rules, secret bindings, and pipelines. Do not let a new key mean different things between local machines and CI.

Periodically review unused keys, long-lived overrides, machine configs mismatched with the schema, runner drift, and outdated environment profiles. When renaming or removing keys, update loaders, documentation, template files, and pipelines in one reviewable change.

When a test is flaky, compare effective configurations across runs, including runner image, browser, worker count, endpoints, feature flags, and dependencies. If conditions differ, identify which factor contributes before editing assertions or increasing retries. Saving snapshots helps the team distinguish product defects from execution environment differences.

Separating shared configuration from machine-specific configuration enables a single test suite to run across diverse runners while preserving consistent rules. When per-environment configuration, machine config, and secrets are managed within proper boundaries, every run can be reconstructed, compared, and traced with concrete evidence.
