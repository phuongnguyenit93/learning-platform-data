# Reduce feature surface: shrinking the attack surface by narrowing capabilities

**Feature surface** is the set of functions, capabilities, protocols, modules, plugins, API operations, and configuration options a product or system can offer. Every feature can introduce code, dependencies, endpoints, privileges, data, state, and execution paths that must be protected. Unneeded features or those left broadly enabled by default increase the number of exploitable components and conditions requiring control.

**Reduce feature surface** is the process of identifying capabilities genuinely required for business purposes, removing redundant capabilities, restricting scope and usage permissions, and maintaining controlled recovery options. Examples include disabling legacy protocols, removing unused modules, eliminating debug endpoints, restricting file formats, disabling unapproved plugins, narrowing HTTP methods, turning off unneeded scripting engines, and gating admin features by role.

Reducing feature surface does not mean shutting down features blindly. Understand consumers, dependencies, business processes, security controls, and recovery prior to changes. The goal is ensuring the system exposes solely capabilities with explicit owners, purposes, access policies, and lifecycles.

## 1. Feature surface in the attack surface

A feature can exist across multiple layers:

- Business functions in the application.
- API routes, operations, methods, and versions.
- Modules, packages, libraries, and plugins.
- Protocols and network listeners.
- File formats, parsers, converters, and upload capabilities.
- Admin, debug, profiling, and diagnostic tools.
- Scripting, templates, expression engines, and dynamic code.
- Authentication methods, federation options, and legacy logins.
- Database extensions, stored procedures, and management commands.
- Cloud services, integration connectors, and automation actions.
- Feature flags, configuration toggles, and product editions.
- Browser/client capabilities and mobile permissions.

A feature can lack its own dedicated endpoint yet still expand a component's capabilities. For example, enabling an XML parser adds entity processing; enabling a plugin loader enables executing new code; enabling import/export creates new data flows; enabling custom scripts lets users steer runtime behavior.

### 1.1. Why do redundant features increase risk?

Every capability can add:

- Code paths requiring testing and maintenance.
- Dependencies and parsers requiring patching.
- Permissions and policies requiring design.
- Reachable endpoints or protocols.
- New data types being processed.
- Configurations and feature flags susceptible to alteration.
- State requiring monitoring and recovery.
- Cross-feature interactions creating dangerous combinations.

An unused feature can still be invoked directly by an attacker if it remains deployed. A module hidden from the UI can still be called via API or CLI. A feature flag turned off at the UI layer while underlying code and endpoints remain active may not actually remove the surface.

### 1.2. Distinguishing feature, endpoint, and permission

| Concept | Description | Example |
|---|---|---|
| Feature | Capability provided by the product | Data import, scripting |
| Endpoint | Communication point to invoke the function | `POST /imports` |
| Permission | Right permitting a principal to act | `import:write` |
| Module | Code component implementing the capability | CSV parser, plugin loader |
| Configuration | Mechanism toggling or tuning behavior | Feature flag, config key |
| Dependency | Component supporting the feature | Library, runtime, external service |

One feature can span multiple endpoints and permissions. Conversely, one endpoint can expose multiple features via parameters or operations. Inventory these relationships so hiding a UI button is never mistaken for removing a capability.

## 2. Modeling features and capabilities

Every feature should have a profile documenting purpose, owner, consumers, data, permissions, dependencies, and lifecycle state.

| Attribute | Content to record |
|---|---|
| Feature ID | Stable ID |
| Name | Feature/capability name |
| Purpose | Business purpose |
| Owner | Accountable team |
| Consumer | User, service, partner, or job |
| Exposure | Public, internal, admin-only, local |
| Entry points | UI, API, CLI, event, file |
| Permissions | Role, scope, action |
| Data | Classification and data flow |
| Dependencies | Modules, libraries, services, protocols |
| Configuration | Defaults, feature flags, overrides |
| Risk | Abuse cases, attack paths, blast radius |
| Lifecycle | Active, deprecated, disabled, removed |
| Evidence | Usage, tests, owner approvals, audits |

Discovery sources:

- Product catalogs and service inventories.
- Source code, module registries, and dependency graphs.
- API specifications and route registries.
- Configuration schemas and feature flag platforms.
- UI navigation, admin consoles, and CLI commands.
- Container images, package manifests, and runtime module lists.
- Firewalls, listeners, protocols, and cloud service inventories.
- Telemetry, access logs, and product analytics.
- Support tickets, customer contracts, and change records.

### 2.1. Feature dependency graph

Features can depend on other features. For instance, export requires report generation, object storage, and download endpoints; a plugin marketplace requires a plugin loader, package verification, and admin approval. Removing a feature requires understanding both upstream and downstream dependencies.

~~~mermaid
flowchart TD
    A[Business feature] --> B[API operation]
    A --> C[Application module]
    C --> D[Parser or plugin]
    B --> E[Permission and identity]
    C --> F[External service]
    D --> G[Runtime capability]
    H[Feature flag and config] --> A
    I[Telemetry and owner evidence] --> J[Impact assessment]
    B --> J
    C --> J
    D --> J
    J --> K[Disable, restrict or remove]
    K --> L[Post-change verification]
~~~

### 2.2. Capability inventory and effective behavior

Declared configurations can differ from runtime state due to defaults, environment overrides, tenant settings, plugins, or feature flags. Observe effective state across every instance and environment.

Record:

- Whether the feature is compiled into binaries or loaded dynamically.
- Whether modules are actually loaded.
- Whether endpoints or commands remain registered.
- Where feature flags can be overridden.
- Whether tenants/users can self-enable capabilities.
- Which control plane synchronizes configuration.
- Which dependencies persist after disabling the feature.
- Whether direct call paths bypass the UI or gateway.

Never conclude a feature is eliminated solely because a toggle reads false. Verify runtime state, routes, permissions, and dependencies.

## 3. Identifying genuinely required features

Before disabling a feature, verify business need and valid consumers.

Evaluation questions:

- What business outcome does the feature serve?
- Who is the owner and who approves?
- Which consumers actively use it?
- What is the frequency and timing of use?
- Are there scheduled consumers or recovery-only uses?
- Are there contracts, regulatory requirements, or support obligations?
- Does a replacement feature exist?
- Does disabling affect data retention, backups, or migrations?
- Can the feature be scoped by role, tenant, or environment?

### 3.1. Usage evidence

Use access logs, feature events, API metrics, job schedules, product telemetry, support tickets, and owner confirmation. Observation windows must span business cycles. A quarterly feature should not be labeled unused based on one week of data.

Distinguish real usage from health checks, synthetic monitoring, automated tests, and scanners. Traffic on an endpoint does not automatically prove business consumers; low traffic on a feature can still reflect critical recovery value.

### 3.2. Business owners and technical owners

The business owner confirms purpose and consumers; the technical owner understands code, dependencies, configurations, and deployment. The security/risk owner evaluates impact and required controls.

If no owner is identified, assign a temporary owner, gather evidence, and set a review deadline. Do not leave features orphaned indefinitely.

## 4. Evaluating feature risks and benefits

Evaluate features by abuse potential, exposure, and impact.

| Factor | Question | Risk indicator |
|---|---|---|
| Reachability | Who can invoke the feature? | Public or anonymous |
| Privilege | What permissions does the feature hold? | Admin, filesystem, network, secrets |
| Input complexity | What inputs are processed? | Files, scripts, XML, archives, binaries |
| Data sensitivity | Which data is accessed? | PII, credentials, confidential |
| Dependencies | Which modules/vendors are involved? | Unmaintained or high-risk dependencies |
| Usage | Are there valid consumers? | No owner, no usage evidence |
| Configuration | Who can enable the feature? | User-controlled overrides |
| Isolation | In what context does it execute? | Shared process, broad service account |
| Monitoring | Are logs/alerts in place? | No auditing or no owner |
| Interaction | How does it combine with other features? | Plugins + scripts + network access |

Prioritize reducing or eliminating features with high privilege, wide exposure, sensitive data, complex parsers, or unclear consumers.

### 4.1. Toxic combinations

Individual features may be valid on their own yet create dangerous capabilities when combined:

- File upload + archive extraction + writable filesystem.
- Plugin loader + network access + broad service identity.
- Scripting engine + secret access + production environment.
- Admin export + cross-tenant queries + public download links.
- Legacy authentication + password reset + privileged roles.
- Debug mode + verbose exceptions + sensitive data.
- Custom webhooks + unrestricted outbound URLs + internal network reachability.

Identify combinations against architecture and threat models. A feature may be retained if privileges are narrowed or execution boundaries separated to break toxic combinations.

## 5. Secure defaults and default-deny

Features should start in the minimal required state. Sensitive capabilities are enabled only with an owner, purpose, and proper approval.

Principles:

- Disable features unneeded for the deployment.
- Enable only approved modules.
- Enforce allowlists for plugins, protocols, and file formats.
- Apply default-deny to capabilities able to execute code or access resources.
- Restrict features by environment and tenant.
- Prevent clients from enabling admin/debug capabilities.
- Separate read-only from write/execute.
- Require explicit opt-in for sensitive capabilities.
- Set expiries for temporary features with automatic reversion.
- Audit every enable/disable event.

### 5.1. Default configs and upgrade behavior

Version upgrades can enable new features or alter defaults. Review release notes, config migrations, and runtime diffs. Prevent upgrades from silently turning on new endpoints, protocols, or plugins in production.

### 5.2. Fail-safe behavior

If a config service becomes unavailable, sensitive features should not silently fail open into permissive mode. Explicitly define fallback behavior: retain verified state, disable capability, or drop to read-only per risk assessment.

## 6. Feature flags and runtime toggles

Feature flags toggle functionality without rebuilding. They also introduce a new control surface because anyone able to edit flags can alter production behavior.

Inventory:

- Flag name, owner, purpose, and consumers.
- Default value per environment.
- Targeting rules by user/tenant/region.
- Controlling admin APIs or consoles.
- Source of truth and precedence.
- Cache/propagation delays.
- Audits and approvals.
- Expiry/cleanup dates.
- Behavior when the flag service fails.
- Code paths remaining once flags are retired.

Controls:

- Separate permissions to create, edit, approve, and publish flags.
- Restrict who can enable sensitive features.
- Never allow client requests to dictate privileged flags.
- Require tickets/reasons for production overrides.
- Set TTLs for temporary enablement.
- Alert when security-sensitive flags change.
- Verify effective state across all instances.
- Delete flags and dead code once migrations finish.

### 6.1. Flags are not authorization

Hiding functionality behind a feature flag does not replace authorization. Backends must check permissions on every request. Clients can call endpoints directly or tamper with requests to bypass UI checks.

### 6.2. Flag lifecycle

Experimental flags require owners, expiries, and removal plans. Long-lived flags must be governed like product configuration. Unowned flags can become avenues to re-enable retired features.

## 7. Eliminating unnecessary modules and dependencies

Packaged modules or libraries add code paths, parsers, protocols, and dependencies even when their features go unused.

Inventory:

- Compiled or loaded modules/packages.
- Direct and transitive dependencies.
- Optional features and build profiles.
- Plugins, extensions, and runtime loaders.
- CLI commands and admin utilities.
- Native libraries, drivers, and system packages.
- Base image and operating system features.
- Packages with install scripts or dynamic code.

Controls:

- Define minimal build profiles per deployment purpose.
- Remove unneeded dependencies.
- Disable plugin auto-discovery if unneeded.
- Pin and verify dependencies.
- Review before/after SBOMs when removing modules.
- Confirm no runtime consumers remain.
- Test remaining functions and compatibility.
- Monitor modules actually loaded at runtime.
- Delete dead code and old configs post-migration.

### 7.1. Minimal container and appliance images

Use minimal base images suited to the workload. Strip unneeded shells, package managers, compilers, debugging tools, and daemons from runtime images where feasible. Separate build tools from runtime stages. Do not strip components essential for patching, observability, or recovery without replacements.

### 7.2. Optional dependencies

A package declared optional may still load via auto-registration or plugin discovery. Inspect dependency graphs, runtime classpaths, and module loaders rather than manifests alone.

## 8. Narrowing protocols and network capabilities

Legacy or unnecessary protocols add parsers, listeners, and authentication paths.

Examples:

- Disable unused HTTP methods.
- Remove weak TLS versions/cipher suites per policy.
- Disable FTP/Telnet or cleartext protocols.
- Disable unneeded SMB/NFS or remote administration.
- Restrict WebSockets, gRPC reflection, and auxiliary listeners.
- Disable unused database protocols or management ports.
- Restrict outbound protocols and destinations.
- Remove IPv6 or secondary interfaces only after verifying non-use and architectural alignment.

Controls:

- Inventory listeners, ports, protocols, and owners.
- Analyze flow logs and consumers.
- Enforce inbound/outbound allowlists.
- Block listeners across application, host, and network layers.
- Verify no alternate routes remain.
- Monitor client errors post-change.
- Update documentation and network baselines.

Do not block ports solely at the firewall while processes continue listening and could be re-exposed. Conversely, do not disable protocols needed for recovery or inter-service communication without impact analysis.

## 9. Narrowing API and operation surfaces

APIs often expose more methods, routes, versions, and operations than business operations require.

Reduction avenues:

- Delete deprecated routes/versions after consumers migrate.
- Allowlist HTTP methods per resource.
- Disable GraphQL introspection in production if not meant to be public.
- Limit mutations, batch operations, and bulk exports.
- Remove admin/debug routes from public listeners.
- Exclude test/mock endpoints from production builds.
- Restrict content types and response formats.
- Constrain dynamic queries, arbitrary filters, and sort expressions.
- Restrict webhook destinations and callbacks.
- Govern API versions and compatibility windows.

Every API operation requires authentication, authorization, validation, rate limiting, auditing, and an owner. Feature flags or hidden UI controls do not remove operations from the backend.

### 9.1. GraphQL and RPC

GraphQL can expose expansive schemas and resolvers; gRPC can expose reflection or unneeded service methods. Inspect service registries, resolvers, introspection, reflection, method authorization, and request complexity. Disable unneeded operations and cap query depth/cost.

### 9.2. Admin and diagnostic APIs

Separate management APIs from business APIs. Place admin capabilities behind access brokers or private management networks; require MFA, dedicated roles, auditing, and session controls. Never expose admin routes merely because they share a listener with the application API.

## 10. Narrowing file formats and parser capabilities

Every supported file format adds parsers and code paths. Accept solely file types genuinely needed by business operations.

Controls:

- Enforce MIME/format allowlists.
- Disable unneeded parsers such as XML or legacy office formats.
- Cap file sizes, nesting depths, and decompression ratios.
- Separate upload, scanning, conversion, and storage.
- Never execute macros/scripts or embedded content.
- Isolate converters/renderers.
- Restrict filesystem and network access.
- Remove retired converters or dependencies.
- Validate archive paths, symlinks, and file overwrites.
- Verify file signatures rather than trusting extensions alone.

When multiple formats must be supported, process them inside isolated workers with dedicated identities and resource caps. Never permit a parser to read secrets or metadata endpoints merely to convert files.

## 11. Narrowing scripting, templates, and dynamic execution

Scripting engines, expression languages, SQL consoles, template evaluation, and dynamic code execution can turn a feature into arbitrary code execution.

Inventory:

- `eval`/`exec` or dynamic compilers.
- User-defined functions and plugin scripts.
- Template engines and expression languages.
- Notebooks or admin query consoles.
- Shell command integrations.
- Runtime module loading.
- Browser custom JavaScript or extensions.
- Workflow actions and automation scripts.

If unneeded, strip the capability from build/runtime. If needed:

- Enforce sandboxes and API allowlists.
- Disable filesystem/network access by default.
- Never expose secrets or environment variables.
- Cap CPU, memory, execution time, and output.
- Isolate processes and identities.
- Review script sources and versions.
- Audit executions and actors.
- Implement kill switches and expiries.
- Prevent untrusted users from editing scripts executed under service privileges.

### 11.1. Templates and expressions

Template engines may offer functions, reflection, file includes, or network access. Disable unneeded features and separate template content from executable expressions. Never render user-controlled templates in high-privilege contexts.

### 11.2. Automation actions

Workflow automation can call APIs, modify resources, or read secrets. Register only approved actions; scope actions by role and environment; require approvals for high-impact side effects; and audit executions.

## 12. Narrowing authentication and identity features

Supporting multiple authentication mechanisms improves compatibility yet adds code, policies, and recovery paths.

Evaluate:

- Password logins, SSO, federation, and social logins.
- Legacy protocols and fallback authentication.
- API keys, personal access tokens, and service credentials.
- Local accounts and emergency logins.
- Password resets, MFA resets, and recovery methods.
- Impersonation, delegation, and token exchange.
- Anonymous/guest access.
- Device enrollment and trust bypasses.

Remove mechanisms lacking consumers or carrying high risk after migration. Do not disable the sole remaining system recovery mechanism; design, restrict, and monitor recovery paths separately.

### 12.1. Authentication fallbacks

Falling back to passwords or local accounts when SSO fails can open bypass paths. Explicitly define conditions, scope, duration, approvals, and alerts. Never allow fallbacks to activate automatically whenever an identity provider is unavailable.

### 12.2. Token capabilities

Restrict scopes, audiences, lifetimes, and resources. Retire unused token types; revoke old credentials; delete unneeded client registrations and redirect URIs.

## 13. Narrowing privileges and features by role

A feature may remain necessary yet apply solely to a specific set of principals. Shrink feature surface by restricting who can invoke capabilities.

Principles:

- Separate viewers, operators, administrators, and security auditors.
- Enforce least privilege by action/resource.
- Scope features by tenant, environment, and data classification.
- Use JIT for privileged capabilities.
- Separate permission to enable a feature from permission to use it.
- Never grant admin roles merely to enable one minor operation.
- Audit grants, revocations, and feature overrides.
- Review role inheritance and permission combinations.

Hiding features in the UI does not replace backend checks. Every API operation must enforce authorization independently.

## 14. Features in cloud and managed services

Cloud platforms offer abundant default services and options. Every enabled service, integration, or feature can create endpoints, identities, data paths, and billing/security responsibilities.

Inventory:

- Enabled managed services and APIs.
- Public and private endpoints.
- Service accounts, roles, and integration connectors.
- Logging, analytics, data export, and diagnostic features.
- Serverless triggers, event subscriptions, and webhooks.
- Snapshots, backups, replication, and sharing options.
- Marketplace extensions and third-party integrations.
- Management consoles and API operations.

Remove unneeded services, disable unused APIs, and narrow permissions. Check resource dependencies before deleting services or disabling APIs; cloud control planes may recreate capabilities via IaC.

## 15. Browser, mobile, and client features

Clients can bundle capabilities unnecessary for all deployments: local file access, deep links, custom URL schemes, browser extensions, debug menus, remote inspection, clipboard, camera/microphone, background services, or embedded webviews.

Controls:

- Maintain separate production build variants.
- Strip debug menus and test endpoints from releases.
- Restrict mobile permissions to functional needs.
- Validate deep links and custom schemes.
- Keep webview debugging and broad bridges disabled.
- Disable unneeded extensions/plugins.
- Restrict local storage and clipboard handling.
- Protect update channels and version policies.
- Ensure feature flags cannot enable debugging capabilities remotely.

Never rely on clients to enforce authorization; backends must validate every request and resource.

## 16. Feature flags and product configuration

Feature flags can generate numerous runtime combinations. Rarely tested combinations can expose inadequately protected code paths.

Governance:

- Flag owner and business purpose.
- Default state per environment.
- Targeting rules by tenant/user.
- Permissions to modify flags.
- TTLs and cleanup dates.
- Inter-flag dependencies.
- Test matrices covering supported combinations.
- Audits and alerts.
- Rollback and fallback behavior.

Delete flags and associated dead code/configs once experiments conclude. Security-sensitive flags require approval, justification, expiry, and independent auditing.

## 17. Inspecting feature interactions

Feature surface is more than the sum of individual functions. Combinations of capabilities can unlock new attack paths.

Examples:

- File upload + archive extraction + public download.
- Plugin loader + scripting + broad service identity.
- Debug mode + production data + verbose logging.
- Custom webhooks + unrestricted URLs + internal network.
- Admin export + bulk queries + weak authorization.
- Legacy auth + password reset + privileged roles.
- Remote configuration + feature flags + unauthenticated clients.
- User-defined templates + filesystem reads + shared processes.

Build a feature interaction matrix for high-privilege or high-data-access capabilities. Evaluate edges and toxic combinations; restrict one of the capabilities or isolate execution boundaries to eliminate dangerous paths.

## 18. Deprecation and removal lifecycle

Features require a clear lifecycle:

1. **Register:** record feature, owner, purpose, and consumers.
2. **Classify:** determine privilege, data, and exposure.
3. **Review:** inspect usage, dependencies, and attack paths.
4. **Deprecate:** announce and set a sunset date.
5. **Migrate:** move consumers to replacement capabilities.
6. **Disable:** turn off the feature in stages.
7. **Verify:** inspect runtime, APIs, configs, and dependencies.
8. **Remove:** delete old code, modules, packages, permissions, and docs.
9. **Monitor:** watch errors, requests, and feature re-enablement.
10. **Close:** update inventory and evidence.

### 18.1. Disable vs. remove

Disable is a reversible off state. Remove strips code/configs/dependencies from the product. A false feature flag does not remove a feature from the attack surface if endpoints or modules remain deployed.

### 18.2. Compatibility and migration

Identify consumers, contracts, data migrations, fallbacks, and support windows. Never remove a feature with valid consumers lacking a confirmed migration path.

### 18.3. Decommission exceptions

Exceptions require an owner, business rationale, scope, compensating controls, expiry, and review date. Never let deprecated or temporary features turn into permanent unowned capabilities.

## 19. Post-reduction verification

Post-change, verify:

- The feature is no longer exposed via UI/API/CLI.
- Backends reject retired operations.
- Modules/packages are no longer loaded if removed.
- Listeners/protocols are no longer open.
- Permissions and role bindings have been narrowed.
- Feature flags cannot be re-enabled by unauthorized principals.
- IaC/GitOps does not recreate the capability.
- Associated dependencies and secrets have been handled.
- Logs/metrics show no unplanned feature activity.
- Tests and monitoring do not rely on removed capabilities.
- Rollbacks restore solely approved versions.
- Inventory, documentation, and SBOMs are updated.

A 404 at the UI does not prove a capability was removed. Test backends/APIs directly using test principals; inspect routes, modules, configurations, and runtime state.

## 20. Detecting feature surface drift

Signals to monitor:

- Changes to security-sensitive feature flags.
- New modules/plugins loaded.
- New API operations or HTTP methods appearing.
- New listeners/protocols enabled.
- Debug/admin endpoints appearing in production.
- New file formats or converters installed.
- New packages/dependencies expanding capabilities.
- New roles gaining rights to enable or execute features.
- Cloud services/APIs enabled outside change records.
- Retired features reappearing after deployments.
- Config drift across instances.
- Unusual use of scripting, export, or diagnostic capabilities.

Combine runtime inventories, configuration audits, API telemetry, package/SBOM scans, and change management. Assign an owner and SLA to every finding based on privilege, exposure, and data impact.

## 21. Prioritizing remediation

| Finding | Potential impact | Remediation direction |
|---|---|---|
| Public debug/admin feature | Information disclosure or system alteration | Disable or move to management plane |
| Unnecessary scripting | Code execution | Remove or sandbox with least privilege |
| Broad plugin loader | Untrusted code execution | Allowlists, signatures, and isolation |
| Legacy protocol | Weak parser/authentication | Disable after consumer migration |
| Redundant file formats | Parser attack surface | Allowlist formats and remove converters |
| Unowned feature flag | Uncontrolled re-enablement of capability | Assign owner, expiry, and audit |
| Unused API operation | Legacy endpoints or bypasses | Deprecate, migrate, and remove |
| Weak identity fallback | Authentication bypass | Eliminate or scope recovery |
| Unloaded/unused module | Dependency and patch burden | Remove from build/runtime |
| Toxic feature combination | Expanded privilege/data paths | Split capabilities or sever an edge |

Prioritize by exposure, privilege, parser complexity, data sensitivity, dependencies, and blast radius. Features capable of executing code, reading secrets, or altering security policies take high priority.

## 22. Scoped testing for feature surface reduction

Testing must specify the feature, environment, consumers, roles, APIs, and permitted actions.

Steps:

1. Reconcile inventory with feature flags and runtime modules.
2. Verify owner and business purpose.
3. Check usage evidence across an appropriate window.
4. Identify direct/indirect consumers and dependencies.
5. Attempt accessing the disabled feature using test principals.
6. Test backends/APIs directly, not merely the UI.
7. Verify modules/plugins no longer load if removed.
8. Inspect listeners, protocols, and firewalls post-change.
9. Test under-privileged and authorized roles.
10. Verify feature flag overrides, TTLs, and auditing.
11. Verify IaC/GitOps does not recreate capabilities.
12. Test compatibility and consumer migration.
13. Test rollback and verify valid version restoration.
14. Monitor errors, requests, and support tickets.
15. Update SBOMs, inventories, and documentation.

Use test identities, staging, and appropriate fixtures. Never disable production capabilities outside approved change windows.

### 22.1. Negative tests

Prove the capability is gone: requests to retired endpoints must be denied; unauthorized principals cannot toggle flags; non-allowlisted plugins fail to load; disabled protocols have no listeners.

### 22.2. Regression tests

Verify supported business flows, integrations, monitoring, recovery, and admin operations. Ensure feature reduction neither removes vital controls nor breaks valid consumers.

## 23. Common attack paths

| Starting point | Weak condition | Impact path |
|---|---|---|
| Feature flag console | Overly broad flag-toggling rights | Re-enable debug/admin capabilities |
| Plugin upload | Loader skips publisher verification | Execute code outside allowlist |
| File import | Supports redundant formats/parsers | Exploit legacy parser |
| Legacy protocol | Listener remains open | Access via weak protocol |
| Admin API | Hidden in UI while backend remains | Directly invoke sensitive operations |
| Dynamic script | Shared process and broad permissions | Read secrets or access networks |
| Cloud integration | Old service/API remains enabled | Introduce extra identities and endpoints |
| Feature interaction | Multiple capabilities combined | Chain input to privileged actions |
| Config override | Clients can modify config | Enable unapproved capabilities |
| Runtime plugin | Writable path and auto-load | Load modules outside release process |

## 24. Example feature inventory

The YAML example below describes a scripting capability under review. Values are illustrative only.

~~~yaml
feature:
  id: custom-report-script
  name: Custom report scripting
  owner_team: analytics-platform
  business_owner: reporting
  purpose: allow approved report customization
  lifecycle:
    state: restricted
    review_date: "2027-02-01"
    expiry_date: "2027-06-30"

  exposure:
    entry_points:
      - admin-report-api
    environments:
      - production
    allowed_roles:
      - report-author

  capabilities:
    filesystem: denied
    network: denied
    secret_access: denied
    execution_timeout_seconds: 5
    memory_limit_mb: 64

  dependencies:
    - approved-expression-runtime

  controls:
    sandbox: required
    code_review: required
    execution_audit: required
    feature_flag_owner: analytics-platform

  consumers:
    - report-template-a
    - report-template-b

  removal:
    unused_consumer_review: required
    rollback_plan: required
~~~

Inventories must reflect effective behavior and actual consumers. If a feature is toggled off yet the runtime still loads the scripting engine, evaluate whether that module still exposes an attack surface.

## 25. Example feature reduction plan

~~~yaml
feature_reduction:
  change_id: CHG-EXAMPLE-318
  feature_id: legacy-xml-import
  owner: integration-platform
  approver: service-owner

  assessment:
    usage_window_days: 180
    consumer_count: 0
    owner_confirmation: approved
    replacement: json-import-v2
    dependencies_reviewed: true

  stages:
    - name: announce
      action: notify_consumers
    - name: disable
      action: disable_feature_flag
    - name: observe
      action: monitor_rejected_requests
      duration_hours: 72
    - name: remove
      action: remove_parser_and_route
    - name: cleanup
      action: remove_dependency_and_config

  verification:
    backend_operation_denied: true
    parser_not_loaded: true
    dependency_removed: true
    inventory_updated: true

  rollback:
    owner: integration-platform
    trigger: confirmed_critical_consumer
    action: restore_approved_release
~~~

Observation durations, consumer criteria, and rollbacks must fit the real system. Never delete dependencies before confirming no code paths or data migrations rely on them.

## 26. Reduce feature surface checklist

- [ ] Inventoried features, modules, plugins, protocols, API operations, and config toggles.
- [ ] Every feature has an owner, purpose, and consumers.
- [ ] Usage verified across business cycles.
- [ ] Direct and indirect consumers checked.
- [ ] Exposure, privilege, data, and dependencies assessed.
- [ ] Unneeded features disabled or removed per plan.
- [ ] Secure defaults and default-deny enforced.
- [ ] Feature flags have owners, audits, and expiries.
- [ ] UI visibility is not used in place of backend authorization.
- [ ] Unneeded modules/dependencies removed from build/runtime.
- [ ] Redundant protocols and listeners disabled across all layers.
- [ ] File formats/parsers support strictly needed types.
- [ ] Scripting/plugins sandboxed and allowlisted when needed.
- [ ] Authentication fallbacks and legacy identities reviewed.
- [ ] Roles and permissions grant solely required capabilities.
- [ ] Toxic feature combinations analyzed.
- [ ] IaC/GitOps does not recreate retired capabilities.
- [ ] Consumer migration and deprecation communications completed.
- [ ] Negative tests prove features are blocked.
- [ ] Regression tests confirm supported business flows.
- [ ] SBOMs, inventories, documentation, and monitoring updated.
- [ ] Rollback plan, owner, and change evidence documented.

## Conclusion

The feature surface expands whenever systems expose more capabilities, modules, protocols, parsers, endpoints, and options than actually required. Surface reduction must begin with inventories and usage evidence, identify owners/consumers, analyze dependencies and toxic combinations, enforce secure defaults, least privilege, and default-deny, and then deprecate, disable, remove, and verify in stages. Feature flags do not replace authorization; hiding UI elements does not remove backend capabilities; and disabling a module is incomplete if listeners or dependencies remain. When every feature carries a clear purpose, owner, permissions, and lifecycle, organizations shrink code paths requiring defense, curb abuse potential, and make systems simpler to test and monitor.
