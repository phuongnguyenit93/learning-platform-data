# Validating Required Configuration and Detecting Invalid Values

A service may start up successfully yet behave incorrectly because a configuration value is missing, mistyped, or unsuitable for the environment. For example, an API may point to a staging endpoint in production, a connection pool may be sized too large, a timeout may be set to 0, a critical feature flag may be enabled unexpectedly, or a certificate may be about to expire. These errors often surface during deployments, environment changes, or when a dependency changes.

**Configuration validation** is the process of checking whether configuration is complete, has the right data types, falls within valid bounds, and aligns with operational requirements. For secrets, validation must also verify that values come from an authorized source, have proper access permissions, are still valid, and are not exposed in logs or reports.

In Operational Readiness, teams must prove that critical configurations have been identified, checked before release, verified at service startup, and monitored for drift during operations. Services should refuse to start or refuse to accept traffic when an essential configuration is invalid, rather than continuing to run in a state likely to cause hard-to-diagnose failures.

## 1. Configuration determines service behavior

Configuration is the set of values controlling how applications and infrastructure operate without changing source code. It can come from config files, environment variables, command-line arguments, configuration management systems, ConfigMaps, secret stores, configuration databases, or remote control services.

A configuration typically describes:

- Endpoints and connection details for dependencies.
- Timeouts, retries, connection pools, and concurrency limits.
- Resource sizes, worker counts, and queue limits.
- Logging, metrics, tracing, and alerting.
- Feature flags, operating modes, and business limits.
- Authentication policies, access permissions, and certificates.
- Storage paths, backups, retention, and encryption.
- Environment parameters such as region, namespace, tenant, or profile.

Not every configuration value carries the same importance. A missing display label might not affect core operations; an incorrect database endpoint or encryption key can take down the service or compromise data.

Classify configuration by impact:

| Type | Examples | Handling when invalid |
|---|---|---|
| Critical | Database endpoint, signing key reference, identity issuer, encryption mode | Do not start or do not accept traffic; report clear error to owner |
| Operational | Timeout, pool size, retry limit, queue capacity | Reject out-of-bounds values; alert if using unsuitable defaults |
| Security-sensitive | Secret reference, certificate, IAM role, TLS policy | Check permissions and status; do not print sensitive values |
| Optional | Display name, dashboard label, secondary description | Use safe defaults if defined |
| Dynamic | Feature flags, rate limits, certain operational thresholds | Validate on update and retain ability to revert to previous value |

Classification must be tied to each service and environment. A configuration optional in development can become mandatory in production.

## 2. Identifying required configuration

Before writing validation rules, you must know which values the service needs to perform its functions and operate safely. Start from architecture diagrams, dependency lists, SLOs, runbooks, security requirements, and deployment procedures.

For each configuration item, identify:

1. Name and purpose of the value.
2. Component or function using the value.
3. Which environments require the value.
4. Whether the value is mandatory or has a default.
5. Data type, format, valid domain, and unit.
6. Relationships with other configurations.
7. Provisioning source and precedence order.
8. Owner accountable for changes.
9. Behavior when the value is missing or invalid.
10. How to validate without exposing secrets.

An inventory table serves as a good starting point:

| Key | Purpose | Required in production | Type / bounds | Source |
|---|---|---|---|---|
| SERVICE_BASE_URL | Public address of the service | Yes | Valid HTTPS URL | Environment config |
| DATABASE_URL | Database connection | Yes | URI with valid scheme and host | Secret/config store |
| REQUEST_TIMEOUT_MS | Request timeout | Yes | Positive integer within approved range | Config file / environment |
| DB_POOL_MAX | Maximum connections | Yes | Integer matching capacity model | Config file |
| OTEL_EXPORTER_ENDPOINT | Telemetry endpoint | Per platform | Properly formatted URL | Environment config |
| PAYMENT_FEATURE_ENABLED | Enable payment flow | Per rollout | Boolean | Feature flag service |
| DATABASE_PASSWORD | Database password | Yes if using password auth | Secret reference; do not store value in inventory | Secret manager |

Key names and bounds in the table are examples. Teams must determine actual values based on service architecture and capacity. Inventories should store descriptions, rules, and sources, never secret contents.

## 3. Building schemas and validation rules

Configuration validation requires multiple layers. Merely checking whether a key exists misses values with the wrong type, wrong format, or unusable contents.

### Checking presence

Verify that required keys have been supplied. Distinguish between:

- Key absent.
- Key present with empty value.
- Value containing only whitespace.
- Value present as a placeholder such as CHANGE_ME, TODO, or example.invalid.
- Value declared, but provisioning source unreachable.

An empty string should not be considered valid configuration merely because the environment variable exists. For critical configurations, placeholders must be rejected before the service receives traffic.

### Checking data types

Configuration values are often passed as strings, requiring explicit parsing and validation. Booleans should accept only specified value sets. Integers must not accept strings with trailing characters. Durations require explicit units.

For instance, a timeout of 5000 could be interpreted as milliseconds or seconds if undocumented. Include units in key names or use a standardized duration format.

### Checking value ranges

A rightly typed value can still be dangerous if out of bounds. Negative timeouts, zero pool sizes, excessive retry counts, or unbounded queues can cause failures or resource exhaustion.

Rules should specify:

- Min/max or allowed value intervals.
- Valid value sets (enums).
- Minimum/maximum lengths.
- Formats and patterns.
- Units and rounding rules.
- Bounds specific to environments or service tiers.

### Checking formats

URLs must have valid schemes and hosts. Emails, hostnames, CIDRs, cron expressions, certificate paths, and namespace names must be validated against appropriate formats. Avoid relying on an overly permissive regular expression when standard library parsers exist.

### Checking cross-field relationships

Some configurations are only valid when evaluated together:

- Min replicas must not exceed max replicas.
- Combined connection pools across workers must not exceed the allocated database limit.
- Read timeouts must align with gateway timeouts and end-to-end time budgets.
- Retry counts and backoffs must fit within the total request budget.
- If TLS is mandatory, endpoints must use HTTPS and certificate validation must not be disabled.
- If a feature flag is enabled, required dependencies and permissions for the feature must be ready.
- If backups are enabled, retention and restore permissions must also be configured.

### Checking by environment

A configuration valid in development may be invalid in production. For example, localhost endpoints, debug mode, fake identity providers, or overly broad permissions may be acceptable during development but must be forbidden in production.

Schemas should support rules per environment or profile. Avoid using a single overly loose rule set across all environments merely to reduce management overhead.

## 4. Configuration validation workflow

A general workflow can follow these steps:

~~~mermaid
flowchart TD
    A[Load configuration sources] --> B[Resolve precedence]
    B --> C[Validate presence and types]
    C --> D[Validate ranges and relationships]
    D --> E[Resolve secret references]
    E --> F[Check access and usability]
    F --> G{All critical checks pass?}
    G -->|Yes| H[Start service / accept traffic]
    G -->|No| I[Fail fast and report safe error]
    I --> J[Owner investigates and corrects]
    J --> A
~~~

The workflow needs clear outcomes at every step. If the secret manager is unreachable, do not assume a secret is valid just because its reference exists. If schema validation fails, error reports must identify the key and violated rule without printing sensitive values.

## 5. Choosing when to validate

Do not push every check to application startup. Some errors must be caught before deployment; others can only be verified once runtime reaches dependencies.

| Stage | Validation checks | Purpose |
|---|---|---|
| Pull request / CI | Schema, type, range, policy, placeholders, and secret scanning | Block invalid configuration before merge |
| Build/package | Verify artifacts and default configs | Ensure release packages contain accurate metadata |
| Pre-deployment | Render manifests, resolve variables, policy, and plan | Catch discrepancies before changing the environment |
| Startup | Required keys, types, ranges, relationships, and secret references | Fail fast before accepting traffic |
| Readiness check | Essential dependencies, credentials, and serving capability | Put instance into load balancer only when ready |
| Runtime | Dynamic config changes, certificate expiry, secret rotation | Detect expired values or anomalous changes |
| Scheduled review | Baselines, permissions, config sources, and exceptions | Maintain accuracy over the service lifecycle |

CI checks cannot prove runtime will reach the secret manager or database. Conversely, checking only at startup may catch config errors too late, after a rollout has started. Validation layers must complement one another.

## 6. Fail fast on critical configurations

When mandatory configuration is invalid, the service should abort startup or fail readiness checks. This prevents an instance from appearing healthy while unable to execute critical functions.

Error messages must be specific enough for operators to fix:

- Name of the failing key or configuration group.
- Environment and starting component.
- Violated rule, such as missing key, wrong type, or out of bounds.
- Configuration source used, if safe to disclose.
- Pointer to relevant documentation or runbook.

Never include passwords, tokens, private keys, connection strings with credentials, or secret values in exceptions, startup logs, crash reports, or telemetry.

Not every configuration needs to halt the application. A missing dashboard label can use a default; a secondary telemetry endpoint can allow the service to continue running while emitting an alert. Decisions to fail fast or degrade must be based on criticality and designed safe behaviors.

Distinguish:

- **Liveness:** the process is alive and can keep running.
- **Readiness:** the instance has finished initialization and can accept traffic.
- **Dependency health:** current status of dependencies and which functions they affect.

Do not tie readiness to every optional dependency, as doing so could pull all instances out of rotation when a secondary feature fails. Conversely, dependencies critical to the primary flow must follow agreed policies.

## 7. Managing configuration source precedence

An application can receive the same key from multiple sources: application defaults, config files, environment variables, startup arguments, secret managers, or remote configs. Without defining precedence, teams may edit one place while runtime still uses a value from another.

Create an explicit precedence table, for example:

| Priority | Source | Usage |
|---|---|---|
| 1 | Approved runtime override | Used for controlled temporary changes |
| 2 | Environment-specific configuration | Configuration dedicated to the environment |
| 3 | Secret/config manager | Provides secrets or centralized parameters |
| 4 | Application defaults | Used only for safe, non-sensitive values |

This is only an illustrative order. A platform may apply a different precedence, provided it is documented and tested in the pipeline. Defaults must not contain production endpoints, sample credentials, or broad permissions.

At each startup, log safe metadata such as source name, config version, commit, or revision. Never log secret values. Metadata helps identify which instances are running stale configurations after a rollout.

## 8. Managing configuration by environment

Development, test, staging, and production typically differ in endpoints, quotas, resources, and permissions. Configuration structure should stay consistent to prevent each environment from evolving into a separate system.

Use:

- One shared schema with environment-specific overlays or variables.
- Consistent key names across environments.
- Safe, explicit default values.
- Production-specific policy checks.
- Identical configuration rendering and validation methods in CI.
- Versions or revisions to track which configuration an environment currently applies.

Avoid copying an entire production file into a separate file and editing it manually. That approach easily introduces uncontrolled drift. Instead, keep shared elements in templates and declare only necessary overrides.

Production requires stricter checks, such as:

- Disallowing debug mode or sample credentials.
- Enforcing TLS for sensitive connections.
- Disallowing localhost or test host endpoints.
- Disallowing wildcard origins or overly broad IAM permissions unless policy-approved.
- Requiring backup, retention, and telemetry configuration for critical data or services.

## 9. Distinguishing configuration and secrets

Configuration describes service behavior and parameters. Secrets are sensitive data used to authenticate, sign, encrypt, or authorize.

| Standard configuration | Secret |
|---|---|
| Timeout, retry count, pool size | Database password |
| Public service endpoint | API token or OAuth client secret |
| Log level and feature flags | Private key and signing key |
| Min/max replicas | Service account credentials |
| Region or namespace name | Encryption key or recovery key |
| Certificate expiry metadata | Private certificate material |

Some items require contextual classification. A public certificate or key identifier may not be secret, whereas a private key always requires protection. A connection string may embed a username/password and thus must be treated as a secret.

Never place secrets directly in source code, Docker images, Git manifests, log files, tickets, screenshots, or user guides. Instead, applications receive references to a secret store or use a controlled injection mechanism.

## 10. Secret lifecycle

Secrets must be managed across their entire lifecycle:

1. **Create:** generate via an approved system using appropriate strength and algorithms.
2. **Store:** store in a secret manager or vault with encryption and access controls.
3. **Grant access:** grant least-privilege access to required workloads or roles.
4. **Retrieve:** fetch secrets via workload identity or controlled injection mechanisms.
5. **Use:** use in memory or secure channels, minimizing disk writes and logging.
6. **Rotate:** replace secrets periodically or when triggered by events.
7. **Revoke:** invalidate old credentials after confirming consumers have transitioned.
8. **Audit and retire:** retain access trails, remove unneeded copies, and confirm no consumers remain.

Secret managers typically provide encryption, access policies, audit logs, and versioning. However, using a secret manager does not automatically make a system secure if workloads have permission to read all secrets or if secrets are logged after retrieval.

### Access permissions and workload identity

Prefer workload identities or short-lived credential mechanisms over sharing a static password across multiple services. If one service account is compromised, its permissions and blast radius must remain bounded.

Each secret should have:

- An accountable owner.
- A list of authorized workloads or roles.
- Purpose and target environment.
- Version and creation timestamp.
- Rotation or expiration policy.
- Revocation procedure and post-revocation verification.

Do not share the same secret across development, staging, and production. Environment isolation limits the impact of a leaked credential.

## 11. Rotation and handling expired secrets

Rotation replaces an old credential with a new one. The process must ensure consumers transition without causing unexpected connectivity outages.

A controlled rotation approach:

1. Create the new secret in the secret manager.
2. Grant access to the workloads or consumers that need to switch.
3. Update references or release a new configuration revision.
4. Verify consumers have read and adopted the new version.
5. Monitor authentication and connection errors during the transition window.
6. Revoke the old secret once no consumers still use it.
7. Record the outcome and update the rotation schedule.

If a system only permits one active credential at a time, coordinate between the credential issuer and consumers. Whenever possible, use an overlap window with two valid credentials to reduce cutover risk.

Certificates must also be tracked for expiration dates, chains, hostnames, and renewal capability. A certificate that is valid by date yet mismatches the hostname or lacks an intermediate certificate will still break TLS connections.

Never log old or new secret values to prove rotation. Log versions, non-sensitive fingerprints, timestamps, and verification statuses instead.

## 12. Validating secrets without exposing values

Secret validation should confirm usability and access rights without printing secret contents.

Checks can verify:

- The reference exists and points to the right secret/version.
- Workload identity has permission to read only the required secrets.
- The secret is neither expired nor revoked.
- Certificates are valid, match the hostname, and have valid chains.
- Credentials can authenticate with dependencies using a minimal test.
- Newly rotated versions are actively used by consumers.
- Audit logs record access from the expected workload.

Messages should read like "unable to read secret reference payment-db/production" or "current credential version failed database authentication." Do not print passwords, tokens, or private key contents.

Avoid logging simple checksums of secrets for comparison if the secret has low entropy or could be guessed. To reconcile versions, use version IDs or purpose-built fingerprints that do not leak contents.

## 13. Controlling secrets in CI/CD

CI/CD is a common place for accidental secret leaks because pipelines typically access repositories, artifacts, runners, and deployment environments.

Required controls:

- Secret scanning on commits and pull requests.
- Blocking secrets from entering repositories or artifacts.
- Using runtime secret injection or short-lived credentials.
- Restricting which jobs can access secrets and which environments are allowed.
- Never printing environment variables or full configurations when debugging pipelines.
- Masking sensitive values in logs, while not relying solely on masking if scripts can transform values.
- Using trusted runners and controlling artifact access permissions.
- Auditing who changed secret references and which pipelines used them.
- Revoking credentials if exposure or runner compromise is detected.

Do not put secrets into build arguments or container image layers, as values can persist in image history or caches. Images should contain only the application and non-sensitive metadata; secrets are provided at deployment or runtime.

## 14. Dynamic configuration and feature flags

Some configurations change while a service is running, such as rate limits, feature flags, alert thresholds, or rollout percentages. Dynamic configuration enables rapid response but introduces risk if values go unvalidated.

Every dynamic config change should:

- Have schemas and validation rules identical to startup configuration.
- Carry a version or revision for traceability.
- Have an owner and modification permissions.
- Be validated before distribution to instances.
- Have a rollout scope or canary capability.
- Have an effective window and rollback mechanism.
- Record adoption outcomes per instance.

If an instance fails to apply a new configuration, define whether it retains the old value or stops accepting traffic. For critical configurations, do not let instances run divergent values without visibility and control.

Feature flags require an owner, purpose, default state, activation conditions, and review date. Temporary flags must be cleaned up when rollout concludes. An accidentally enabled flag in production can expose unfinished features or alter business workflows.

## 15. Detecting invalid configuration at runtime

Even after startup validation succeeds, configuration can become invalid due to expired secrets, expiring certificates, remote config updates, or changed dependency endpoints.

Signals to monitor:

- Active config revision used by each instance.
- Configuration load time and last update time.
- Count of failed reloads.
- Secret version and validity period, never secret contents.
- Certificate expiry and handshake failures.
- Authentication errors against dependencies.
- Runtime values exceeding defined limits.
- Count of instances running stale or inconsistent revisions.

Do not create metric labels containing secrets, tokens, sensitive user IDs, or full config values. Use sanitized key names, revisions, sources, and check statuses.

If configuration changes cannot be applied safely, the system needs a clear policy: keep the old revision, revert to the previous version, or mark the instance not ready. Avoid partial updates across related keys that leave configuration in an inconsistent state.

## 16. Example: invalid production database configuration

A service uses a database to store transactions. In the production config file, the database URL is valid, but pool maximum is set to 500 while the database allocates only 100 connections to the service. Retry count is also set too high, and timeouts lack uniform units.

The application may start cleanly because the parser only checks variable existence. Under rising traffic, multiple instances open connections concurrently, exhausting the database limit and timing out requests. Retries further amplify load, spreading the outage.

A sound validation suite must:

1. Verify the database URL has a valid scheme, host, and database name.
2. Confirm credentials come from the secret manager and the workload has read permissions.
3. Check pool maximum against instance count and total allocated quota.
4. Check timeouts have units, sit within allowed bounds, and align with request budgets.
5. Cap retries and backoffs to prevent retry storms.
6. Run a minimal connectivity check before marking the instance ready.
7. Monitor connection usage, timeouts, and authentication errors post-deployment.

If validation detects that total pool size could exceed quota, the pipeline or startup must reject the config with an error specifying the key and limit. There is no need to display the connection string or password in the error.

## 17. Example: incomplete secret rotation

A service uses credentials to call a Payment API. The team creates a new credential and updates the secret manager, yet some instances keep the old value in cache. Once the old credential is revoked, those instances begin returning authentication errors.

To detect this early, track the secret version each instance uses, refresh results, and authentication error rates. Rotation procedures must verify all instances have switched to the new version before revoking the old credential.

If a subset of instances fails to update, determine whether they can continue using the old credential during the overlap window or must be drained from traffic. The runbook must state how to check versions, refresh secrets safely, and confirm recovery without printing secrets to logs.

## 18. Bringing configuration validation into Operational Readiness Review

ORR must confirm that critical configurations have schemas, provisioning sources, validation rules, owners, and runtime error detection.

| Review domain | Question to answer | Suitable evidence |
|---|---|---|
| Inventory | Have mandatory and optional configs been listed? | Configuration catalog, key descriptions, and owners |
| Schema | Are presence, types, ranges, formats, and cross-field rules checked? | Schemas, validation rules, CI results |
| Environment | Does production config have dedicated policies and authoritative sources? | Environment overlays, rendered configs, policy reports |
| Precedence | Is it clear which source runtime pulls values from? | Precedence document, config revision metadata |
| Startup | Do invalid critical values block readiness? | Startup validation results, negative tests |
| Dependency | Are connection configs and dependency reachability verified? | Connection checks, health/readiness evidence |
| Secrets | How are secrets stored, authorized, rotated, and revoked? | Secret manager policies, access audits, rotation records |
| Exposure | Are secrets prevented from entering source, images, artifacts, logs, or tickets? | Secret scans, pipeline reviews, log inspections |
| Runtime | Are stale config revisions, reload failures, and certificate expiry detected? | Dashboards, alert rules, runtime status |
| Recovery | Can you safely revert to previous config/secret versions? | Rollback procedures, rotation runbooks, test evidence |

Before the review, the Technical Owner should prepare the list of critical configs, schemas or rules, CI outcomes, an invalid-value negative test, secret access status, and relevant rotation or rollback evidence. Reviewers must verify that reports do not expose secret values.

If a secret cannot yet be rotated or a configuration is not automatically validated, document the scope, temporary mitigation, owner, and remediation deadline. Key presence alone does not prove a value is usable or safe.

## 19. Common mistakes

- **Only checking key existence:** values may be empty, placeholders, or malformed.
- **Using dangerous defaults:** applications silently use test endpoints or sample credentials in production.
- **Ignoring cross-field relationships:** individual values look valid yet combine to exhaust resources.
- **Failing to isolate environments:** debug configs or test endpoints slip into production.
- **Logging entire configurations on error:** accidentally exposes tokens, passwords, or connection strings.
- **Embedding secrets in images or repositories:** values persist in history, layers, and caches.
- **Sharing credentials across environments:** one leak compromises multiple systems.
- **Rotating without verifying consumers:** old credentials get revoked while instances still rely on them.
- **Not tracking certificate expiry:** connections fail simultaneously when certificates expire.
- **Dynamic config without rollback:** a bad value gets pushed to every instance.
- **Treating failed scans as passes:** missing check data cannot prove configuration compliance.

## 20. Pre-production configuration and secrets validation checklist

1. Configuration inventory established and classified into critical, operational, security-sensitive, optional, and dynamic.
2. Each key has a description, type, unit, range, source, environment, and owner.
3. Checks cover presence, empty values, placeholders, types, formats, enums, and cross-field constraints.
4. Production rules block debug mode, test endpoints, sample credentials, and unauthorized permissions.
5. Precedence across files, environments, runtime overrides, and secret/config managers is defined.
6. CI and pre-deployment validate schemas, policies, and rendered configurations.
7. Startup validation fails fast on invalid critical configs; readiness reflects traffic-serving capability.
8. Dependency checks do not leak connection strings or credentials.
9. Secrets are stored in appropriate systems, least-privilege authorized, and isolated by environment.
10. Rotation, expiration, revocation, and compromised-credential response processes are in place.
11. Pipelines do not print secrets, do not bundle secrets into images, and run secret scanning.
12. Dynamic configuration has versioning, ownership, validation, rollouts, and rollbacks.
13. Runtime tracks revisions, reload failures, secret versions, and certificate expiry.
14. Evidence covers tests for missing keys, wrong types, out-of-range values, and unreachable secrets.
15. Service profiles and ORR link to relevant catalogs, dashboards, policies, and runbooks.

Strong configuration validation catches mistakes before they turn into production incidents. When every value has a schema, authoritative source, owner, and defined invalid-value behavior, teams can deploy consistently, safeguard secrets, and prove operational readiness with verifiable evidence.
