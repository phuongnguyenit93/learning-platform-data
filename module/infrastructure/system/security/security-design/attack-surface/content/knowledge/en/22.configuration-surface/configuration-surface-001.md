# Application properties

Applications need configuration to know how to authenticate users, connect to databases, call external APIs, write logs, enable features, and process data. These values typically reside in `application.properties` files, YAML, environment variables, command-line arguments, secret managers, config servers, or orchestration platforms. They determine the actual behavior of the application and are therefore a direct part of the configuration attack surface.

**Application properties** are named configuration attributes with values that an application reads at startup or during runtime. A property can control business behavior, infrastructure connectivity, security mechanisms, resource limits, or administrative features. A property may be non-sensitive data such as a service name, or sensitive data such as credentials, private key references, and internal endpoints.

An incorrect property can disable TLS, expose administrative endpoints, allow overly broad CORS, leave session cookies missing protection attributes, route traffic to a spoofed server, or cause the application to use a database account with excessive privileges. A property overridden from a higher-precedence source can invalidate a previously reviewed configuration. A compromised config server can alter the behavior of multiple services simultaneously.

Secure design requires inventorying properties, identifying sources and precedence, validating types and values, separating secrets from regular configuration, controlling who can modify configuration, protecting the reload process, and logging audits for every security-impacting change.

## 1. Application properties in the attack surface

Application properties serve as the control interface for application behavior. Unlike business data, a single property can affect many requests or the entire service lifecycle.

Common property groups:

- **Identity and authentication:** issuer, audience, JWKS endpoint, session lifetime, MFA requirement.
- **Authorization:** role mapping, default access, policy mode, and permission cache.
- **Network:** listen address, port, proxy trust, outbound endpoint, timeout, and TLS.
- **Data store:** database host, schema, pool size, encryption, and migration mode.
- **Messaging:** broker endpoint, topic, queue, consumer group, and retry.
- **Application behavior:** feature flag, upload limit, pagination, rate limit, and validation mode.
- **Operations:** log level, health endpoint, metrics, tracing, debug mode, and admin interface.
- **Secrets references:** secret name, key reference, certificate reference, or secret manager path.

Not every property is equally sensitive. They must be classified by the impact if their values are read, modified, spoofed, or missing.

### 1.1. Properties and secrets are different

Properties generally describe how an application operates. Secrets are credentials or confidential data used for authentication or decryption. A property can hold a secret directly, but good design typically stores a reference to a secret manager instead of storing the secret value in a configuration file.

Examples:

- Non-sensitive: service name, page limit, default locale.
- Architecturally sensitive: database hostname, private endpoint, internal queue name.
- Secret: database password, API token, signing key, private key, and session encryption key.

Do not put secrets into property files simply because the framework supports reading from files. Separate rules for storage, access permissions, rotation, and redaction are required.

### 1.2. Properties are not a source of authorization

A property such as `admin.enabled`, `allow-all`, or `trusted.tenant` should not become the sole way to grant permissions to a user or tenant. Authorization must be based on an authenticated identity and controlled policies.

A feature flag can enable a capability, but it does not replace per-request permission checks. If a flag enables an administrative feature, the endpoint still needs independent authentication and authorization.

## 2. Configuration lifecycle

A property can pass through multiple steps before affecting a request:

~~~mermaid
flowchart LR
  source["Config source"] --> load["Load and resolve"]
  load --> precedence["Source precedence"]
  precedence --> bind["Bind to typed settings"]
  bind --> validate["Validate policy and values"]
  validate --> runtime["Effective runtime config"]
  runtime --> app["Application components"]
  change["Config change"] --> audit["Approval and audit"]
  audit --> load
  validate --> reject["Reject / rollback"]
~~~

The steps that must be clearly defined:

1. Which source provides the property.
2. Precedence order when multiple sources declare the same property.
3. How strings are converted into data types.
4. Rules for validating values and relationships between properties.
5. Which component receives the configuration.
6. When the configuration takes effect.
7. How to audit, roll back, and recover on failure.

### 2.1. Static and dynamic configuration

Static configuration is typically read when the application starts up. Dynamic configuration can be reloaded while the service is running, such as feature flags, rate limits, or endpoint routing.

Dynamic configuration enables rapid response but introduces another path to alter behavior without an application release. It requires source authentication, schema validation, approval, versioning, auditing, and rollback.

### 2.2. Effective configuration

The value in a file is not necessarily the value the application is using. Environment variables, command-line arguments, remote config, or platform injection can override the initial value.

Therefore, it is necessary to inspect the effective configuration after all sources have been merged and binding is complete. Effective configuration reports must redact secrets and only be viewable by authorized personnel.

## 3. Configuration sources and precedence order

An application can receive properties from multiple sources:

| Source | Example | Risk |
|---|---|---|
| Built-in default | Default values in code | Insecure defaults or forgotten updates |
| Packaged config | Files bundled with artifact | Topology leakage or packaged secrets |
| Mounted config file | ConfigMap, volume, or deploy file | Filesystem permissions and file replacement |
| Environment variable | Runtime environment | Out-of-review overrides, leakage via process |
| Command-line argument | Startup parameter | The user running the process can alter behavior |
| Remote config server | Central configuration service | Compromise can affect multiple applications |
| Secret manager | Secret reference and value | Overly broad identity reading secrets |
| Orchestrator injection | Kubernetes, VM agent, or platform | Control plane permissions and drift |
| Feature flag service | Per-tenant or rollout flags | Enabling dangerous features outside process |

### 3.1. Document precedence

Frameworks may apply different precedence orders among defaults, files, environment variables, command lines, and remote sources. A universal order should not be assumed across all frameworks.

The organization needs to:

- Document the exact precedence for the framework version in use.
- Define which properties are allowed to be overridden from each source.
- Prohibit lower-trust sources from overriding security-critical properties.
- Record the source providing the effective value.
- Test precedence in the staging environment.

### 3.2. Dangerous overrides

For example, a production configuration file sets authentication as mandatory, but an environment variable might override it to permissive mode. If someone with permission to modify the deployment manifest or pipeline can change this variable, they can disable the reviewed policy.

Security-critical properties should have dedicated policies, such as only accepting values from protected management sources and disallowing overrides from the command line or request parameters.

### 3.3. Defaults and fallbacks

Defaults must be secure when a property is missing. For authentication, authorization, TLS, encryption, and access control, prefer failing closed. Do not automatically switch to a permissive mode when unable to read the config server or secret manager.

Fallbacks may be appropriate for telemetry or non-sensitive caches, but must be clearly defined. Do not use the same fallback strategy for all properties.

### 3.4. Configuration drift

Drift occurs when the actual configuration differs from the reviewed configuration or what is declared in the source of truth. Causes can include manual changes, environment variables, hotfixes, remote config, or controllers.

Periodically compare desired state with effective state; alert on changes outside change records; identify owners and recovery procedures.

## 4. Property schema, types, and validation

Every property should not be treated as an arbitrary string. A schema must be defined to specify types, valid values, defaults, sensitivity, and relationships with other properties.

### 4.1. Typed configuration

Bind properties to explicit data types such as boolean, integer, duration, URI, enum, or structured schemas. Avoid manual parsing in multiple places because each component may interpret values differently.

Examples:

- Timeout is a duration with minimum and maximum bounds.
- Port is an integer within a valid range.
- TLS mode is an enum, not a free-form string.
- Allowed origins is a parsed and normalized list of origins.
- Retry count is a bounded non-negative integer.
- Endpoint is a URI with a validated scheme and host.

### 4.2. Range and cross-field validation

An individual property may be valid, yet unsafe when combined with another property. Examples:

- Long session lifetime while refresh tokens do not rotate.
- CORS enabling credentials together with a wildcard origin.
- TLS verification disabled while the endpoint is production.
- Debug mode enabled together with a public admin endpoint.
- Infinite retries together with a queue lacking a dead-letter policy.
- Excessive upload limit together with high worker concurrency.

Validate both individual values and invariants across multiple properties.

### 4.3. Unknown properties

A misspelled property may be ignored by the framework, causing the application to run with unexpected defaults. In production environments, unknown or deprecated properties should be detected via validation, warnings, or startup failure depending on severity.

Do not automatically accept arbitrary new properties from remote sources. Schemas must be versioned and changes reviewed.

### 4.4. Enums and allowlists

For properties that determine modes, parsers, or destinations, use allowlists. For example, only permit supported TLS modes, service endpoints in an approved registry, or log levels within a defined set of values.

Do not allow arbitrary values to be interpreted as expressions, class names, scripts, shell commands, or dynamic code.

### 4.5. Validate after resolution

If a property contains placeholders, interpolation, or secret references, validate the final value after resolution. A syntactically valid placeholder string might resolve to an invalid runtime value or an unauthorized source.

Do not log raw resolved secrets when validation fails. Only log the property name, source, validation rule, and redacted status.

## 5. Property binding and mass assignment

Some frameworks automatically bind properties from multiple sources into configuration objects. If binding is overly broad, users or untrusted sources can modify fields the application did not intend to expose.

### 5.1. Bind by namespace

Group properties under clear prefixes and components, such as `app.security`, `app.database`, or `app.integrations`. Avoid binding entire request parameters or arbitrary maps into internal configuration objects.

### 5.2. Do not bind config from requests

Do not allow HTTP requests, webhook payloads, or message headers to write directly to application properties. If users are allowed to adjust certain options, create a dedicated business API with schema, authorization, validation, and auditing.

### 5.3. Immutable configuration objects

After loading and validating, prefer immutable configuration or updating only through a controlled service. Avoid letting multiple components directly mutate the same global configuration map.

### 5.4. Mass assignment and property pollution

If an application merges configuration objects from multiple untrusted sources, special keys or nested keys can overwrite security fields. Use field allowlists, typed schemas, reject unknown keys where appropriate, and do not merge arbitrary maps into security settings.

## 6. Secrets and credentials in application properties

Secrets frequently appear in configuration for databases, message brokers, email, cloud APIs, and service-to-service connections. If stored directly, they can leak through repositories, artifacts, backups, support bundles, or logs.

### 6.1. Secret references

Instead of storing passwords directly, configuration can hold a reference to a secret manager. The runtime identity reads the exact secret needed at startup or during credential refresh.

References can also be sensitive because they reveal service names, environments, or topology. Limit metadata read permissions and do not expose the entire configuration publicly.

### 6.2. Secret manager access

- Use a dedicated workload identity for the application.
- Only grant read permissions for secrets by specific path or key.
- Separate secrets by environment and service.
- Do not use a single master credential to read the entire secret store.
- Log audit events for every secret read or modification.
- Have rotation and revocation in place.

### 6.3. Environment variables

Environment variables are convenient for runtime injection but can be exposed through process inspection, crash dumps, diagnostic endpoints, shell tracing, or debug configurations. Do not assume environment variables are a secret store.

Only inject secrets into processes that need them; restrict process access permissions; avoid dumping the entire environment; do not pass values in command lines or logs.

### 6.4. Secret files and mounted volumes

If an application must read secrets from files:

- Mount them into the exact container and exact path.
- Set least-privilege permissions.
- Use read-only mounts where appropriate.
- Do not include the files in images or source repositories.
- Do not share volumes with containers that do not need the secret.
- Have safe rotation and reload mechanisms.

Kubernetes Secrets are typically represented as base64 in manifests/APIs; base64 is not encryption. Protect etcd encryption at rest, RBAC, API access, and node access according to cluster configuration.

### 6.5. Do not log effective secrets

Diagnostic endpoints, startup banners, configuration dumps, and exceptions can accidentally print secrets. Use metadata to mark sensitive properties and redact by default. Do not rely on developers remembering to remove individual fields.

## 7. Remote configuration and config servers

A central configuration service helps manage many applications but also creates a centralized control point. An incorrect change can affect fleets of services.

### 7.1. Authentication and authorization

Applications must authenticate the config server; the config server must authenticate clients. Use TLS and workload identities or dedicated credentials. Restrict services to reading only their own namespace, application, and environment.

Do not allow every service to read the entire config repository or secret paths.

### 7.2. Integrity and provenance

Configs must have a version, source revision, owner, and change record. For high-impact configurations, use approvals and signatures or appropriate integrity mechanisms prior to release.

Do not load config from a URL specified by a client or untrusted property. The config server endpoint must be configured from a trusted source.

### 7.3. Availability and fallback

If the config server is unavailable, the application needs defined behavior. For security properties, do not fall back to permissive configuration or stale invalid credentials. Verified last-known-good config may be used if policy permits.

### 7.4. Blast radius

Segregate config namespaces, projects, or tenants; roll out in small cohorts; use canary and rollback. Do not release fleet-wide security changes without an impact assessment.

### 7.5. Config servers are privileged assets

Protect admin APIs, signing keys, repositories, databases, and deployment pipelines of the config server. Changes to trust policies or config publish permissions must be independently audited.

## 8. Parsers, interpolation, and configuration injection

Configuration files are structured input. Parsers and property resolution mechanisms can expand the attack surface.

### 8.1. YAML, JSON, and properties parsers

Use maintained parsers with secure configurations. Avoid unsafe object deserialization, unnecessary custom constructors, or parsers that allow code execution when loading data.

For YAML, validate schemas and avoid unnecessary tag/object construction features. For JSON, limit depth, field count, and size. For properties files, handle encoding and escaping according to framework standards.

### 8.2. Include and import

A config may include another file or import from a URL. If the path or URL is controlled by an untrusted source, it can cause path traversal, out-of-scope file reads, or SSRF.

Only allow configured import sources; restrict schemes, hosts, and directories; block redirects to unauthorized hosts; do not allow remote config to arbitrarily expand sources.

### 8.3. Placeholders and interpolation

Placeholders can reference environment variables, files, secret managers, or other properties. Restrict allowed namespaces and prevent circular reference chains. Do not allow user input to enter interpolation expressions that have permission to read files or environment variables.

### 8.4. Expression languages

Some frameworks support expressions inside configuration. Expressions can access objects, invoke methods, or execute logic. Do not evaluate expressions from configurations controlled by users or untrusted repositories. Disable unnecessary features and use literal values or enums.

### 8.5. Command and script properties

Properties such as startup commands, post-deploy hooks, health check commands, or script paths can lead to code execution. Values must come from protected sources, be reviewed, and use allowlists. Do not pass such properties to a shell via string concatenation.

## 9. Security-critical properties

Security properties require owners, secure defaults, strict validation, and post-deployment verification of effective values.

### 9.1. Authentication

Properties may include issuer, audience, JWKS URI, allowed algorithms, token clock skew, session lifetime, and login policy.

Review:

- Issuer and audience are allowlisted.
- Weak algorithms or `none` are prohibited.
- JWKS endpoint uses TLS with verified host.
- Signature validation is not disabled when the key endpoint fails.
- Clock skew is bounded.
- Session and refresh tokens have appropriate lifetimes.
- Changes to authentication mode require approval.

### 9.2. Authorization

Default access must fail closed. Do not use a default configuration that allows every user or every tenant. Role mappings and policy sources must be controlled, versioned, and audited.

If the policy service is unavailable, define explicit behavior per action; sensitive actions must never automatically switch to allow.

### 9.3. TLS and certificates

Review:

- Minimum TLS version follows current baselines.
- Certificate validation is enabled.
- Trust store contains only necessary CAs.
- Hostname verification is not disabled.
- Private keys are stored in an appropriate secret manager or HSM.
- Certificate expiry and rotation are monitored.
- Insecure skip-verify is never used in production.

### 9.4. CORS

Only allow necessary origins. Avoid wildcard origins when credentials are enabled. Do not reflect arbitrary `Origin` headers into `Access-Control-Allow-Origin`. Distinguish CORS from authorization; CORS does not prevent non-browser clients from calling APIs.

### 9.5. Cookies and sessions

Inspect `Secure`, `HttpOnly`, `SameSite`, domain, path, session timeout, and rotation. Do not set overly broad cookie domains if subdomains have different trust levels. Do not allow config to override cookie security in production without approval.

### 9.6. Proxy and host trust

Only trust forwarded headers from identified proxies. Canonical host and public base URL should come from protected config or an allowlist. Do not generate password reset URLs or redirects based on an arbitrary `Host` header.

### 9.7. Database

Separate runtime identities from migration/admin identities. Restrict host, database, schema, and privileges. TLS verification must be enabled; connection pools, timeouts, and retries must be bounded.

Do not allow debug or health endpoints to display connection strings and credentials.

### 9.8. Logging and diagnostics

Production log levels should be appropriate; avoid debug/trace containing payloads or credentials. Error responses should not display stack traces or internal config to users. Diagnostic endpoints must only be open to authenticated operations teams.

### 9.9. Management and health endpoints

Health, metrics, env, config, heap dump, thread dump, and management endpoints can disclose information or allow operations. Only expose necessary endpoints, restrict network access and authentication, disable dangerous endpoints, and redact data.

For Spring Boot Actuator, review the list of endpoints exposed over the web and access permissions for each endpoint. Do not expose all endpoints merely for debugging convenience.

## 10. Feature flags and dynamic properties

Feature flags can alter behavior without deployment. Flags related to security controls must be managed as privileged configuration.

### 10.1. Flags do not replace authorization

A flag enabling an admin feature does not mean the user is allowed to use that feature. The endpoint must still check permissions. The flag only determines whether the feature is available.

### 10.2. Per-tenant flags

If a flag is configured per tenant, verify the tenant context from a verified identity. Do not allow users to modify tenant IDs to enable features on another tenant.

### 10.3. Kill switches

Kill switches can disable a feature during an incident. Protect modification permissions, define who can re-enable them, audit changes, and test the behavior when the config service is unavailable.

### 10.4. Rollout and targeting

Restrict rollouts by group, tenant, region, or cohort. Do not include PII or secrets in targeting rules. Monitor targeting changes and ensure rules do not accidentally cover all of production.

### 10.5. Atomic updates

When reloading multiple related properties, avoid half-old, half-new states. Validate the entire snapshot and apply it atomically; if validation fails, keep the last-known-good state or fail according to policy.

## 11. Tenant-specific configuration

Multi-tenant applications may allow each tenant to customize themes, integrations, limits, or features. This is a distinct surface because one tenant's configuration must not affect other tenants.

### 11.1. Segregate configuration by tenant

Every configuration record must be bound to a verified tenant and protected by object-level authorization. Do not use a client-supplied tenant ID as the sole key.

### 11.2. Property allowlist

Only allow tenants to modify approved business properties such as locale, branding, or notification preferences. Do not allow tenants to modify TLS, authentication issuers, database endpoints, secret references, network routes, or admin settings.

### 11.3. Limits and validation

Limit size, count, type, and change frequency. Validate URLs, hostnames, regexes, and templates according to their exact usage context. One tenant must not be able to use config to call internal services or access another tenant's resources.

### 11.4. Isolation

Cache keys, config lookups, and reload events must include tenant context. Test to ensure tenant A's configuration is never returned to or applied for tenant B.

## 12. Configuration files and deployment platforms

Property files can live in source, images, mounted volumes, ConfigMaps, VM filesystems, or remote stores. Each location has different access permissions and lifecycles.

### 12.1. Do not bake environments into images

Images should contain non-sensitive defaults and application code. Environment configuration and secrets are injected at deployment time per policy. Do not bake production passwords, private endpoint credentials, or signing keys into image layers.

### 12.2. File permissions and ownership

Restrict who can read/modify configuration files. Use appropriate owners and permissions; avoid world-writable configs or parent directories. Monitor file integrity and changes outside the deployment pipeline.

### 12.3. Kubernetes ConfigMaps and Secrets

ConfigMaps are suitable for non-secret configuration data; Secrets are for sensitive data but require encryption at rest, RBAC, and access control. Pods should only mount required resources. Do not let every container in a Pod read secrets if unnecessary.

### 12.4. Environment and deployment manifests

Deployment manifests, Helm values, Terraform variables, and CI variables can all change effective config. Protect repositories, pipelines, state, and deploy permissions. Review changes to security-critical properties like code.

### 12.5. Image and config compatibility

New configs may be incompatible with older application versions. Version schemas; test compatibility before rollout; avoid properties being silently ignored or having different defaults across versions.

## 13. Configuration change management

Changing a property can shift trust boundaries or open new endpoints. Changes must be managed according to risk level.

### 13.1. Change records

Each significant change should record:

- Property or group of properties changed.
- Redacted before/after values.
- Reason and ticket.
- Requester and approver.
- Source of truth and version.
- Affected environments and services.
- Effective timestamp.
- Validation result.
- Rollback plan.

### 13.2. Risk-based approval

Changing a log level may carry lower risk than changing an authentication issuer, CORS, TLS, admin endpoint, or database identity. Set approvals and separation of duties accordingly.

### 13.3. Canary and staged rollouts

Release config to a small cohort first. Monitor authentication, authorization, connection errors, and resource usage; then expand in stages.

### 13.4. Rollback

Retain previously verified configuration versions. Rollbacks must restore the entire group of related properties and be audited. Do not roll back to a permissive configuration merely to restore availability.

### 13.5. Emergency changes

Emergency changes require a verified actor, reason, scope, expiration, and audit. Following the event, review, formalize or roll back, and revoke temporary permissions.

## 14. Logging, auditing, and monitoring

Application properties must be monitored both at startup and during runtime changes.

### 14.1. Events to record

- Config source added/removed.
- Property created, changed, deprecated, or deleted.
- Effective value changed (redacted).
- Secret reference or identity binding changed.
- Config reload success/failure.
- Validation rejection and fallback.
- Feature flag targeting or rollout changed.
- Admin endpoint exposure changed.
- TLS, authentication, CORS, or authorization policy changed.
- Config server access and publication events.
- Drift detection and rollback.

### 14.2. Context to correlate

Record service, environment, tenant if applicable, property name, source, config version, actor, approval, timestamp, and result. Do not log secret values or full config dumps.

### 14.3. Anomaly indicators

- Security-critical property changed outside change windows.
- Production config receiving overrides from unauthorized sources.
- Debug or actuator endpoints suddenly exposed.
- TLS verification or authentication validation disabled.
- CORS origin switched to wildcard.
- Config server accessed by an unfamiliar workload.
- Sudden spike in secret manager reads.
- Dynamic config reloads failing repeatedly.
- Tenant-specific config containing URLs or properties outside the allowlist.
- Effective config differing from desired state.

### 14.4. Protecting audit logs

Send audit logs to a centralized system that regular application operators cannot modify or delete. Restrict config viewing permissions because metadata can reveal topology, endpoints, and secret names.

## 15. Application properties inventory

An inventory helps identify which properties impact security, who manages them, and where values originate.

### 15.1. Recommended fields

| Field | Purpose |
|---|---|
| Property name | Full name |
| Description | Purpose |
| Component | Service or module using it |
| Type | Boolean, integer, duration, URI, enum, or structure |
| Classification | Public, internal, sensitive, or secret |
| Security impact | Authentication, network, data, operations, or feature |
| Default | Safe default value |
| Allowed values | Range, enum, or allowlist |
| Source of truth | File, env, secret manager, or config server |
| Precedence | Override rules |
| Owner | Responsible team |
| Change approval | Approving person or policy |
| Reload behavior | Startup-only or dynamic |
| Audit source | Where changes are recorded |
| Environment scope | Dev, staging, production |
| Last reviewed | Review date |

Do not store raw secrets in the inventory. Use references to the secret manager and necessary metadata.

### 15.2. Inventory example

~~~yaml
application_property:
  name: app.security.session.max-idle
  description: Maximum idle time for an authenticated session
  component: web-api
  type: duration
  classification: sensitive
  security_impact: authentication
  default: 15m
  allowed_range:
    minimum: 1m
    maximum: 30m
  source_of_truth: protected_environment_config
  override_sources:
    - approved_config_release
  owner: identity-platform
  reload_behavior: dynamic
  audit_required: true
  environment_scope:
    - staging
    - production
~~~

Values are illustrative only. Actual ranges and lifetimes must follow threat models, business requirements, and organizational policies.

### 15.3. Inventory reconciliation

Periodically reconcile the inventory against:

- Property schemas in source code.
- Properties/YAML files in repositories and artifacts.
- Deployment environment variables.
- ConfigMaps, Secrets, and mounted volumes.
- Secret managers and cloud IAM.
- Remote config servers and feature flag services.
- Deployment manifests, Helm values, and infrastructure code.
- Effective config reports and audit logs.

## 16. Secure application properties design process

### Step 1: Enumerate properties

Collect properties from source, deployments, environments, secret managers, config servers, and feature flag services.

### Step 2: Classify impact

Flag properties related to authentication, authorization, network, secrets, data stores, diagnostics, and features.

### Step 3: Define sources and precedence

Specify which sources are allowed to supply values, which sources can override them, and who has permission to modify each source.

### Step 4: Define schema

Declare types, defaults, allowed ranges, enums, cross-field invariants, and sensitivity.

### Step 5: Separate secrets

Use a secret manager or workload identity; restrict secret access and apply redaction.

### Step 6: Protect parsers and remote sources

Use safe parsers, allowlist imports, validate interpolation, and authenticate config servers.

### Step 7: Control changes

Version configs, review, approve, canary, audit, and maintain rollback.

### Step 8: Verify effective config

Verify final values after binding and overrides in each environment; do not expose secrets.

### Step 9: Monitor drift

Compare desired state against runtime state and handle out-of-process changes.

## 17. Application properties security testing

Only test approved environments, config servers, and accounts. Use test secrets; never print or copy production credentials into logs or test documentation.

### 17.1. Test matrix

| Category | Scenario | Expected outcome |
|---|---|---|
| Default | Security property missing | Default fails closed |
| Precedence | Untrusted source overrides security property | Rejected or override blocked |
| Type validation | Malformed boolean/duration/URI | Startup or reload fails safely |
| Range | Timeout or size exceeds limits | Rejected |
| Cross-field | CORS wildcard with credentials | Validation fails |
| Unknown property | Misspelled or unsupported property | Warning or failure per policy |
| Secret storage | Secret appears in source/image | Scanner detects and credential is rotated |
| Secret access | Service reads out-of-scope secret | Secret manager denies |
| Log redaction | Config dump contains secret | Secret does not appear |
| Remote config | Unauthenticated client reads config | Rejected |
| Config integrity | Invalid config version or signature | Not applied |
| Import | URL/path outside allowlist | Rejected |
| Parser | Unsafe YAML/object payload | Rejected |
| Interpolation | Placeholder points to unauthorized source | Rejected |
| Dynamic reload | One property in snapshot is invalid | Half-applied state does not occur |
| Rollback | New config causes security error | Restores verified last-known-good |
| Feature flag | Tenant modifies another tenant's flag | Rejected |
| Management endpoint | Sensitive endpoint exposed outside policy | Network/auth policy blocks |
| TLS | Invalid certificate or hostname mismatch | Connection fails |
| Drift | Runtime value differs from desired state | Alerted and handled |
| Audit | Security property modified | Records actor, source, version, and approval |

### 17.2. Testing precedence

Create a test property with different values across defaults, files, environment variables, and command line. Verify the actual framework order and record which source produces the effective value. Repeat with security-critical properties in a test environment to ensure unauthorized sources cannot override them.

### 17.3. Testing dynamic reload

Submit valid config followed by invalid config. Verify the application applies valid snapshots atomically and does not fall into a partial state. Check audit, rollback, and behavior when the config server loses connectivity.

### 17.4. Testing tenant isolation

Create two test tenants with distinct properties. Attempt cross-tenant reads, modifications, caching, and reloads; verify one tenant's configuration is never applied to another.

## 18. Monitoring and configuration incident response

### 18.1. Anomaly signals

- Authentication or authorization mode changed without approval.
- Debug, trace, or management endpoints enabled in production.
- TLS verification disabled or trust store changed abnormally.
- Database or outbound endpoint switched to an unfamiliar host.
- CORS, cookies, or proxy trust changed outside baseline.
- Config server publishing versions outside change windows.
- Secret reference changed to another path or identity.
- Feature flag enabled for all tenants outside rollout.
- Effective config drifting from desired state.
- Service reloading continuously or falling back abnormally.

### 18.2. When unauthorized config modification is suspected

1. Identify service, environment, property, source, and config version.
2. Preserve audit events and redacted effective config.
3. Halt rollouts or dynamic reloads if possible.
4. Revoke identities or config publishing permissions suspected of compromise.
5. Determine which properties affected requests and data.
6. Restore a verified configuration version.
7. Rotate secrets if config or logs may have exposed credentials.
8. Inspect endpoints, TLS, authentication, CORS, and outbound connections.
9. Check other services sharing the same config source.
10. Preserve logs and deployment metadata.
11. Re-test effective config and security invariants.
12. Update inventory, owners, and change control procedures.

Do not merely restore files in the repository. Inspect environment overrides, remote configs, mounted files, and dynamic state because they can continue overriding the restored configuration.

## 19. Common mistakes

- **Reviewing only config files:** overlooking environment variables, CLI, and remote overrides.
- **Putting secrets in `application.properties`:** credentials can enter source, images, or artifacts.
- **Trusting masking is enough:** secrets can still be read via process, files, or network.
- **Using permissive defaults:** the application opens permissions when config is missing.
- **Not validating effective values:** the final configuration may differ from reviewed values.
- **Letting remote config modify every property:** one source can alter both authentication and networking.
- **Binding arbitrary maps:** unexpected properties can overwrite security settings.
- **Evaluating expressions from config:** turns configuration into a code execution path.
- **Importing arbitrary URLs:** creates SSRF or reads out-of-scope sources.
- **Exposing all actuator/management endpoints:** leaks information or exposes administrative operations.
- **Using wildcard CORS with credentials:** widens origins beyond intent.
- **Disabling TLS verification to fix errors:** allows connections to spoofed endpoints.
- **Not versioning feature flags:** makes it hard to know who enabled a feature and when.
- **Reloading properties individually:** creates half-old, half-new configuration states.
- **Not testing tenant isolation:** one tenant's config affects another tenant.
- **Not monitoring drift:** manual changes persist outside the source of truth.

## 20. Design and operations checklist

Before deploying an application to production, verify:

- [ ] Property inventory and owners exist.
- [ ] Properties are classified by sensitivity and security impact.
- [ ] Source of truth and precedence are clearly documented.
- [ ] Security-critical properties only accept values from protected sources.
- [ ] Defaults for authentication, authorization, and TLS fail closed.
- [ ] Properties are bound to explicit types and range-validated.
- [ ] Cross-field invariants are verified.
- [ ] Unknown/deprecated properties are detected.
- [ ] Requests or arbitrary maps are not bound into security settings.
- [ ] Secrets are stored in a secret manager or appropriate mechanism.
- [ ] Environment variables and secret files have least-privilege access.
- [ ] Secrets are redacted from logs, diagnostics, and errors.
- [ ] Remote config has authentication, authorization, and integrity.
- [ ] Config imports and interpolation are restricted.
- [ ] Parsers do not use unsafe deserialization or unnecessary expression evaluation.
- [ ] TLS, CORS, cookies, proxy trust, and management endpoints have baselines.
- [ ] Feature flags do not replace authorization.
- [ ] Tenant-specific configs have isolation and allowlists.
- [ ] Dynamic reloads are validated and applied atomically.
- [ ] Config changes have owners, approvals, audits, and rollbacks.
- [ ] Effective config is verified after deployment.
- [ ] Drift and changes outside change records are alerted.
- [ ] Tests cover precedence, secret leakage, tenant isolation, and rollback.

## 21. Practical example: secure configuration for a web API

Suppose a web API uses OIDC for authentication, PostgreSQL as its database, an internal service for notifications, and Spring Boot Actuator for health monitoring. The goal is to separate configs by environment, keep secrets outside artifacts, and avoid exposing administrative endpoints.

### 21.1. Example application.properties

~~~properties
spring.application.name=invoice-api
server.port=8080
server.error.include-message=never
server.error.include-stacktrace=never

app.security.oidc.issuer-uri=https://identity.example.internal
app.security.oidc.audience=invoice-api
app.security.session.max-idle=15m
app.security.cors.allowed-origins=https://portal.example.internal

spring.datasource.url=jdbc:postgresql://db.internal.example:5432/invoice
spring.datasource.username=invoice_runtime
spring.datasource.password=<SECRET_MANAGER_REFERENCE>
spring.datasource.hikari.maximum-pool-size=20
spring.datasource.hikari.connection-timeout=5s

management.endpoints.web.exposure.include=health
management.endpoint.health.show-details=never
logging.level.root=INFO
~~~

This is an illustrative configuration in Spring Boot style. Property names and duration units must be verified against the actual framework version. The password value here is only a placeholder; runtime must retrieve the secret from a secret manager or approved mechanism. Never commit real credentials into files.

### 21.2. Environment separation

- Development uses a dedicated database and identity provider.
- Staging uses staging roles and secrets.
- Production uses production identity and secrets, provisioned via workload identity.
- Production config is only published from protected pipelines.
- Environment variables only override properties within the allowlist.

### 21.3. Validation

At startup, the application verifies:

- OIDC issuer is in the allowlist and uses HTTPS.
- Audience is non-empty.
- Session idle timeout is within the approved range.
- CORS origin is an explicit origin, not a wildcard when using credentials.
- Database TLS verification is enabled per policy.
- Pool size and timeout are within bounds.
- Only the health endpoint is exposed over management web.
- No debug mode or error stack traces in production.

If security-critical validation fails, the application refuses to accept traffic and raises an alert; it does not automatically fall back to permissive authentication or TLS.

### 21.4. Configuration changes

1. The operator creates a change record.
2. The pipeline validates schema and policy.
3. An authorized reviewer reviews security-sensitive properties.
4. Config is published as a new version.
5. A canary instance loads the config, validates it, and reports the effective version.
6. Monitor authentication, database, and error metrics.
7. Roll out in cohorts; roll back if invariants are violated.
8. Audit logs record actor, version, property names, and result, without logging secret values.

### 21.5. Testing

- Disallowed environment variables cannot override the OIDC issuer.
- Secret passwords do not appear in logs or actuator.
- CORS origins outside the allowlist are rejected.
- Management endpoints `env`/`config` are not exposed.
- Unauthenticated config server clients cannot read or publish configs.
- Invalid configs are not partially applied.
- Runtime effective config matches the approved version.

This example shows that application properties must be managed as part of release and access control. The configuration file is only one source; what matters are the effective values, their provenance, and permissions to modify them.

## 22. Self-check

1. Why do application properties belong to the attack surface?
2. How does effective configuration differ from a configuration file?
3. Why is it necessary to document precedence between files, environment variables, and remote config?
4. Which properties should fail closed when missing or invalid?
5. Why do secret manager references still need protection?
6. How can overly broad property binding cause mass assignment or property pollution?
7. What identity and integrity controls does a remote config server need?
8. Why does dynamic configuration need atomic updates and rollback?
9. Can a feature flag replace authorization?
10. What should an inventory record without storing raw secrets?

Application properties determine runtime behavior and can directly alter an application's security boundaries. Secure design defines sources of truth and precedence, uses typed schemas and validation, separates secrets, protects remote configs, limits dynamic changes, inspects effective values, and audits every significant change. When the inventory covers files, environments, secret managers, config servers, and feature flags, organizations can detect overridden configs or drift before they open unintended access paths.
