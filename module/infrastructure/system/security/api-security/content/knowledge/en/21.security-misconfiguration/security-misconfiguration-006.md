# Feature flags and environment configuration

Feature flags and environment configurations help development teams toggle functionality, roll out changes to specific user groups, and configure applications for development, staging, or production. If managed carelessly, they can also become a source of API security vulnerabilities: administrative endpoints unintentionally opened, authentication disabled in an environment, CORS permitting untrusted origins, debug or actuator endpoints exposed to the Internet, or a financial feature enabled for the wrong tenant.

In API security, configuration determines many critical properties: which endpoints are served, which systems are called, which credentials are used, what resource limits apply, how errors are displayed, and which business steps are allowed to run. Feature flags can alter that behavior while the application is running. Therefore, both flags and environment configurations must be treated as part of the security control plane, with owners, change permissions, validation, auditing, and rollback procedures.

One principle must hold throughout: a feature flag determines whether a feature is available within a deployment scope; authorization determines whether a specific principal is allowed to perform an action on a specific object. Enabling a feature does not grant permissions to a user, and disabling a feature does not replace revoking permissions.

## 1. Distinguishing feature flags and environment configuration

These two concepts are often used together but serve different purposes:

| Component | Purpose | Example |
|---|---|---|
| Feature flag | Enable/disable or select a behavior variant of a feature | Enable the new export API for 5% of tenants |
| Release flag | Control the rollout of a feature version | Enable the new checkout flow in staging first |
| Operational flag | Allow operations to pause or limit an activity | Temporarily halt export creation when storage is overloaded |
| Experiment flag | Select a variant to measure user experience | Compare two ways of sorting search results |
| Environment config | Supply configuration values per deployment environment | Database endpoint, CORS origins, timeouts |
| Security policy config | Define the active security policy | Issuer/audience, upload limits, outbound host allowlists |
| Secret | Supply credentials or cryptographic keys | Database passwords, API keys, signing keys |

Feature flags typically change at runtime and can target a specific group of users or tenants. Environment configuration is typically set at deployment time or reloaded through a controlled process. Secrets are a distinct class of sensitive data requiring dedicated storage and strict access controls; never treat a secret like a regular flag or configuration value.

### 1.1. Example in an API

A service may have the following settings:

- The `new-invoice-export` flag determines which tenants can use the new export flow.
- The `MAX_EXPORT_ROWS` setting limits the number of rows per export in that environment.
- Security policy requires the `INVOICE_EXPORT` permission on the export endpoint.
- A secret stores the credentials used to write files to object storage.

These four values are related but not interchangeable. If the export flag is enabled, the server must still verify permissions and invoice scope. If the export limit is set too high, a single tenant can overload the system. If the secret leaks, attackers can access storage even when the flag is off.

## 2. Feature flags are not an authorization mechanism

A common design mistake is using a flag to decide who can access an API. For example, the frontend displays an admin button only when a flag is enabled, while the server allows every request to the corresponding endpoint. Users can call the endpoint directly without going through the UI.

Feature flags should only determine whether a capability is deployed or offered within a scope. Every request must still pass through the defense layers:

1. Authenticate the principal and credentials.
2. Check function-level permission for the endpoint/action.
3. Check object and tenant scope.
4. Check field, state, and business rules.
5. Check whether the feature is enabled for the deployment/tenant.
6. Record audit events and execute side effects within an appropriate transaction.

The exact ordering may vary by architecture, but enabling a flag must never bypass authorization checks.

### 2.1. Feature and permission matrix

| Feature | Flag enabled | Authorization | Outcome |
|---|---|---|---|
| Export invoice | Yes | User has `INVOICE_EXPORT`, invoice is within allowed scope | Allowed subject to quotas and policies |
| Export invoice | Yes | User lacks permission | Denied |
| Export invoice | No | User has permission | Feature is not yet available; export does not execute |
| Admin role editor | Yes | Principal lacks `USER_ROLE_MANAGE` | Denied |
| Admin role editor | No | Principal has administrative permission | Feature is disabled per rollout/incident policy |

A flag can make a feature unavailable even to authorized users, such as during a staged rollout or an incident. A flag can never turn an unauthorized principal into an authorized one.

### 2.2. Do not trust flags or roles sent by clients

Never accept values such as `isAdmin`, `featureEnabled`, `tenantTier`, `permissions`, or `environment` from the request body or headers to determine security policy. Clients can alter JavaScript, call APIs directly, or craft requests outside the official UI.

If the application sends UI variant info to the client, that info is strictly for presentation. The server must evaluate flags independently using trusted configuration and the authenticated tenant/principal context. Never let an arbitrary header like `X-Feature-Enabled: true` open an endpoint or bypass validation.

## 3. Designing and managing the feature flag lifecycle

Every flag must have a clear definition before creation:

- Stable name, purpose description, and flag type.
- Business and technical owners.
- Applicability scope: system-wide, environment, tenant, user, or client.
- Default value and behavior when the flag provider is unavailable.
- Enable/disable conditions and rollout criteria.
- Affected dependencies, endpoints, and workflows.
- Creation date, review date, and removal deadline.
- Permissions required to create, modify, and approve the flag.

Do not create flags without an owner or without knowing what behavior they control. Old flags can be forgotten and become untested code branches; an uncontrolled proliferation of flags also makes policies hard to reason about and easy to misconfigure.

### 3.1. Classification by impact level

| Flag type | Example | Controls to emphasize |
|---|---|---|
| UI/release | Display a new screen | Do not rely on UI flags to protect endpoints |
| Business capability | Enable a new invoice creation feature | Enforce permissions, tenant scope, quotas, and workflow checks |
| Financial/security-sensitive | Enable automated refunds or modify payouts | Approvals, auditing, scope limits, and fail-safe defaults |
| Operational kill switch | Halt job creation or provider calls | Define handling of in-flight side effects and recovery steps |
| Experiment | Select a UI variant | Never use experiments to alter permissions or protected data |

Flags controlling financial actions, privilege grants, sensitive data, or broad external communication must be governed like security policy changes. They require approvers, change history, and pre-application verification.

### 3.2. Avoiding permanent flags

Release flags should have an exit condition: once rollout is complete, remove the old branch and delete the flag. Operational flags may persist longer, but still require an owner, description, runbook, and periodic reviews.

A useful flag inventory categorizes:

- Flags actively rolling out.
- Flags at 100% awaiting cleanup.
- Flags disabled due to incidents.
- Expired flags not yet cleaned up.
- Flags no longer referenced in code.

Do not delete a flag merely because its current value is `false`; first verify whether any code paths, dashboards, automations, or runbooks still depend on it.

## 4. Evaluating flags by tenant and principal

In multi-tenant systems, flag targeting must rely on verified tenant context. A user may belong to multiple tenants, and a tenant may have multiple roles. Flags must explicitly specify whether they target a tenant, user, API client, or deployment.

Principles:

- Obtain the tenant from the verified security context or checked membership.
- Never trust an arbitrary tenant ID in query parameters or request bodies to select flag-enabled cohorts.
- Separate tenant rollout configuration from per-user permissions.
- Avoid using email addresses, phone numbers, or personal data as targeting keys unless necessary.
- Define explicit behavior when a tenant lacks custom configuration.
- Prevent tenant A's cached flag results from being served to tenant B.

### 4.1. Secure targeting example

Suppose the new invoice export flow is enabled only for pilot tenants. The server can:

1. Authenticate the caller.
2. Resolve the tenant from verified membership.
3. Evaluate the flag for that tenant.
4. Check the `INVOICE_EXPORT` permission.
5. Verify the invoice belongs to the tenant and the user has read access.
6. Check quotas, row limits, and concurrency limits.
7. Create the export job with the trusted tenant context.

Being in the pilot cohort only allows the tenant to use the new feature version; it does not grant export permission to every member of that tenant.

### 4.2. Caching and consistency

Flags are often cached to reduce latency. Define:

- Cache key dimensions: environment, tenant, flag, and possibly user/client.
- Maximum TTL and invalidation mechanisms.
- Behavior when configuration changes before caches expire.
- Safeguards against cross-tenant cache bleed.
- Handling when the flag provider or cache is unavailable.

For kill switches or flags guarding high-impact operations, an overly long TTL can allow an instance to keep permitting actions after the flag was turned off. Consider push invalidation, short polling, versioned configs, or direct checks at execution time. Never assume all instances receive updates simultaneously.

## 5. Fail-safe and secure defaults for flags

No single fallback value fits every flag. Behavior when the flag service fails must match the impact of the feature.

| Flag type | Typical fallback to consider | Reason |
|---|---|---|
| Unreleased new feature | Off | Prevent unintentionally exposing unready features |
| Sensitive financial action | Off or route to manual review | Avoid executing side effects when policy is uncertain |
| Mandatory security guard | Use packaged, verified safe policy | Never let a flag provider outage disable authentication/authorization |
| Low-risk read feature | May use most recent cached value within TTL | Preserve bounded availability |
| Kill switch | Requires an independent, controlled operational path | Disable quickly without depending solely on a failing service |

Never use feature flags to toggle core authentication, authorization, or validation in a way that could accidentally open access when a provider fails. If an emergency mode is needed, explicitly define its state, change permissions, auditing, and per-instance behavior.

### 5.1. A kill switch is not a complete rollback

A kill switch can block new operations from starting, but it does not automatically undo side effects that already occurred. For example, disabling an automated refund flag does not recall refunds already sent to a payment provider. A well-designed kill switch specifies:

- Does it block new requests only, or queued jobs as well?
- Are in-flight jobs allowed to finish, canceled, or routed to review?
- How are callbacks arriving after the flag is disabled handled?
- Are pending operations reconciled afterward?
- Who may re-enable it and under what approval conditions?

For financial workflows, do not blindly drop reconciliation steps or callbacks simply because new initiation was turned off.

## 6. Environment configuration and environment isolation

Development, test, staging, and production have different data, credentials, endpoints, and access levels. Configuration must prevent one environment from accidentally using another environment's resources or privileges.

| Property | Development/Test | Staging | Production |
|---|---|---|---|
| Data | Synthetic or anonymized | Controlled test data | Real data governed by policy |
| Credentials | Dedicated, low privilege | Dedicated sandbox/pre-prod credentials | Production secrets, least privilege |
| API providers | Mock/sandbox | Sandbox or test endpoints | Allowlisted official endpoints |
| Debug | Enabled in isolated environments | Restricted | Off or strictly controlled internal access |
| API docs | Internal | Controlled | Not public unintentionally |
| CORS | Specific dev origins | Specific staging origins | Approved production origins |
| Rate limits | Sized for testing | Close to production | Sized for traffic and SLAs |
| Logging | Controlled debug, no real secrets | Near-production structure | Redaction, retention, and access control |

Never copy raw production configuration onto developer workstations or CI runners. Never use real production data in test environments without proper anonymization and approval.

### 6.1. Do not infer environment from requests

Never let clients select the environment via headers, query parameters, or request bodies. The environment must be determined by deployment and infrastructure configuration. If a request sends `X-Environment: production`, the server must never switch to production credentials or endpoints based on that value.

Similarly, never use unverified hostnames or headers to decide whether to enable debug mode, skip TLS, alter CORS, or switch databases. Reverse proxy headers are trustworthy only when requests arrive from a trusted, properly configured proxy that strips/overwrites prior headers.

### 6.2. Configuration must be typed and validated

Avoid reading every configuration value as a raw string and converting it across scattered places. Use strongly typed structures, validate ranges, and fail startup if mandatory configuration is invalid.

Spring Boot example:

~~~java
@ConfigurationProperties(prefix = "security.api")
@Validated
public record ApiSecurityProperties(
    @NotEmpty List<String> allowedOrigins,
    @NotEmpty List<String> allowedPartnerHosts,
    @Min(1) @Max(1000) int maxPageSize,
    @NotNull Duration requestTimeout,
    boolean exposeApiDocs
) {}
~~~

These annotations are examples only. Add validators for URLs/schemes/hosts, duplicate checks, positive timeouts, and cross-field rules. Never allow the application to start with empty or invalid values and silently fall back to overly permissive defaults.

## 7. API security configurations requiring strict control

Certain settings directly affect security boundaries:

| Configuration group | Unsafe example | Target secure behavior |
|---|---|---|
| Authentication | Allowing anonymous access on protected endpoints | Require authentication by default; declare public routes explicitly |
| Authorization | Skipping method security or granting overly broad roles | Explicit permissions per function and object policy |
| CORS | Allowing all origins with credentials | Allowlist specific origins; enable credentials only when needed |
| TLS/proxy | Trusting forwarded headers from any source | Trust only verified proxies; configure TLS properly |
| Error handling | Returning stack traces and configs | Stable error responses; internal details only in controlled logs |
| Debug/actuator | Public heap dumps, env, metrics, or shutdown | Expose only required operational endpoints on protected networks/identities |
| API docs | Swagger UI or admin schemas unintentionally public | Restrict by environment, network, and access permissions |
| Rate limits | Unlimited or IP-only limits | Enforce limits by principal/tenant/client/action and global capacity |
| Upload/body | No byte limits or parser limits | Bound size, time, nesting depth, and element counts |
| Outbound integrations | Arbitrary URLs or unchecked redirects | Host/scheme allowlists, timeouts, and response limits |
| Cookies/sessions | Cookies missing appropriate `Secure`/`HttpOnly`/`SameSite` | Configure per client type and threat model |
| Logging | Logging tokens or sensitive payloads | Redaction, access control, and retention |

### 7.1. CORS is configuration, not authorization

CORS controls which origins' JavaScript the browser permits to read responses. It does not prevent non-browser clients from calling the API and does not replace authentication or authorization. Never use CORS as a barrier to protect admin endpoints.

In production, declare exact origins by scheme, host, and port. Never reflect `Origin` arbitrarily, and never combine wildcard origins with credentials. Verify preflight methods/headers and credential settings against real requirements.

### 7.2. Debug, actuator, and API documentation

Debug endpoints, environment dumps, heap dumps, metrics, and actuators can disclose environment variables, internal paths, dependency states, or operational details. Expose only needed endpoints with network restrictions and separate authentication/authorization.

API documentation can also reveal internal endpoints, sensitive schemas, and administrative operations. Do not rely on obscure URLs. If docs are needed in production, restrict who can access them and never publish real secrets or real user data in examples.

### 7.3. Proxies and forwarded headers

Applications behind reverse proxies may use `X-Forwarded-For`, `X-Forwarded-Proto`, or `Forwarded` to determine client IP and scheme. Trusting these headers from direct Internet requests allows attackers to spoof IPs, bypass rate limits, or forge callback URLs.

Configure only trusted proxy ranges/instances; proxies must overwrite client-supplied headers. Test direct access paths to the application port when architecture mandates that all traffic go through the gateway.

## 8. Managing configuration sources and runtime changes

Configuration may originate from files, environment variables, secret managers, config servers, databases, or feature flag platforms. Define clear precedence and which source is authoritative.

Principles:

- Allow only approved configuration sources.
- Authenticate and authorize access to config servers and secret managers.
- Use TLS and workload identity for communication between applications and the control plane.
- Validate configuration before applying it.
- Never allow user requests to write directly into runtime configuration.
- Attach version, timestamp, actor, and justification to every change.
- Retain the ability to roll back to a verified version.
- Never allow configuration values to contain arbitrarily evaluated expressions.

### 8.1. Immutable vs. runtime configuration

Some values should change only at deployment time, such as listen ports, trust stores, or database endpoints. Other values can change at runtime, such as rollout percentages or kill switches. Clear separation reduces change paths and avoids situations where an application loads half of a new configuration while retaining stale parts.

When runtime reload is required:

1. Fetch a versioned configuration bundle.
2. Authenticate the source and change permissions.
3. Validate the entire configuration as a single unit.
4. Check compatibility with the running application version.
5. Apply atomically or switch cleanly to the complete new version.
6. Record audit events and metrics for the outcome.
7. Roll back if health checks or invariants fail.

Never update critical security fields piecemeal in an order that creates an insecure intermediate state.

### 8.2. Detecting config drift

Config drift happens when instances in the same environment run with unexpectedly different values. One instance might have debug enabled, broader CORS, or different rate limits than its peers.

Monitor:

- Applied config versions and hashes per instance.
- Flag versions and update timestamps.
- Instances that missed an update or failed to reload.
- Actual values diverging from desired state.
- Manual changes made outside the pipeline.
- Expiring or unrotated secrets.

Never expose secret values in drift dashboards. Compare versions, safe fingerprints, or rotation statuses without displaying secret contents.

## 9. Secrets are not feature flags

Never store passwords, API keys, private keys, signing keys, or tokens in feature flag files, flag targeting rules, source code, or public configuration variables. Feature flag platforms typically allow read/write access to far more people than secret managers.

Secrets require:

- Storage in a secret manager or equivalent vault.
- Access governed by workload identity and least privilege.
- Separation by environment, service, and provider.
- Rotation, revocation, and expiration monitoring.
- Zero output in logs or error messages.
- Minimal memory lifetime and restricted process access scope.
- Incident response procedures for secret compromise.

Environment variables may pass secrets into processes on some platforms, but evaluate exposure risks via process inspection, crash dumps, diagnostic endpoints, and logs. Prefer native platform secret-manager integrations; never assume environment variables are automatically secure.

## 10. Safe feature flag rollout

Percentage rollouts catch issues before enabling a feature for everyone. However, rollouts must be designed so they neither create security disparities between cohorts nor corrupt data when toggling between versions.

A reference workflow:

1. Keep the flag off by default and deploy code supporting both execution paths.
2. Test both flag-off and flag-on paths in CI.
3. Enable in test environments using synthetic data.
4. Enable for internal teams or approved pilot tenants.
5. Monitor errors, latency, denials, data anomalies, and side effects.
6. Increase rollout percentage according to predefined criteria.
7. Halt rollout if metrics cross thresholds.
8. Enable at 100%, then remove temporary flags and legacy code once stable.

### 10.1. Deterministic targeting

For percentage rollouts, assign cohorts deterministically using a verified tenant/user key so a principal does not flip variants across consecutive requests. Never use a client-chosen value as the seed allowing callers to place themselves in the enabled cohort.

In multi-tenant systems, consider tenant-level rollouts so two users in the same organization do not observe conflicting data-mutating behaviors. If user-level rollouts are necessary, examine workflows sharing state across users and the impact of running two versions concurrently.

### 10.2. Verifying data compatibility

If a flag alters schemas, event formats, or write semantics, ensure old and new versions can coexist during rollout. Never enable the new flag before database migrations, consumers, and downstream services are compatible.

For events/messages, make additive changes first, deploy consumers that understand both schemas, and only then enable the new producer. Rolling back a flag does not automatically roll back data already written in the new format; maintain a migration or compensation plan.

## 11. Controlling permissions to change flags and configs

Permission to modify configuration can equal permission to alter production behavior. Someone lacking permission to call a refund endpoint could still trigger equivalent impact if allowed to enable an auto-refund flag or alter payout policies.

Control plane permissions should separate:

- Requesters proposing changes.
- Reviewers/approvers for sensitive changes.
- Service identities applying configurations.
- Operators authorized to trigger kill switches during emergencies.
- Auditors with read-only access to history and state.

For sensitive changes, enforce separation of duties, MFA/step-up authentication, approvals, and auditing. Avoid a single shared admin account across all operators.

### 11.1. Audit events for flags/configs

Record at minimum:

- Actor or service identity.
- Flag/config key and environment.
- Non-secret before/after values.
- Targeting scope: global, tenant, or approved cohort.
- Justification, ticket/change reference, and approval.
- Version, timestamp, and application result.
- Affected instances/regions if applicable.

Never log secret values. If configurations contain sensitive URLs or identifiers, apply appropriate masking.

## 12. Testing feature flags and environment configuration

Testing must cover on/off states, provider failures, environment differences, and permissions of actors modifying configuration.

| Test category | Scenario | Expected result |
|---|---|---|
| Default | Flag does not exist or is unconfigured | Follows defined secure default |
| Flag provider failure | Timeout, auth error, or cache miss | Falls back appropriately per flag type |
| Authorization | Flag enabled but user lacks permission | API still denies |
| Object/tenant | Flag enabled for tenant A, user sends tenant B | Does not apply targeting to wrong tenant |
| Client tampering | Sends `featureEnabled`/`isAdmin` in body or header | Does not affect server decision |
| Cache isolation | Two tenants share an instance/cache | No flag leakage across tenants |
| Kill switch | Disabled while jobs are running | Jobs and callbacks follow runbook without losing reconciliation |
| Environment separation | Staging and production have distinct configs | No cross-use of endpoints/credentials |
| Secure config | Wildcard CORS, debug, or public actuator | Caught by startup/deployment checks |
| Runtime reload | New config has invalid schema or missing field | Rejected; safe previous version retained |
| Config drift | One instance fails to receive new version | Metrics/alerts fire and remediation runs |
| Rollback | Flag rolled back after writing new data | Data and workflows remain consistent |
| Control plane | Unauthorized user attempts to change a flag | Denied and audited |
| Secret handling | Inspect logs, flag console, and crash diagnostics | No secrets exposed |

### 12.1. Testing both code branches

Every flag needs tests for:

- Flag off.
- Flag on.
- Unknown flag.
- Flag provider error.
- Targeting match and mismatch.
- Old and new config versions during transitions.

Testing only the enabled path can let legacy code break. Testing only the disabled path can let new features ship without authorization or validation.

### 12.2. Testing in the pipeline

CI/CD can validate configurations against schemas, flag unknown keys, verify URLs/schemes/hosts, detect disallowed debug settings, and diff policies across environments. Never print secrets in logs when running validators.

Before production deployment, verify:

- Security config version has been reviewed.
- Sensitive flags have owners and approvals.
- Production secrets are injected from trusted sources.
- CORS, debug, docs, and actuator match policy.
- Authentication, authorization, and rate limits are not disabled.
- Health checks do not disclose internal details.

## 13. Monitoring and responding to misconfiguration

Track metrics:

- Flag/config versions by instance and environment.
- Frequency of toggling sensitive flags.
- Targeting changes by tenant or principal.
- Traffic split across new and old code paths.
- Authorization denials and business errors post-rollout.
- Timeout rates, 5xx errors, latency, and resource usage.
- Fallbacks triggered by flag/config provider errors.
- Config validation/reload failures.

Alerts should focus on anomalous changes or baseline deviations—for example, an automated refund flag enabled outside a change window, a non-pilot tenant hitting a new endpoint, an actuator becoming public, or an instance running an outdated config version.

When misconfiguration is detected:

1. Determine scope: single instance, region, tenant, or system-wide.
2. Halt rollout or engage an approved kill switch.
3. Preserve audit trails and config versions for investigation.
4. Identify requests/jobs that executed side effects.
5. Reconcile data and run compensation if needed.
6. Restore verified configuration.
7. Verify every instance received the correct configuration.
8. Document root cause and add tests/policies to prevent recurrence.

Do not see a flag turned off in a dashboard and immediately conclude the system is safe. Verify live state across instances, queues, workers, and involved providers.

## 14. Common mistakes

- **Using feature flags instead of authorization:** unauthorized users can still call endpoints directly.
- **Trusting client-sent flags:** clients can enable features themselves or spoof tenants.
- **Defaulting to enabled on provider failure:** unapproved features can open unintentionally.
- **Using one fallback for every flag:** financial actions and read features carry different risk levels.
- **Missing owners or expirations:** stale flags linger and leave untested code paths.
- **Targeting on untrusted inputs:** attackers can place themselves into pilot cohorts.
- **Caches lacking tenant scope:** one tenant's flag state is applied to another tenant.
- **Kill switches blocking only new requests:** in-flight jobs/callbacks keep creating unexpected side effects.
- **Treating environment as a client header:** requests can select production configs or credentials.
- **Sharing credentials across environments:** staging compromise impacts production.
- **Leaving debug/actuator/docs public:** leaks configuration and operational internals.
- **Treating CORS as authorization:** non-browser clients can still invoke APIs.
- **Reloading configuration partially:** instances land in inconsistent security policy states.
- **Ignoring config drift:** some instances continue enforcing stale policies.
- **Putting secrets in flag platforms:** anyone viewing flags can obtain credentials.
- **Not testing both rollout branches:** bugs surface during toggling or rollback.

## 15. Pre-release checklist

- [ ] Every flag has a name, purpose, owner, type, scope, default, and review date.
- [ ] Flags control availability/variants only; authorization remains enforced server-side.
- [ ] Targeting uses verified principal/tenant contexts.
- [ ] Clients cannot submit flags, roles, or environments to unlock capabilities.
- [ ] Sensitive flags have approvals, auditing, and rollback/kill-switch runbooks.
- [ ] Fallbacks on flag provider failures are defined per flag impact.
- [ ] Kill switches explicitly govern new requests, in-flight jobs, and late callbacks.
- [ ] Flag caches have proper tenant scoping, TTLs, and invalidation.
- [ ] Release flags have removal plans; operational flags have periodic reviews.
- [ ] Environments are determined by deployment, never by client requests.
- [ ] Dev, staging, and production isolate data, endpoints, credentials, and permissions.
- [ ] Configurations are typed, schema-validated, and use secure defaults.
- [ ] CORS, TLS/proxies, debug, actuator, API docs, rate limits, and error handling are verified.
- [ ] Secrets live in a secret manager, separated by service/environment, with rotation.
- [ ] Runtime configs support versioning, atomic application, auditing, and rollback.
- [ ] Config drift detection monitors across all instances.
- [ ] CI/CD validates configs and tests both flag-on and flag-off branches.
- [ ] Tests cover provider failures, targeting, cache isolation, kill switches, and rollbacks.
- [ ] Dashboards/alerts monitor flag changes, config versions, and post-rollout errors.

Feature flags and environment configuration form part of the API security surface because they can alter endpoints, operational permissions, dependencies, and workflow behavior. When flags are decoupled from authorization, configurations are schema-validated, environments and secrets are isolated, and every change has an owner and audit trail, the system lowers the risk of accidentally enabling capabilities or deploying flawed security policies.
