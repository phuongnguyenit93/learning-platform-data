# Parameterizing Environments, Endpoints, and Test Accounts

Parameterizing environments, endpoints, and test accounts is the practice of separating values that change by execution target or per run from test logic. As a result, the same test suite can run on a developer workstation, an integration environment, staging, or a CI/CD pipeline without modifying test code every time the environment changes.

A test may verify login, order creation, or authorization. The test logic describes the behavior to verify; configuration provides the application address, dependency service endpoints, accounts with appropriate roles, timeouts, locale, and execution conditions. Authentication information such as passwords, tokens, and private keys is supplied through a controlled secret management mechanism.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** service, configuration is part of test evidence. If a run uses the wrong endpoint, an overly privileged account, or an unexpected feature flag, the results may not reflect the quality of the build. To reproduce and trace results, the team must know which configuration was selected, which values took effect, which source provided each value, and which version was applied.

## 1. Goals of Parameterization

Parameterization solves common problems encountered when operating a test suite:

- **Reusability:** a single test suite can run across multiple environments using appropriate profiles.
- **Reproducibility:** the team can restore the endpoints, accounts, feature flags, and execution conditions of a test run.
- **Maintainability:** changing a hostname, timeout, or account does not require editing multiple tests.
- **Control:** configuration is validated before tests start, enabling early detection of missing values or selecting the wrong environment.
- **Isolation:** each worker or test run can receive its own account and data namespace.
- **Security:** credentials are retrieved from a secret manager or CI/CD secret store rather than hardcoded in source code.
- **Traceability:** configuration metadata is attached to the build, suite, run ID, and evidence.

If URLs are written directly in multiple tests, switching environments easily leads to divergent code branches. If an administrator account is used for all tests, authorization checks may yield false results. If a pipeline silently uses default values when configuration is missing, tests may run against the wrong system. Good parameterization must prevent these situations through clear rules and early checks.

## 2. Distinguishing Environment Configuration, Test Parameters, and Secrets

Three categories of data serve different purposes and must be managed separately.

| Category | Purpose | Examples |
|---|---|---|
| Environment configuration | Describes where and under what conditions tests run | Environment name, base URL, locale, timezone, timeout |
| Scenario parameters | Describes data or variants of the scenario under test | Product quantity, currency, expected status, feature flag |
| Secret | Grants authentication or access permissions | Password, API token, client secret, private key |

For example, `APP_BASE_URL` is environment configuration; `ORDER_QUANTITY=3` is a scenario parameter; `PAYMENT_API_TOKEN` is a secret. Not every environment variable is a secret. Conversely, a username, tenant ID, or internal hostname may be classified by the organization as restricted information even though it is not a password.

A useful rule of thumb is:

- Environment configuration determines **where** and **how** the test runs.
- Scenario parameters determine the **scenario** the test must verify.
- Secrets determine the **identity** or **access permissions** required.

Do not store secrets in regular YAML or JSON files merely because the application can read those files. Do not place secrets in command-line arguments, documentation examples, reports, or screenshots.

## 3. Values Commonly Requiring Parameterization

Depending on the application, a test profile may contain the following groups:

| Configuration Group | Examples | Reason for Management |
|---|---|---|
| Target environment | local, integration, staging | Select the right execution target and access permissions |
| Application endpoints | Web URL, API URL | The application may be deployed differently across environments |
| Dependency endpoints | Identity, inventory, payment, storage | Services may have independent deployment lifecycles |
| Network parameters | Connection timeout, request timeout, proxy | Affects connectivity and execution duration |
| Application configuration | Feature flags, locale, timezone | Can alter behavior or data formatting |
| Accounts | Reader, buyer, operator, administrator | Each test requires a defined role |
| Secret reference | Secret path or name | Allows retrieving credentials according to job permissions |
| Data | Tenant, namespace, fixture, seed version | Prevents conflicts and supports reproducibility |
| Execution | Worker count, retry policy, test timeout | Controls duration and concurrency level |

It is not necessary to put everything into a single file. Choose a structure suited to the framework and system scale, but maintain one canonical configuration source and consistent value-merging rules.

## 4. Organizing Profiles by Environment

Each environment should have a clearly identified profile. The profile contains non-secret values and references to secrets to retrieve at runtime.

Example YAML configuration:

~~~yaml
settings:
  request_timeout_seconds: 15
  connect_timeout_seconds: 5
  test_timeout_seconds: 90
  max_workers: 4

environments:
  local:
    application:
      base_url: http://127.0.0.1:3000
    services:
      identity:
        base_url: http://127.0.0.1:8081
      orders:
        base_url: http://127.0.0.1:8082
    allowed_hosts:
      - 127.0.0.1

  staging:
    application:
      base_url: https://staging.example.test
    services:
      identity:
        base_url: https://identity-staging.example.test
      orders:
        base_url: https://orders-staging.example.test
    allowed_hosts:
      - staging.example.test
      - identity-staging.example.test
      - orders-staging.example.test

accounts:
  reader:
    role: read-only
    username_env: TEST_READER_USERNAME
    password_secret_ref: qa/staging/reader-password
  order_operator:
    role: order-operator
    username_env: TEST_ORDER_OPERATOR_USERNAME
    password_secret_ref: qa/staging/order-operator-password
~~~

The hostnames, variable names, and secret references in the example are illustrative values. When applying in practice, replace them with organization-approved profiles. Do not put real passwords or tokens into this file.

Configuration can be split into a shared file and override files:

~~~text
config/
  defaults.yml
  environments/
    local.yml
    integration.yml
    staging.yml
  schemas/
    test-run-config.schema.json
.env.example
.env.local
~~~

`defaults.yml` contains safe default values. Environment-specific files only record differing values. `.env.example` only lists variable names and placeholders; `.env.local` contains machine-specific personal configuration and must be excluded from the repository using `.gitignore`.

Avoid duplicating the entire configuration into multiple independent files if doing so causes them to drift apart over time. Use a schema or validation step to ensure every profile has all required fields and correct types.

## 5. Selecting the Environment Explicitly

The environment must be selected via an explicitly named parameter or profile, such as `--target-env=staging` or `TEST_ENV=staging`. Avoid inferring the environment from part of a hostname or branch name. An implicit rule can select the wrong environment when domain names or branches change.

Key principles:

1. Only accept environments present in the allowed list.
2. Record the selected environment in the test run.
3. Verify that endpoints belong to that environment's profile.
4. Do not default `local` or `integration` to `staging` when the parameter is missing.
5. Reject production endpoints in regular test runs.
6. Secret access permissions must depend on the job identity and the selected environment.

For shared environments, require HTTPS and a hostname allowlist. If an approved production testing activity is needed, use a dedicated procedure with clearly defined scope, accounts, data, endpoints, action limits, and responsible owner.

## 6. Parameterizing Application and Dependency Endpoints

A system may include a web frontend, business APIs, an identity provider, inventory, payment, notification, object storage, and a message broker. A single `BASE_URL` variable usually cannot adequately describe all targets that tests need to call.

Name parameters by function:

| Endpoint | Suggested Parameter Name | Purpose |
|---|---|---|
| Web frontend | TEST_WEB_BASE_URL | Navigating browser tests |
| Application API | TEST_API_BASE_URL | Sending business requests |
| Identity provider | TEST_AUTH_ISSUER_URL | Logging in and issuing tokens |
| Inventory | TEST_INVENTORY_BASE_URL | Checking stock levels |
| Payment sandbox | TEST_PAYMENT_BASE_URL | Testing simulated payments |
| Object storage | TEST_STORAGE_ENDPOINT | Reading/writing test files |
| Message broker | TEST_BROKER_ENDPOINT | Testing asynchronous flows |

Standardize how base URLs, paths, and query parameters are combined in a client layer. Do not concatenate strings arbitrarily in individual tests, because that easily produces invalid URLs when paths have `/` slashes, base URLs have prefixes, or queries require URL encoding.

JavaScript example:

~~~javascript
const baseUrl = new URL(config.services.inventory.base_url);
const stockUrl = new URL("v1/stock/check", ensureTrailingSlash(baseUrl));

stockUrl.searchParams.set("sku", testData.sku);

const response = await fetch(stockUrl, {
  method: "GET",
  headers: { "Accept": "application/json" },
  signal: AbortSignal.timeout(config.settings.request_timeout_seconds * 1000)
});
~~~

`ensureTrailingSlash` is an illustrative helper to normalize the base path before joining URLs. In a real project, check the behavior of the URL library in use with the service's path prefix.

Before execution, preflight checks should verify:

- The URL is valid and uses an allowed scheme.
- The hostname belongs to the profile's allowlist.
- DNS and connectivity work from the runner.
- The TLS certificate is valid.
- The health endpoint returns the expected status.
- The service version is compatible with the build under test.
- The URL does not contain a username, password, or token.

Do not place tokens in query strings or URLs in the form `https://user:password@host`. URLs can appear in logs, proxies, browser history, and error reports. Credentials should be sent via headers or an appropriate authentication mechanism, and then redacted from logs.

Do not disable TLS verification to bypass certificate errors. If the environment uses an internal CA, configure the trust store or certificate bundle properly.

## 7. Choosing Mock, Sandbox, or Real Services

Endpoints must match the testing objective:

- **Mock:** isolates the test from dependency services, suitable for unit tests or scenarios requiring deterministic responses.
- **Service virtualization:** simulates the behavior of a complex service when the real service cannot be used.
- **Sandbox:** verifies integration with a provider through their test environment.
- **Real service in a test environment:** verifies interactions among components deployed together.

Clearly record the mode used in test run metadata. A payment test running on a sandbox does not prove production transactions work. A test using mocks likewise does not prove the real service is ready.

For endpoints that can cause external side effects such as email, SMS, payment, or webhooks, default to approved sandboxes, sinks, or mocks. If a test must call a real service, the scope and action limits must be defined beforehand.

## 8. Parameterizing Accounts by Role

Test accounts represent user or system identities and permissions. Each test requires a role appropriate to the behavior under verification.

| Account Profile | Expected Permissions | Suitable Test Group |
|---|---|---|
| anonymous | Not logged in | Accessing public features |
| reader | Read-only | Viewing data and verifying write actions are denied |
| buyer | Create and view owned orders | Checkout and order management |
| order_operator | Process orders within scope | Updating order statuses |
| tenant_admin | Administration within a test tenant | Managing members and tenant settings |
| locked_user | Currently locked | Testing login denial policies |
| service_account | Minimum API permissions | Inter-service integration |

Do not use a single administrator account for the entire suite. Doing so may allow authorization tests to pass actions that regular users are not permitted to perform.

Each account profile should declare:

- Alias and expected role.
- Permitted environments.
- Owner or responsible team.
- Secret reference or credential retrieval method.
- Validity period and rotation rules.
- Required account state before the test.
- How to reset, lock, and revoke it.
- Corresponding tenant or data namespace.

Example account configuration:

~~~yaml
test_accounts:
  reader:
    username_env: TEST_READER_USERNAME
    password_secret_ref: qa/staging/reader-password
    expected_role: read-only

  buyer:
    username_env: TEST_BUYER_USERNAME
    password_secret_ref: qa/staging/buyer-password
    expected_role: buyer
~~~

Usernames may also be considered restricted data. If policy requires, retrieve usernames from the secret store as well. An alias name can be used in reports to identify the profile without exposing the real identity.

## 9. Managing Secrets and Credentials

Secrets are data that can grant access or modify system state. Once a secret appears in source code, logs, or artifacts, revocation and impact assessment can be costly.

Principles to follow:

1. Store secrets in a secret manager or CI/CD secret store with access control.
2. Provision secrets per job, environment, and required duration.
3. Prefer short-lived credentials or workload identities when supported by the platform.
4. Apply least privilege and separate credentials across environments.
5. Do not write secrets into source code, committed config files, or documentation.
6. Do not pass secrets via the command line if arguments may be logged.
7. Do not print the entire configuration object when debugging.
8. Mask or strip `Authorization` headers, cookies, and sensitive fields in request/response logs.
9. Rotate or revoke secrets when expired, suspected of exposure, or no longer needed.
10. Record audit logs for secret access in accordance with organizational policy.

Configuration should only contain references, such as `qa/staging/payment-token`. The runner uses a workload identity or granted mechanism to read the secret at runtime. Do not store secret values in test run snapshots.

If a `.env` file must be used locally, it must be listed in `.gitignore`. `.env.example` only contains variable names and placeholders. CI masking is an additional safeguard, not an absolute guarantee; logging design must avoid collecting secrets from the start.

## 10. Isolating Accounts and Data During Parallel Execution

Running multiple workers shortens pipeline duration, but can create race conditions if multiple tests log in with the same account, edit the same profile, or operate on the same shopping cart.

Commonly used strategies:

| Strategy | Implementation | Suitable When |
|---|---|---|
| Shared read-only account | Multiple tests only read stable state | Lookup tests or non-mutating permission checks |
| Per-worker account | Each worker has its own identity | Tests that update data or sessions |
| Per-test-run account | Each run creates its own group of accounts | Multiple runs operate concurrently |
| Per-test-case account | Each test has an independent identity | Tests that mutate extensive state |
| Ephemeral account | Created before the test and revoked afterward | An identity management API exists with low creation cost |

Data must also be isolated. A namespace can be tied to the run ID and worker ID, such as `qa-run-123-worker-2`. Do not include personal information or secrets in namespace names.

If dedicated accounts cannot be provisioned, lock resources, schedule runs separately, or redesign tests so they do not write to the same state. Every locking mechanism must have timeouts and cleanup so a terminated worker does not hold locks indefinitely.

Tests should prepare the data they need and clean up after execution, even when assertions fail. Avoid having a test depend on records created by another test unless that dependency is an intentional part of the scenario.

## 11. Precedence Order and Configuration Merging

Configuration may come from shared files, environment profiles, run arguments, environment variables, and secret stores. Without precedence rules, the same variable could receive different values depending on how execution is started.

A possible merging rule is:

1. Safe built-in defaults in the framework.
2. Versioned shared configuration file.
3. Selected environment profile.
4. Explicitly passed non-sensitive run parameters.
5. Environment variables provided by the runner or CI/CD to override permitted fields.
6. Secrets resolved separately from the secret store according to job permissions.

This is a reference convention; a project may choose another order. What matters is documenting it as a configuration contract, implementing it consistently, and being able to identify the source of the final value.

Do not allow every variable to override every field. For instance, `TEST_API_BASE_URL` should only override the endpoint if the hostname still belongs to the environment's allowlist. An untrusted pull request must not be allowed to select a profile with high-privilege secret access.

For critical environments and endpoints, require explicit passing. Missing parameters must cause preflight to fail with a message naming the missing field, rather than silently falling back to an old value.

## 12. Validating Configuration Before Execution

Checking configuration at startup helps catch errors before the first test runs. A good preflight check verifies completeness, data types, compatibility, and access permissions.

| Item | Verification |
|---|---|
| Environment | Present in the allowed list |
| Endpoint | Valid URL, host matches profile, scheme complies with policy |
| Service | DNS, connectivity, TLS, and health check pass |
| Account | Profile exists, role and state are correct |
| Secret | Reference exists, job has read permission, credential is valid |
| Timeout | Positive number within bounds |
| Concurrency | Does not exceed runner or environment limits |
| Feature flag | Value matches test objective |
| Data namespace | Valid and does not conflict with other runs |
| Compatibility | E.g., payment sandbox must pair with a sandbox endpoint |

Concise Python validation example:

~~~python
from urllib.parse import urlparse

ALLOWED_ENVIRONMENTS = {"local", "integration", "staging"}

def validate_run_config(config, allowed_hosts):
    errors = []

    environment = config.get("environment")
    if environment not in ALLOWED_ENVIRONMENTS:
        errors.append("environment is missing or not allowed")

    endpoints = {
        "application": config.get("application", {}).get("base_url"),
        "identity": config.get("services", {}).get("identity", {}).get("base_url"),
        "orders": config.get("services", {}).get("orders", {}).get("base_url"),
    }

    for name, value in endpoints.items():
        if not value:
            errors.append(f"{name}.base_url is required")
            continue

        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            errors.append(f"{name}.base_url must be an absolute HTTP(S) URL")
            continue

        if parsed.username or parsed.password:
            errors.append(f"{name}.base_url must not contain credentials")

        if parsed.hostname not in allowed_hosts:
            errors.append(f"{name}.base_url host is not allowed")

        if environment != "local" and parsed.scheme != "https":
            errors.append(f"{name}.base_url must use HTTPS outside local")

    execution = config.get("execution", {})
    if execution.get("request_timeout_seconds", 0) <= 0:
        errors.append("request_timeout_seconds must be positive")

    if execution.get("max_workers", 0) < 1:
        errors.append("max_workers must be at least 1")

    if errors:
        raise ValueError("Invalid test configuration: " + "; ".join(errors))
~~~

This is an illustrative example; schema validation, upper limits, secret reference checks, and account role verification must be added according to the real system. The allowlist must come from a trusted source, never from the endpoint being verified.

Error messages should state the field name and cause without printing sensitive values. For example, "missing services.orders.base_url" is safer than dumping the entire resolved configuration.

## 13. Injecting Configuration into the Test Framework

Once loaded and validated, configuration should be supplied to tests via fixtures, dependency injection, or a shared context object. Tests should not read environment variables individually inside each function, as that creates multiple hard-to-control configuration sources.

Example with pytest:

~~~python
import os
import pytest

from test_settings import load_test_settings

def pytest_addoption(parser):
    parser.addoption(
        "--target-env",
        action="store",
        default=os.getenv("TEST_ENV"),
    )
    parser.addoption(
        "--test-account",
        action="store",
        default=os.getenv("TEST_ACCOUNT", "reader"),
    )

@pytest.fixture(scope="session")
def test_settings(pytestconfig):
    environment = pytestconfig.getoption("--target-env")
    if not environment:
        raise pytest.UsageError("--target-env or TEST_ENV is required")

    return load_test_settings(
        environment=environment,
        account_name=pytestconfig.getoption("--test-account"),
    )

@pytest.fixture(scope="session")
def api_client(test_settings):
    return ApiClient(
        base_url=test_settings.api_base_url,
        timeout=test_settings.request_timeout_seconds,
        credentials=test_settings.credentials,
    )
~~~

`ApiClient` and `load_test_settings` represent project components. Credentials should be fetched from the secret provider during fixture initialization and must not appear in `repr`, logs, or exceptions.

Tests can focus on behavior:

~~~python
def test_reader_cannot_create_order(api_client):
    response = api_client.post(
        "/orders",
        json={"items": ["sample-item"]},
    )

    assert response.status_code == 403
~~~

The execution command only selects the profile and account alias:

~~~bash
pytest --target-env=staging --test-account=reader
~~~

Do not pass passwords in commands. If credentials are missing, endpoints are invalid, or the account profile does not exist, the run must stop during setup with a message that does not expose secrets.

## 14. Configuration Snapshots and Test Run Reproducibility

Storing only a profile name like `staging` may not suffice to reproduce a test run, because the profile contents may be updated later.

Each run should store sanitized metadata including:

- Environment name and config version.
- Commit or version of configuration files.
- Selected endpoints if policy permits storing them.
- Feature flags, locale, timezone, and timeouts.
- Test suite, runner, and dependency versions.
- Account alias and role identifier, without storing passwords.
- Secret reference or version identifier, without storing secret values.
- Data namespace and seeding method.
- Build ID, run ID, configuration resolution timestamp, and worker.

Snapshots must exclude passwords, tokens, cookies, private keys, and sensitive data. Internal endpoints, account names, or tenant IDs must also comply with data classification policies.

A test run's configuration should remain immutable once started. If an endpoint, account, or feature flag must change mid-run, finish or split the run according to team rules and start a new run. Silent changes cause tests within the same run to no longer share the same conditions.

`config_version`, configuration commit, or `config_hash` can be stored to identify the profile. A hash does not replace a saved snapshot and should not be computed over data containing secrets if the output could reveal information through comparison or guessing.

## 15. Integrating into CI/CD

A pipeline should select the environment from a controlled source, validate configuration, resolve secrets, prepare accounts and data, and then run tests.

Conceptual flow:

~~~mermaid
flowchart TD
    A["Commit or trigger"] --> B["Select environment profile"]
    B --> C["Load versioned configuration"]
    C --> D["Validate endpoints and parameters"]
    D --> E{"Preflight passed?"}
    E -- "No" --> F["Stop and report configuration error"]
    E -- "Yes" --> G["Provision secrets per job permissions"]
    G --> H["Prepare accounts and data"]
    H --> I["Execute test suite"]
    I --> J["Save sanitized report"]
    J --> K["Attach config metadata to test run"]
~~~

Illustrative pipeline example:

~~~yaml
test_job:
  inputs:
    environment: integration
    suite: order-regression

  steps:
    - name: Load configuration
      run: load-config --environment integration

    - name: Validate configuration
      run: validate-test-config

    - name: Resolve secrets
      run: resolve-secret-references

    - name: Prepare test accounts and data
      run: prepare-test-fixtures

    - name: Run tests
      run: execute-suite order-regression

    - name: Publish sanitized report
      run: publish-test-report
~~~

This is a conceptual structure, not syntax directly usable on a specific CI platform. When implementing, ensure:

- Environment configuration comes from an approved version.
- Secrets are granted only to jobs that need them.
- Jobs from untrusted pull requests cannot read high-privilege secrets.
- Endpoints are verified before tests start.
- Accounts and data are provisioned per run or worker scope.
- Reports and logs are sanitized before saving.
- Artifacts record config version, build, suite, and run metadata.
- Preflight errors are classified as configuration or environment errors, not automatically as product defects.

Test jobs typically only need permission to call APIs and manipulate data within the assigned namespace. Do not grant full environment administrative permissions if tests do not require them.

## 16. Differences Between Local, Integration, and Staging

The same test suite can run in multiple environments, but profiles and permissions must match the objective.

| Environment | Purpose | Endpoints and Dependencies | Accounts and Data |
|---|---|---|---|
| Local | Fast development and debugging | Localhost, containers, or mocks | Simulated accounts, freshly generated data |
| Integration | Testing inter-component communication | Integration services and sandboxes | Dedicated test accounts, controlled seeding |
| Staging | Verifying close to release configuration | Staging endpoints and approved sandbox services | Staging accounts, synthetic or policy-compliant processed data |

Some systems also have ephemeral environments per pull request or dedicated performance environments. Add corresponding profiles and allowlists rather than implicitly reusing `staging`.

Do not use production as the default environment for tests. If approved production verification is performed, it must follow a dedicated procedure with defined scope, accounts, data, endpoints, action limits, and an accountable owner.

## 17. Detecting and Handling Configuration Drift

Configuration drift occurs when the actual environment differs from the declared configuration. Examples:

- The config file points to a staging endpoint, but an environment variable overrides it with another host.
- DNS or routing sends requests to the wrong service version.
- The account alias is still `reader`, but actual permissions were elevated.
- A feature flag changed between two runs.
- A secret reference points to an expired or revoked credential.
- A worker uses an outdated profile due to configuration caching.

Investigation procedure:

1. Compare the config version and metadata of the two test runs.
2. Inspect final effective values after merging configuration sources.
3. Verify endpoints, hostnames, TLS, and service versions.
4. Check account alias, role, and credential status without printing secrets.
5. Cross-check feature flags and execution parameters.
6. Compare the timing of divergence with deployment or configuration change history.
7. Record the root cause, update the profile, and start a new run with the correct configuration.

Drift should be detected via preflight and periodic checks rather than waiting until many tests fail. If an endpoint or account permission does not match the approved profile, stop the run or mark it `BLOCKED` by convention. Do not proceed under undetermined conditions.

Do not alter old test run history to make it look as though it used the new configuration. Preserve the run's original metadata and attach the fix to the next run.

## 18. Common Mistakes

**Hardcoding URLs in tests:** switching environments requires code edits and easily creates divergent branches. Put endpoints into named profiles.

**Using one base URL for all services:** blurs dependency boundaries and makes per-service configuration checks difficult. Identify endpoints by service.

**Using an admin account for all tests:** defeats the purpose of authorization checks. Choose identities matching the role to verify.

**Sharing a writable account across multiple workers:** creates data conflicts and flaky errors. Isolate accounts or state per worker/run.

**Putting passwords in committed YAML or `.env` files:** credentials can remain in repository history. Use a secret manager or CI/CD secret store; revoke exposed secrets.

**Using silent fallbacks when required variables are missing:** pipelines may run against unintended environments. Fail fast and name the missing field.

**Not checking endpoints before running:** tests may hit the wrong system or unready services. Verify URLs, allowlists, TLS, and health checks.

**Printing the full configuration for debugging:** logs may expose tokens or restricted data. Only log non-sensitive metadata.

**Changing configuration mid-run:** tests no longer run under the same conditions. Create a new run or a recorded execution boundary.

**Storing only the profile name without version:** impossible to know the profile content at execution time. Store the config version or a sanitized snapshot.

**Disabling TLS verification to bypass certificate errors:** masks misconfigured trust settings. Install the appropriate CA or certificate bundle.

**Using uncontrolled real data:** can expose information and make results depend on unexpected state. Use synthetic or policy-compliant processed data.

## 19. Checklist for Configuring a Test Run

**Before running**

- [ ] Select the environment from the allowed list.
- [ ] Load the right configuration file version and profile overrides.
- [ ] Validate required fields, data types, and limits.
- [ ] Verify endpoints, allowlist, TLS, and health checks.
- [ ] Determine mock, sandbox, or real service for each integration.
- [ ] Verify account alias, role, status, and permissions.
- [ ] Verify secret references using the job's identity.
- [ ] Create dedicated namespaces and data per run/worker when needed.
- [ ] Confirm timeouts, concurrency, locale, and timezone.
- [ ] Verify logging does not collect secrets.

**During the run**

- [ ] Keep configuration immutable within the test run scope.
- [ ] Monitor endpoint, authentication, and credential expiration errors.
- [ ] Record config version and required metadata in the run.
- [ ] Do not print tokens, passwords, cookies, or private keys.
- [ ] Watch for account and data conflicts during parallel execution.
- [ ] Record any controlled configuration changes.

**After the run**

- [ ] Save a sanitized configuration snapshot or config version.
- [ ] Verify reports and artifacts have removed sensitive data.
- [ ] Revoke or clean up temporary accounts, tokens, and namespaces per policy.
- [ ] Record any detected drift or configuration errors.
- [ ] Rotate or revoke credentials if exposure is suspected.
- [ ] Maintain links among run, build, suite, config version, and evidence.

## 20. Operational Principles

Parameterizing environments, endpoints, and test accounts requires upholding the following principles:

1. **Separate configuration from test logic:** environment changes do not require editing scenario code.
2. **Clear configuration sources:** every value has a defined source, precedence order, and data type.
3. **Bounded endpoints:** only call hosts permitted for the selected environment.
4. **Role-accurate identities:** accounts reflect the permissions under test and have owners.
5. **Protected secrets:** credentials are supplied through secure mechanisms and never appear in logs or snapshots.
6. **Early validation:** missing or invalid values must be caught before execution.
7. **Reproducible runs:** configuration metadata, versions, and run conditions are saved after removing sensitive data.
8. **Isolated resources:** accounts and data avoid conflicts across workers and test runs.
9. **Auditable changes:** configuration of an active run is never silently modified.
10. **Least privilege:** runners have only the permissions needed in their assigned environment and namespace.

When configuration is parameterized and controlled, the same test suite can run across multiple environments while maintaining consistent logic. Endpoints are verified, accounts reflect the right roles, secrets are protected, and configuration versions are tied to test runs. As a result, the team can reproduce test conditions, investigate discrepancies, and evaluate results based on clear evidence.
