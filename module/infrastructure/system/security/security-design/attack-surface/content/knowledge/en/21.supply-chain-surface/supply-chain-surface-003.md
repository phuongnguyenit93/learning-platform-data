# Plugin: inventorying and securing the extension attack surface

A **plugin** is a software component that extends the functionality of an application or platform through a predefined integration interface. Plugins can run inside the application's process, inside a sandbox, on a vendor's server, in a browser, IDE, CI/CD runner, or as a separate service communicating over an API. Plugins are typically installed from a marketplace, package registry, internal repository, or built by an internal development team.

In attack surface management, the **plugin surface** encompasses the catalog and distribution source, publisher, package/artifact, manifest, requested permissions, installation and update mechanisms, runtime, APIs, secrets, data the plugin can read/write, network egress, callbacks/webhooks, and administration paths. A small plugin can inherit the host application's privileges or receive broadly scoped tokens. If a plugin is compromised, a flaw in the plugin or publisher account can become an access path into organizational data, identities, networks, and resources.

One cannot conclude a plugin is safe merely because it appears in a marketplace, has many installations, or is signed. Signatures help verify the release source against a trust policy; they do not prove the code has no vulnerabilities or that the publisher has not been compromised. It is necessary to determine exactly what the plugin does, where it runs, which permissions it is granted, which systems it communicates with, and who is accountable for its lifecycle.

## 1. Plugins in the supply chain attack surface

Plugins allow a host application to add functionality without embedding all integration code into the core product. Examples include browser/IDE extensions, content management system plugins, SaaS platform integrations, CI/CD extension packages, server modules, data connectors, and enterprise application add-ons.

Plugins can perform the following activities:

- Read or modify content inside the host application.
- Access files, workspaces, repositories, documents, or databases provided by the host.
- Call internal APIs or third-party services using granted credentials.
- Receive events and execute callbacks upon changes.
- Add endpoints, commands, UI actions, jobs, or webhooks.
- Read user, tenant, project, or session contexts.
- Send telemetry, logs, business data, or files externally.
- Self-update or download dependencies during installation/execution.

Plugins expand the attack surface because they add code paths, identities, packages, permissions, and data flows. A plugin with read access to all repositories can significantly amplify the impact of a bug inside the plugin. A plugin with workspace admin rights can alter pipelines or production configurations. A plugin that only renders UI can still transmit data to the publisher's server or issue requests using the user's session.

### 1.1. Distinguishing plugins, extensions, integrations, and connectors

Terminology varies across platforms. For inventorying, focus on actual capabilities rather than product names:

| Type | Typical operation | Surface to inspect |
|---|---|---|
| In-process plugin | Loads module into host process | Process privileges, memory, filesystem, and dependencies |
| Sandboxed extension | Runs in a separate sandbox/runtime | Permission grants, message bridge, and sandbox escape |
| Browser/IDE extension | Runs in browser or editor | Host permissions, workspace/file access, tokens, and network |
| SaaS integration | External service calls host API or vice versa | OAuth scopes, webhooks, data sharing, and vendor identity |
| CI/CD plugin/action | Runs inside workflows or runners | Runner state, secrets, token permissions, and artifact integrity |
| Server connector | Connects data sources or internal systems | Database/API credentials, egress, and tenant boundaries |
| Native module | Library or binary loaded into host | OS privileges, ABI, memory safety, and update chain |

A single plugin can combine multiple models: a UI extension sends requests to a publisher's backend, the backend uses an OAuth token to call a SaaS API, and a webhook triggers another job. The inventory must describe that entire chain.

## 2. Plugin architecture and trust boundaries

A typical architecture involves an administrator or user selecting a plugin, the catalog providing metadata and packages, the installer verifying and installing the plugin, the runtime initializing the plugin, and the host providing context/APIs according to permissions. The plugin may communicate with external services or send events back to the host.

```mermaid
flowchart LR
    A[User / administrator] --> B[Plugin catalog]
    B --> C[Publisher and package registry]
    C --> D[Install and verification]
    D --> E[Host application]
    E --> F[Plugin runtime / sandbox]
    F --> G[Host API and permission broker]
    G --> H[Files / data / identity]
    F --> I[External plugin service]
    I --> J[Third-party APIs]
    E --> K[Audit and telemetry]
    F --> K
```

Trust boundaries to identify:

- From marketplace/catalog to package source and publisher.
- From downloaded package to installer and host runtime.
- From host application to plugin process/sandbox.
- From plugin to host APIs, files, secrets, and user context.
- From plugin/backend to third-party services and internal networks.
- From the user installing the plugin to admin/organization policy.
- From the plugin build pipeline to the published package.
- From the auto-update mechanism to the running plugin version.

A plugin can run with the current user's privileges, the host process's privileges, or a dedicated service identity. These three models have different impacts. Verify the actual runtime and do not infer isolation levels solely because a plugin runs in a separate process/container.

## 3. Inventorying the plugin surface

The inventory must include installed plugins, approved plugins, disabled plugins that still hold credentials, internally developed plugins, and integrations running outside the platform. A plugin can be installed at the user, project, workspace, organization, or system-wide level.

| Group | Fields to record | Questions to answer |
|---|---|---|
| Identity | Plugin ID, name, version, host platform | Which component is in use? |
| Publisher | Organization, maintainer, contact, reputation | Who is responsible for publishing? |
| Source | Marketplace, registry, Git repository, internal feed | Where does the package come from? |
| Artifact | Package digest, signature, provenance, build ID | Can the exact artifact be verified? |
| Install scope | User, project, workspace, tenant, organization | At what scope is the plugin installed? |
| Runtime | In-process, sandbox, remote service, runner | Where does the code run and under what identity? |
| Permissions | Host APIs, files, network, data, admin scopes | What can the plugin do? |
| Identity | User context, service account, OAuth client | Under which identity does the plugin call systems? |
| Secrets | Tokens, keys, certificates, secret references | Which credentials are issued and where are they stored? |
| Data flow | Source, destination, events, telemetry | What data leaves the host? |
| Network | Domains, IPs, ports, webhooks, egress | Who does the plugin communicate with? |
| Dependencies | Libraries, SDKs, native modules, transitive packages | Which components affect the runtime? |
| Update | Auto-update, channel, version policy | Who can modify the running code? |
| Operations | Owner, support, incident contact, SLA | Who handles incidents? |
| Lifecycle | Active, disabled, deprecated, expiry | When is review or removal required? |

### 3.1. Discovery sources

Combine plugin managers/marketplaces, host application admin APIs, endpoint management, browser/IDE policies, package registries, software inventories, CI/CD configurations, OAuth application inventories, secret managers, network egress logs, and audit trails. Reconcile the approved list against actual plugins across each user/workspace/host.

Do not inspect only active plugins. Disabled plugins may still hold OAuth grants, API tokens, webhooks, or previously shared data. Uninstalled plugins may leave behind service accounts, scheduled jobs, or callbacks. Record manually installed plugins, sideloaded plugins, internal plugins, and policy-distributed extensions.

### 3.2. Shadow plugins

A shadow plugin is a plugin installed or used without the administration team's knowledge or approval. It can appear via personal marketplaces, directly installed packages, browser extensions, or integrations built independently by a team. Detect them via endpoint inventories, admin audits, OAuth grants, and network telemetry; do not rely solely on central installation lists.

## 4. Publishers, marketplaces, and package sources

Marketplaces can provide metadata, reviews, ratings, requested permissions, and signing mechanisms. However, a marketplace is a distribution channel, not a safety guarantee. Publisher accounts can be compromised, packages can be modified, dependencies can be tampered with, or new updates can expand permissions.

When evaluating a publisher:

- Verify organization/developer identity and official support channels.
- Check release history, maintainer changes, and ownership transfers.
- Review requested permissions and compare against advertised functionality.
- Check security policies, vulnerability disclosure, and incident response processes.
- Inspect dependencies, build provenance, signatures, and update release mechanisms.
- Check CVE/advisory history and remediation timelines.
- Identify backend services, subprocessors, and shared data.
- Evaluate data retention, deletion, residency, and usage terms.

Installation counts, ratings, and marketplace badges are reference signals only. Do not use them as substitutes for reviewing permissions, data flows, and supply chain evidence.

### 4.1. Package sources and namespaces

Prefer organization-controlled catalogs/registries or verified official sources. For internal packages, protect namespaces, publish permissions, and ownership transfer processes. Avoid installing packages with names similar to popular plugins or links in issues/chats without verifying the publisher. Pin versions/digests where supported by the platform and specify stable/beta/nightly channels.

### 4.2. Internal plugins

Internally developed plugins still require threat modeling, code reviews, dependency checks, signing, release processes, and owners. Do not assume internal plugins are safe simply because they reside in private repositories; contributors, build runners, or package registries can be compromised.

## 5. Manifests and permission models

A manifest describes metadata, entry points, versions, dependencies, and permissions requested by the plugin. Permissions can include reading files, editing workspaces, accessing browser tabs, calling host APIs, receiving events, managing users, accessing repositories, or sending requests to external domains.

A manifest must be reviewed under the principle of least privilege:

- Which permissions are essential for core functionality and which serve secondary conveniences?
- Can broad permissions be replaced with resource- or action-specific permissions?
- Are permissions requested immediately at install time or only when the user invokes a feature?
- Can individual permissions be revoked without uninstalling the entire plugin?
- Can permissions expand after an update without new approval?
- Does the plugin receive data or events outside the scope of the user currently operating?
- Does it hold access to an entire workspace/repository when only one project is needed?

Reject wildcard permissions if functionality can operate with narrow scopes. Permissions must be described in clear terms for admins/users and reconcilable against the actual APIs called by the plugin.

### 5.1. Permission differences across host platforms

Permission names are not synonymous across platforms. `read`, `storage`, `host`, `workspace`, `repository`, or `admin` can cover very different scopes. Look up semantics for the specific host/plugin API version in use, document exact resources/actions, and verify through telemetry or policy tests.

### 5.2. Permission escalation during updates

A plugin may initially request only read access, then later add write permissions or access to new domains. Compare manifest and permission diffs across versions. If scope expands, require corresponding review and approval; do not automatically accept simply because the plugin was previously installed.

## 6. Plugin runtime and isolation

Isolation levels depend on the host platform and plugin type. In-process plugins can usually access process APIs and resources according to runtime privileges; sandboxed plugins can be constrained by a capability broker; remote plugins run on publisher infrastructure yet still receive data/tokens from the host.

Architectural controls:

- Prefer sandbox/capability models with explicitly granted permissions.
- Separate plugins of differing trust levels from sharing the same process or runner where possible.
- Run under a dedicated user/service identity rather than host admin privileges.
- Restrict filesystem, process spawning, devices, IPC, and environment variables.
- Limit CPU, memory, threads, file descriptors, and execution time.
- Apply appropriate seccomp/LSM/container policies when plugins run on servers.
- Do not mount the Docker socket, host filesystem, or credential stores into plugins unless required.
- Control the communication bridge between plugin and host using schema/API allowlists.
- Revoke capabilities when a plugin is disabled or uninstalled.

A separate container or process does not automatically guarantee isolation if sharing the kernel, filesystem, sockets, or broad identities. For remote plugins, evaluate data residency, backend security, and credential delegation like a SaaS integration.

### 6.1. Host API broker

A host API broker is an intermediary layer allowing plugins to request specific operations instead of directly accessing resources. The broker must authenticate plugin identity, check resource/action permissions, validate inputs, enforce rate limits, and audit results. Do not let plugins self-declare users/tenants or pass arbitrary object IDs without host authorization checks.

### 6.2. Browser and IDE extensions

Browser/IDE extensions may request permission to read web pages, clipboards, tabs, workspace files, terminals, or repositories. An extension able to read all pages can observe sensitive sessions/data; an IDE extension able to run tasks/terminals can execute code in the workspace. Inspect host permissions, content script scopes, command activation, workspace trust, update channels, and the extension's ability to exfiltrate data.

## 7. Data flows and data access permissions

Plugins can read data from the host, transform it, cache it, and send it to a publisher's backend or third-party service. Map data flows to know what data leaves organizational boundaries.

Questions to answer:

- What data does the plugin read: content, metadata, files, messages, user profiles, or secrets?
- Does the data come from the current user, current tenant, or multiple tenants?
- Is data sent to the publisher, analytics, or subprocessors?
- Is an entire document/repository sent when only metadata is needed?
- Is data encrypted in transit and at rest?
- Do caches/logs/telemetry contain PII, tokens, or sensitive content?
- Who can access data after the plugin sends it?
- Upon uninstallation, is data on the plugin backend deleted upon request?

### 7.1. Data minimization

Provide only data necessary for functionality. Prefer field/record scopes, select specific resources, and filter events on the host before sending. Do not send an entire workspace or conversation if the plugin only needs one file or action. Pseudonymization can reduce identifiability but does not always eliminate personal data; consider re-identification risk.

### 7.2. Tenant and user context

In multi-tenant applications, plugins must not use a client- or plugin-asserted tenant ID as proof of authorization. The host must bind tokens and context to a verified principal, enforce object-level authorization, and scope data by tenant. If a plugin backend serves multiple organizations, segregate credentials, storage, and keys per tenant accordingly.

### 7.3. Sensitive data and secrets

Do not pass passwords, private keys, bearer tokens, or session cookies to plugins unless truly required for functionality. If a plugin needs OAuth access, grant minimal scopes and short-lived tokens; prefer audience/resource-specific tokens. Prevent plugins from writing secrets into logs, analytics, crash reports, or unprotected caches.

## 8. OAuth, API tokens, and delegated identity

Plugins commonly use OAuth or API tokens to call host APIs and third-party services. Consent screens must clearly describe scopes, client identity, redirect URIs, and accessed data.

Required controls:

- Use the OAuth authorization code flow with PKCE for public clients where appropriate.
- Verify exact redirect URIs; disallow arbitrary wildcard redirects.
- Use `state`/`nonce` and validate issuer/audience per the protocol.
- Restrict scopes by resource/action, avoiding admin or wildcard scopes.
- Use short-lived access tokens; protect and rotate refresh tokens as supported by the provider.
- Do not place tokens in URLs, unprotected browser local storage, or logs.
- Bind tokens to users/tenants/resources and check permissions on every API call.
- Revoke grants/tokens upon uninstall, disable, or publisher offboarding.
- Separate OAuth clients per environment and plugin deployment.

### 8.1. User-delegated and app-only permissions

User-delegated tokens operate within the permissions of the consenting user; app-only tokens can operate with application/service principal privileges and hold broader scope. Document which type a plugin uses. Do not escalate app-only permissions to tenant-wide privileges merely to bypass user consent prompts.

### 8.2. Consent and admin approval

For organization-wide plugins, admins need visibility into publisher, scopes, data flows, tenant impact, and revocation steps. Consent should bind to the reviewed plugin version/client; if the publisher alters scopes or client identity, require re-review. End users should not be able to grant admin-wide privileges via personal consent.

## 9. Network egress, callbacks, and webhooks

Plugins can open outbound connections to publisher APIs, analytics, update servers, or config-controlled domains. A compromised plugin can use egress to exfiltrate data or access internal services if the network is unrestricted.

Controls:

- Document domains, ports, protocols, and purposes of each egress flow.
- Allowlist destinations where supported by architecture; restrict outbound traffic from servers/plugin runners.
- Block access to metadata services, loopback, link-local, and private networks unless necessary.
- Verify DNS resolution and redirects when plugins fetch user/config-supplied URLs.
- Use TLS with certificate/hostname validation.
- Webhook receivers must verify signatures, timestamps, and prevent replay.
- Limit webhook event types, tenants, payload sizes, and retries.
- Prevent plugins from opening unapproved listeners/public endpoints outside design.
- Monitor new destinations, traffic spikes, and DNS anomalies.

If a plugin has URL fetch, document import, or link preview features, assess SSRF. Validate URLs after canonical parsing, inspect DNS/IPs, redirects, and egress policies; do not rely solely on hostname blocklists.

## 10. Plugin dependencies and software supply chain

Plugins often depend on libraries, SDKs, native binaries, package managers, or remote services. A compromised dependency can alter plugin behavior without the publisher modifying main application code.

Controls:

- Lock dependencies and pin versions/digests/commits as supported by the ecosystem.
- Use managed registries/namespaces; prevent dependency confusion and typosquatting.
- Inspect transitive dependencies and package post-install scripts.
- Scan for vulnerabilities and licenses; monitor advisories post-installation.
- Use SBOMs to record components inside plugin artifacts.
- Verify release signatures and provenance if provided by the publisher.
- Protect plugin build runners, signing keys, and release credentials.
- Do not dynamically load code from mutable URLs at plugin runtime without dedicated controls and verification.
- Maintain a process to handle compromised dependencies and issue replacements.

Plugin marketplaces may bundle dependencies without displaying all build inputs. For critical plugins, require publishers to provide SBOMs, vulnerability disclosures, build provenance, or equivalent evidence commensurate with risk.

## 11. Signing, integrity, and artifact verification

Package signing helps verify an artifact was signed by a trusted key or publisher. Integrity checks detect package tampering. Provenance describes the source and build process. These pieces of evidence complement one another but do not prove code is vulnerability-free.

When installing or updating a plugin:

- Fetch packages from registered sources.
- Verify publisher identity and signature against official trust stores.
- Compare digests against trusted metadata/release records.
- Verify version, platform compatibility, and permission diffs.
- Record package digest, signer, version, timestamp, and install actor.
- Reject packages from unknown sources or failing integrity verification.
- Protect the trust store and the process for adding new publishers/keys.
- Re-verify when restoring from cache, mirror, or backup.

Do not automatically trust a signature if the key is not bound to a verified publisher or if the key has been revoked. When a publisher transfers ownership or rotates signing keys, verify out-of-band and re-evaluate trust.

## 12. Installation, approval, and plugin governance

Plugin installation privileges can enable code execution or grant data access. Organizations must decide who can install plugins, at what scope, and which plugin types are allowed.

Controls:

- Use plugin/publisher allowlists for environments with sensitive data.
- Restrict sideloading or installing packages from arbitrary URLs.
- Require admin approval for broadly privileged or organization-wide plugins.
- Separate installation rights from host application administration rights.
- Enforce policies to block unapproved plugins or outdated versions.
- Inspect permission diffs at initial install and during updates.
- Maintain an exception process with owner, justification, scope, and expiry.
- Audit actor, plugin ID/version, package digest, scope, and consent.
- Support centralized disabling/revoking of plugins during incidents.

### 12.1. User-level vs. organization-wide installation

User-installed plugins may only access that user's data, yet can still leverage sessions or shared data. Organization-wide plugins typically carry a larger blast radius, especially when using app-only permissions or admin consent. Do not infer permission scope solely from where a plugin is installed; verify actual tokens and host API scopes.

### 12.2. Approval workflow

Reviews should document functionality, publisher, permissions, data flows, dependencies, runtime, update policy, support contact, retention, and revocation procedures. For plugins able to read repositories, email, documents, or tenant-wide data, require security/privacy reviews per organizational policy.

## 13. Update channels and version management

Auto-updates deliver patches quickly but are also a vector for introducing new code into runtime. If an update server or publisher is compromised, a plugin may pull a malicious version automatically. If updates are disabled completely, a plugin may retain known vulnerabilities.

An update policy must:

- Distinguish stable, beta, preview, and nightly channels.
- Pin or restrict versions in critical environments where appropriate.
- Verify signatures, digests, and publishers on every update.
- Compare permission/manifest/dependency diffs.
- Test new versions on a pilot group or staging prior to broad rollout.
- Monitor crashes, network traffic, API calls, and data access post-update.
- Support rolling back to a verified package if supported by the host.
- Record actual versions across each user/host/workspace.
- Revoke releases or block compromised versions.

Do not treat rollback as sufficient if a plugin has exfiltrated data or created new credentials. When compromise is suspected, revoke tokens, webhooks, sessions, and granted permissions, then investigate accessed data.

## 14. Runtime configuration and feature exposure

Plugins can receive configuration from the host, local files, environment variables, remote services, or admin consoles. Determine precedence and trusted sources. Prevent user-controlled configs from altering endpoints, secret references, or permission scopes without validation.

Points to check:

- Can the plugin dynamically load other modules or scripts?
- Can it alter API base URLs, telemetry destinations, or update channels?
- Can it enable debug mode or sensitive logging?
- Can it receive events from other tenants?
- Can it modify host settings or security policies?
- Does the config have schema/versioning and validation?
- Does the runtime apply changes atomically and audit them?

Never let a plugin grant itself additional permissions. Permission grants must be controlled by host/admin policy, independent of plugin-supplied configuration.

## 15. Logging, telemetry, and behavior monitoring

Organizations need visibility into what plugins are doing and whether their behavior aligns with approved functionality. Host audits must record installs, updates, permission grants, sensitive API calls, and uninstalls. Runtime telemetry can record network destinations, file access, or event usage depending on the platform.

Information to record:

- Plugin ID, version, publisher, package digest, and runtime instance.
- User/admin actor, install scope, and approval/exception reference.
- Permissions requested, granted, modified, or revoked.
- OAuth client/grant/scope and token issuance/revocation timestamps.
- Sensitive API/resource actions and verified tenant context.
- Network destinations, protocols, volumes, and event types per policy.
- Update channel, previous/new version, and signature results.
- Crashes, runtime errors, resource usage, and sandbox violations.
- Uninstall/disable events and cleanup status.

Do not write tokens, session cookies, private keys, or sensitive payloads into logs. Limit telemetry by purpose and retention; observational data may also contain personal information.

Useful alerts:

- New plugin installed or installed at organization scope.
- Publisher, signer, or package digest changes outside process.
- Permissions expanded following an update.
- Plugin calls APIs or reads data outside baseline.
- New destinations/domains or sudden egress spikes.
- New OAuth grants, expanded token scopes, or anomalous refresh token activity.
- Plugin attempts to access secrets, files, or tenants outside scope.
- Runtime crashes, sandbox violations, or abnormal resource usage.
- Plugin uninstalled while credentials/webhooks/service accounts persist.

## 16. Scoped plugin testing

Testing must define the host application/version, plugin ID/version, publisher, user/project/tenant, permissions, APIs, and environments in scope. Use test tenants, test accounts, and synthetic data; do not install unevaluated plugins into environments holding production data.

Appropriate verification steps:

1. Reconcile the plugin inventory against the approved list and host runtime.
2. Verify publisher, package source, signature, digest, and release metadata.
3. Compare manifests/permissions across versions.
4. Verify the plugin receives only necessary scopes/resources.
5. Verify user/tenant context cannot be spoofed to access other data.
6. Check OAuth redirect URIs, scopes, token storage, and revocation behavior.
7. Observe network egress and verify destinations against policy.
8. Check whether telemetry/log data contains PII, secrets, or unnecessary content.
9. Test sandbox, filesystem, process, workspace, and host API boundaries as supported by the platform.
10. Test updating to a test version and verify permission diff/approval/signature checks.
11. Verify disable/uninstall revokes tokens, webhooks, scheduled tasks, and caches.
12. Verify audits contain actor, version, digest, scope, and approval.
13. Test alerts when a plugin calls out-of-baseline resources or domains.

Do not attempt sandbox escapes, exfiltrate real data, or call other tenants' APIs in production. Use fixtures and test environments to verify authorization, isolation, and egress. If plugin code inspection is required, use static/dynamic analysis in an isolated environment and adhere to approved scope.

## 17. Common attack paths

| Starting point | Weak condition | Potential impact path |
|---|---|---|
| Compromised publisher account | Marketplace auto-distributes updates | Malicious plugin published → installed across many hosts |
| Plugin holds wildcard permissions | Host does not restrict API/file scopes | Plugin flaw → reads or modifies data beyond needs |
| Broad OAuth grant | Tenant-wide or app-only token | Plugin backend accesses extensive organizational data |
| Compromised browser/IDE extension | Access to pages/workspace/terminal | Harvests sessions or source code → exfiltrates externally |
| Compromised dependency | Build does not pin/verify packages | Malware executes inside plugin runtime |
| Mutable update channel | No signature/permission diff checks | New version expands permissions or alters behavior |
| Compromised remote plugin service | Host sends data/tokens to backend | Organizational data accessed or forwarded |
| Unverified webhooks | Missing signature/replay protection | Spoofed events trigger actions or import data |
| Plugin with SSRF/URL fetch | Unrestricted egress | Accesses metadata/private services from host network |
| Uninstall lacks revocation | Tokens/webhooks remain active | Access continues after plugin removal |

These paths depend on architecture and actual permissions. A remote plugin lacks direct host filesystem access yet can still receive tokens or data sent by the host. A sandboxed plugin does not mean every host-exposed API is safe; brokers and authorization still require verification.

## 18. Detection prioritization and remediation guidance

| Finding | Potential impact | Initial remediation |
|---|---|---|
| Unknown publisher/source plugin | Difficult to verify code and updates | Disable per process, verify source, and replace with trusted version |
| Plugin requests wildcard/admin scope | Large blast radius upon compromise | Reduce scope, restrict installation, and require approval |
| Management/API tokens inside plugin client | Credentials can be extracted | Revoke/rotate and switch to appropriate delegated identity |
| Plugin sends data to undeclared domain | Data leakage or C2 | Block egress, investigate data flow and publisher |
| Unverified signature/digest | Package may be tampered with in transit | Enforce integrity verification and trusted publisher policy |
| Auto-update without permission diff review | Unintended privilege expansion | Require approval for scope changes and staged rollout |
| Plugins sharing a service account | Difficult to restrict and attribute | Separate identities per plugin/tenant/function |
| Remote plugin receives excessive data/secrets | Vendor compromise exposes data | Data minimization, narrow token scopes, and contractual controls |
| Missing server-side tenant binding | Cross-tenant access | Verified context and object-level authorization |
| Webhooks lack signature/replay controls | Spoofed or replayed events | Verify signatures, timestamps, and nonces/event IDs |
| Disabled plugin has active OAuth grants | Credentials still allow access | Revoke grants/tokens and delete webhooks/service accounts |
| Missing owner or expiry | Stale plugins go unreviewed | Assign owner, review date, and lifecycle policy |

Prioritize plugins holding admin privileges, reading sensitive data, accessing repositories/workspaces, managing identities, running on CI runners, or transmitting data to external services. Low-privilege plugins still require checking update sources, data flows, and dependencies.

## 19. Example inventory and approval policy

The following YAML example describes an issue-management integration plugin with read/write access to a specific project. Values illustrate inventory structure only.

```yaml
plugin:
  id: issue-sync-extension
  name: Issue Sync Extension
  version: 3.4.2
  host_platform: engineering-workspace
  publisher:
    id: verified-publisher-042
    contact: security-contact-on-file
    source: approved-marketplace
  artifact:
    package_digest: sha256:approved-package-digest
    signature_verification: required
    provenance: reviewed
  installation:
    scope: project
    project_id: engineering-project-a
    approval: security-and-project-owner
  runtime:
    type: sandboxed-extension
    identity: issue-sync-service-identity
  permissions:
    host_api:
      - issues.read
      - issues.write.project-scoped
    filesystem: none
    admin: false
  oauth:
    grant_type: delegated
    scopes:
      - issues.read
      - issues.write.project-a
    token_storage: managed-secret-store
  network:
    egress_allowlist:
      - api.publisher.example
    webhook_signature: required
  data:
    categories:
      - issue-metadata
    tenant_binding: server-verified
    raw_content_logging: prohibited
    retention: policy-defined
  lifecycle:
    owner_team: engineering-platform
    review_date: policy-defined
    expiry_date: policy-defined
    status: active
```

The metadata above does not by itself prove permissions or network controls are enforced. Verify manifests, token grants, runtime API calls, DNS/egress, and audits from the actual host. If the plugin requests additional permissions or changes publisher, re-evaluate prior to updating.

## 20. Example least-privilege authorization flow

The pseudocode below illustrates the host checking plugin identity and permissions before granting an operation. Actual APIs depend on the platform:

```python
def invoke_plugin_action(plugin_id, principal, resource_id, action, payload):
    plugin = load_registered_plugin(plugin_id)
    if plugin is None or plugin.status != "approved":
        raise PermissionError("plugin_not_approved")

    if not verify_installed_artifact(plugin.package_digest):
        raise PermissionError("plugin_artifact_unverified")

    tenant = resolve_verified_tenant(principal)
    resource = load_resource(resource_id)
    if resource.tenant_id != tenant.id:
        raise PermissionError("resource_out_of_tenant_scope")

    if not permission_policy.allows(
        plugin_id=plugin.id,
        action=action,
        resource=resource,
        principal=principal,
    ):
        raise PermissionError("plugin_permission_denied")

    validate_plugin_payload(action, payload)
    result = host_api_broker.invoke(plugin, action, resource, payload)
    audit_plugin_action(plugin, principal, resource, action, result.status)
    return result
```

This is an illustrative structure. In production implementations, prevent race conditions between check and execution, enforce payload/rate limits, verify plugin runtime identity, and never let the plugin determine tenant or permissions. Artifact verification must bind to the running version, not solely the package name.

## 21. Lifecycle and change management

Plugins can change owners, publishers, permissions, dependencies, endpoints, backend services, or update channels. Removing a plugin from the UI does not necessarily revoke OAuth grants, tokens, webhooks, or previously sent data. Therefore, the lifecycle must cover both the host and external systems.

A reference lifecycle:

1. **Proposal:** record purpose, host application, owner, and user group.
2. **Inventory:** verify publisher, source, artifact, version, and dependencies.
3. **Threat model:** identify runtime, permissions, identity, data flows, and network.
4. **Privacy/security review:** evaluate data, subprocessors, retention, and access rights.
5. **Approval:** restrict install scope, permissions, and update policy.
6. **Installation:** verify signature/digest, record audit, and grant minimal tokens.
7. **Operations:** monitor versions, permissions, egress, API calls, and incidents.
8. **Updates:** compare manifest, dependencies, publisher, and artifacts; test on a pilot group.
9. **Review:** verify owner, business need, grants, endpoints, and exception expiries.
10. **Removal:** disable plugin, revoke OAuth/tokens, delete webhooks/jobs, revoke secrets, and handle data per policy.

Changes triggering re-review include publisher transfers, signer rotations, permission expansions, major dependencies, new backend endpoints, data category changes, new install scopes, SDK/API version changes, and incidents/advisories. Exceptions require an owner, justification, scope, compensating controls, and expiration date.

## 22. Plugin inventory checklist

- [ ] Plugins listed across user, project, workspace, tenant, and organization levels.
- [ ] Sideloaded plugins, shadow plugins, internal plugins, and disabled plugins discovered.
- [ ] Publishers, package sources, owners, and support contacts verified.
- [ ] Versions, digests, signatures, provenance, and dependencies recorded.
- [ ] Manifests and permissions reviewed against actual functionality.
- [ ] Wildcard/admin permissions restricted and subject to separate approval.
- [ ] Permission diffs inspected on every update.
- [ ] Runtime model, sandbox, and host API broker clearly understood.
- [ ] Plugins run under dedicated identities or properly scoped user permissions.
- [ ] Data flows, telemetry, backend services, and subprocessors mapped.
- [ ] Tenant/user context verified server-side; object-level authorization enforced.
- [ ] Secrets/tokens not embedded in plugin packages, logs, or unprotected client storage.
- [ ] OAuth redirects, scopes, token lifetimes, storage, and revocation controlled.
- [ ] Network egress, webhooks, callbacks, and URL fetches allowlisted/validated.
- [ ] Dependencies pinned, scanned, and monitored for advisories; SBOM present where appropriate.
- [ ] Package signatures/digests verified against trusted sources.
- [ ] Organization-wide installations require admin/security approval per policy.
- [ ] Auto-updates use channels, staged rollouts, permission reviews, and rollbacks.
- [ ] Audits log installs/updates/permissions/APIs/disables/uninstalls and actors.
- [ ] Alerts exist for new destinations, scope expansions, and anomalous behaviors.
- [ ] Uninstallation revokes related tokens, webhooks, service accounts, and scheduled jobs.
- [ ] Plugins have owners, review dates, expiries, and incident/offboarding processes.
- [ ] Testing uses only approved hosts, plugins, accounts, tenants, and data in scope.

## Conclusion

Plugins extend functionality while introducing code, dependencies, identities, permissions, and data flows into the system. Inventorying must identify publishers, package sources, manifests, runtimes, permissions, OAuth grants, secrets, network egress, backends, and update channels. Enforce least privilege, isolate tenant contexts, protect host API brokers, verify artifacts and permission diffs, restrict egress, monitor behavior, and thoroughly revoke credentials when disabling/uninstalling. Marketplaces, signatures, and sandboxes are supporting layers; they do not replace evaluating actual functionality, data flows, and privileges. When every plugin has a clear owner, purpose, scope, integrity evidence, and lifecycle, an organization can reduce the risk of plugins becoming an uncontrolled access vector to data and infrastructure.
