# Configuration input

## Lesson objectives

After this lesson, you will be able to recognize configuration as an input type that directly affects application behavior and privileges, map configuration sources and precedence order, distinguish ordinary configuration data from secrets, and assess risks when configuration is loaded, parsed, interpolated, or updated at runtime. You will also learn how to validate configuration against schemas, apply safe defaults, protect integrity and provenance, manage changes, detect drift, and test within an approved scope.

## 1. What is configuration input?

**Configuration input** is a value or set of values provided to an application to determine how it initializes, operates, connects to services, processes data, and enforces policies. Configuration may be read at build time, startup time, or updated dynamically while the application is running.

Common configuration examples:

- Environment variables such as `APP_ENV`, `LOG_LEVEL`, `DATABASE_URL`, or `FEATURE_X_ENABLED`.
- YAML, JSON, TOML, INI, or custom-format configuration files.
- Command-line arguments and container startup parameters.
- Values stored in `ConfigMap`, secret stores, parameter stores, or centralized configuration management systems.
- Settings loaded from APIs or remote configuration services.
- Infrastructure as Code (IaC), Kubernetes manifests, Helm values, and pipeline variables.
- Tenant settings, product policies, feature flags, and administrator-modifiable preferences.
- Metadata from cloud providers, orchestrators, service discovery, or deployment systems.

Configuration is not harmless operational data. A single value can determine which address an application listens on, which server it calls, which CA it trusts, which admin features it enables, which role it uses, what data it logs, or which resources it allows connecting to. If a configuration source is compromised, settings are altered, or the application interprets values unsafely, an attacker can change system behavior without modifying source code.

Therefore, configuration input must be treated as part of the attack surface and managed with the same rigor as request payloads, API inputs, or user-uploaded files.

## 2. Configuration types and sensitivity levels

Not all configurations share the same characteristics. Classify them by function, origin, mutability, and impact if misconfigured or tampered with.

| Configuration type | Examples | Impact if invalid or tampered |
|---|---|---|
| Runtime behavior | Log level, timeout, worker count | Information disclosure, resource exhaustion, or service disruption |
| Network endpoint | Hostname, port, proxy, callback URL | Wrong destination connection, SSRF, or data leakage |
| Security policy | CORS, CSP, TLS, authentication mode | Broadened permissions or weakened protections |
| Authorization mapping | Role, group, tenant policy | Incorrect privileges or cross-tenant access |
| Feature flag | Feature toggles, beta endpoints | Exposing unready features or bypassing controls |
| Data handling | Retention, export, caching, masking | Over-retention, data leakage, or accidental deletion |
| Secret reference/value | API key, password, private key, token | Service takeover or unauthorized data access |
| Build/deployment | Image tag, artifact source, deployment target | Deploying untrusted code or configuration |
| Tenant/user setting | Webhook URL, branding, workflow rules | Integration abuse or impact on other tenants |
| Cloud/IaC | IAM role, bucket policy, security group | Privilege expansion or resource exposure |

Some configurations can be modified by users or administrators through a UI. In those cases, the values remain input and must be validated on the server. Never trust configuration simply because it came from an admin console; admin accounts can be compromised or hold narrower privileges than the underlying system.

### 2.1. Ordinary configuration vs. secrets

Ordinary configuration may be displayed or stored in a repository if policy permits, such as log level or service name. Secrets are values enabling authentication, signing, decryption, or resource access—such as passwords, API keys, access tokens, refresh tokens, private keys, and connection strings containing credentials.

Never embed secrets directly inside config files, images, source code, tickets, or logs. Config files should reference a secret manager or appropriate credential-issuing mechanism. If secrets are passed via environment variables, recognize that environment variables can leak via process dumps, debug endpoints, crash reports, child processes, or operational tools.

### 2.2. Static vs. dynamic configuration

Static configuration is typically packaged or loaded at startup. Dynamic configuration can be altered without redeploying, such as feature flags, tenant policies, or remote configuration. Dynamic configuration enables rapid response while increasing demands for origin authentication, change authorization, version control, and auditing.

For dynamic configuration, know which value is currently effective, when it takes effect, whether nodes are synchronized, and how the system behaves if the config service becomes unavailable. A change active on only a subset of instances can produce inconsistent policy enforcement.

## 3. Configuration sources and trust boundaries

Applications commonly merge configuration from multiple sources. Each source has a different trust level, write access model, and change cadence.

```mermaid
flowchart TD
    A[Repository / build defaults] --> M[Configuration loader]
    B[Deployment manifest / IaC] --> M
    C[Environment variables / CLI] --> M
    D[Config file / ConfigMap] --> M
    E[Secret manager] --> M
    F[Remote config service] --> M
    G[Admin / tenant settings] --> M
    M --> V[Parse, validate and authorize]
    V --> R[Effective runtime configuration]
    R --> APP[Application components]
    R --> AUDIT[Version, source and audit record]
```

Boundaries to inspect:

- **Repository to build:** who can alter defaults, scripts, or packaged configs?
- **CI/CD to deployment:** which pipelines have permissions to set environment variables, images, and deployment parameters?
- **Orchestrator to workload:** who can edit `ConfigMap`, `Secret`, pod specs, or service accounts?
- **Secret manager to application:** which workloads may read which secrets and how are credentials issued?
- **Remote config to runtime:** how does the application verify origin, signatures, version, and integrity?
- **Admin UI to policy store:** which fields may admins alter, within which tenant, and is approval required?
- **Tenant input to shared service:** can one tenant's configuration impact another tenant or shared resources?

Never treat all internal sources as equally trustworthy. An environment variable injected by a privileged pipeline, a webhook URL entered by a tenant, and a reviewed repository default hold distinct trust levels. Identify who can write each source, who can read it, how it is verified, and the impact if that source is compromised.

## 4. Precedence order and configuration merging

Applications routinely merge multiple configuration sources. For example, code defaults may be overridden by a config file, then environment variables, or CLI flags. Remote config may update certain values at runtime.

Precedence order must be explicitly defined and documented. Otherwise, operators may believe a policy is active while another source silently overrides it.

Illustrative order:

```text
In-application defaults
    < Config file
    < Deployment/environment setting
    < Approved startup arguments
    < Authenticated and versioned remote policy
```

This is illustrative only. Actual precedence varies by framework and application; never copy this order without verification. For each key, identify which sources may override it and whether a less-trusted source could override a security-critical setting.

### 4.1. Preventing unintended security configuration overrides

Never let an arbitrary environment variable override critical policies such as enabling anonymous admin access, disabling TLS verification, or turning off auditing. When emergency overrides are needed, require special privileges, time bounds, justification, auditing, and rollback procedures.

Isolate configurations by environment and scope. A setting intended for development must never accidentally apply to production. Settings like debug mode, permissive CORS, test credentials, and mock endpoints must be blocked or trigger alerts if present in production.

### 4.2. Handling missing values and defaults

When configuration is missing or invalid, the application needs safe default behavior. For example, if authentication policy cannot be loaded, the system must never fall back to anonymous access. If TLS peers cannot be verified, never silently skip certificate validation.

For non-essential settings, applications can use reviewed defaults. For security-critical configuration, fail closed or refuse to start the dependent component until a valid value exists. Avoid empty strings or shared cross-environment defaults without understanding their impact.

## 5. Validating configuration against schemas

All configuration must be parsed and validated before use. Schemas define allowed keys, data types, required fields, value ranges, and cross-field relationships.

Core checks:

- **Key allowlist:** accept only defined keys; reject or quarantine unknown keys.
- **Data types:** confirm booleans, integers, strings, lists, maps, or objects match expected types.
- **Value ranges:** bound ports, timeouts, sizes, worker counts, URL schemes, and log levels.
- **Formats:** validate hostnames, URIs, certificate references, enums, and identifiers.
- **Required fields:** ensure critical settings exist and are non-empty.
- **Cross-field relationships:** e.g., `min_workers` does not exceed `max_workers`, or production endpoints require TLS.
- **Scope:** verify keys apply to the proper environment, tenant, or service.
- **Version:** verify schema version and legacy configuration handling.

Never validate data types alone. A string may be properly typed yet contain an out-of-allowlist URL, sensitive filesystem path, or resource-exhausting pattern. Validate in context of usage.

Conceptual schema example:

```yaml
service:
  name: orders-api
  environment: production
network:
  listen_port: 8443
  outbound_hosts:
    - payments.internal.example
security:
  require_tls: true
  debug_mode: false
limits:
  request_timeout_seconds: 10
  max_workers: 8
```

Values are illustrative. In production deployments, validate target hosts, ports, timeouts, and cross-field rules against organizational policy. Never copy this example as a complete production config.

### 5.1. Safe parsing

Select maintained parsers and enable safe modes. For YAML, avoid deserialization modes capable of instantiating arbitrary objects or invoking behaviors from input; prefer safe loaders producing only basic data types. For JSON, cap size, nesting depth, and element counts to prevent excessive resource consumption.

Never deserialize untrusted configuration into arbitrary objects via mechanisms that can invoke constructors or execute code. Never use `eval`, dynamic imports, or shells to evaluate configuration strings. If expressions or templates are needed, use a constrained language with a strict grammar and proper sandbox, paired with time and resource caps.

### 5.2. Validating paths and file references

If configuration contains file, certificate, plugin, or template paths, verify paths stay inside permitted directories, handle symlinks and path normalization properly, and restrict read access. Never concatenate raw input into paths to open arbitrary files.

If the application permits configuring plugins or modules, load only from controlled registries or directories and verify origin and signatures where appropriate. Never let tenants or regular users pick arbitrary module paths on the server.

## 6. Risks from interpolation, templates, and commands

Configuration often contains placeholders, templates, or values interpolated into statements. This is where data can turn into executable syntax.

Scenarios to review:

- Concatenating config variables into shell commands.
- Inserting config into SQL or NoSQL queries via string concatenation.
- Using template engines to render tenant-supplied configuration.
- Building URLs from unvalidated hostnames, paths, or query parameters.
- Using config as dynamic regular expressions or filters.
- Using class, package, or module names from config for dynamic loading.

Example illustrating safe parameter passing to a process:

```python
import subprocess

allowed_modes = {"check", "report"}
mode = config["operation_mode"]

if mode not in allowed_modes:
    raise ValueError("Unsupported operation mode")

subprocess.run(
    ["report-tool", "--mode", mode],
    check=True,
    shell=False,
    timeout=10,
)
```

This example uses an allowlist, passes arguments separately, and disables the shell. In real systems, also verify the executable, process privileges, working directory, and remaining arguments. Avoid taking an entire command string from configuration and passing it to a shell.

For SQL, use parameterized queries. For templates, escape by context or restrict template languages. For regexes, cap length and processing time to mitigate ReDoS. For URLs, verify scheme, host, port, redirects, and resolved IP addresses per policy before connecting.

## 7. URL configurations and SSRF risks

Some applications allow configuring webhook destinations, callback URLs, image fetch URLs, proxies, or integration endpoints. If the server sends requests to user- or tenant-controlled URLs, configuration becomes an SSRF input.

Risks include connecting to loopback addresses, private networks, cloud metadata services, control planes, admin ports, or internal hostnames. String checks on URLs alone are insufficient because DNS resolution, redirects, IPv4/IPv6 forms, and address representations can alter the actual target.

Mitigations:

- Allow only necessary schemes, typically HTTPS.
- Use allowlists of approved hostnames or endpoint registries where applicable.
- Block loopback, link-local, private, and metadata addresses per network policy.
- Verify DNS resolution and post-redirect destinations; prevent redirects into forbidden networks.
- Cap ports, timeouts, response sizes, and redirect counts.
- Enforce network/workload egress filtering as defense in depth.
- Never send internal credentials or sensitive headers to tenant-configured URLs.
- Record owner, purpose, and scope for each webhook or callback.

If business logic requires connecting to custom endpoints, enforce a destination verification and approval process, re-verify when DNS or configs change, and provide revocation mechanisms. Never rely on a one-time URL check at config creation if DNS can subsequently change targets.

## 8. Security policies and authorization configuration

Some configurations directly establish the application's protection level. Treat these values as policies with clear owners and change workflows.

Examples:

- Authentication modes and lists of trusted issuers/audiences.
- CORS allowed origins, CSP directives, and cookie attributes.
- Minimum TLS version, CA bundles, and certificate validation.
- IAM roles, service accounts, permission boundaries, and network policies.
- Session timeouts, MFA requirements, password policies, and token lifetimes.
- Tenant isolation, data export, and retention policies.
- Audit logging, alert routing, and incident response settings.

Required controls:

- Allow only designated teams or pipelines to modify policies.
- Use allowlists and enums instead of free-form strings wherever possible.
- Separate permissions to read, edit, approve, and deploy sensitive configurations.
- Require reviews or extra approvals for changes that weaken protection levels.
- Audit before/after values, actor, rationale, and linked tickets.
- Validate policies after loading and periodically reconcile against baselines.
- Alert if production configuration enables debug mode, disables TLS verification, or opens out-of-standard permissions.

Avoid using a single broad boolean such as `security_enabled` to toggle multiple distinct controls. Separate settings by purpose so one change does not inadvertently disable multiple layers of defense.

## 9. Managing secrets inside configuration

Secrets can appear in environment variables, files, container environments, CI/CD variables, command lines, remote configs, or configuration management systems. Track where secrets are generated, stored, distributed, consumed, rotated, and revoked.

Principles:

- Use a secret manager, KMS, or HSM instead of storing secrets in repositories.
- Issue short-lived credentials or use workload identities wherever possible.
- Restrict secret read access by workload, environment, and purpose.
- Never embed secrets inside images, artifacts, source maps, crash dumps, or logs.
- Avoid passing secrets via command lines where they appear in process listings or shell history.
- When using environment variables, restrict process inspection, debug access, and dumps; evaluate how secrets propagate to child processes.
- Rotate and revoke credentials on owner changes, suspected leaks, or asset retirement.
- Monitor secret access and alert on anomalous patterns.

Config files may hold references like `secret://payments/prod/api-key`, yet those references also require permission and scope checks. Never allow one workload to swap a secret reference to point at another service's secret without policy approval.

If a secret is committed or packaged into an artifact, removing it in a new commit is insufficient. Rotate/revoke the secret, identify exposed history and released artifacts, inspect logs/caches, and verify no deployments continue using the old credential.

## 10. Remote configuration and integrity

Remote configuration services allow altering application behavior without shipping new binaries. While useful for feature flags, rollouts, policies, or operational tuning, they introduce a source capable of directly changing runtime behavior.

Verify:

- Which services are authorized to publish configs and which clients may fetch them?
- Are requests and responses authenticated, encrypted, and bound to tenant/environment?
- Do configs carry signatures or appropriate integrity verification?
- Are versions, timestamps, or sequence numbers verified to prevent replay?
- Can older configs be replayed or rolled back improperly?
- How do nodes behave when new configs cannot be fetched?
- Which changes require approvals, canarying, or pre-application checks?
- Are audit logs and visibility into active per-instance versions available?

When using signatures, verify signer identity and key rotation, not merely signature presence. A valid signature proves the content matches the signing key; it does not prove values are safe or the approver held authority. Combine signature checks with policy and publishing-permission checks.

### 10.1. Versioning and anti-rollback

Each config revision should carry a stable version/revision, origin, timestamp, and publisher/automation identity. For security policies, prevent weaker legacy revisions from being replayed out of process using monotonic versions, approval records, or signed baselines. Legitimate rollbacks must be recorded as deliberate changes with rationale and time bounds.

### 10.2. Behavior when remote config is unavailable

Applications need an explicit strategy when the config service fails: continue using the last verified revision, fall back to safe defaults, or refuse to start sensitive features. Never fetch config from unverified fallback sources or silently downgrade to weaker security modes solely to preserve availability.

## 11. IaC, container, and orchestration configuration

Infrastructure as Code, Dockerfiles, Helm charts, Kubernetes manifests, and pipeline YAML represent configuration capable of creating or altering production resources. Errors in these files can expose networks, grant overly broad IAM permissions, make storage public, or inject secrets into workloads.

Items to review:

- Do IAM roles and policies follow least privilege?
- Do security groups, firewalls, and network policies open only required flows?
- Are storage, databases, or dashboards unintentionally public?
- Do containers run with non-privileged users, proper filesystems, and dropped capabilities?
- Do pods use scoped service accounts and minimal Kubernetes RBAC?
- Are secrets referenced from a secret manager rather than stored in plaintext?
- Are images referenced by digest or trusted sources?
- Do pipelines hold privileges to alter production config or read secrets beyond their need?
- Do admission policies and IaC checks block dangerous configurations prior to deployment?

Integrate IaC reviews into pull requests and CI. Scanning tools help catch misconfigurations, yet accountable engineers must still evaluate context, exceptions, and blast radius. Never blindly apply destructive automated fixes to production just because a scanner raised an alert; follow structured fix-and-verify workflows.

## 12. Tenant- or administrator-supplied configuration

SaaS applications often let tenants configure webhooks, custom domains, workflows, role mappings, integrations, retention, or feature flags. This constitutes input capable of affecting shared services.

Principles:

- Derive tenant from the authenticated identity; never trust arbitrary tenant IDs in payloads.
- Verify the actor holds permissions to change that configuration type.
- Isolate configurations by tenant and filter every query/consumer by tenant context.
- Restrict allowed fields, sizes, formats, counts, and value domains.
- Disallow arbitrary tenant-selected hostnames, callbacks, or file paths without proper controls.
- Evaluate blast radius across other tenants, shared workers, queues, and shared infrastructure.
- Audit changes and support reverting to prior versions.
- Enforce domain or endpoint verification before activating integrations.

For example, a tenant may configure a webhook URL. When workers dispatch events, validate the destination per policy, withhold internal credentials, cap redirects, and log results. Tenant A's config must never alter egress policies or secrets used by workers for Tenant B.

## 13. Configuration drift and baseline reconciliation

**Configuration drift** is the state where live runtime configuration diverges from the approved or declared baseline in authoritative sources. Drift can stem from manual changes, buggy automation, emergency edits, resources provisioned outside IaC, or compromised accounts.

Examples:

- A production security group opens an extra port absent from IaC.
- Debug mode is enabled on one instance.
- A workload receives a broader role than baseline.
- A CORS allowlist gains an unapproved origin.
- A tenant webhook is redirected to an unexpected destination.
- Remote config on certain nodes falls out of sync with the active version.

Drift management workflow:

1. Establish authoritative baselines and owners for each configuration.
2. Collect live state from runtime, cloud APIs, orchestrators, and config stores.
3. Normalize and compare by key, version, environment, and scope.
4. Classify discrepancies: approved change, temporary exception, operational error, or compromise indicator.
5. Assign owners to assess impact and either revert or update the baseline.
6. Record approvals, exception expirations, and evidence.
7. Re-verify after remediation and monitor for recurrence.

Not every discrepancy is an incident. An emergency change may be legitimate yet still requires a ticket, owner, expiration, and a plan to codify into the authoritative source. Persistent ownerless drift creates risk because the organization no longer knows which policies actually govern production.

## 14. Safe configuration change workflow

A configuration change can alter permissions, data flows, or system exposure. The workflow should match the change's impact level.

```mermaid
flowchart TD
    A[Change request] --> B[Identify owner, scope, and purpose]
    B --> C[Validate schema and policy]
    C --> D[Risk-based review / approval]
    D --> E[Test in appropriate environment]
    E --> F[Release with versioning and audit]
    F --> G[Canary / rollout]
    G --> H[Observe and verify effectiveness]
    H --> I{Stable and policy-compliant?}
    I -->|Yes| J[Complete and update inventory]
    I -->|No| K[Safe rollback / remediation]
    K --> H
```

Key steps:

1. Define purpose, assets, environment, tenants, and accountable owner.
2. Assess impact on authentication, authorization, networking, data, and secrets.
3. Validate schema, types, value domains, and cross-field rules.
4. Review the change and require additional approvals if protection levels decrease.
5. Test in an appropriate environment using non-sensitive data.
6. Release with version, provenance, and audit records.
7. Roll out in stages or canaries where feasible; monitor errors and policies.
8. Confirm effective configuration across running instances.
9. Maintain a pre-tested rollback plan ensuring rollbacks never restore revoked secrets or weaker policies.
10. Update inventory, baselines, and operational documentation.

## 15. Scoped configuration input testing

Testing requires clear scope: applications, repositories, environments, config sources, granted permissions, change types, and impact limits. Never edit production configurations or alter live network/IAM settings without explicit approval.

Safe test scenarios:

| Scenario | What to verify |
|---|---|
| Missing mandatory key | Application refuses startup or applies defined safe default |
| Wrong type or out-of-range value | Parser/schema validation rejects prior to application |
| Unknown key | System rejects or alerts per policy; never silently triggers alternate behavior |
| Debug config in production | CI/policy or runtime blocks and alerts |
| Disallowed destination URL | Allowlists, DNS/redirect checks, and egress policy block connection |
| Unsafe YAML/object payload | Safe parser never executes constructors or arbitrary code |
| Out-of-scope secret reference | Workload cannot read another service/tenant's secret |
| Remote config with invalid signature/version | Client rejects config and logs event |
| Replayed legacy config | Version/anti-rollback policy detects and rejects |
| Out-of-IaC drift | System detects, classifies, and routes to owner |
| Tenant alters sensitive fields | Server enforces permissions and allowlists; never grants arbitrary roles or tenants |
| Rollback | State reverts cleanly to approved version without reviving revoked secrets/policies |

Prioritize static review, schema tests, policy-as-code, test fixtures, and staging. When runtime checks are necessary, use synthetic values, test endpoints, and limited-privilege accounts. Never use resource-exhausting payloads or real internal/metadata URLs to prove SSRF outside an approved simulated environment.

## 16. Recording findings and prioritizing remediation

A configuration finding must specify key, source, redacted value, environment, owner, affected behavior, and evidence. Never put plaintext secrets into tickets or reports.

| Finding | Potential impact | Remediation direction |
|---|---|---|
| Debug mode enabled in production | Info leakage or exposed diagnostics | Block via baseline and require approved exceptions |
| Arbitrary webhook URLs | SSRF or data sent to unintended destinations | Allowlists, DNS/redirect checks, and egress controls |
| Secrets stored in files or images | Credential compromise | Rotate, move to secret manager, and audit released artifacts |
| Role or tenant taken from client input | Wrong permissions or cross-tenant access | Derive server-side from trusted context |
| Unsafe parser deserialization | Unwanted execution behavior | Safe parser, schema validation, and data limits |
| Unverified remote config integrity | Unauthorized runtime modifications | Origin auth, signatures, versioning, and auditing |
| Ownerless configuration drift | Inconsistent policies and difficult investigation | Assign owner, classify, and revert/update baseline |
| TLS verification disabled | Unverified peer connections | Block in production and configure proper CA/cert validation |

Prioritize by impact on permissions, data, connectivity, code execution, tenant isolation, and production environments. Because a single configuration value can unlock multiple assets simultaneously, evaluate attack paths and privileges of the consuming workloads.

## 17. Example: webhook configuration for SaaS

Suppose a SaaS platform allows tenants to declare a URL to receive order events. The value is stored in tenant settings, and a worker uses it to dispatch webhooks.

The design must ensure:

1. The person changing the URL holds integration-management privileges for that exact tenant.
2. The server validates scheme, hostname, port, and destination against policy; never trust a URL simply because it came from the database.
3. The destination is verified and re-checked if DNS or redirects change.
4. Workers enforce egress policies, timeouts, response limits, and withhold internal credentials.
5. Webhook signing secrets are managed separately per tenant and never embedded in URLs.
6. URL edits are audited, rollback-capable, and allow pausing the integration.
7. Logs record only normalized hostnames or references, avoiding secrets or unnecessary sensitive payloads.

If a tenant switches the URL to a disallowed hostname, the server rejects saving or marks it pending approval per policy. If the hostname is allowed yet DNS later resolves to a forbidden address, the worker blocks the connection at execution time. This shows that ingestion-time validation and execution-time network controls must work together.

## 18. Monitoring and operational metrics

Configuration security requires continuous maintenance because settings and sources evolve across releases, tenants, cloud accounts, and operations.

Events to monitor:

- Changes to security keys, IAM, networking, CORS, TLS, authentication, or retention.
- Changes to remote config, versions, signatures, or publishers.
- Secrets read by unexpected workloads or principals.
- Debug mode or permissive configurations appearing in production.
- New URL/webhook settings or destination changes.
- Drift among IaC, baselines, and runtime.
- Changes to roles, tenant policies, or sensitive feature flags.
- Configurations rejected for invalid schema, signature, version, or policy.
- Rollbacks, emergency overrides, and overdue exceptions.

Useful metrics include:

- Percentage of critical configurations with assigned owners and schemas/baselines.
- Count of unacknowledged or SLA-overdue drift items.
- Count of secrets detected in repositories, images, or logs.
- Percentage of remote configs with verified version, origin, and integrity.
- Count of sensitive policy changes lacking approval or audit.
- Count of unsafe production configs blocked prior to deployment.
- Mean time from drift detection to remediation.
- Count of tenant endpoints violating destination policies.

Logs should capture which person or automation changed configuration, which key changed, source and version, rationale, approval, and outcome. For secrets, log metadata and references only; never log values. For tenant data, scope log contents to purpose and privacy requirements.

## 19. Common misconceptions

- **"Internal configuration is always trustworthy."** Internal sources can be modified by pipelines, admin accounts, or compromised workloads.
- **"YAML/JSON files are just data."** Unsafe parsers or string concatenation can turn data into execution behavior.
- **"Environment variables are safer than files."** They can still leak via processes, dumps, debugging, or child processes.
- **"Validating only on user input is enough."** Configuration can change afterward, be edited directly, or arrive from remote services; validate at load time and before sensitive use.
- **"Stored URLs are safe to call."** DNS, redirects, and target IPs can change; enforce SSRF checks at connection time.
- **"A valid signature means the config is safe."** Verify signer identity, publishing permissions, schemas, and policies.
- **"Convenient defaults are fine for production."** Defaults must be evaluated per environment and risk; debug or permissive modes must never auto-enable.
- **"IaC means zero drift."** Manual edits and other automation can still push runtime away from the authoritative source.
- **"Rollbacks are always safe."** Rollbacks can revive weak policies or revoked secrets without proper version and lifecycle controls.

## 20. Configuration input review checklist

- [ ] Are environment variables, files, CLI flags, remote config, secrets, IaC, and tenant settings inventoried?
- [ ] Does every source have an owner, read/write permissions, and clear trust boundaries?
- [ ] Are configuration precedence and allowed override sources documented?
- [ ] Does configuration enforce schemas, key allowlists, types, value ranges, and cross-field rules?
- [ ] Do parsers run in safe mode, enforce size/depth limits, and refuse arbitrary input execution?
- [ ] Are interpolation, templates, SQL, commands, regexes, module loading, and file paths handled safely per context?
- [ ] Do URLs/webhooks enforce allowlists, DNS/redirect verification, port caps, and anti-SSRF egress policies?
- [ ] Are secrets stored in a secret manager or approved mechanism with least privilege and rotation?
- [ ] Do security policy, IAM, TLS, CORS, and authentication configs enforce review/approval/auditing?
- [ ] Does remote config enforce origin authentication, integrity, versioning, and anti-rollback?
- [ ] Are IaC/container/orchestration configs scanned and reviewed before deployment?
- [ ] Are tenant configs authorized and isolated so they cannot affect other tenants?
- [ ] Are baselines, drift detection, owners, and exception workflows established?
- [ ] Are rollouts, canaries, and rollbacks tested, audited, and prevented from reviving revoked secrets/policies?
- [ ] Do logs/monitoring retain sufficient evidence without storing plaintext secrets or sensitive data?
- [ ] Does testing use fixtures, staging, and synthetic values within approved scope?

## Conclusion

Configuration input governs how an application runs, connects, authenticates, and enforces privileges, so every configuration source must be treated as part of the attack surface. By mapping sources and precedence, validating against schemas, parsing safely, protecting secrets, checking URLs and policies, verifying remote config integrity, governing IaC, and detecting drift, teams prevent misconfiguration or tampering from weakening security and maintain a verifiable runtime state.
