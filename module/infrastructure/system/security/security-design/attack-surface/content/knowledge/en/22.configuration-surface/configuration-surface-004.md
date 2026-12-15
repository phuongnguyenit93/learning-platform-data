# Secret reference

A secret reference is an identifier or path that an application, workload, or configuration system uses to locate and retrieve a secret from a centralized management source at the time it is needed. A reference typically specifies the provider, namespace, secret name, key, and possibly a version or stage. The actual secret values—such as passwords, API tokens, private keys, certificates, or connection credentials—are stored in a secret manager, vault, cloud secret service, or equivalent system.

Within the configuration attack surface, a secret reference is the bridge between configuration and access to secrets. Configuration may not contain the secret value itself, yet still determines which workload is allowed to retrieve which secret, from which environment, at what time, and using which identity. A wrong, modified, or overly broadly resolved reference can cause an application to pull the wrong production secret, read another tenant's credentials, or expose information about internal systems.

The goal is to separate secret values from configuration, standardize references, verify sources and scope, use workload identities with least privilege, control versions and rotation, protect the resolution process, and monitor usage. The inventory must link references to consumers, secret owners, providers, environments, keys/versions, access identities, purposes, rotation policies, and verification evidence.

## 1. What is a secret reference?

A secret reference is a non-sensitive—or less sensitive than the secret value—configuration value used to locate a secret inside a secret management system. The application reads the reference and invokes an SDK, API, agent, or platform integration to retrieve the value under the workload's permissions.

Conceptual examples:

- Secret name in a vault: `payments/prod/database-password`.
- ARN or resource identifier of a cloud secret.
- Secret name and key in a Kubernetes Secret.
- Path and field in a certificate management system.
- Reference to dynamically issued short-lived credentials.
- Internal URI defined by an application platform so a resolver knows the provider and resource.

There is no unified secret URI syntax across all providers. Each platform has its own naming, version, alias, namespace, and permission rules. Use the exact format supported by the provider or application platform.

Secret references may be stored in YAML files, environment variables, deployment manifests, IaC, database configurations, CI variables, command parameters, or service registries. A reference alone is normally insufficient to fetch a secret; the workload also needs an authenticated identity and valid access permissions.

## 2. Distinguishing secret references, secret values, and secret metadata

These three data types must be classified separately:

| Type | Example | Protection |
|---|---|---|
| Secret value | Password, API token, private key, client secret | Do not commit/log; store in secret manager; restrict reads |
| Secret reference | Provider, path, secret name, key/version | Manage as configuration; limit disclosure and modification permissions |
| Secret metadata | Owner, purpose, rotation date, classification, audit state | Manage in inventory/catalog; protect according to sensitivity |

References are generally not credentials used for authentication, yet they can reveal system names, environments, tenants, services, or business functions. For instance, a path containing `prod/payroll/database-admin` can reveal architectural details even without containing a password.

Do not place secret values in fields named `secretRef`, `secretPath`, or `vaultKey`. Nor should references be treated as strictly public data; limit who can view and modify sensitive metadata.

## 3. Where do secret references sit in the configuration attack surface?

References can appear across many configuration layers:

| Location | Example | Risk |
|---|---|---|
| Application config | YAML/TOML/JSON files pointing to secrets | Reference modified or fetching wrong environment |
| Environment variable | `DB_PASSWORD_REF` or `SECRET_URI` | Environment logs/dumps expose metadata |
| Deployment manifest | Secret name/key in Pod spec | Pod may mount the wrong secret |
| CI/CD pipeline | Reference to signing token or deploy key | Pipeline identity is over-privileged |
| IaC | Resource ID or secret data source | State/config may expose values or paths |
| Container platform | Secret volume/env injection | Runtime process and node access |
| Service mesh/sidecar | Certificate or workload credential reference | Wrong identity or mount path |
| Database/config store | Secret pointer in a record | Unauthorized reference update |
| Feature/config service | Dynamic secret selector | Config control plane can redirect |
| Local development | Reference to dev credentials | Developer accidentally accesses production |

A reference may be copied across multiple layers. It is necessary to know the source of truth, who can modify it, which resolver processes it, and which workload actually receives the value.

## 4. Secret resolution flow

A typical flow includes these steps:

1. The workload loads configuration containing a secret reference.
2. The resolver identifies the provider, namespace, secret name, key, and version.
3. The workload authenticates to the provider using a workload identity or provisioned credential.
4. The provider evaluates policy and decides whether to allow access.
5. The provider returns the secret value or a short-lived credential.
6. The workload passes the value to its point of use, such as a client library, memory, or file mount.
7. The workload refreshes/rotates when versions or leases change.
8. Audit events record the identity, resource, timestamp, and access outcome.

Security boundaries exist at reading configuration, authenticating identity, resolving the reference, returning the value, delivering the value to the process, and refreshing. Protecting the secret manager while letting a config writer redirect a reference to another resource still creates an unintended access path.

```mermaid
flowchart TD
    C[Application configuration] --> R[Secret reference resolver]
    W[Workload identity] --> A[Authentication]
    R --> A
    A --> P[Secret provider / vault]
    P --> Z[Authorization policy]
    Z --> V[Secret value or short-lived credential]
    V --> M[Workload memory / protected mount]
    M --> U[Database, API or signing client]
    P --> L[Provider audit log]
    R --> L
```

## 5. Structure of a reference

Depending on the system, a reference may include several components:

- **Provider:** secret manager or backend responsible for storage.
- **Account/project/tenant:** administrative or billing boundary.
- **Namespace/region:** region or namespace.
- **Secret path/name:** secret identifier.
- **Key/field:** specific field inside a secret object.
- **Version/stage:** version or alias currently in use.
- **Format:** data type, encoding, or certificate bundle.
- **Resolution mode:** resolved at deploy time, startup, or runtime.

Illustrative example, not a standard provider syntax:

```text
secretref://provider/project/namespace/secret-name?key=username&version=7
```

References should be clear enough to identify the resource without carrying secret values, authentication tokens, or arbitrary parameters that could cause the resolver to execute commands. Parsers must validate each component against the provider schema.

## 6. Naming conventions and canonical references

Secret names should be clear, stable, and reflect owner, application, environment, purpose, or data classification without embedding unnecessary sensitive information in the name.

A convention might look like:

```text
<organization>/<application>/<environment>/<purpose>/<credential-type>
```

Illustrative examples:

- `platform/orders/prod/database/readonly`
- `platform/orders/staging/external-api/client-credential`
- `security/build/prod/signing/certificate`

Actual conventions depend on provider limits. Avoid ambiguous names like `password`, `secret1`, `new-token`, or `prod-final2`; they are hard to inventory and prone to misuse.

Every reference needs a canonical form. If a system permits aliases, relative paths, abbreviations, or multiple URI forms, canonicalize before checking policies and auditing to prevent bypasses via alternative representations.

## 7. Environment and tenant separation

References must explicitly indicate environment and tenant scope. A staging deployment must not retrieve a production secret simply because a reference was copied from another manifest.

Controls:

- Separate secret namespaces or accounts across dev, test, staging, and production where appropriate.
- Use dedicated identities per application/environment.
- Policies must bind secret resources to authorized workloads/environments.
- Do not allow dev identities to read production secrets.
- Separate tenant secrets and validate tenant context on the backend.
- Avoid wildcard paths spanning multiple environments.
- Verify aliases like `current` do not mispoint across environments.
- Review every reference change in deployment manifests.

Do not rely on `prod` in a path name as a security control. Provider permissions must enforce boundaries; references merely describe the requested resource.

## 8. Workload identity and authenticating to the secret provider

Workload identity enables an application to authenticate to a secret provider using the workload's own identity, usually via federation, service accounts, managed identities, or equivalent mechanisms. This reduces the need to store long-lived credentials in config.

Principles:

- Each workload has its own identity, or groups of workloads share the same trust boundary.
- Prefer short-lived, automatically provisioned tokens.
- Restrict token audience, issuer, subject, and lifetime.
- Bind identities to namespaces, service accounts, repositories, or deployment environments.
- Never use developer personal access tokens in production.
- Never share one identity that reads the entire vault across multiple applications.
- Revoke identities when workloads are decommissioned.
- Audit role assumptions and provider accesses.

Workload identity solves authentication; it does not automatically decide which secrets should be read. Granular authorization policies per secret or secret group remain necessary.

## 9. Authorization and least privilege

Policies must restrict a workload to reading only the exact secrets, keys, and versions needed. An application needing only a read-only database password should not have permission to read signing keys or administrative credentials.

Review:

- Which principal can resolve the reference?
- Are permissions read secret, list secret, update, delete, or manage policy?
- Can it read the entire secret object or only one key?
- Does the identity have permission to enumerate secret names?
- Does it have permission to change aliases/versions?
- Can it impersonate another workload?
- Does the policy constrain project, namespace, environment, and resource tags?
- Are emergency permissions controlled separately?

Separate `read`, `list`, `write`, `rotate`, `delete`, and `manage-policy` permissions if supported by the provider. Restrict `list` permissions because enumerating secret names can disclose system structure.

## 10. Reference substitution and confused deputy

If an attacker can alter a reference in config, they can instruct the resolver to fetch a different secret. If the resolver uses its own powerful identity, the application can inadvertently act as a confused deputy: using its own privileges to read a resource the config editor had no direct permission to read.

For example, a service is only supposed to read `orders/prod/db-readonly`. If a config writer changes the reference to `payments/prod/admin-key` and the resolver has vault-wide permissions, the service can retrieve out-of-scope secrets.

Mitigations:

- Bind provider policies to workload identities and resource scopes.
- Validate references against approved allowlists or schemas.
- Never let end users control secret paths.
- Never use a single resolver identity with broad privileges across all workloads.
- Review reference changes like access permission changes.
- Audit both the actor modifying config and the workload resolving it.
- Verify tenant/environment ownership before resolution.

Provider authorization must be the final decision layer. Checking reference strings in the application is an additional layer, not a replacement for provider-side policy.

## 11. Reference validation and parser safety

References can come from config files, databases, environment variables, APIs, or config services. If parsers handle them loosely, attackers can exploit path traversal, encoding ambiguity, aliases, or unusual schemes.

Controls:

- Accept declared schemes/providers; reject unknown schemes.
- Validate account, namespace, path, key, and version against schemas.
- Block path traversal, control characters, and invalid delimiters.
- Canonicalize before comparing against allowlists.
- Disallow shell expressions, template execution, or arbitrary URL fetches inside references.
- Limit length, nesting, and resolution depth.
- Do not follow redirects to other providers/hosts unless permitted by policy.
- Return operationally clear errors without disclosing secrets or sensitive contents.

Never concatenate references into arbitrary commands or URLs. Use provider SDKs/APIs with discrete parameters and verify resource identity before reading.

## 12. Version pinning, aliases, and stages

Secret managers may support specific versions or aliases such as `current`, `latest`, `active`, `previous`, or provider-specific stages.

Two common approaches:

- **Pin version:** the workload requests a specific version. Useful for controlled rollouts and reproducibility, but requires a process to update references on rotation.
- **Resolve alias/stage:** the workload fetches whichever version the provider currently marks. Convenient for rotation but requires controlling alias updates and cache refreshes.

Review:

- Does the reference use a pinned version or an alias?
- Who is authorized to move aliases?
- Can an alias point to an old version or wrong environment?
- Does the workload refresh when an alias changes?
- Can it roll back safely to a prior version within policy limits?
- Do audits log the exact resolved version?

Do not use `latest` blindly. Understand provider semantics, caching, and when the application picks up new versions.

## 13. Secret rotation and updating references

Rotation changes secret values or creates new versions to limit how long credentials can be abused. References must be designed so consumers can receive new credentials without causing outages.

A typical rotation workflow:

1. Create a new credential or version.
2. Grant usage permissions to the workload and verify connectivity.
3. Update aliases/references or deploy consumers to the new version.
4. Monitor consumers switching over and confirm operation.
5. Revoke the old credential after a defined overlap window.
6. Update inventory, expiry, and audit evidence.

For systems that do not support two concurrent credentials, coordinate deployment schedules and maintenance windows. Never revoke old credentials before verifying all consumers have transitioned.

References can stay unchanged when aliases update, or require updating version IDs if hard-pinned. Rotation plans must document how this operates.

## 14. Dynamic secrets and short-lived credentials

Some providers generate credentials on demand, such as temporary database users, cloud tokens, or certificates with TTLs. The reference then points to a role/policy or credential-issuing engine rather than a static password.

Benefits:

- Reduces credential lifespan.
- Limits usage window after workload compromise.
- Ties credentials to leases and audits.
- Supports automatic revocation or expiration.

Risks:

- Workloads failing to refresh before lease expiration.
- Jobs outliving TTLs and failing mid-execution.
- Connection pools retaining old credentials after rotation.
- Multiple replicas sharing one lease improperly.
- Overly broad permissions on the renewal identity.

Applications must handle lease expiration, renewal, connection pool rotation, and graceful reconnection. TTLs must align with task durations and refresh capabilities.

## 15. Runtime resolution and injection timing

Secrets can be resolved at multiple stages:

- **Deploy time:** pipeline fetches secrets and writes them into deployment artifacts or manifests.
- **Startup time:** application fetches secrets on boot.
- **Runtime on demand:** application resolves when needed and can refresh.
- **Sidecar/agent:** agent fetches secrets and supplies them over protected files/sockets.
- **CSI/volume integration:** platform mounts secrets into the filesystem.
- **Environment injection:** platform places secrets into the process environment.

Each approach carries trade-offs in rotation, caching, exposure, and availability. Deploy-time injection risks placing secrets in artifacts or logs; environment variables can appear in dumps; file mounts require permissions and lifecycle management; runtime APIs must handle outages and refreshes.

Choose mechanisms based on threat model, platform, and rotation needs. No single method fits every workload.

## 16. Environment variable and command-line exposure

Environment variables are a common way to pass secrets to processes, yet can leak via diagnostic dumps, crash reports, child processes, process inspection, or careless logging. Command-line arguments can additionally appear in process lists, audit logs, and shell history.

Principles:

- Prefer SDKs or protected file/socket mounts when appropriate.
- Never pass secret values via command-line arguments.
- Restrict permissions to read process environments.
- Never log full environments or resolved configs.
- Do not let child processes inherit secrets unnecessarily.
- Redact diagnostics and crash dumps.
- Clean up temporary files and protect permissions.
- Retain secrets in memory for the minimum duration needed.

Environment variables may suit certain runtimes, but evaluate who can inspect processes and how the application generates logs.

## 17. File mounts, volumes, and sidecars

Secret providers can supply secrets via file mounts, CSI drivers, agents, or sidecars. This avoids putting values directly in manifests but introduces additional filesystem and process boundaries.

Review:

- At what path are files mounted and with what permissions?
- Can the application user/group read the files?
- Can other containers or the host read the files?
- Do files update when versions change?
- Does the application reload files without restarting?
- Do sidecars/agents have separate identities and permissions?
- Can temporary copies be saved into images, persistent volumes, or backups?
- Can symlinks/path replacements redirect to other files?

Mount read-only where appropriate, restrict file modes, avoid mounting the entire secret store, and never place secret files in shared workspaces.

## 18. Kubernetes Secret references

Kubernetes lets Pods reference Secrets via environment variables, `envFrom`, volume mounts, or projected volumes. Some systems use External Secrets Operator, Secrets Store CSI Driver, or custom integrations to sync secrets from external providers.

Illustrative example:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
  namespace: orders-prod
spec:
  serviceAccountName: orders-api
  containers:
    - name: app
      image: registry.example.invalid/orders-api@sha256:approved-digest
      env:
        - name: DB_PASSWORD
          valueFrom:
            secretKeyRef:
              name: orders-db-credential
              key: password
```

This is a reference to a Kubernetes Secret object and key, not the secret value. Protect:

- RBAC permissions `get`, `list`, `watch`, `create`, `update`, and `delete` on Secrets.
- Pod service accounts and kubelet/node permissions.
- Encryption at rest for Secret data in etcd.
- Network/API access to the Kubernetes control plane.
- Admission policies and namespace separation.
- Secret volume/env exposure inside containers.
- Sync/rotation mechanisms from external providers.

Kubernetes Secrets are Base64-encoded in the API representation; Base64 is not encryption. Enable encryption at rest per cluster configuration and restrict read permissions. Never put secret values directly into committed manifests.

## 19. External Secrets and provider integrations

External Secrets Operator or similar integrations read secrets from cloud vaults and create Kubernetes Secrets. Configurations typically include `SecretStore`/`ClusterSecretStore`, `ExternalSecret`, remote key, property, and refresh interval.

Review:

- Does the store identity use workload identity or static credentials?
- Does the store have a clear namespace/tenant scope?
- Can external references point to secrets outside the environment?
- Who has permission to modify `ExternalSecret`, `SecretStore`, and service accounts?
- Does the refresh interval align with rotation?
- Do created Secret objects have owner references and cleanup policies?
- How does a provider outage affect running Pods and new Pods?
- Do audits link external secret names to Kubernetes objects?

`ClusterSecretStore` can create a broader shared scope than namespace-scoped stores. Review RBAC and policies so one namespace cannot use that store to read unauthorized secrets.

## 20. Cloud secret managers and vault references

Cloud providers and vaults typically use resource identifiers, projects/accounts, regions, secret names, and versions. Workload identities are granted permissions via IAM or policy engines.

Practices:

- Use managed/workload identities instead of long-lived access keys.
- Separate projects/accounts and roles by environment.
- Restrict `get` or `access` permissions to necessary resources.
- Avoid granting `list` or `admin` to runtimes unless needed.
- Use full resource IDs to prevent ambiguity.
- Protect alias/stage and version updates with approvals/audits.
- Enable audit logging and alert on anomalous access.
- Verify region, replication, and data residency per policy.

Never hardcode provider credentials in application config to read the secret manager. Workloads should authenticate using platform-issued identities and only read approved references.

## 21. CI/CD and build-time secret references

Pipelines may resolve secrets to sign artifacts, publish packages, deploy, or access registries. Untrusted build jobs can execute scripts before secrets are used.

Controls:

- Separate pull request workflows from release/deploy workflows.
- Resolve secrets only after approval and on protected branches where required.
- Use OIDC/workload federation for cloud secret managers.
- Scope tokens by repository, branch, environment, and audience.
- Never expose secrets in steps installing dependencies or running external code.
- Separate signing, publishing, and deployment identities.
- Never upload artifacts containing resolved secrets.
- Redact logs and protect build caches.
- Audit who modified secret references in pipelines.

References in pipelines are also a security dependency. Anyone authorized to modify a pipeline can switch a reference to another secret if the job identity has sufficient privileges.

## 22. IaC and secret references in infrastructure config

Terraform, Pulumi, CloudFormation, Helm, and IaC tools can reference secret providers. Distinguish read-only data sources, resources managing metadata, and resources capable of storing secret values.

Review:

- Does IaC state store secret values or only references?
- Does the provider mark a field as `sensitive` yet still write it into state?
- Does the state backend have encryption, access controls, and locking?
- Can plan output or debug logs display secrets?
- Are secret references rendered as plaintext into manifests?
- Who has permission to read state and modify data sources?
- Can workload identity/runtime resolution replace deploy-time fetching?

The `sensitive` attribute typically hides output in UIs/consoles without necessarily preventing values from being saved in state. Read provider semantics and protect state backends as sensitive data if secret values are present.

## 23. Local development and developer workstations

Developers need secrets to run applications locally, yet production references must not be used automatically on personal machines.

Measures:

- Provide dedicated dev secrets and synthetic data.
- Use developer identities with read-only permissions and narrow scopes.
- Never grant production credentials for routine local builds/tests.
- Store references in uncommitted local configs or via a developer portal.
- Never write secrets into committed `.env` files, shell history, or editor backups.
- Use secret manager CLIs with short-lived sessions where appropriate.
- Maintain procedures to revoke local credentials and handle lost laptops.
- Clearly distinguish local, test, staging, and production references.

Never share `.env` files containing secrets over chat or repositories. If a template config is needed, commit a template file containing only variable names and placeholders.

## 24. References in config services and databases

Some systems store secret references in databases or configuration services to allow changes without redeploying applications. This introduces another permission capable of redirecting secret resolution.

Review:

- Who is authorized to modify reference records?
- Do changes have approval/version history?
- Are references validated against schemas and allowlists?
- Do config caches retain old references after revocation?
- Can a tenant alter another tenant's references?
- Does the config update API authenticate actors and scopes?
- Do audits save before/after references and consumers?
- Is rollback to verified references available?

If a config service can modify runtime references, protect it like a control plane capable of indirectly granting privileges. Never let user-facing APIs write arbitrarily to secret references.

## 25. Caching, refresh, and stale references

Applications may cache secret values to reduce latency and provider dependency. Caching raises questions about lifetimes, rotation, revocation, and storage locations.

Design:

- Define TTLs and refresh strategies per secret type.
- Never cache longer than the allowed credential lifetime.
- Handle version/alias changes and invalidation.
- Avoid writing caches to disk unless necessary.
- If disk caching is needed, encrypt and restrict permissions/retention.
- Partition caches by workload and tenant.
- Never share cached values across distinct identities.
- Define clear behavior when providers time out or rate-limit.

Stale references and stale values are two distinct problems. A reference may point to the correct secret while the cache retains a rotated credential; or the cache is fresh while the reference points to the wrong resource. Monitor both resolved versions and cache age.

## 26. Provider outages, fallbacks, and availability

Secret managers can experience outages, throttling, DNS failures, or authorization failures. Workloads need deterministic behavior when unable to resolve secrets.

Principles:

- Identify which secrets are required for startup and which are only for optional features.
- Retry with backoff and jitter; avoid retry storms.
- Never fall back to another secret or another environment.
- Only use cached credentials within defined TTLs and policies.
- Never write secrets into temporary configs to work around outages.
- Distinguish authentication, authorization, not found, timeout, and provider unavailable errors.
- Alert on resolution failures and cache age.
- Maintain recovery runbooks and post-incident rotation procedures.

Fail closed does not mean every feature must halt immediately; determine behavior by impact. However, never automatically switch to broader credentials or credentials from another environment to preserve availability.

## 27. Secret reference injection and configuration tampering

Attackers can alter references in files, environments, databases, deployment manifests, CI variables, or remote configs. They may redirect an application to another service's secret or point to a spoofed provider/endpoint.

Mitigations:

- Protect sources of truth and branches containing configs.
- Review reference changes like IAM/resource access changes.
- Sign or verify integrity of config artifacts where appropriate.
- Enforce schema validation and provider/resource allowlists.
- Separate config writer permissions from secret reader permissions.
- Never allow clients/users to supply secret paths directly.
- Audit actor, commit, deployment, and resolved resource.
- Alert when references change environment, provider, or namespace.

A syntactically valid reference can still violate ownership. Validate relationships between workload, secret owner, purpose, and environment.

## 28. Logging, tracing, and error handling

Resolution flows can produce logs from applications, SDKs, sidecars, providers, and CI. Logs help troubleshooting but can expose secret values or sensitive metadata.

Recommended to log:

- Workload identity and application/environment.
- Appropriately normalized provider/resource identifier.
- Resolved version/stage.
- Timestamp, request ID, and allow/deny outcome.
- Cache hit/miss, refresh, and latency.
- Actor or change reference associated with config updates.
- Error category and provider request ID.

Never log secret values, tokens, private keys, full connection strings, or response bodies containing secrets. Avoid error messages echoing raw provider payloads. For sensitive references, partially hash or mask identifiers in centralized logs.

## 29. Auditing and change management

Audits must correlate reference modifications with secret resolution and usage.

Events to track:

- Secret reference create/update/delete.
- Provider, namespace, path, key, and version changes.
- Identity/role grants, revocations, and impersonation.
- Secret reads/accesses, denied accesses, and enumeration.
- Alias/stage moves and version rotations.
- External secret syncs and Kubernetes Secret updates.
- Config deployments, rollbacks, and emergency overrides.
- Secret manager policy, replication, and retention changes.
- Secret expirations, lease renewals, and revocations.

A production reference change should have an owner, purpose, ticket/approval, expected consumer, environment, rollback, and verification. Permission to modify a reference must not automatically include permission to read the secret value.

## 30. Inventory for secret references

The inventory should manage references and relationships among workloads, identities, providers, and secret owners. Never store secret values in the inventory.

| Field group | Suggested fields | Purpose |
|---|---|---|
| Identification | Reference ID, canonical path, provider | Identify reference |
| Secret | Secret name, key, version/stage | Identify resource |
| Ownership | Secret owner, consumer owner, contact | Assign accountability |
| Purpose | Database, API, signing, certificate | Explain business need |
| Environment | Account/project, namespace, region | Separate environments |
| Consumer | Application, job, Pod, pipeline | Identify where used |
| Identity | Workload principal, role, audience | Control permissions |
| Authorization | Allowed actions, resource scope | Verify least privilege |
| Resolution | Startup/runtime, SDK/agent/mount | Understand resolution flow |
| Lifecycle | Rotation, TTL, expiry, cache policy | Manage lifecycle |
| Reliability | Provider dependency, fallback, refresh | Assess availability |
| Governance | Approval, source config, audit reference | Trace changes |
| Sensitivity | Metadata classification, disclosure level | Limit visibility |
| Evidence | Last verified, observed_at, test date | Verify current state |

Example record:

```yaml
reference_id: orders-db-readonly
provider: approved-secret-manager
resource:
  path: platform/orders/prod/database/readonly
  key: password
  version_mode: provider-alias
consumer:
  application: orders-api
  environment: production
  owner: orders-platform
purpose: database_read_access
identity:
  principal: orders-api-workload
  auth_method: workload_identity
authorization:
  actions:
    - read
  scope: exact_secret_resource
resolution:
  mode: runtime_sdk
  cache_ttl_seconds: policy-defined
lifecycle:
  rotation_policy: managed
  review_date: recorded-in-evidence
governance:
  config_source: protected-deployment-config
  approval: required-for-reference-change
audit:
  provider_access_logging: enabled
```

Values are illustrative only. Never record secret values, tokens, private keys, or raw credentials in the inventory; store only references and required metadata.

## 31. Scoped secret reference testing

Testing must define the provider, reference, workload identity, environment, and permitted actions. Use canary secrets without real privileges or fixtures in a test vault.

Test plans should record:

- Providers/accounts/projects/namespaces in scope.
- Specific reference IDs and consumers.
- Workload identities and expected permissions.
- Environments and secret classifications.
- Read-only access or permitted test changes.
- Version/alias, cache TTL, and refresh behavior.
- Prohibition on reading/copying production secrets or out-of-scope secrets.
- Request rate, duration, and resolution count limits.
- Stop conditions, owners, rollbacks, and contacts.
- Audit references and how to store evidence without values.

Safe verification steps:

1. Reconcile references against inventory, owners, purposes, and environments.
2. Check parser/schema, canonicalization, and provider allowlists.
3. Verify workload identities and resource-level authorization.
4. Test denied access with out-of-scope identities using canary secrets.
5. Verify config writers cannot redirect references to out-of-policy resources.
6. Confirm secret values never appear in logs, command lines, artifacts, or caches.
7. Test rotation/alias refresh and stale version handling in test environments.
8. Test provider timeouts, throttling, and fallback behavior.
9. Verify file mount/environment permissions and consumer reloads.
10. Verify audits link actors, references, workloads, and versions.
11. After remediation, repeat tests and update the inventory.

Do not attempt to read out-of-scope production secrets, alter production aliases, or revoke real credentials in routine testing. Use provider sandboxes and unprivileged canary secrets.

## 32. Responding when a secret reference is altered or misresolved

When detecting that a workload read the wrong secret, a reference was modified, or an identity accessed an unusual resource, assess both the reference change and potential secret value exposure.

Procedure:

1. Identify reference, provider, resource, version, consumer, and timestamp.
2. Preserve config history, deployment records, provider audits, and identity logs.
3. Identify the actor that altered the reference and which workloads resolved it.
4. Prevent subsequent resolutions by rolling back config or disabling the reference per runbook.
5. Revoke/rotate secrets if values may have been accessed without authorization.
6. Revoke compromised tokens/sessions or identities.
7. Inspect logs, caches, environments, mounted files, artifacts, and downstream connections.
8. Determine which data or services could have been accessed with that credential.
9. Restore verified references and check provider-side authorization.
10. Rebuild/redeploy workloads if runtimes or hosts show signs of compromise.
11. Update inventory, policies, alerts, and review config writer permissions.

Do not merely revert the path to its old value if an attacker still controls the config source or alias. Address identities, write permissions, caches, and everywhere the secret value might have been copied.

## 33. Risk prioritization and management metrics

Prioritize based on secret sensitivity, workload permissions, consumer scope, ability to alter references, and behavior on provider errors.

| Factor | Assessment question |
|---|---|
| Sensitivity | Does the reference point to an ordinary password, signing key, or admin credential? |
| Scope | Can the workload read one exact secret or an entire namespace/vault? |
| Identity | Is the identity bound specifically to the workload and environment? |
| Config integrity | Who can edit the reference and are approvals/audits enforced? |
| Resolution | Are secrets fetched at deploy, startup, or runtime? |
| Version | Are version pinning/aliases and rotation behavior clearly defined? |
| Exposure | Can values appear in logs, env, files, caches, or artifacts? |
| Availability | How are provider outages, TTLs, and refreshes handled? |
| Tenant boundary | Can secrets of another tenant/environment be resolved? |
| Evidence | Are actor, reference, identity, and version traceable? |

Cases typically requiring high priority:

- Resolver identity has permission to read the entire vault or multiple tenants.
- Config editors can redirect references to signing/admin secrets.
- Dev/staging workloads can resolve production references.
- Secret values are injected into logs, command lines, or artifacts.
- Aliases can be changed without audit or approval.
- Long-lived credentials lack rotation or expiration.
- Caches retain revoked secrets beyond allowed TTLs.
- External secret integrations have unnecessary cluster-wide permissions.
- IaC state or deployment outputs contain secret values.

Metrics to track:

| Metric | Meaning |
|---|---|
| Percentage of references with owner, purpose, and consumer | Measures inventory coverage |
| Percentage of workloads using workload identity | Measures static credential reduction |
| Number of principals with read permissions broader than needed | Tracks overprivilege |
| Percentage of references bound to correct environment/tenant | Measures separation |
| Percentage of secrets with rotation/expiry policies | Measures lifecycle governance |
| Number of reference changes with approval and audit | Measures change control |
| Percentage of consumers refreshing within SLA after rotation | Measures rotation readiness |
| Number of secret values appearing in logs/artifacts | Detects exposure |
| Percentage of provider accesses linked to workload identities | Measures traceability |
| Time to revoke/rotate after an incident | Measures containment |

Each metric needs a defined scope, denominator, data source, and cadence. Do not measure security merely by the count of secrets inside a vault; evaluate resolution permissions, injection destinations, and consumer refresh mechanics.

## 34. Practical example: database credential reference for a service

A service `orders-api` needs a read-only password to access the production database. Initially, the password was stored in a `.env` file in the repository. The team moved the value into a secret manager and added a reference in the deployment config. During the next review, they found the resolver used a service identity with vault-wide read access, the reference used the alias `current`, and the application only read the secret at startup so it failed to receive new credentials after rotation.

| Observation | Risk | Remediation |
|---|---|---|
| Resolver identity reads entire vault | Config substitution can fetch secrets of other services | Restrict permissions to exact resource |
| Alias `current` lacks change alerts | Could be silently redirected | Approvals/audits and alerts on alias moves |
| Application resolves only at startup | Stale credentials continue to be used | Design controlled refresh/restart |
| Old `.env` remains in Git history | Credential may still be exposed | Rotate password and audit history/artifacts |
| Missing owner/reference inventory | Hard to identify consumers during rotation | Record owner, purpose, consumer, and review date |

The team revoked the old password, issued a new credential, restricted the workload identity to reading only the specific secret, switched to the runtime SDK, and added a refresh strategy and auditing. Staging tests confirmed other identities were denied, references could not be pointed to other services' secrets, and rotations took effect within target SLAs.

This example shows that moving secret values into a vault solves only part of the problem. References, identities, authorization, caches, and consumer lifecycles must be managed together.

## 35. Common mistakes

- **Treating references as secret values:** putting passwords in `secretRef` fields or committing plaintext.
- **Treating references as completely public:** exposing paths that disclose tenants, services, and environments.
- **Using one resolver identity system-wide:** increases blast radius and confused deputy risks.
- **Relying on paths to enforce permissions:** having `prod` in a name does not replace IAM policies.
- **Letting users control secret paths:** opens paths to reference substitution.
- **Using aliases without auditing:** makes it hard to know which version a workload actually used.
- **Pinning versions while forgetting rotation:** workloads keep using stale credentials.
- **Using `latest` without understanding caching:** replicas may receive differing versions.
- **Putting secrets in command lines or debug logs:** creates additional leakage points.
- **Treating Base64 as encryption:** Kubernetes Secrets need encryption at rest and RBAC.
- **Giving external secret stores unrestricted cluster-wide permissions:** widens cross-namespace access.
- **Assuming `sensitive` in IaC keeps values out of state:** state may still store secret values.
- **Not handling provider outages:** causes retry storms or fallbacks to wrong credentials.
- **Not updating consumer inventories:** rotation can cause service outages.
- **Fixing only the reference after an incident:** forgetting to rotate values and revoke exposed identities.

## 36. Secret reference management checklist

- [ ] Secret values are stored in a secret manager/vault or appropriate secret management mechanism.
- [ ] References and secret values are separated in schemas, documentation, and inventories.
- [ ] References have explicit canonical forms, providers, namespaces, paths, keys, and versions.
- [ ] References contain no secret values, tokens, or authentication credentials.
- [ ] Every reference has an owner, purpose, consumer, and environment.
- [ ] Workloads use dedicated identities or explicit trust boundaries.
- [ ] Authorization is scoped to minimal resources/keys and actions.
- [ ] Dev, staging, production, and tenants are separated by policy.
- [ ] Config writers cannot arbitrarily redirect references to out-of-scope resources.
- [ ] Parsers validate schemes, paths, keys, versions, and canonicalization.
- [ ] Version/alias strategies and rotation behaviors are defined.
- [ ] Consumers refresh or restart safely when secrets change.
- [ ] Dynamic credentials have TTL, renewal, and expiry handling.
- [ ] Environments, file mounts, sidecars, and caches have proper permissions and retention.
- [ ] Kubernetes Secrets are protected with RBAC and encryption at rest.
- [ ] External secret integrations have proper namespace/store scopes and identities.
- [ ] CI/CD and IaC do not leak secret values into logs, artifacts, or unprotected state.
- [ ] Provider outages, throttling, and fallbacks are tested.
- [ ] Audits cover reference changes, identities, resolutions, versions, and denied accesses.
- [ ] Secret values never appear in command lines, debug logs, or telemetry.
- [ ] Runbooks exist to revoke/rotate and identify consumers when references are wrong.
- [ ] Tests use provider sandboxes/canaries without reading out-of-scope production secrets.
- [ ] Inventories track evidence, review dates, exceptions, and lifecycle statuses.

A secret reference is a configuration component that determines which secrets a workload can access. When organizations standardize references, bind them to workload identities and resource-level authorization, control changes, versions, rotation, caching, and injection processes, secret managers can supply properly scoped credentials without turning configuration into a privilege bypass or secret leakage path.
