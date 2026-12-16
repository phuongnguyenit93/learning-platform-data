# Printing Useful Configuration Without Exposing Secrets

When a test run fails, teams typically need to know which environment, browser, timeout, worker count, feature flags, and configuration version the application used. Printing configuration enables rapid diagnosis, yet dumping the entire configuration object or all environment variables can expose passwords, tokens, cookies, private keys, user data, and internal endpoints.

In testing operations, configuration output must be designed as a purposeful report: display only approved fields, retain enough information to explain execution conditions, and strip sensitive data before logging or saving artifacts. This practice is especially critical in CI/CD, where logs, traces, and reports may be shared more broadly than secret access permissions.

## 1. Define the Purpose Before Printing Configuration

Not every configuration value belongs in logs. Before adding a field to a report, identify the question that field helps answer.

For example, when investigating a test behaving differently between a developer workstation and CI, the team may need to know:

- Did the test run belong to QA or staging?
- Which build, commit, and configuration revision were used?
- Which browser, headless mode, and runtime version ran?
- What were the effective timeout, retry policy, and worker count?
- Were test-relevant feature flags enabled or disabled?
- What capabilities or resource limits did the runner have?
- Were any overrides applied to the run and who requested them?

Answering these questions rarely requires passwords, access tokens, cookies, private keys, or the full contents of configuration files. If a field does not help explain or reproduce results, do not automatically emit it to logs.

## 2. Classify Data Before Logging

Each configuration field should be classified before appearing in output. A practical classification scheme includes:

| Category | Examples | Logging Handling |
|---|---|---|
| Project-public | Environment name `qa`, browser `chromium`, headless mode | Safe to log if permitted and diagnostically useful. |
| Internal operational | Service host, namespace name, workspace path, device ID | Log only when needed and readers are authorized. May shorten or replace with less sensitive identifiers. |
| Authentication secrets | Passwords, tokens, API keys, cookies, private keys, connection strings with credentials | Never log values. Never include in configuration reports. |
| Personal or sensitive test data | Real emails, phone numbers, customer IDs, request payloads containing personal data | Use synthetic data, mask/redact, or log only non-identifiable test identifiers. |
| Access-enabling data | URLs with userinfo, query tokens, signed URLs, session IDs, authorization headers | Strip or replace with safe labels; never log raw URLs. |

Do not assume a value is safe merely because the key name omits `password` or `token`. For example, a URL may carry credentials in userinfo or a signature in the query string; an exception message may echo authentication headers. Evaluate both content and usage context.

## 3. Prefer an Allowlist Over Dumping Everything and Redacting Later

The primary control is constructing a dedicated summary configuration for logging via an allowlist. Only selected fields with defined types and value domains are permitted in reports.

### 3.1. Selecting Fields by Diagnostic Need

An allowlist may include:

- `run_id`, `build_id`, commit SHA, and approved configuration revision.
- Environment name or test profile.
- Logical browser, browser version, and headless mode.
- Timeouts, worker count, retry count, and execution mode.
- Boolean feature flags directly relevant to the test.
- Schema or migration version if it affects outcomes.
- Normalized runner ID or runner type, if needed to compare across workers.

Do not put an entire config object into the allowlist. Every field needs an owner, data type, and valid values. Free-form values such as URLs, command lines, home paths, secret references, or request bodies require separate review before logging is allowed.

### 3.2. Example Safe Summary Construction in Python

Suppose the application uses nested configuration. Instead of serializing all of `config`, build a new object containing only approved fields:

```python
import json
import logging

logger = logging.getLogger(__name__)

ALLOWED_ENVIRONMENTS = {"qa", "staging"}
ALLOWED_BROWSERS = {"chromium", "firefox", "webkit"}


def safe_config_summary(config):
    environment = config["environment"]["name"]
    browser = config["browser"]["name"]
    workers = config["execution"]["parallel_workers"]
    timeout = config["test_run"]["timeout_seconds"]
    headless = config["browser"]["headless"]
    payment_callback_v2 = config["features"]["payment_callback_v2"]
    config_revision = config["metadata"]["config_revision"]

    if environment not in ALLOWED_ENVIRONMENTS:
        raise ValueError("Unsupported environment in run configuration")
    if browser not in ALLOWED_BROWSERS:
        raise ValueError("Unsupported browser in run configuration")
    if type(workers) is not int or workers < 1:
        raise ValueError("parallel_workers must be a positive integer")
    if type(timeout) not in (int, float) or timeout <= 0:
        raise ValueError("timeout_seconds must be a positive number")
    if type(headless) is not bool:
        raise ValueError("headless must be a boolean")
    if type(payment_callback_v2) is not bool:
        raise ValueError("payment_callback_v2 must be a boolean")
    if not isinstance(config_revision, str) or not config_revision:
        raise ValueError("config_revision must be a non-empty string")

    return {
        "environment": environment,
        "browser": browser,
        "headless": headless,
        "parallel_workers": workers,
        "timeout_seconds": timeout,
        "payment_callback_v2": payment_callback_v2,
        "config_revision": config_revision,
    }


summary = safe_config_summary(config)
logger.info(
    "test_run_config=%s",
    json.dumps(summary, sort_keys=True),
)
```

This snippet illustrates building a new object from fields with known types and value ranges. In production code, validate `payment_callback_v2` and `config_revision` against the corresponding schema as well. Never add a field to the summary solely for debugging convenience without assessing data exposure risk.

### 3.3. Do Not Use `repr` or Dump Entire Objects

The following logging calls carry high risk:

```python
logger.debug("config=%s", config)
logger.debug("config=%r", config)
logger.debug("environment=%s", os.environ)
logger.debug("settings=%s", vars(settings))
```

These calls can print every field, including future fields the log author did not anticipate. When the schema evolves, logs may start containing secrets without any change to the logging code.

Invoke an allowlist-based summary builder and log only the validated result. If a new field is needed for investigation, add it through review and impact assessment before release.

## 4. Redaction as a Defense-in-Depth Layer

Allowlists reduce what enters logs in the first place. Redaction serves as an additional safeguard for complex structured outputs such as exceptions, request metadata, or selected configuration snapshots.

### 4.1. Detecting Sensitive Keys in Nested Data

When handling a multi-level mapping, a recursive filter can mask known sensitive keys:

```python
SENSITIVE_KEY_PARTS = (
    "password",
    "passwd",
    "token",
    "secret",
    "authorization",
    "cookie",
    "api_key",
    "private_key",
    "credential",
)


def is_sensitive_key(key):
    normalized = str(key).lower().replace("-", "_")
    return any(part in normalized for part in SENSITIVE_KEY_PARTS)


def redact_mapping(value):
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            if is_sensitive_key(key):
                result[key] = "[REDACTED]"
            else:
                result[key] = redact_mapping(item)
        return result

    if isinstance(value, list):
        return [redact_mapping(item) for item in value]

    if isinstance(value, tuple):
        return tuple(redact_mapping(item) for item in value)

    return value
```

Usage example:

```python
safe_view = redact_mapping(config_for_diagnostics)
logger.info("diagnostic_config=%s", json.dumps(safe_view, sort_keys=True))
```

This is only a defense-in-depth layer. It cannot guarantee catching every secret because secrets can reside under generic key names like `value`, inside free-form strings, URLs, exceptions, or encoded content. Never rely on recursive redaction as an excuse to dump entire configurations.

### 4.2. Handling URLs, Headers, and Free-Form Strings

URLs can carry usernames/passwords in userinfo, tokens in query strings, or signatures in fragments. When logging endpoints, prefer logging the service name or an approved host. If URL details are needed for diagnostics, parse and extract only allowed components; never log raw URLs.

Example extracting scheme and hostname from a validated URL:

```python
from urllib.parse import urlsplit


def safe_url_origin(url):
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        return "[URL REDACTED]"
    return f"{parts.scheme}://{parts.hostname}"
```

Internal hostnames may also be sensitive. Log the origin only if logging policy allows; otherwise use a service identifier such as `payment-provider-sandbox`.

For HTTP headers, do not log the full dictionary. Permit only correlation headers such as `traceparent` or `x-request-id` if they carry no credentials and are policy-approved. Always strip `Authorization`, `Cookie`, `Set-Cookie`, and similar credential headers.

### 4.3. Redaction Does Not Replace Source Data Control

Secret strings can surface in error messages, stack traces, SQL statements, command lines, or response bodies. No single regular expression catches every secret reliably. Safe output must be enforced where data is created, serialized, and stored.

If using a secret wrapper or dedicated data type, keep secrets inside the wrapper and use a serializer designed to emit a masked representation. Avoid calling unwrap methods solely for logging or debugging. Likewise, do not log hashes of weak or low-entropy secrets; hashes can be reversed through guessing attacks.

## 5. Common Places Where Configuration and Secrets Leak

Secrets do not leak solely via `print(config)`. Inspect the entire data flow during execution.

| Location | Risk | Control |
|---|---|---|
| Application and test framework logs | Debug logs or exceptions print configuration objects. | Use allowlist loggers; control log levels; sanitize exceptions before writing. |
| CI stdout/stderr | Shell commands print environment variables or enable command tracing. | Never dump environments; disable shell tracing around secrets; use CI secret masking as a secondary layer. |
| HTTP request/response logs | Authorization, cookies, query tokens, or sensitive payloads get logged. | Log only allowlisted headers; mask data fields; drop queries and bodies unless needed. |
| Screenshots and videos | Tokens, emails, customer data, or config details appear on screen. | Use synthetic data; mask sensitive regions; restrict access and retention. |
| Browser trace/HAR | Can contain request headers, cookies, URLs, and response bodies. | Configure safe capture, sanitize before upload, and restrict read permissions. |
| Crash dumps and diagnostic bundles | Can contain memory contents, environment variables, and secrets. | Enable only when needed; restrict permissions, retention, and sharing procedures. |
| Artifacts and test reports | Config files, `.env` files, logs, or dumps are uploaded automatically. | Use artifact allowlists; exclude secret files; review before publishing. |
| Command line and process list | Credentials passed as arguments can appear in process listings or command logs. | Use secret bindings, stdin, or restricted-permission temp files as supported; avoid secrets in arguments. |
| Issues, chat, and defect tickets | Reporters paste raw logs or configs. | Provide redacted report templates and guidelines against attaching secrets. |

CI secret masking is not an absolute guarantee. Platforms may fail to mask secrets that are transformed, encoded, truncated, or formatted unexpectedly. Prevent secrets from entering logs at the source.

## 6. Structured Logging and Tracing Configuration Sources

A useful configuration report tells which value was used and which source supplied it, without printing secret content.

### 6.1. Log Identifiers and Revisions Instead of File Contents

Typically useful metadata includes:

- Run ID, build ID, and commit SHA.
- Environment profile and configuration revision.
- Browser/runtime version and runner image.
- Suite name, selector, and count of selected tests.
- List of approved overrides, including key name, source, and rationale.
- Schema validation result and snapshot timestamp.

Logging absolute paths to configuration files is unnecessary because they may reveal usernames or internal directory layouts. Log profile names, revisions, or record identifiers instead. Secret references can also reveal project names, environments, or features; log them only when policy allows and genuinely needed.

### 6.2. Separate Effective Configuration from Secret Resolution

Diagnostic snapshots should store non-sensitive values alongside secret resolution status. Example:

```json
{
  "run_id": "RUN-2026-12-11-014",
  "environment": "qa",
  "config_revision": "qa-profile-rev-18",
  "browser": "chromium",
  "headless": true,
  "parallel_workers": 4,
  "timeout_seconds": 20,
  "payment_callback_v2": true,
  "payment_provider_credential": "configured"
}
```

The `payment_provider_credential` field indicates only that the credential is configured. Never substitute tokens, sensitive secret references, hashes, or partial tokens into snapshots.

### 6.3. Distinguish Intended Configuration from Effective Configuration

During investigation, you may need to know whether a value was overridden. Log as follows:

```text
parallel_workers: value=4 source=runner-capability
timeout_seconds: value=20 source=shared-config
environment: value=qa source=pipeline-profile
payment_provider_credential: state=configured source=secret-provider
```

Do not log secret values or secret paths. For overrides, record the request ID, source, and scope. This reveals when a run used non-default values without exposing authentication data.

## 7. Example Safe Logger Design

A configuration logging function should accept a constructed, validated summary rather than the raw configuration object. This separation reduces the chance a caller accidentally passes the entire configuration.

```python
import json
import logging

logger = logging.getLogger("test-run")


def log_config_summary(summary):
    allowed_fields = {
        "run_id",
        "environment",
        "config_revision",
        "browser",
        "headless",
        "parallel_workers",
        "timeout_seconds",
        "payment_callback_v2",
        "payment_provider_credential",
    }

    unexpected = set(summary) - allowed_fields
    if unexpected:
        raise ValueError(
            "Unexpected fields in config summary: "
            + ", ".join(sorted(unexpected))
        )

    logger.info(
        "test_run_config=%s",
        json.dumps(summary, sort_keys=True),
    )
```

In production implementations, validate types and value ranges of every field in `summary` while controlling where `summary` is built. Checking key names blocks unapproved keys, yet cannot catch a secret placed inside an approved key name. Consequently, field schemas and value ranges must also be validated.

Do not add an `include_secrets=True` parameter or a "dump everything on debug" mode to shared loggers. For deep investigation, use controlled access to the secret source or execution environment instead of writing secrets into logs.

## 8. Testing Anti-Leakage Mechanisms

Safe logging rules must be tested as part of the test suite. Visual code review alone is insufficient because new fields or exception paths can leak secrets into logs later.

### 8.1. Using Synthetic Canary Secrets

In tests, create a fake value with a recognizable marker, such as `CANARY_SECRET_DO_NOT_LOG_7F3A`. Never use real credentials. Inject this value into sensitive-named fields and nested fields, then invoke serializers/loggers.

Verify:

- The canary never appears in logs, stdout, or snapshots.
- Sensitive keys are omitted or replaced with `[REDACTED]`.
- Non-sensitive fields needed for diagnostics still appear.
- URLs with userinfo/query tokens never appear verbatim.
- Exceptions and error messages do not leak the canary.

### 8.2. Example Test Checking Redaction Output

```python
def test_redaction_hides_nested_secret_values():
    canary = "CANARY_SECRET_DO_NOT_LOG_7F3A"
    source = {
        "environment": {"name": "qa"},
        "services": {
            "payment": {
                "api_token": canary,
                "timeout_seconds": 20,
            }
        },
    }

    result = redact_mapping(source)
    rendered = json.dumps(result)

    assert canary not in rendered
    assert result["environment"]["name"] == "qa"
    assert result["services"]["payment"]["api_token"] == "[REDACTED]"
    assert result["services"]["payment"]["timeout_seconds"] == 20
```

This tests the illustrative recursive filter. Add tests for the allowlist summary, actual loggers, URLs, headers, exceptions, CI outputs, and artifacts. Verify final outputs where logs are serialized or uploaded, not merely intermediate objects.

### 8.3. Regression Checks When Schemas Change

When adding configuration fields, code reviews should answer:

- Could the field contain secrets or personal data?
- Is the field permitted to appear in logs?
- Are new validators, redaction rules, or canary tests needed?
- Do artifacts, traces, and reports collect this field automatically?
- Do log readers require special permissions to view the value?

Static checks can be added to flag code serializing whole `config`, `os.environ`, settings objects, or request headers. Static checks serve as review signals; evaluate context because some serialization may occur in internal processing without logging.

## 9. Log Access Permissions, Retention, and Sharing

Even redacted logs may contain internal details such as hostnames, service topologies, workspace paths, or test user identifiers. Therefore, govern logs according to data classification and intended use.

- Grant log and artifact read access only to teams needing diagnostics.
- Set retention periods matching testing and defect investigation policies.
- Use managed storage with access controls and auditing when needed.
- Review files before attaching them to tickets, chats, or reports shared outside the team.
- Do not copy production logs or real customer data into test environments without approval and proper safeguards.
- If a secret is found in uploaded logs, treat it as a credential exposure incident: restrict access, revoke/rotate the secret, and assess copies per organizational procedures.

Do not treat log expiration as proof that a secret is no longer exposed; artifacts may have been downloaded or copied to other systems.

## 10. Checklist Before Enabling Configuration Logging

Before enabling configuration reporting in local tests or CI/CD, confirm:

- [ ] Diagnostic question answered by each logged field is defined.
- [ ] A dedicated allowlist exists for summary configuration; raw configuration objects are never serialized.
- [ ] Loggable fields have clear types, value ranges, and owners.
- [ ] Passwords, tokens, API keys, cookies, private keys, and credentials are never logged.
- [ ] URLs, headers, exceptions, command lines, and free-form strings are reviewed.
- [ ] Secret references and internal operational data are logged only when policy permits.
- [ ] Snapshots record necessary configuration revisions/sources and contain no secrets.
- [ ] Redaction is used as defense-in-depth, not a replacement for allowlists.
- [ ] Logs, traces, HAR files, screenshots, crash dumps, and CI artifacts have dedicated protection rules.
- [ ] Canary tests verify fake secrets never appear in output.
- [ ] Checks run when schemas or loggers change.
- [ ] Read permissions, retention periods, and log-sharing procedures are defined.

If it is unclear whether a field is safe to log, exclude it from the summary until an explicit decision is made. When deep diagnostics are required, prefer authorized access to configuration or secret sources over turning logs into full dumps.

## 11. Maintaining Safety as Test Suites Evolve

Logging changes over time alongside schemas, frameworks, plugins, and pipelines. A new plugin might log request headers automatically; a trace mode might store cookies; a new exception might embed a full URL in its message. Therefore, inspect actual outputs after upgrading tools or enabling debug modes.

Periodically audit sample logs and artifacts from local runs, CI runners, browser automation, and integration services. Confirm redaction policies still hold, canary tests still run, and new fields have not bypassed allowlists. Monitor stdout/stderr, log files, HTML reports, traces, HAR files, and diagnostic bundles.

When a leak incident occurs, preserve evidence per incident response procedures without further spreading sensitive values. Revoke or rotate affected credentials, restrict access to impacted logs, and update anti-leakage tests to prevent recurrence.

A good configuration report provides enough information to reproduce and analyze a test run: environment, versions, browser, timeouts, workers, feature flags, and revisions. By permitting only necessary fields to appear, teams can still diagnose failures while drastically lowering the risk of secret exposure via logs and artifacts.
