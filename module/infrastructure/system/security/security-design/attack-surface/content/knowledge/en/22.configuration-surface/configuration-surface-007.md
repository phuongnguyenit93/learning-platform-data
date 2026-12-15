# Profile setting

## Learning objectives

After this lesson, you can:

- Explain the role of application profiles in selecting configuration by environment or execution purpose.
- Distinguish profile settings, environment variables, configuration sources, and feature flags.
- Map profile activation sources, configuration precedence orders, profile groups/includes, and inherited configurations.
- Assess risks when insecure profiles are activated in production.
- Control who can set, change, or override profiles in source, CI/CD, containers, Kubernetes, and cloud control planes.
- Design secure default profiles, profile allowlists, and fail-closed mechanisms on conflicting configs.
- Protect secrets, authentication, authorization, TLS, logging, and network policies per profile.
- Detect profile drift, unfamiliar profiles, debug mode, and overridden production configurations.
- Test profile selection and effective configurations without exposing secrets or altering production out of scope.

## 1. What is a profile setting?

**An application profile** is a label or set of conditions used by an application to select configuration suited to an environment or execution purpose. For example, an application may use `development`, `test`, `staging`, and `production` profiles. Each profile can select different endpoints, logging, features, data sources, caches, security policies, or dependencies.

**Profile settings** are configurations determining which profiles are active, which profiles are combined, and which rules govern effective configuration.

Profiles are commonly used to:
- Select databases or API endpoints by environment.
- Enable/disable debug, tracing, and diagnostics.
- Select authentication providers or security integrations.
- Select caches, message brokers, and storage.
- Select TLS certificates or trust stores.
- Enable test, mock, or sandbox configurations.
- Adjust logging and monitoring.
- Select adapters or implementations for dependencies.
- Load specialized configurations by region, deployment, or workload.

Profiles are not a security boundary in themselves. Naming a configuration `production` does not make it secure; naming it `test` does not guarantee data and privileges in the test environment are non-sensitive.

## 2. Why do profile settings belong to the configuration attack surface?

Profiles can alter the behavior of the entire application. An incorrect or unauthorized active profile can:
- Enable debug endpoints or verbose errors.
- Disable authentication, authorization, or CSRF protection.
- Use databases, queues, or API endpoints from the wrong environment.
- Route traffic through untrusted proxies or hosts.
- Enable mock services where real dependencies are required.
- Disable TLS verification or pick the wrong trust store.
- Load secrets, certificates, or credentials from another environment.
- Enable inappropriate migration, seed, or cleanup jobs.
- Alter log retention, auditing, or monitoring.
- Activate experimental implementations with overly broad privileges.

Risk arises when profiles can be set from multiple sources, have insecure defaults, can be overridden via command line or environment variables, or can be modified through control planes without approval and audit.

### 2.1. Assets to inventory

- Profile names and purposes.
- Default profile and allowed profiles.
- Profile activation sources.
- Profile groups, includes, inheritance, or composition.
- Profile-specific configuration files.
- Security, network, data, and logging configs within each profile.
- Environment variables, command-line arguments, and system properties.
- CI/CD variables, deployment manifests, and release parameters.
- Secret references, certificates, and workload identities.
- Related feature flags and activation conditions.
- Runtime configuration APIs or dynamic configuration services.
- Owners, approvers, audits, and review schedules.

### 2.2. Minimum inventory

| Field | Content |
|---|---|
| Application ID | Application identifier |
| Profile name | Name of the profile |
| Purpose | Intended use |
| Allowed environments | Environments permitted to activate it |
| Activation source | File, environment, CLI, platform, or API |
| Default behavior | Profile when no value is provided |
| Included profiles | Combined profiles |
| Configuration files | Files or documents loaded |
| Security controls | Authentication, authorization, TLS, audit |
| Data endpoints | Database, cache, queue, storage, and API |
| Secret references | Secret manager paths or credential references |
| Override policy | Which sources may override |
| Owner/approver | Accountable owner and approver |
| Monitoring | Audits, drift detection, and alerts |
| Review | Evidence, exceptions, and review date |

The inventory stores only variable names, profiles, metadata, and references. Never put passwords, tokens, private keys, or secret values into inventory tables.

## 3. Profile selection and trust boundaries

An application can receive profiles from source code, config files, environment variables, command lines, container runtimes, orchestrators, or cloud control planes.

~~~mermaid
flowchart TD
    A[Source defaults] --> F[Configuration resolution]
    B[Config files] --> F
    C[Environment variables] --> F
    D[Command line / system properties] --> F
    E[Deployment platform] --> F
    G[Profile allowlist and validation] --> F
    F --> H[Active profile set]
    H --> I[Effective configuration]
    I --> J[Application components]
    I --> K[Security controls]
    I --> L[Data and network endpoints]
    M[Audit and drift monitoring] --> F
~~~

The diagram depicts a conceptual flow. Exact precedence order depends on the framework, version, config loader, and implementation. Verify the application's actual precedence rather than assuming a universal rule.

### 3.1. Trust boundaries

- Repositories and config files.
- Developer workstations and local shells.
- CI control planes and runners.
- Container images and runtime configuration.
- Kubernetes API, ConfigMaps, Secrets, and Pod specifications.
- Cloud task/function/app configurations.
- Secret managers and identity providers.
- Runtime admin endpoints or dynamic configuration services.
- Operators, deployment bots, and service accounts.

### 3.2. Mapping questions

- Who can select profiles?
- Who can change profiles after deployment?
- Is a default profile activated when configuration is missing?
- Does any profile contain debug or security bypasses?
- Which source has highest precedence?
- Can one profile activate another profile?
- Can profile groups pull in unintended configuration?
- Can production config be overridden by PRs or untrusted jobs?
- Can effective profiles be viewed without printing secrets?
- Are all profile changes audited and alerted?

## 4. Distinguishing profiles, environments, and feature flags

These concepts are related yet serve distinct purposes.

| Concept | Purpose | Example |
|---|---|---|
| Deployment environment | Where the application runs | dev, staging, production |
| Application profile | Activated configuration set | production, read-only, batch |
| Environment variable | Channel passing values to processes | `APP_PROFILE=production` |
| Configuration source | Where configuration is stored | YAML, JSON, secret manager |
| Feature flag | Conditional feature toggle | `new-checkout=true` |
| Tenant context | Defines customer data scope | verified tenant ID |
| Runtime mode | Process execution mode | worker, web, migration |

### 4.1. Profiles are not authorization

Never use profile names to decide whether a user may access admin features or sensitive data. Authorization must rely on authenticated principals, permissions, and policies.

### 4.2. Profiles are not tenant selectors

Never let user requests set profiles or use profiles to choose tenants. Tenant contexts must be verified from server-side identities and trusted data.

### 4.3. Profiles are not feature flags

Profiles usually select application- or deployment-level configuration. Feature flags typically alter behavior per user, cohort, or time. Never use production/debug profiles to enable a feature for a user subset.

### 4.4. Environment names are not proof

`APP_ENV=production` or `profile=prod` are merely configuration values. They do not prove the application runs in the right production account, network, or workload identity. Verify deployment properties independently.

## 5. Common profile types

Profile names should reflect purpose and ownership, avoiding excessive overlapping profiles.

| Profile | Purpose | Controls to watch |
|---|---|---|
| development | Local development | No production secrets; limited debug |
| test | Unit/integration tests | Dedicated fixtures, controlled mocks |
| qa | System testing | Dedicated test identities and data |
| staging | Pre-release rehearsal | Security parity with production |
| production | Serving real users | Hardening, auditing, and least privilege |
| performance | Load/capacity testing | Verified targets, rates, and downstreams |
| migration | Running schema/data tasks | Separate permissions and approvals |
| batch/worker | Background processing | Clear data scopes and queues |
| read-only | Read-only data access | Enforce at data/API layer, not just profile name |
| debug | Diagnostics | Only in approved environments and durations |

### 5.1. Avoid overly broad profiles

A profile named `internal` or `trusted` fails to describe permissions and purpose clearly. Name profiles by use case, owner, and environment.

### 5.2. Composed profiles

An application may combine a `production` profile with an `observability` or `worker` profile. Understand how configs merge and which profile overrides another.

### 5.3. Special profiles

Migration, bootstrap, admin, debug, or maintenance profiles may hold elevated privileges. Activate them only in dedicated jobs with explicit approvals, durations, and identities.

## 6. Default profiles and fail-safe behavior

Default profiles take effect when deployments omit an explicit profile or when frameworks activate defaults.

### 6.1. Secure defaults

Defaults must be securely configured and exclude:
- Public debug endpoints.
- Anonymous administration.
- Wildcard CORS or open network access.
- Disabled TLS verification.
- Default credentials.
- Automatic data seeding or destructive migrations.
- Secrets from other production environments.

### 6.2. Fail closed

If a production application fails to receive a mandatory profile, abort startup or refuse traffic instead of falling back to `development`/`debug`.

### 6.3. Never infer from hostnames

Do not automatically choose the production profile solely from hostnames, IPs, or DNS suffixes if those values can be altered or untrusted.

### 6.4. Independent environment verification

Cross-check profiles against workload identities, cloud accounts, namespaces, deployment metadata, or signed deployment manifests. If sources conflict, fail closed and raise an alert.

## 7. Profile activation sources

Profiles can be activated via:
- Defaults in code/frameworks.
- Main config files.
- Profile-specific config files.
- Environment variables.
- Command-line arguments.
- System properties or runtime options.
- Container entrypoints and image configurations.
- Kubernetes Pod specifications.
- Cloud task/function configurations.
- CI/CD deployment parameters.
- Runtime management APIs.
- Configuration servers or dynamic configuration services.

### 7.1. Write access to activation sources

Anyone authorized to edit deployment manifests, pipeline variables, or service definitions can change profiles. Protect these sources with reviews, branch protection, RBAC, and audits.

### 7.2. External sources

Never accept profiles from query strings, HTTP headers, cookies, request bodies, or end-user-controlled data. If an application needs per-request mode selection, use a dedicated policy and capability allowlist rather than switching the global profile.

### 7.3. CLI and system properties

Command lines can outrank config files in some frameworks. Protect entrypoints, startup scripts, and process execution rights; prevent untrusted users or jobs from injecting profile arguments.

### 7.4. Runtime mutation

If a framework or platform permits changing configurations while a process is running, define endpoints, principals, approvals, atomicity, and rollbacks. Never allow arbitrary profile switching from unprotected admin interfaces.

## 8. Configuration precedence and overrides

When multiple sources provide the same property, the framework picks the effective value according to defined precedence.

Common sources:
- Code defaults.
- Packaged config files inside artifacts.
- External config files.
- Profile-specific files or documents.
- Environment variables.
- System properties.
- Command-line arguments.
- Remote configuration services.
- Runtime overrides or management APIs.

No single order applies universally across frameworks. Order can also shift across versions and config loaders.

### 8.1. Document precedence

Record the source order and exceptions. Each critical security variable requires a single source of truth and owner.

### 8.2. Unintended overrides

A debug value or endpoint may be overridden at runtime even though the production file was reviewed. Inspect effective configuration after merging all sources.

### 8.3. Duplicate keys

The same key appearing across multiple files or documents can produce unpredictable behavior. Avoid duplicates or clearly define which source may override.

### 8.4. Controlled overrides

Allow overrides only within narrow bounds with schemas, allowlists, owners, approvals, and audits. Never allow wildcard overrides from user input.

### 8.5. Never log secret values

To verify precedence, log sources, key names, active profile sets, or config versions; never print passwords, tokens, private keys, or connection strings.

## 9. Profile-specific configuration files

Many frameworks support separate files per profile. For instance, in Spring Boot, `application.yaml` may sit alongside `application-development.yaml`, `application-test.yaml`, or `application-production.yaml`.

### 9.1. File conventions

Use clear, consistent, version-controlled profile names. Avoid lookalike filenames differing only by case or hyphens that cause confusion across operating systems.

### 9.2. Sensitive configuration

Profile-specific files are not suitable for storing static secrets. Use secret references or secret managers; restrict file read permissions and protect repositories.

### 9.3. Profile documents

Some frameworks support multiple documents in a single file with profile-based activation conditions. Review both document markers and activation conditions.

### 9.4. Includes and groups

Profiles may include other profiles or form groups. Review the entire activation graph to understand which configurations load last.

### 9.5. Keep debug files out of production artifacts

When unnecessary, exclude development/debug files from production artifacts or ensure those profiles cannot activate in production. Inspect the actual packaged artifact, not merely the repository.

## 10. Spring Boot profile setting example

Spring Boot supports profiles to select beans and configuration by environment. Conceptual example:

~~~yaml
# application.yaml
spring:
  profiles:
    default: safe
  application:
    name: order-api

management:
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Profile-specific file:

~~~yaml
# application-production.yaml
server:
  error:
    include-message: never

logging:
  level:
    root: INFO

management:
  endpoint:
    health:
      show-details: never
~~~

Activating a profile from deployment:

~~~bash
SPRING_PROFILES_ACTIVE=production
~~~

This is an illustrative example. Verify behavior for your Spring Boot version, config sources, and deployment platform. Never store real secrets in YAML files or command lines.

### 10.1. Profile groups

Spring Boot supports profile groups to activate multiple profiles together. Conceptual example:

~~~yaml
spring:
  profiles:
    group:
      production:
        - prod-database
        - prod-observability
~~~

When the `production` profile is active, member profiles may activate together per framework semantics. Review every member file and merge precedence.

### 10.2. Profile activation inside documents

Some Spring Boot configs use `spring.config.activate.on-profile` to select documents by profile. Properties controlling active/default/include/group have placement restrictions depending on the version; do not place them arbitrarily inside profile-specific documents.

### 10.3. Bean activation

Annotations or profile conditions can determine which beans get instantiated. Review production/test beans, mock adapters, security filters, data seeders, and scheduled jobs to keep experimental implementations out of production.

## 11. Profile settings in other frameworks

The profile concept exists across many platforms with varying names and precedence.

- **ASP.NET Core:** environment names and configuration providers select `appsettings` per environment.
- **Node.js:** applications typically define `APP_ENV`/`NODE_ENV` or custom config modules; there is no unified profile model across all Node apps.
- **Python:** frameworks or apps typically use settings modules, environment variables, and config objects.
- **Java/Spring:** Spring profiles can control beans and config documents.
- **.NET deployments:** environment names, `appsettings`, and provider order must be verified per host/runtime.
- **Mobile apps:** build flavors or build configurations select endpoints and features per build.

Do not apply Spring Boot rules to other frameworks. Document your own application's profile model and precedence.

## 12. Profiles and security controls

Profiles can alter security controls. Review at least the following groups in every profile.

### 12.1. Authentication

Verify identity providers, token validation, session policies, and anonymous access. Test profiles must never accidentally run in production.

### 12.2. Authorization

Role mappings, permissions, and admin endpoints must be enforced at the application/data layer. Never rely on profile names to grant privileges.

### 12.3. TLS and certificates

Inspect TLS versions, hostname verification, trust stores, client certificates, and certificate paths. Never use test configs that trust all certificates in production.

### 12.4. Network exposure

Review bind addresses, ports, ingress, egress, proxies, and service discovery. Development profiles must never make production listeners bind wildcards out of policy.

### 12.5. Logging and diagnostics

Debug logging, stack traces, actuator/management endpoints, and diagnostic bundles need per-environment policies. Production must restrict information returned to clients.

### 12.6. Data protection

Profiles must not redirect databases or storage to unapproved sources. Verify encryption, backups, retention, and data classification.

### 12.7. Auditing

Security-sensitive profile changes, overrides, runtime activations, and configuration reloads require audit events.

## 13. Debug, development, and test profiles

Development/test profiles commonly need rapid convenience tools, yet these utilities become risks if activated outside permitted environments.

Settings to review:
- Debug endpoints and remote debuggers.
- Verbose errors and stack traces.
- Mock authentication or fixed test users.
- In-memory databases or test databases.
- Seed data and fixtures.
- Broad CORS for local frontends.
- Disabled TLS verification in tests.
- Default admin accounts.
- Hot reload and dynamic class loading.
- Diagnostic consoles and profilers.

### 13.1. Mock authentication

Mock identities are only for isolated tests. Never let external requests trigger mock authentication or bypass token validation.

### 13.2. Test data seeding

Seed jobs can delete or create data. Run them only against verified test data stores; never let a misselected profile trigger seed/cleanup jobs on production.

### 13.3. Debug interfaces

Remote debuggers, consoles, and diagnostic endpoints need restricted interface bindings, authentication, and network restrictions. Disable when unneeded.

### 13.4. Test profiles are not sandboxes

Test profiles may still access cloud credentials, network routes, or real data. Evaluate actual resources and identities.

## 14. Production profiles and hardening

Production profiles require explicit configuration and pre-traffic verification.

Baselines may include:
- Debug and development tools disabled.
- Error responses free of stack traces or secrets.
- Authentication/authorization mandatory per use case.
- TLS verification and trust stores properly configured.
- Minimal management endpoint exposure.
- Logging with redaction and appropriate retention.
- Database/queue/storage endpoints within production allowlists.
- Short-lived credentials or secret references.
- Auditing and monitoring enabled.
- Migrations, seeds, and destructive jobs requiring separate approvals.

### 14.1. Production profiles do not protect production by themselves

Independently verify cloud accounts, workload identities, namespaces, networks, endpoints, and deployment provenance.

### 14.2. Startup validation

When the production profile activates, the application can verify mandatory invariants such as debug disabled, approved identity provider, TLS verification enabled, and endpoints allowlisted.

### 14.3. No insecure fallbacks

If production config lacks secrets or certificates, fail startup or readiness per policy. Never fall back to anonymous, plaintext, or mock services.

## 15. Profile groups, includes, and inheritance

Some frameworks let profiles include or activate other profiles. This aids reuse yet creates dependency relationships.

### 15.1. Activation graphs

Map root profiles, included/grouped profiles, and corresponding files. Check for cycles, nonexistent names, and unexpectedly activated profiles.

### 15.2. Override order

If multiple profiles define the same key, the final value depends on ordering and framework behavior. Do not rely on visual order inside files; verify effective configuration.

### 15.3. Profile collisions

Avoid two independent profiles modifying the same security-critical property. If unavoidable, designate an owner and precedence rules.

### 15.4. Inheritance does not guarantee secure inheritance

A base profile may hold weak values that child profiles forget to override. Use explicit baselines and policy checks to ensure every production profile meets requirements.

### 15.5. Unknown profiles

Reject profiles outside the allowlist. Never silently ignore typos that leave the application running with unintended defaults.

## 16. Profile settings in containers and Kubernetes

Container images can embed default configs; runtimes can override via environment or commands. Kubernetes can set profiles in Pod specs, ConfigMaps, Secrets, or Helm values.

### 16.1. Image configuration

Never bake secrets or sensitive production profiles into images. Prefer a single verified image with configuration supplied at deploy time.

### 16.2. Pod environments

Protect write access to Pod specs, `env`, `command`, and `args`. A principal able to alter `SPRING_PROFILES_ACTIVE` or similar variables can change runtime configuration.

### 16.3. ConfigMaps and Secrets

ConfigMaps hold non-secret configuration. Secrets require RBAC, encryption at rest, and secret lifecycles. Never put secret values into source profile files.

### 16.4. Helm and Kustomize

Review values, overlays, patches, and rendered templates. A production overlay can be overridden by another values file or command-line `--set` parameters.

### 16.5. Namespaces and clusters

Never treat namespaces as absolute boundaries. Restrict RBAC, admission policies, network policies, and cluster administration rights.

### 16.6. Rollouts

Changing profiles usually requires creating new Pods or restarting processes. Verify rollouts complete, old Pods terminate, and no workloads keep running old profiles.

## 17. Profile settings in CI/CD and cloud

Pipelines can select profiles via variables, parameters, task definitions, or deployment manifests.

### 17.1. Protected variables

Restrict who can edit profile variables for production. Use protected branches/tags, environment approvals, and audits.

### 17.2. Untrusted pull requests

Code from forks or untrusted pull requests must not set profiles to gain production secrets, deployment roles, or runners with internal network access.

### 17.3. Build-time vs. runtime

Distinguish profiles used at build time from those used at runtime. Build-time profiles can alter bundled source, endpoints, dependencies, or packaged features; runtime profiles select process configuration.

### 17.4. Cloud control planes

Permissions to modify task definitions, function configurations, app settings, or deployment slots can change profiles. Separate deploy permissions, config modification permissions, and secret read permissions where appropriate.

### 17.5. Release promotion

Promote the exact tested artifact while swapping configuration through managed sources. Avoid rebuilding separate artifacts merely to switch profiles if doing so breaks provenance.

## 18. Secrets and credentials per profile

Profiles may select different secret references across dev, staging, and production. However, secret values must be managed independently of profile files.

Requirements:
- Separate secret manager paths per workload/environment.
- Roles reading only strictly required secrets.
- Short-lived credentials when supported by the platform.
- Rotation and revocation.
- Access and version auditing.
- No secrets logged or dumped in effective config dumps.
- No shared signing keys between test and production.
- Debug profiles prevented from reading production secrets.

### 18.1. Profiles are not secret boundaries

If a process can activate another profile and read the secret manager, IAM policies must block it from retrieving out-of-scope secrets. Profile names cannot substitute for access control.

### 18.2. Secret reference validation

Verify secret references belong to the right environment/account/namespace. Never let configurations from pull requests point to production secret paths.

### 18.3. Rotation

After changing secret references, verify workloads reload or restart and old credentials are revoked. Do not check only the updated config file.

## 19. Dynamic configuration and runtime profile switches

Some systems support updating configuration while the application runs. Switching profiles at runtime can impact multiple components simultaneously.

Risks:
- Some components reload while others retain stale values.
- In-flight requests encounter half-old, half-new configs.
- Credentials or connection pools fail to update synchronously.
- Profile switches enable debug or change endpoints.
- Admin APIs are abused to alter runtime behavior.

Mitigations:
- Disable runtime profile switching if unnecessary.
- Require authentication, authorization, and approval.
- Validate the entire configuration before applying.
- Use atomic updates or versioned configs where possible.
- Log before/after audits, actor, and reason.
- Maintain rollback and health verification.
- Never allow user requests to directly trigger profile switches.

## 20. Feature flag and profile interactions

Feature flags can interact with profiles yet require independent policies.

### 20.1. Security invariants

A feature flag must never disable authentication, authorization, auditing, or TLS verification if policy requires them. Security invariants must be enforced on the backend.

### 20.2. Profile-specific flags

Default flags may be set per profile, but runtime targeting requires owners, scopes, expirations, and audits.

### 20.3. Flag drift

Flags can linger long after experiments finish. Audit ownerless flags, debug flags, and flags capable of unlocking admin functions.

### 20.4. Do not replace permissions with flags

Hiding UI buttons or turning off features by profile does not prevent callers from invoking APIs directly. Authorization must still be enforced server-side.

## 21. Validation and policy enforcement

Profile selection must be validated before the application starts up or receives traffic.

### 21.1. Allowlists

Define valid profiles and which environments may use each profile. Reject unfamiliar values, typos, or unsupported profiles.

### 21.2. Cross-field validation

Validate configuration combinations. Examples:
- `production` must not enable debug.
- `production` must not use mock authentication.
- `production` endpoints must belong to allowlists.
- TLS verification must be enabled.
- Destructive migrations must use dedicated modes/jobs.
- Secret references must match the right account/environment.

### 21.3. Fail closed

If a profile or configuration is invalid, never fall back to weaker settings. Abort startup or withhold instance readiness.

### 21.4. Startup/readiness gates

Mark ready only once security invariants pass verification. Never expose health details containing configuration values.

### 21.5. Policy as code

Use schema validation, configuration unit tests, policy-as-code, or deployment admission policies to block non-compliant configurations.

## 22. Profile logging, monitoring, and auditing

Record profile selection and configuration changes impacting security.

### 22.1. Events to collect

- Active profile set at startup.
- Config source and revision.
- Environment and deployment identity.
- Profile/override changes.
- Config reloads or runtime switches.
- Unknown profiles or validation failures.
- Debug/diagnostic enablement.
- Secret reference/version changes.
- Endpoint, TLS, or authentication provider changes.
- Deployment rollbacks and rollout outcomes.
- Access to management/configuration APIs.

### 22.2. Anomaly signals

- Production running `development`, `test`, or `debug` profiles.
- Active profile set differing from deployment manifests.
- Unapproved override sources.
- New profiles appearing without change records.
- Debug enabled or management endpoints broadened.
- Production endpoints pointing to sandbox/test hosts.
- Secret references belonging to the wrong environment.
- Unscheduled runtime profile switches.
- Configuration precedence shifting after upgrades.
- Startup validation bypassed or disabled.

### 22.3. Safe logging

Log profile names, sources, config versions, and validation results. Never log passwords, tokens, private keys, or full effective configurations.

### 22.4. Audit integrity

Ship audit events to a centralized system with independent retention and access controls. Anyone authorized to edit profiles should not be able to delete centralized trails.

## 23. Configuration drift and profile reviews

Profiles can change in source, CI, platforms, or runtime. Drift causes identical artifacts to run with differing behaviors.

### 23.1. Baselines

Maintain profile baselines and security invariants per application/environment. Baselines require owners and versions.

### 23.2. Effective configuration

Collect metadata of effective configs: active profile set, sources, versions, and key statuses. Redact secret values.

### 23.3. Drift detection

Compare runtime state against baselines and deployment declarations. Alert on unfamiliar profiles, debug enablement, changed endpoints, or disabled security controls.

### 23.4. Event-driven reviews

Review when:
- Adding or removing profiles.
- Modifying profile groups/includes.
- Upgrading frameworks.
- Modifying deployment pipelines.
- Changing secret managers or identities.
- Adding endpoints or integrations.
- Changing environments or regions.

### 23.5. Exceptions

Exceptions require owners, justifications, scopes, approvers, expirations, compensating controls, and review schedules. Never allow debug profiles indefinitely.

## 24. Example secure profile configuration

Conceptual YAML illustrating profile separation. Exact syntax must match your framework.

~~~yaml
application:
  allowed-profiles:
    - development
    - test
    - staging
    - production

  profile-policy:
    production:
      debug: false
      mock-authentication: false
      tls-verification: required
      public-management-endpoints: false
      secret-source: secret-manager
      destructive-jobs: approval-required

    staging:
      debug: false
      mock-authentication: false
      tls-verification: required
      data-source: masked-test-data

    test:
      debug: limited
      mock-authentication: test-fixture-only
      data-source: synthetic-data

    development:
      debug: local-only
      secret-source: local-development-store

runtime:
  reject-unknown-profile: true
  reject-production-debug: true
  log-secret-values: false
  audit-profile-change: true
~~~

This is an illustrative policy, not native configuration for every framework. Implement via real validation and policy enforcement rather than leaving descriptions solely in YAML.

## 25. Responding to unauthorized profile activation or override incidents

When detecting production running the wrong profile or altered security settings:

### Step 1: Identify scope

Record application, environment, deployment ID, active profile set, source, config version, principal, and timestamp.

### Step 2: Preserve evidence

Collect deployment manifests, CI runs, redacted configuration snapshots, audit logs, startup logs, and runtime metadata. Never dump secrets or full configs.

### Step 3: Containment

Per the incident commander:
- Block further profile or runtime config modifications.
- Pause related rollouts or releases.
- Revoke principals/tokens authorized to edit config if abuse is suspected.
- Isolate exposed debug or management endpoints.
- Prevent workloads from connecting to wrong endpoints if needed.
- Preserve audit and deployment evidence.

### Step 4: Assess impact

Determine which controls the profile enabled/disabled, which data was accessed, which secrets were loaded, which requests reached wrong endpoints, and whether any migration/seed/cleanup jobs executed.

### Step 5: Restore

Restore profiles and configurations from verified baselines. Fix source precedence, roles, and policies. If credentials leaked, rotate/revoke before returning instances to service.

### Step 6: Verify

Check active profiles, effective config metadata, identities, TLS, endpoints, audits, and readiness. Confirm old instances have stopped.

### Step 7: Lessons learned

Update allowlists, startup validation, change approvals, monitoring, and tests. Add regression tests for the profile combination that caused the incident.

## 26. Controlled profile setting testing procedure

### Step 1: Confirm scope

Record applications, framework/version, environments, allowed profiles, config sources, principals, and permitted actions. Never attempt to activate debug or production profiles on out-of-scope systems.

### Step 2: Collect read-only metadata

Retrieve profile names, active profile sets, config sources, precedence, profile groups/includes, and owners. Never read secret values.

### Step 3: Verify allowlists and defaults

Confirm unfamiliar profiles are rejected and defaults do not activate weak settings. Use fixtures in test environments.

### Step 4: Verify precedence

Place non-sensitive canary values across test sources to confirm precedence winners. Do not override production security settings to test.

### Step 5: Verify profile composition

Check groups/includes, profile-specific files, and document activation. Check for duplicate keys and nonexistent profiles.

### Step 6: Verify security invariants

Confirm the production profile does not enable debug, mock auth, insecure TLS, or public management endpoints. Confirm authorization is enforced independently of profiles.

### Step 7: Inspect CI/CD and platforms

Review variable scopes, protected environments, Pod specs, Helm values, task definitions, and profile modification rights.

### Step 8: Verify secret isolation

Confirm profiles reference only secrets for the matching environment and workload. Never print or export secret values.

### Step 9: Check auditing/drift

Make an approved test change to verify audits, alerts, and drift detection trigger properly.

### Step 10: Check rollback

Use a deployment fixture to confirm rollbacks restore the exact profile/config version without restoring revoked credentials.

### Step 11: Record evidence

Record active profile, source, version, principal, policy, and outcome. Redact secrets and sensitive data.

## 27. Read-only inspection command examples

The commands below illustrate viewing metadata or checking configs in an approved workspace. Actual flags depend on frameworks and platforms.

Check a profile variable without printing secret values:

~~~bash
if [ -n "$SPRING_PROFILES_ACTIVE" ]; then
  printf '%s\n' "SPRING_PROFILES_ACTIVE is set"
else
  printf '%s\n' "SPRING_PROFILES_ACTIVE is not set"
fi
~~~

View profiles declared in repository config files:

~~~bash
rg -n "profiles:|active:|default:|include:|group:" config/ application*.yml
~~~

Check Git status of configs:

~~~bash
git status --short --branch
~~~

Inspect config diffs without applying:

~~~bash
git diff -- config/
~~~

Inspect Kubernetes deployment metadata without dumping Secret objects:

~~~bash
kubectl get deployment APP_NAME -n NAMESPACE -o yaml
~~~

Inspecting a Deployment can display variable names, Secret references, images, commands, and internal structure. Review output before saving or sharing; never use commands that read Secret objects to check profiles.

Check permissions to read Pods and ConfigMaps in an approved namespace:

~~~bash
kubectl auth can-i get pods -n NAMESPACE
kubectl auth can-i get configmaps -n NAMESPACE
~~~

Never run commands that modify profiles, restart, roll out, patch, or set environment variables on production during read-only inventorying.

## 28. Practical example: Spring Boot API on Kubernetes

An API service has three environments: `development`, `staging`, and `production`. Spring Boot uses profiles to select databases, logging, health details, and integrations. The Kubernetes deployment sets `SPRING_PROFILES_ACTIVE` in the Pod specification.

Assessment flow:

1. **Source of truth:** identify the profile policy and protected deployment repository.
2. **Allowlist:** accept only `development`, `staging`, and `production`.
3. **Activation:** `production` profile is set by protected deployment pipelines, never from requests.
4. **Precedence:** inspect environment, command line, and config sources to prevent unintended overrides.
5. **Security:** `production` disables debug, mock authentication, and broad management endpoints.
6. **Data:** each profile points to the matching environment's data store; staging uses masked data.
7. **Secrets:** database credentials are referenced from a secret manager readable only by the matching workload.
8. **Network:** production endpoints and egress are restricted per baseline.
9. **CI/CD:** untrusted pull requests cannot modify protected variables or deploy to production.
10. **Runtime:** rollouts spawn new Pods; confirm old Pods stopped and active profiles match.
11. **Audits:** profile, Helm values, and Pod spec changes are recorded.
12. **Monitoring:** alert if production runs `development`/`test`/`debug` or endpoints switch to sandbox.
13. **Recovery:** roll back to a verified deployment revision, then check profile and credential lifecycles.

The desired outcome is that profiles are chosen from controlled sources, security invariants do not depend on profile names, and effective configurations remain traceable.

## 29. Inventory template for profile settings

Illustrative metadata example:

~~~yaml
application_id: ORDER-API-01
owner: order-platform
framework: spring-boot
profile_policy:
  allowed:
    - development
    - test
    - staging
    - production
  unknown_profile: reject
  default_profile: safe
activation:
  source: protected_deployment_configuration
  request_controlled: false
  runtime_switch: disabled
profiles:
  production:
    debug: false
    mock_authentication: false
    tls_verification: required
    management_exposure: minimal
    secret_source: secret_manager
    data_store: production_only
  staging:
    debug: false
    mock_authentication: false
    tls_verification: required
    data_store: masked_test_data
  test:
    debug: limited
    mock_authentication: fixture_only
    data_store: synthetic
  development:
    debug: local_only
    data_store: local_test
composition:
  groups_reviewed: true
  include_graph_validated: true
  duplicate_security_keys: prohibited
override:
  precedence_documented: true
  production_override: protected_and_audited
monitoring:
  active_profile: recorded
  config_drift: alerted
  debug_enablement: alerted
  secret_values_in_logs: prohibited
review:
  owner: order-platform
  date: "2027-05-01"
~~~

Values are illustrative only. Real inventories must reflect the verified framework, activation sources, effective configuration, and policies.

## 30. Common mistakes

**Treating profile names as security boundaries:** profiles do not replace authentication, authorization, IAM, or network isolation.

**Defaulting to `development` when config is missing:** production apps can boot with debug or mock services enabled.

**Accepting profiles from requests:** users can activate configurations not intended for them.

**Checking only the main YAML file:** environment variables, CLI, or remote configs can override values.

**Assuming profile groups are simple:** includes/groups can load additional files and overwrite security properties.

**Storing secrets in profile files:** repositories, artifacts, or diagnostics can expose credentials.

**Using mock authentication in production:** a misselected profile can bypass identity validation.

**Sharing profiles across staging and production:** endpoints, data, and secrets can mix.

**Not checking active profiles after rollout:** deployments may run stale or unintended profiles.

**Enabling debug temporarily and forgetting to turn it off:** debug can persist across restarts or rollouts.

**Allowing broad runtime profile switching:** abused admin endpoints can alter entire configurations.

**Using profiles in place of feature flags or tenant authorization:** can create business-layer bypasses.

**Not auditing profile changes:** makes it hard to identify who activated weak settings.

**Not validating unknown profiles:** typos can drop applications onto unintended defaults.

**Assuming the production profile is inherently secure:** cloud accounts, identities, and networks still require independent verification.

## 31. Profile setting review checklist

- [ ] Every profile has a purpose, owner, and allowed environments.
- [ ] Default profile is safe and fails closed when required config is missing.
- [ ] Profile names belong to an allowlist.
- [ ] Profiles are never accepted from requests or user data.
- [ ] Activation sources and configuration precedence are documented.
- [ ] Profile-specific files and document activation conditions are inspected.
- [ ] Profile groups/includes/inheritance have clear activation graphs.
- [ ] Duplicate keys and overrides of security-critical properties are restricted.
- [ ] Development/test/debug profiles cannot be activated illicitly in production.
- [ ] Production does not enable debug, mock authentication, or insecure TLS.
- [ ] Authentication and authorization are enforced independently of profiles.
- [ ] Data stores, endpoints, proxies, and networks match the environment.
- [ ] Secrets are provisioned via secret managers and separated per workload/environment.
- [ ] Profile files and deployment manifests are protected by reviews/RBAC.
- [ ] CI/CD variables and production environments have protection/approvals.
- [ ] Untrusted pull requests cannot modify production profiles or receive secrets.
- [ ] Container/Kubernetes/Cloud control planes have auditing and least privilege.
- [ ] Runtime profile switching is disabled or gated by authorization/approvals/audits.
- [ ] Startup validation checks security invariants.
- [ ] Effective configuration can be inspected without exposing secrets.
- [ ] Rollouts verify old instances stopped and new profiles are active.
- [ ] Feature flags do not bypass authorization or security invariants.
- [ ] Alerts exist for unfamiliar profiles, debug enablement, and configuration drift.
- [ ] Audits log actor, source, revision, and change timestamp.
- [ ] Exceptions have owners, scopes, expiries, and compensating controls.
- [ ] Incident response and profile rollback procedures exist.
- [ ] Owners and review schedules are current.

## 32. Conclusion

Profile settings determine which configuration set an application uses and can influence identity, data sources, networking, TLS, logging, diagnostics, and runtime jobs. Their attack surface spans profile activation, defaults, precedence, profile-specific files, groups/includes, environment variables, command lines, CI/CD, containers, Kubernetes, cloud control planes, and runtime configuration APIs.

Secure design requires profile allowlists, safe defaults, fail-closed handling on invalid configurations, protection of all override sources, and post-deployment verification of effective configurations. Profiles are not authorization boundaries, tenant selectors, or secret stores. Security invariants—such as authentication, authorization, TLS, auditing, and network policies—must be enforced independently of profile names. Auditing, drift detection, and fixture-based testing detect misconfigured or overridden profiles before they impact production.

## Key terms to remember

- **Application profile:** label or condition set selecting an application's configuration.
- **Profile setting:** configuration activating, composing, or selecting profiles.
- **Active profile:** profile currently in use by the application.
- **Default profile:** profile used when no explicit choice is provided.
- **Profile-specific configuration:** configuration file or document scoped to a profile.
- **Profile group:** group of profiles activated together per framework rules.
- **Profile include:** mechanism activating or loading another profile.
- **Configuration precedence:** priority order among configuration sources.
- **Effective configuration:** final configuration values after merging all sources.
- **Configuration drift:** difference between actual configuration and baseline.
- **Feature flag:** conditional feature toggle.
- **Fail closed:** refusing operation when safe conditions cannot be verified.
- **Allowlist:** explicit list of permitted values or sources.
- **Runtime configuration:** configuration used by a running process.
- **Protected environment:** deployment environment with dedicated approvals and access policies.
- **Security invariant:** security condition that must always be upheld.
- **Secret reference:** reference to a secret stored in a secret manager.
- **Profile activation graph:** dependency graph of activation relationships among profiles.
- **Least privilege:** granting only the minimum required permissions.
