# Classifying Application Configuration, Operational Parameters, and Secrets

A service may run smoothly in staging yet fail when deployed to production due to an incorrect configuration value, an inappropriate operational limit, or an expired credential. These values often live in many places: in source code, environment variables, configuration files, configuration management systems, secret managers, deployment pipelines, or admin interfaces. Without classifying them and identifying their authoritative sources, teams struggle to know which values may be committed, which must vary by environment, who has permission to edit them, and which data must be protected.

Within the `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS` module, configuration and secrets management is part of safe operational capability. Configuration determines where the application connects and which mode it operates in; operational parameters control limits, timeouts, retries, concurrency, and behavior under overload; secrets provide authentication credentials or protection keys. Proper classification helps teams deploy consistently, make controlled changes, troubleshoot incidents quickly, and prove readiness with evidence.

## 1. Why classify before storing and using

Not every configuration value has the same purpose or sensitivity level. An endpoint URL, worker count, timeout, feature flag, and database password may all be read when the application starts, yet their storage methods, access permissions, lifecycles, and change processes differ.

Grouping everything into a single file or one set of environment variables without conventions makes an organization prone to the following issues:

- Credentials committed to Git, printed to logs, or included in deployment artifacts.
- Production parameters accidentally copied to staging or development environments.
- Inappropriate timeouts, retries, or pool sizes causing a dependency failure to amplify into a system-wide outage.
- Multiple configuration sources overriding one another, leaving operators unable to determine the effective value.
- Changes to a feature flag or endpoint without an owner, history, or rollback capability.
- Secrets expiring or being revoked without a rotation and workload verification procedure.
- On-call teams not knowing which configurations may be modified during an incident and who has approval authority.

Classification is the first step in deciding how to manage values. Every value should have a purpose, scope, sensitivity level, provisioning source, owner, change process, and review period or condition.

## 2. Three main groups to distinguish

### 2.1. Application configuration

Application configuration describes the choices an application needs to operate in a specific environment or with a specific integration. Examples:

- Endpoints of internal services or third-party providers.
- Database names, schemas, topics, queues, or buckets used by the application.
- Operating modes, locales, timezones, or data formats.
- Feature flags and toggles for enabling/disabling functionality.
- Profile names, tenant groups, business routes, or processing policies.
- Logging, tracing, and observability level configurations.

This group typically varies by environment or integration architecture. Some values can be exposed in a repository if they contain no sensitive information; others, such as internal endpoints, resource names, or network structures, may require restricted read access even though they are not credentials.

Key distinction: application configuration describes where the application needs to connect or how it should behave. It is not necessarily a capacity-control parameter or an authentication credential.

### 2.2. Operational parameters

Operational parameters control the limits, resources, and runtime behavior of the application. They directly affect performance, stability, scalability, and how the service degrades during incidents.

Common examples:

- Connection pool size, worker count, thread pool, and concurrency limit.
- Request timeout, connect timeout, read timeout, and deadline.
- Retry count, backoff, jitter, circuit breaker threshold, and rate limit.
- Queue batch size, maximum in-flight messages, and consumer parallelism.
- Cache TTL, cache size, eviction policy, and memory limits.
- CPU/memory requests and limits, autoscaling thresholds, and replica counts.
- Log level, sampling rate, and payload size limits.
- Graceful shutdown timeout, health check interval, and readiness delay.

These values need a technical owner, safe bounds, sensible defaults, and testing evidence. Do not increase retries, pool sizes, or concurrency merely to treat an immediate symptom without examining dependency capacity. For instance, increasing worker counts may reduce backlog while simultaneously pushing the database into saturation.

### 2.3. Secrets

Secrets are data used to authenticate, authorize, encrypt, or prove identity. If exposed, others can access systems, impersonate workloads, read data, or decrypt information.

Examples:

- Database passwords, API keys, access tokens, and refresh tokens.
- Private keys, client secrets, certificate key pairs, and signing keys.
- Credentials for service accounts, CI/CD, or third-party providers.
- Encryption keys, data keys, and keys used to sign webhooks or JWTs.
- Recovery codes or emergency authentication credentials.

Secrets must be stored in a secret management system or equivalent protection mechanism, with least-privilege read access, encryption, auditing, and a defined lifecycle. Do not commit secret values into source code, shared `.env` files, public manifests, logs, or tickets.

### Comparison table

| Criterion | Application configuration | Operational parameters | Secrets |
|---|---|---|---|
| Purpose | Select endpoints, modes, and application behavior | Control limits and runtime behavior | Authenticate, authorize, sign, or encrypt |
| Examples | API base URL, feature flag, schema name | Timeout, pool size, retry, worker count | Password, token, private key |
| Sensitivity level | From public to internal | Typically internal; some values reveal architecture | High, requiring special protection |
| Common storage | Config files, config service, environment-specific values | Config service, deployment values, runtime config | Secret manager, vault, or dedicated secret mechanism |
| Change permissions | Application or configuration owner | Application/operations owner by scope | Secret owner and identity management system |
| Primary controls | Versioning, schema validation, review | Safe limits, load testing, change audit | Least privilege, encryption, rotation, audit |

A single value may span multiple classification perspectives. For example, a database URL is application configuration; a username may be sensitive information; a password is a secret. An internal endpoint is not a secret in the authentication sense, yet it may still be internal information requiring restricted read access. Classify by both purpose and sensitivity level, not solely by field name.

## 3. Classifying by sensitivity and impact

In addition to the three functional groups, assign sensitivity labels to select appropriate access permissions and storage methods.

| Reference classification level | Examples | Handling |
|---|---|---|
| Public | Product name, public documentation URL, non-sensitive feature flag | May be stored in a public repository if it does not expose internal structure |
| Internal | Internal endpoints, queue names, topology, deployment information | Share only on a need-to-know basis; control repository and documentation access |
| Confidential | Sensitive tenant identifiers, configurations that could expose data or attack surface, customer information | Restrict access, encrypt at rest/in transit, audit, and apply retention policies |
| Secret / Restricted | Passwords, tokens, private keys, signing keys, encryption keys | Appropriate secret manager or HSM/KMS, least privilege, rotation, audit, and exposure response procedures |

Classification level names may vary across organizations. Use current data policies to map them and identify authorized personnel. A non-secret field can still be confidential; a secret may require stricter controls than standard confidential data.

Assess the impact if a value is modified or exposed:

- Could it cause the application to connect to the wrong system or send data to the wrong destination?
- Could it increase load, reduce availability, or cause data loss?
- Could it escalate privileges, bypass authentication, or allow unauthorized access?
- Could it affect multiple services because it is shared?
- Can it be reverted to the previous value without breaking compatibility?

Classification results should be recorded in a schema, catalog, or configuration documentation so pipelines and reviewers can apply corresponding controls.

## 4. Choosing the authoritative source for each value type

A configuration value can be supplied from many places: application defaults, configuration files, environment variables, config services, container parameters, secret managers, or runtime arguments. Without clear precedence rules, the same application may behave differently depending on how it is deployed.

### 4.1. Identifying the source of truth

Each value needs an authoritative source (source of truth) and an agreed-upon update mechanism. Examples:

| Value type | Suitable source | Governance evidence |
|---|---|---|
| Non-sensitive defaults | Application source code | Commits, reviews, and release versions |
| Environment-specific endpoints or feature flags | Config repository or config service | Change records, owner, audit, and value history |
| Timeouts, pool sizes, retry limits | Config repository or controlled runtime config | Reviews, tests, limits, and observability results |
| Passwords, API keys, private keys | Secret manager or HSM/KMS | Secret versions, access audits, rotation records |
| Platform-issued values | Metadata/service discovery or workload identity | Platform owner, policies, and provisioning logs |

Do not maintain the same value in multiple places without knowing which one wins. If there is a fallback, clearly define whether the fallback value is safe when the primary source is unavailable and whether operators can observe that fallback is occurring.

### 4.2. Configuration precedence rules

An application might use a precedence order such as:

1. Safe defaults declared in the application.
2. Shared configuration files packaged with the release.
3. Environment-specific configuration.
4. Runtime values provided by a config service or deployment platform.
5. Approved emergency overrides, audited and time-bounded.

This is only an example. Secrets must be resolved through a dedicated secret source and should not be placed in standard configuration files. The actual order must be documented and tested, including behavior when two sources declare the same key, when a value is empty, when a source is unreachable, and when an override expires.

Do not let emergency overrides persist indefinitely. Each override should have a requester, approver, reason, start time, expiration time, and tracking ticket to restore the configuration to the authoritative source.

### 4.3. Distinguishing build-time and runtime configuration

Build-time configuration is fixed when creating an artifact, such as enabling a compile module or selecting dependencies. Runtime configuration is supplied when the application runs, such as endpoints, feature flags, pool sizes, or timeouts.

For the same artifact promoted across staging and production, environment-specific values should be supplied at deployment or runtime whenever possible. This prevents teams from having to rebuild a separate version merely because a production endpoint changed. However, some values that genuinely affect artifact contents still need to be fixed at build time; document them clearly and never package secrets into artifacts.

## 5. Managing application configuration safely

### 5.1. Using schemas and validation

A configuration needs a name, data type, meaning, default value, valid range, and owner. For example, `request_timeout_ms` must be a positive number within an allowed range; `environment` must belong to a defined set of values; endpoints must match allowed schemes and hosts.

Validation should occur before the application accepts traffic. If a required configuration is missing or invalid, the application should fail fast with a message that contains no sensitive values. Do not silently replace a critical value with an unsafe default.

Example of non-sensitive configuration:

```yaml
application:
  name: checkout
  environment: production
  order_service:
    base_url: https://orders.internal.example
    connect_timeout_ms: 500
    request_timeout_ms: 1800
  features:
    saved_payment_method: false
```

The endpoints and values above are illustrative only. Real configurations must come from approved internal systems and be scoped by environment. The schema should prevent using development endpoints in production or enabling unapproved features.

### 5.2. Avoiding ambiguous configurations and dangerous defaults

Variable names should describe units and meaning. `TIMEOUT=30` does not indicate 30 milliseconds, seconds, or minutes; `MAX_CONNECTIONS` does not indicate whether the limit is per instance or cluster-wide. Use names like `REQUEST_TIMEOUT_MS` and clearly document scope.

Defaults should be safe and fit for purpose. A production configuration should not automatically switch to debug mode, open broad CORS rules, or skip authentication when a variable is missing. For required values, explicitly demand they be provided instead of guessing.

### 5.3. Controlling runtime changes

Some configurations can be changed without restarting the application. Before supporting hot reload, determine:

- Which values can be dynamically updated and which are read only at startup.
- How schemas are validated and changes are applied atomically.
- How to handle cases where only a subset of instances receives the new configuration.
- Propagation time, caching, and rollback capability to the previous version.
- How audits are logged and how to determine which version each instance is running.
- Which changes require approval or staged rollouts.

Do not allow critical configurations to change without a trace. Dashboards or diagnostic endpoints may display the applied configuration version/hash, but must not display secrets or confidential values beyond the viewer's permissions.

## 6. Managing operational parameters with safe limits

Operational parameters are often interrelated. Increasing timeouts can hold connections open longer; increasing retries can multiply request volume; increasing concurrency can exceed database capacity; lowering cache TTL can increase backend load.

### 6.1. Recording meaning and limits

Each critical parameter should have:

- Purpose and affected components.
- Unit, applicability scope, and current value.
- Default value, min/max, and rationale for the bounds.
- Relationships with other timeouts, retries, pools, queues, quotas, and capacity.
- Owner authorized to propose or approve changes.
- Testing approach and post-change verification metrics.
- Method to revert to the previous value and stop conditions.

Do not choose limits based solely on a single instance. For instance, a pool size of 50 per pod across 20 pods can create up to 1,000 connections, exceeding the database limit even though each pod individually looks reasonable. Calculate totals across rollout scale and autoscaling limits.

### 6.2. Relationship between timeouts, retries, and deadlines

Timeouts should match how long the user or caller can wait. Retries should only apply to transient errors and operations safe to retry; they require backoff, jitter, attempt limits, and an overall deadline. If every layer retries independently, a single request can trigger many downstream calls and amplify an outage.

For example, a request passes through an API gateway, a checkout service, and a payment provider. If each layer has three retries, downstream calls can grow exponentially in certain designs. Define the retry owner, overall retry budget, and idempotency handling for write operations.

### 6.3. Gradual changes and monitoring

For high-impact parameters, deploy to a canary or a subset of instances first. Monitor latency, error rate, saturation, queue age, connection count, and SLI/SLO. Halt the change if defined thresholds are breached. Do not increase multiple related parameters simultaneously unless there is a way to isolate cause and effect when outcomes degrade.

Parameters may be tuned during an incident, but before/after values, executor, reason, and expiration must be recorded. After the incident ends, the owner must evaluate whether the temporary change should become the standard configuration or be reverted.

## 7. Storing and provisioning secrets

### 7.1. Secret manager as the primary management source

A secret manager or dedicated key management service stores secrets with encryption, authorization, versioning, auditing, and rotation. Workloads should fetch secrets using their own identity rather than using a shared credential embedded in an image or repository.

A typical provisioning flow:

1. Create a workload identity for the application or pipeline.
2. Grant read-only permission to only the required secrets in the target environment.
3. The workload authenticates using a supported identity mechanism, preferring short-lived credentials when appropriate.
4. The secret manager returns the secret or reference over a protected channel.
5. The application uses the secret in memory or from a protected mounted file.
6. Access is audited and can be reconciled with the workload identity.

Do not grant read permission to all secrets in an account just because one application needs a single password. Permission scopes should be restricted by secret, environment, workload, and required action.

### 7.2. Do not confuse encoding with secret management

Base64 is merely representation encoding; it does not protect secrets. Putting a password in YAML and Base64-encoding it does not make it secure. Encryption at rest and in transit, decryption access controls, access auditing, and key lifecycle management are required.

Kubernetes `Secret` objects must also be protected via etcd data encryption, proper RBAC, and cluster access policies. Do not treat an object being named `Secret` as proof that the data is adequately protected.

### 7.3. Avoiding secret leaks through side channels

Secrets can be exposed through:

- Source code, Git history, `.env` files, image layers, or packages.
- Environment variables printed in debug dumps, process inspections, or crash reports.
- Command-line arguments, shell history, or pipeline logs.
- Output from plan, deploy, test commands, or administrative tools.
- Tickets, chats, emails, runbooks/guides, or screenshots.
- Unprotected backups, state files, build artifacts, and caches.
- Telemetry, exception messages, or diagnostic endpoints.

Do not log secrets, even when logs are viewed only by internal teams. If you need to verify that the application retrieved the right secret version, log the version ID or success status without logging the secret value.

### 7.4. Provisioning secrets via the runtime environment

Secrets can be provisioned via environment variables or file mounts depending on the platform. Understand the limitations of each approach:

- Environment variables are easy to integrate but may appear in process dumps, diagnostic outputs, or admin tools.
- File mounts can support file permissions and content updates, but require protecting the volume, path, and read permissions.
- Sidecars or agents can fetch and refresh secrets, but introduce an additional dependency that must be monitored.
- Workload identity reduces the need to store long-lived credentials, but requires properly configured trust relationships and permissions.

No single method fits every system. Choose a controlled provisioning method, limit how long secrets persist in memory or on disk, and ensure on-call teams can check status without needing to view values.

## 8. Secret lifecycle, rotation, and revocation

Secrets have a lifecycle: creation, provisioning, usage, rotation, revocation, and verification. Focusing solely on secure storage without rotation means an exposed credential can continue to be abused for a long time.

### 8.1. Scheduling rotation

Rotation can be triggered periodically, when personnel or workloads change, when required by a provider, when credentials near expiration, or upon signs of exposure. Frequency should be based on security policies, system capabilities, and risk levels.

Every secret should have metadata:

- Owner and authorized workloads.
- Purpose, environment, and permission scope.
- Secret version or key identifier.
- Creation date, expiration date, and next rotation time.
- Dependent systems and how consumers are updated.
- Runbooks for rotation, rollback, and emergency revocation.
- Audit channels and alert recipients for anomalous access.

### 8.2. Zero-downtime rotation

For credentials that support two simultaneous versions, use an overlap process:

1. Create a new credential with equivalent least-privilege permissions.
2. Provision the new secret version to the workload or secret reference.
3. Roll out gradually and confirm new instances authenticate successfully.
4. Monitor authentication errors and confirm no consumers still use the old credential.
5. Revoke the old credential.
6. Verify the old credential is no longer valid and close the rotation record.

If a system only allows one active credential at a time, establish a change window and a clear recovery plan. For signing keys or encryption keys, rotation may require a transition period accepting both old and new keys to verify signatures or decrypt previously created data. Do not revoke an old key before understanding its impact on existing data and tokens.

### 8.3. Emergency revocation upon secret exposure

When secret exposure is suspected, trigger the appropriate response procedure:

- Identify the secret, owner, permission scope, workloads, and dependent systems.
- Revoke or disable the credential according to urgency.
- Create a new credential and update consumers following a safe plan.
- Inspect audit logs to identify anomalous access and blast radius.
- Rotate other potentially affected secrets if there is a risk of sharing or concurrent access.
- Handle copies in Git history, artifacts, logs, and backups according to security procedures.
- Record decisions, timestamps, executors, and post-remediation verification.

Deleting a secret line in a new commit does not remove the old value from Git history or already downloaded copies. The credential must be revoked first; cleaning historical copies is a supplemental step per organizational procedure.

## 9. Permissions and ownership accountability

Each configuration type needs a specific owner. Someone permitted to edit application configuration does not automatically need permission to read secrets; on-call engineers may need permission to trigger a rotation workflow without needing to view private keys.

| Activity | Typical suitable owner | Required controls |
|---|---|---|
| Defining application configuration | Application Owner | Schema, review, versioning, and environment separation |
| Setting runtime parameters | Application Owner with Operations/SRE | Safe limits, testing, rollout, and audit |
| Managing endpoints and integrations | Service Owner or Integration Owner | Change approval, connectivity checks, and environment separation |
| Storing and provisioning secrets | Secret Owner/Security or Platform depending on model | Secret manager, least privilege, audit, and rotation |
| Issuing workload identities | Identity/Platform Owner | Workload identity, least privilege, and credential lifetimes |
| Monitoring production configuration | Operations/SRE | Status dashboards, versions, alerts, and runbooks |
| Approving exceptions | Authorized approver per policy | Reason, scope, mitigations, and expiration |

Development teams typically own the semantics and behavior of application configurations. Platform teams own shared configuration and secret delivery mechanisms. Security defines standards and advises on risk. Operations monitors production changes and coordinates incident response. The Service Owner ensures cross-team responsibilities are clear, including backups and escalation paths.

## 10. Configuration and secret reference example for a checkout service

Suppose checkout calls an Order Service and a Payment Provider, uses its own database, and has operational parameters tuned for load. Data can be separated into parts:

**Application configuration:** Order Service endpoint, queue names, feature flags, and operating modes. These values live in an environment-specific config repository or config service, with a schema and owner.

**Operational parameters:** timeouts, retry budgets, connection pools, and worker concurrency. These values are load-tested, have min/max bounds, and are monitored after changes. Production changes require review and controlled rollout.

**Secrets:** database password, Payment Provider credentials, and signing keys. These values reside in a secret manager, are provisioned via workload identity, and have a rotation schedule.

Example reference configuration manifest, containing no real secrets:

```yaml
service: checkout
environment: production
application_config:
  order_service_url: "https://orders.internal.example"
  payment_provider: "primary"
  enable_saved_payment: false
operational_parameters:
  request_timeout_ms: 1800
  connect_timeout_ms: 500
  max_retry_attempts: 2
  database_pool_max: 24
  worker_concurrency: 12
secret_references:
  database_password:
    provider: approved-secret-manager
    path: "production/checkout/database-password"
    version: "current"
  payment_api_key:
    provider: approved-secret-manager
    path: "production/checkout/payment-api-key"
    version: "current"
ownership:
  application_config: checkout-development
  operational_parameters: checkout-service-owner
  secret_access_policy: platform-security
```

The secret paths and values above are illustrative only. Real manifests must use platform-supported reference mechanisms; never place secret values into this file. Read permissions for each secret must be restricted to the exact workload and environment.

When the Payment Provider requires an API key rotation, the Secret Owner creates a new version and updates the secret reference. Development confirms the application can read the new version; Operations monitors authentication errors and transaction rates; Platform checks workload identity permissions. Once instances have switched to the new version and no requests use the old key, the owner revokes the old key and archives rotation evidence.

## 11. Integrating configuration and secrets into Operational Readiness Review

ORR must verify that production configuration can be understood, protected, changed, and recovered. Evidence must demonstrate effective values and actual owners, not merely a committed configuration file.

| Item | Evidence to review | Readiness question |
|---|---|---|
| Configuration classification | Catalog/schema, sensitivity labels, owners, and source of truth | Is it clear which values are app config, runtime parameters, and secrets? |
| Environment configuration | Config repository, deployment values, and change history | Are staging and production values prevented from being mixed up? |
| Validation | Schema validation, startup checks, and policy results | Are missing or invalid configs detected before accepting traffic? |
| Operational parameters | Baselines, limits, load test results, and change records | Do timeouts, retries, pools, and concurrency fit capacity? |
| Secret storage | Secret manager, encryption, RBAC, and workload identity | Are secrets protected and provisioned strictly to the right workloads? |
| Secret rotation | Rotation records, versions, expiry, and verification results | Can secrets be rotated and revoked without causing outages? |
| Audit and logging | Access audits, log redaction, and artifact checks | Are secrets prevented from leaking via logs, pipelines, or files? |
| Runtime state | Config version/hash, rollout status, and dashboards | Is it visible which instances are running which configuration? |
| Runbooks | Guides for config changes, rotation, revocation, and recovery | Can on-call engineers handle misconfigurations or expired secrets? |

### Pre-production acceptance checklist

- [ ] Each critical value has a type, purpose, owner, and authoritative source.
- [ ] Application configuration is separated from operational parameters and secrets.
- [ ] Environment-specific values are managed separately with validation and history.
- [ ] Critical parameters have units, min/max bounds, defaults, and test evidence.
- [ ] Secrets are absent from source code, images, logs, tickets, or unprotected artifacts.
- [ ] Workloads use dedicated identities and least-privilege secret read permissions.
- [ ] The secret manager enforces encryption, access auditing, and rotation policies.
- [ ] There is a way to verify the active configuration version without exposing secrets.
- [ ] Runtime changes have reviews, audits, rollouts, and rollback conditions.
- [ ] Runbooks cover handling misconfigurations, expired secrets, rotation, and emergency revocation.
- [ ] Exceptions have an approver, mitigation measures, and an expiration date.

If any criterion is unmet, record the risk level, owner, and remediation actions. An application starting up successfully does not prove that secrets are properly protected or that operational parameters fit production load.

## 12. Common mistakes

- **Calling every value "config":** failing to identify secrets and confidential data leads to improper storage or sharing. Classify by purpose and sensitivity.
- **Putting secrets in environment variables and assuming they are safe:** runtime environments can be dumped or exposed via diagnostic tools. Choose appropriate provisioning methods and permission controls.
- **Using Base64 to "encrypt" passwords:** Base64 does not secure data. Use a secret manager and genuine encryption.
- **Committing a secret to Git and deleting it in a later commit:** history may still contain the old value. Revoke the credential and handle historical copies per procedure.
- **Lacking a source of truth:** multiple sources overriding each other make effective values hard to determine. Establish authoritative sources and precedence rules.
- **Using dangerous defaults:** applications may run with debug mode, broad permissions, or wrong endpoints when config is missing. Validate and fail fast for required values.
- **Increasing retries or concurrency without calculating total load:** can overload dependencies. Check parameter relationships and system-wide limits.
- **Rotating only by changing the secret in the vault:** workloads may retain old values in caches or processes. Verify all consumers have switched before revoking.
- **Not recording owners:** when a secret expires or a config causes an incident, nobody is accountable for coordination. Assign owners and backups.
- **Not knowing which config version instances are using:** complicates investigating inconsistent rollouts. Record safe versions/hashes and track deployment status.

Classifying application configuration, operational parameters, and secrets ensures each value is managed according to its purpose and risk. When authoritative sources, owners, access permissions, validation, change history, and lifecycles are clearly defined, development and operations teams can change production safely, resolve incidents rapidly, and provide reliable evidence for Operational Readiness Review.
