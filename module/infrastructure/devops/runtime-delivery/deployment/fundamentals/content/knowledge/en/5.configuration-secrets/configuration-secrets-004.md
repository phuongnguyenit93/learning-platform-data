# Required Configuration, Default Values, and Pre-Startup Validation

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, a deployment delivers an artifact and its configuration into a target environment, launches the application, and verifies that the service works properly. The artifact may remain identical across integration, staging, and production, while runtime configuration typically differs: each environment has its own endpoints, resources, access permissions, and policies.

An application starts correctly only when it receives valid configuration. A missing required value can cause the application to connect to the wrong service or fail to handle requests. An omitted optional value can use a default if that default is safe and appropriate. A present value with the wrong type, wrong format, or a conflict with another setting can also cause the service to malfunction even though the process continues running.

This lesson explains how to classify required and optional configuration, choose safe defaults, define precedence across configuration sources, and validate the entire configuration before the application accepts traffic. The goal is to catch configuration errors early, provide actionable error messages, and avoid exposing secrets in logs.

After this lesson, learners will be able to:

- Distinguish required, optional, and conditional configuration.
- Design safe, bounded, and understandable default values.
- Determine configuration sources and precedence order when multiple sources supply the same key.
- Validate data types, ranges, formats, and cross-field relationships.
- Distinguish configuration validation from dependency health checks.
- Structure a fail-fast workflow before the application accepts traffic while protecting secrets and sensitive information.

## 1. Configuration Governs How an Application Runs

Configuration is the set of values controlling an application's behavior in a specific environment. These values can be supplied via configuration files, environment variables, command-line arguments, configuration management systems, secret managers, or metadata injected into the workload by the deployment platform.

Runtime configuration typically spans these categories:

| Category | Examples | Impact |
|---|---|---|
| Service identity | Service name, version, environment, region | Supports logging, metrics, tracing, and per-environment policies |
| Connectivity | Database URL, broker endpoint, API base URL | Determines which systems the application communicates with |
| Security | Secret references, certificates, audience, identity | Defines how data is authenticated and protected |
| Application behavior | Feature flags, processing modes, business limits | Controls enabled features and how the application responds |
| Performance | Timeouts, connection pools, worker count, cache TTL | Affects latency, throughput, and resource usage |
| Resources | CPU, memory, worker count, batch size | Defines resource consumption limits |
| Observability | Log level, tracing sample rate, metrics endpoint | Supports monitoring and incident investigation |

Configuration must be distinguished from source code and artifacts. Source code defines possible behaviors; artifacts package a built version; configuration selects how that behavior operates in the current environment. A configuration change can substantially alter production behavior even with no new source code commit.

Therefore, configuration requires ownership, naming conventions, version control, and change history. Operations teams must be able to identify exactly which configuration is active for each deployment.

## 2. Classifying Required and Optional Configuration

Not every configuration key must be explicitly provided. Each key should be classified by its role and usage conditions.

**Required configuration** is a value for which no safe fallback exists when the application performs a core function. For example, an API must know the primary database endpoint and the identity used to authenticate against that database. Without either, the application cannot fulfill its purpose.

**Optional configuration** is a value that can be omitted while the application still operates correctly under a defined default behavior. For example, log level may default to INFO, or cache duration may default to an appropriate short interval.

**Conditional configuration** is required only when a specific feature or mode is enabled. For instance, if external payment provider integration is enabled, the provider's endpoint and credentials become required. When the feature is disabled, those keys do not need to be present.

| Classification | When Value Is Missing | Examples | Handling |
|---|---|---|---|
| Required | Cannot start or cannot serve core functionality | Database endpoint, service identity | Report clear error and halt startup |
| Optional | Defined default behavior can be used | Log level, cache TTL | Apply safe default |
| Conditional | Fails only when the associated feature is enabled | Payment provider key when payment integration is enabled | Check condition and require corresponding values |
| Derivable | Can be obtained from environment or trusted metadata | Pod identity, platform-injected region | Derive via clear rules and record source |
| Sensitive | Missing value may disable authentication or encryption | Database password, signing key | Retrieve from secret manager or workload identity; never use dummy secrets in production |

A key should never be marked optional merely to let the application start. If core functionality requires that value, substituting an empty string or dummy value turns a configuration error into a subtle business error that is much harder to detect.

Conversely, do not require every key in every environment. Conditional configuration allows the application to demand only the values needed for active features. This condition must be checked consistently: if `PAYMENT_ENABLED=true`, then `PAYMENT_ENDPOINT` and the corresponding authentication mechanism must be valid.

## 3. Choosing Safe Default Values

A default value is what the application uses when no configuration source supplies the corresponding key. Defaults reduce boilerplate declarations, simplify local development, and provide consistent behavior when optional settings are left blank.

A good default should meet these criteria:

- **Safe:** does not broaden access permissions, disable security controls, or point to production resources unintentionally.
- **Bounded:** timeouts, retries, concurrency, and batch sizes have sensible limits to prevent unbounded resource consumption.
- **Predictable:** operators can understand the behavior when no value is declared.
- **Environment-appropriate:** defaults meant for local development are not automatically applied in production if doing so introduces risk.
- **Observable:** the system can report which keys are using defaults without revealing secrets.
- **Intentional:** defaults are deliberately designed and documented, not leftover temporary values.

Examples of generally reasonable defaults:

| Key | Usable Default | Rationale |
|---|---|---|
| `LOG_LEVEL` | `INFO` | Provides basic operational visibility without excessive log volume |
| `HTTP_PORT` | `8080` | Standard container application port when platform conventions align |
| `REQUEST_TIMEOUT_MS` | `3000` | Caps wait time; adjust according to actual SLOs |
| `CACHE_TTL_SECONDS` | `60` | Short-term caching for suitable data |
| `MAX_RETRIES` | `2` | Bounds retry attempts and prevents infinite retries |
| `METRICS_ENABLED` | `true` or `false` per platform policy | Ensures observability per chosen standard |

These examples are not universal values for every system. Timeouts must reflect business processing duration and downstream service timeouts. Retry counts must account for idempotency, load, and total execution time. Default ports must align with container, service, and health check settings.

Certain values must never have production defaults:

- Passwords, API tokens, private keys, or signing secrets.
- Specific production database endpoints or resources if there is risk of pointing to the wrong environment.
- Administrative identities or broad access permissions.
- Encryption keys requiring uniqueness and confidentiality.
- Modes that bypass authentication or certificate verification.

If a required secret is missing, the application should clearly report the missing secret reference name and exit before serving requests. Never use a fixed string as a default password just to bypass startup failure.

## 4. Defining Precedence Order Across Configuration Sources

A key can appear in multiple sources: application defaults, configuration files, environment variables, command-line arguments, or runtime configuration systems. Without precedence rules, the same workload can receive different values depending on how it is launched.

A common ordering is:

1. Application default values.
2. Common configuration file.
3. Environment-specific configuration file.
4. Platform-injected environment variables.
5. Command-line arguments or deployment parameters with the highest priority.

This is only a design convention; frameworks and platforms may use a different order. What matters is that the system documents and tests its actual ordering. Secrets may be resolved from a secret manager via a dedicated provider; do not assume secrets always behave as a regular override layer.

For example, `LOG_LEVEL` has default `INFO`, staging configuration file sets `DEBUG`, and environment variable `LOG_LEVEL` sets `WARN`. If the rule states environment variables take precedence over files, the application uses `WARN`. Operators must know where the effective value comes from when investigating unexpected configuration.

A clear way to organize documentation is to record for each key:

| Attribute | Description |
|---|---|
| Key | Configuration key name |
| Type | String, integer, boolean, duration, URL, or list |
| Required | Whether it is mandatory |
| Default | Default value if permitted |
| Source precedence | Precedence order across sources |
| Validation | Validity constraints |
| Sensitive | Whether the data is sensitive |
| Owner | Team responsible for changes |

At startup, the application can log metadata such as key name, supplying source, and whether a default was used. Never log secret values or full connection strings containing credentials.

## 5. Validating Data Types, Ranges, and Formats

The mere existence of a key does not guarantee its value is valid. Configuration must be parsed and validated against a schema.

Basic validation types include:

- **Data types:** port must be an integer; feature flag must be a boolean; timeout must parse as a duration.
- **Ranges:** port falls within valid bounds; replica count is non-negative; retry count is bounded.
- **Formats:** URL has a valid scheme and hostname; email, CIDR, or cron expressions follow proper syntax if used by the application.
- **Allowed values:** log level only accepts one of `DEBUG`, `INFO`, `WARN`, `ERROR`.
- **Cross-key constraints:** min replicas must not exceed max replicas; if TLS is enabled, a certificate reference must be present.
- **Environment constraints:** production must not enable debug mode or use local endpoints.
- **Feature constraints:** enabling the payment provider requires its endpoint and credentials to be present.

For example, a configuration might declare:

~~~yaml
server:
  port: 8080
  request_timeout: 3s

database:
  host: db.internal.example
  port: 5432
  name: orders
  connection_pool:
    min: 2
    max: 20

features:
  payment_enabled: true

payment:
  endpoint: https://payments.example/api
  credential_ref: secret://production/checkout/payment-token

logging:
  level: INFO
~~~

The configuration schema should define types and constraints:

~~~text
server.port:
  type: integer
  required: true
  range: 1..65535

server.request_timeout:
  type: duration
  required: false
  default: 3s
  range: greater than 0 and at most 60s

database.host:
  type: hostname
  required: true

database.connection_pool.max:
  type: integer
  required: false
  default: 20
  range: 1..200

features.payment_enabled:
  type: boolean
  required: false
  default: false

payment.endpoint:
  type: URL
  required when payment_enabled is true

payment.credential_ref:
  type: secret reference
  required when payment_enabled is true
~~~

Specific limits must be tuned to load, infrastructure, and business requirements. The schema turns assumptions into automatically verifiable conditions rather than leaving components to guess.

## 6. Validating Relationships Between Values

Some configurations are valid only when evaluated together. This category of errors is easily missed if the application validates each key in isolation.

Examples:

- `DATABASE_TLS=true` while certificate reference is missing.
- `PAYMENT_ENABLED=true` while `PAYMENT_ENDPOINT` is absent.
- `HTTP_PORT` and `METRICS_PORT` collide when the application needs two separate listeners.
- `CONNECTION_POOL_MIN` is greater than `CONNECTION_POOL_MAX`.
- `REQUEST_TIMEOUT` is shorter than the expected maximum retry duration.
- `MAX_RETRIES` is high with no total processing time limit.
- `ENABLE_ADMIN_API=true` in production without an appropriate authentication policy.
- `CACHE_ENABLED=true` while no cache backend endpoint is configured.

Cross-field validation should run after configuration sources have been merged into the effective configuration. Only then does the application have complete information to evaluate cross-key conditions.

A good error message identifies the key or group of keys, the expected condition, and the remediation. For example: `"PAYMENT_ENABLED=true requires PAYMENT_ENDPOINT to be a valid HTTPS URL and PAYMENT_CREDENTIAL_REF to point to an existing secret."` The message does not need—and must not print—the actual credential value.

## 7. Validating Configuration Before Accepting Traffic

The startup flow should include a configuration verification phase before opening request listeners. A clean flow includes:

1. Load defaults and permitted configuration sources.
2. Merge sources according to published precedence order.
3. Parse data types.
4. Check required keys.
5. Check ranges and formats.
6. Check cross-key and environment constraints.
7. Resolve secret references using the appropriate runtime identity.
8. Initialize core components.
9. Mark readiness only when the application is fit to receive traffic.

~~~mermaid
flowchart TD
    A["Start process"] --> B["Load defaults and configuration sources"]
    B --> C["Merge according to precedence"]
    C --> D["Parse and validate schema"]
    D --> E{"Configuration valid?"}
    E -->|No| F["Log safe error and halt startup"]
    E -->|Yes| G["Resolve secrets and initialize components"]
    G --> H{"Core components ready?"}
    H -->|No| I["Bounded retry or report error"]
    H -->|Yes| J["Mark readiness"]
    J --> K["Accept traffic"]
~~~

Configuration validation should happen early, before accepting traffic. If a database endpoint is missing or a port is malformed, halting startup immediately avoids creating an instance that looks healthy but cannot serve properly.

However, not every transient connectivity error should force the process to exit immediately. For instance, a database might still be starting up after a new workload is created. The application can retry connecting for a finite period with backoff while keeping readiness false. If the deadline expires or an error cannot be recovered via retries, the application must report a clear failure state.

## 8. Distinguishing Configuration Validation, Startup Checks, and Readiness

These concepts are related but serve different purposes.

| Check | Question Answered | Examples | Result on Failure |
|---|---|---|---|
| Configuration validation | Are configuration values complete and valid? | Port is a valid number, endpoint URL is valid, secret reference is declared | Halt startup or reject configuration |
| Startup check | Has the application finished initializing? | Load schema, warm cache, initialize runtime | Prevent liveness/readiness from evaluating the app as started |
| Readiness check | Can this instance currently serve traffic? | Core connections ready, listener active, serving state enabled | Remove instance from traffic endpoints |
| Liveness check | Is the process still functioning normally? | Event loop or workers are not deadlocked | Platform may restart the instance |

Configuration validation checks input correctness. Readiness checks current ability to serve. A configuration may be completely valid while the database is temporarily unreachable; in that case, the application is not Ready. Conversely, a health endpoint returning 200 does not prove all configuration keys are set properly if that endpoint only checks process liveness.

Do not place every external dependency check inside liveness probes. If a database temporarily drops connections and liveness fails, the platform may continuously restart every instance, increasing load and prolonging the outage. Readiness is usually more appropriate for temporarily halting traffic to unready instances.

## 9. Fail-Fast and Actionable Error Messages

Fail-fast means detecting and reporting errors early when the application cannot operate properly under its current configuration. This is especially useful for required settings, type mismatches, missing secrets, or safety constraint violations.

A good error message should include:

- Key name or configuration path.
- Error type: missing, parse error, out of range, invalid format, or conflict.
- Expected validity condition.
- Hint on which source to inspect, such as environment variable or config revision.
- Stable error code so pipelines or monitoring systems can classify it.

Example:

~~~text
CONFIG_VALIDATION_FAILED
- key: database.port
- error: out_of_range
- expected: integer between 1 and 65535
- source: environment variable DATABASE_PORT
- action: check deployment configuration and restart the workload
~~~

This message gives operators enough detail to fix the issue without dumping the entire configuration or any secrets.

Configuration errors must not be caught and silently ignored. Logic such as `"if parsing fails, use 0"` can cause the application to start with unpredictable behavior. Use defined defaults for optional keys; for required keys or invalid values, raise an error and halt.

## 10. Managing Secrets During Startup

Secrets are sensitive data used for authentication, signing, encryption, or accessing resources. Examples include database passwords, API tokens, private keys, signing keys, and external service credentials.

Secrets should be managed separately from regular configuration:

- Use a secret manager, workload identity, or short-lived credential issuance where possible.
- Grant least-privilege access per service and environment.
- Store secret references in manifests instead of secret values.
- Resolve secrets using runtime identity after startup via a protected mechanism.
- Never log secrets into logs, exceptions, command lines, metric labels, or trace attributes.
- Never embed secrets into image layers, source repositories, build arguments, or artifact metadata.
- Maintain credential rotation and revocation procedures.
- When a secret cannot be resolved or is invalid, fail in a controlled manner and keep readiness closed.

Environment variables are convenient but not inherently secure. Values can be exposed via process inspection, crash dumps, diagnostic bundles, or logs if the system prints the full environment. When supported by the platform, permission-restricted file mounts or dedicated secret providers may be more appropriate.

When logging configuration status, record only the secret reference name, version, or resolution success/failure. Never log secret values or partial connection strings containing passwords.

## 11. Configuration Changes After Application Startup

Some settings are read once at startup; others can change at runtime. Clearly distinguish between the two.

**Startup-only configuration** consists of values used to initialize listeners, thread pools, database drivers, or components that do not support hot swapping. Changing them requires restarting or rolling out new instances.

**Dynamic configuration** consists of values that can be updated while the application is running, such as feature flags, log levels, or certain business thresholds. Updates require versioning, validation, and handling if new values cannot be applied.

Do not assume environment variables update automatically when the platform updates configuration. Many runtimes read the environment only at process launch. If hot updates are required, an explicit mechanism such as a config provider, file watcher, or authenticated API must exist.

A safe dynamic configuration process should:

1. Receive a versioned configuration revision.
2. Parse and validate the entire new revision before applying.
3. Verify constraints and policies.
4. Apply atomically or switch in a manner that avoids a half-old, half-new state.
5. Record the applied revision.
6. If validation or application fails, retain the last known good configuration and emit an alert.
7. Support rolling back to a previous revision if necessary.

## 12. Example: Checkout API Starting with Environment-Specific Configuration

Suppose a checkout API must listen on HTTP, connect to a database, and optionally integrate with a payment provider. The same image is deployed to staging and production, while endpoints and secret references differ.

Staging configuration:

~~~yaml
environment: staging

server:
  port: 8080
  request_timeout: 3s

database:
  host: postgres.staging.internal
  port: 5432
  name: checkout
  credential_ref: secret://staging/checkout/database

features:
  payment_enabled: true

payment:
  endpoint: https://sandbox-payments.example/api
  credential_ref: secret://staging/checkout/payment
~~~

Production configuration:

~~~yaml
environment: production

server:
  port: 8080
  request_timeout: 2s

database:
  host: postgres.production.internal
  port: 5432
  name: checkout
  credential_ref: secret://production/checkout/database

features:
  payment_enabled: true

payment:
  endpoint: https://payments.example/api
  credential_ref: secret://production/checkout/payment
~~~

Both environments use the same artifact but separate endpoints and secret references. The application must validate:

- `SERVER_PORT` is an integer within the allowed range.
- `DATABASE_HOST` and `DATABASE_NAME` are non-empty.
- `DATABASE_CREDENTIAL_REF` can be resolved by the current environment's workload identity.
- Because `PAYMENT_ENABLED=true`, `PAYMENT_ENDPOINT` must be a valid HTTPS URL.
- `PAYMENT_CREDENTIAL_REF` exists and is accessible.
- `REQUEST_TIMEOUT` falls within acceptable service limits.
- The production environment does not enable debug mode or use sandbox endpoints.

If configuration is valid but the database is not yet ready, the application can retry connections with backoff for a finite duration. During that time, readiness stays false so the load balancer sends no traffic. Once the database and core components are ready, the application marks readiness true.

If `PAYMENT_ENABLED=false` in a test environment, the payment endpoint and credential keys may be omitted. However, once the feature is enabled, validation must enforce both keys before accepting traffic.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using empty strings as defaults for required config | Application starts but fails on the first request | Enforce required checks and fail fast |
| Using default secrets in production | Credentials may be guessable or shared across environments | Use a secret manager or workload identity |
| Not defining precedence | Effective values are hard to explain and inconsistent | Publish precedence order and test it |
| Checking only key existence | Wrong types or out-of-range values slip through | Parse and validate against a schema |
| Validating keys in isolation | Cross-key contradictions go unnoticed | Perform cross-field validation |
| Using development defaults in production | May enable debug mode or point to wrong services | Enforce per-environment policies |
| Logging the full configuration | Exposes passwords, tokens, or private keys | Redact and log safe metadata only |
| Restarting continuously on transient dependency failure | Increases load and prolongs outages | Distinguish startup retries, readiness, and liveness |
| Putting all dependencies in liveness probes | One external outage can restart every instance | Use readiness to reflect serving ability |
| Hot-reloading config without validation | Application enters a half-old, half-new state | Validate first and apply atomically |
| Not recording config revisions | Difficult to trace differences across deployments | Attach revisions to release records |

## 14. Pre-Startup Configuration Checklist

### Designing Configuration Keys

- [ ] Every key has a name, data type, description, and owner.
- [ ] Required, optional, and conditional keys are clearly classified.
- [ ] Defaults are intentional, safe, and bounded.
- [ ] Secrets have no default values in production.
- [ ] Precedence across files, environment, CLI, and providers is documented.

### Pre-Run Validation

- [ ] All required keys are present.
- [ ] Values parse to the expected types and formats.
- [ ] Numeric values and durations fall within allowed ranges.
- [ ] Cross-key constraints are checked.
- [ ] Per-environment policies are enforced.
- [ ] Secret references resolve securely.
- [ ] Errors report the key name and remediation without exposing sensitive values.

### Startup and Serving Verification

- [ ] Core components initialize successfully.
- [ ] Dependency retries use backoff and time limits.
- [ ] Readiness becomes true only when the instance is fit to accept traffic.
- [ ] Liveness does not unnecessarily depend on external services.
- [ ] Logs record config revision and configuration sources without leaking secrets.
- [ ] A clear restart or reload procedure exists when configuration changes.

## 15. Conclusion

Configuration determines how an artifact behaves in each environment. For reliable deployments, teams must clearly classify required, optional, and conditional values; choose safe defaults; define precedence across configuration sources; and validate types, ranges, and cross-key constraints before accepting traffic.

An application should not be considered ready simply because its process is running. Configuration must be valid, secrets must be provisioned securely, core components must be initialized, and readiness must accurately reflect serving capability. When validation runs early, error messages are actionable, and configuration is traceable, teams reduce configuration-induced deployment failures and operate services more reliably.
