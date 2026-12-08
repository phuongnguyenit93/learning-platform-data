# Protecting Secrets

## 1. What Are Secrets in a DSL Ecosystem?

A secret is sensitive information used to authenticate, authorize, or protect a system and its data. Common examples include passwords, API keys, access tokens, refresh tokens, private keys, certificates, database credentials, signing keys, and encryption keys.

In a Domain-Specific Language (DSL) ecosystem, secrets may be used by compiler services, build workers, plugins, query engines, workflow runtimes, connectors, or deployment agents. A workflow may need credentials to call a payment service; a query engine needs a database identity to read data; a build pipeline needs a token to download private dependencies or sign artifacts.

Example configuration:

~~~text
connector paymentGateway {
    endpoint: "https://payments.example"
    credential: secretRef("payment-api-key")
}
~~~

Source declares only the secret's identifier. The actual value is fetched from a secret manager or trusted credential provider when needed. This avoids placing passwords or tokens directly in DSL source, repositories, and artifacts.

Secret protection is more than encrypting a config file. It spans the entire lifecycle: creation, storage, authorization, distribution, usage, logging, rotation, revocation, backup, and compromised-secret response.

## 2. Why Does a DSL Need Secret Protection?

A DSL often describes behavior that runs over data or invokes services. If secrets appear in source or are granted too broadly to the runtime, anyone able to read or edit the DSL can gain access to downstream systems.

Common risks:

- Developers committing API keys into repositories.
- Secrets printed in compiler diagnostics or runtime logs.
- Workflow state retaining tokens longer than necessary.
- IDE plugins reading all of a developer's environment variables.
- Build scripts obtaining release credentials during untrusted pull requests.
- Query connectors using database accounts with admin privileges.
- One tenant resolving secrets belonging to another tenant.
- Old secrets remaining valid after personnel or service changes.
- Artifacts embedding secret values resolved during build time.
- Backups or crash dumps accidentally storing credentials.

Secret protection reduces the impact of leaked source, logs, artifacts, or workspaces. It also limits damage if a component is compromised.

## 3. Classifying Secrets

Not all secrets serve the same purpose or carry the same risk. Classify them to determine storage, lifetime, usage permissions, and rotation procedures.

| Type | Purpose | Example |
|---|---|---|
| Password | Account authentication | Database password |
| API key | Calling APIs | Payment API key |
| Access token | Short-lived access | OAuth access token |
| Refresh token | Issuing new access tokens | OAuth refresh token |
| Private key | Signing or decryption | Artifact signing key |
| Certificate | Identity authentication | Client certificate |
| Encryption key | Encrypting data | Data encryption key |
| Signing secret | Signing requests or webhooks | HMAC secret |
| Connection credential | Connecting to backends | Database username/password |
| Recovery code | Restoring access | Backup authentication code |

Secrets can also be classified by scope:

- Developer secrets: used on individual workstations.
- Build secrets: used in CI to download dependencies or produce artifacts.
- Runtime secrets: used by services or workflows during execution.
- Deployment secrets: used to deploy or administer infrastructure.
- Tenant secrets: belonging to a customer or organization.
- Platform secrets: used for platform-wide administration.

Avoid sharing a single credential across multiple purposes when separate credentials can be issued. When a credential is compromised, the scope of revocation and replacement will be smaller.

## 4. Design Principles

A secret protection system should follow these principles:

1. Never write literal secret values directly into DSL source or repositories.
2. Store secrets in a secret manager or dedicated credential management system.
3. Grant secrets only to workloads that need them.
4. Use workload identities instead of shared credentials when supported by the platform.
5. Limit credential lifetimes and permission scopes.
6. Resolve secrets close to usage time and within the proper execution context.
7. Never write secrets into logs, traces, diagnostics, or error messages.
8. Never package secrets into artifacts, container images, or caches.
9. Support rotation and revocation without modifying source.
10. Audit creation, reading, modification, and revocation of secrets.
11. Separate secrets by environment and tenant.
12. Maintain an incident response process for exposed secrets.

The goal is to minimize the number of places where secret values are visible and minimize how long secrets persist in memory or systems.

## 5. Secret References in a DSL

A DSL should reference secrets using a structured identifier rather than holding raw values.

Example:

~~~text
connector inventory {
    endpoint: "https://inventory.example"
    credential: secretRef("inventory-reader")
}
~~~

A secret reference can be:

- A logical name in a secret manager.
- A URI with namespace and version.
- A platform-issued alias.
- A cloud secret service resource ID.
- A binding name declared in a deployment manifest.

A reference can be represented as:

~~~text
secret://production/payments/api-key
~~~

The exact format depends on the system. What matters is that the reference contains no credential and is resolved using an authorized identity.

### 5.1. A Reference Is Not Access Permission

Knowing a secret's name does not mean the caller is permitted to read it. The secret manager must authenticate the principal and check permissions on the secret resource.

If a user modifies the DSL to reference a different secret, the runtime must re-check permissions. Never treat successful source compilation as proof that the caller is authorized to use a secret.

### 5.2. Aliases and Versions

A reference can point to an alias such as `current` or a specific version. Aliases make rotation convenient because targets can switch without changing source. Version pinning is useful when reproducibility or tightly controlled rollouts are required.

A policy might:

- Use aliases for frequently rotated runtime credentials.
- Use fixed versions for artifact signing or strictly controlled processes.
- Record the actual resolved version in audit metadata without logging the secret value.

## 6. Secret Managers and Secure Stores

A secret manager is a service or component dedicated to managing secrets. It provides operations such as create, store, read, version, rotate, revoke, and audit.

A secret manager typically provides:

- Encrypted storage.
- Authentication and authorization.
- Secret versioning.
- Rotation workflows.
- Audit logs.
- Access policies.
- APIs or SDKs for workloads to retrieve secrets.
- Backup and recovery.

You can use cloud secret management services, internal vault systems, or the deployment platform's secret store. The choice depends on infrastructure, operational requirements, compliance, and identity integration.

### 6.1. Encryption at Rest

Secrets must be encrypted in storage. Encryption keys should be managed separately with proper access, rotation, and backup policies.

Encryption at rest does not stop a workload already granted read permission from accessing a secret. Therefore, authorization and auditing remain necessary.

### 6.2. Encryption in Transit

Secrets must travel over protected channels such as TLS. Clients must verify server identity and never disable certificate validation in production.

### 6.3. Access Policies

The secret manager needs per-secret or per-namespace policies. For example, a payment worker may read only the payment credentials for the production environment it serves.

Never grant all workers read access to the entire secret store simply for initial configuration convenience.

## 7. Workload Identity and Credential Issuance

Workload identity lets a service or worker prove its own identity to receive permissions. For example, a pod, virtual machine, or build runner can obtain an identity from the platform without storing a long-lived password in config files.

Conceptual flow:

~~~mermaid
flowchart TD
    A["DSL workflow"] --> B["Workflow runtime"]
    B --> C["Workload identity"]
    C --> D["Secret manager"]
    D --> E["Short-lived credential"]
    E --> F["External service"]
~~~

The runtime authenticates with the identity provider, the secret manager checks policy, and then issues the appropriate secret or token.

### 7.1. Least Privilege

Credentials should hold only necessary permissions:

- Read-only if only reads are required.
- Restricted to a single database/schema if possible.
- Restricted to a single API scope.
- Restricted to a single tenant or resource group.
- Restricted to a single environment.
- Restricted to a single operation type.

For example, a query engine reading reports should not use database administrator credentials. A workflow sending emails does not need permission to manage user accounts.

### 7.2. Short-Lived Credentials

Short-lived credentials reduce exposure window if leaked. The runtime can fetch a fresh token as the old one nears expiration.

Determine how refreshing works when a long-running workflow executes. Avoid storing long-lived access tokens inside workflow state if they can be re-acquired via workload identity.

### 7.3. Distinct Service Identities

Each service or workload group should have its own identity. If all workers share one credential, it is hard to tell which component accessed a secret, and revocation can have overly broad blast radius.

## 8. Resolving Secrets at Execution Time

Secrets should be resolved at runtime when the workload actually needs to use them. The compiler can validate references syntactically or against a schema, yet should not fetch secret values to embed in outputs.

A typical flow:

1. Parser reads the secret reference.
2. Semantic validation confirms the reference format is valid.
3. Deployment binding identifies the secret resource for the environment.
4. Runtime authenticates workload identity.
5. Secret manager checks policy.
6. Runtime receives the credential or token.
7. Connector uses the credential to call the service.
8. Runtime clears or releases temporary copies once no longer needed.
9. Audit records principal, secret ID, version, and access timestamp.

### 8.1. Compile Time vs. Runtime

Never resolve runtime secrets during compilation. If the compiler fetches a secret and writes it into generated source or bytecode, the artifact will contain sensitive data and may be distributed more widely than the original permission scope.

Builds may need secrets to download private dependencies or sign artifacts. These are separate build secrets, supplied only during the corresponding CI step and never placed into artifact outputs.

### 8.2. Per-Environment Bindings

The same DSL source may run in development, staging, and production:

~~~yaml
bindings:
  payment-api-key:
    development: secret://dev/payment/key
    staging: secret://staging/payment/key
    production: secret://prod/payment/key
~~~

Bindings must be managed by deployment configurations with appropriate permissions. Source should not unilaterally pick production secrets when running in development.

## 9. Scope and Tenant Isolation

In multi-tenant systems, one tenant's secrets must never be resolved by another tenant's workload.

A policy might constrain:

~~~text
allow secret.read
when
    principal.tenantId == secret.tenantId
    and principal.workload == secret.allowedWorkload
~~~

Tenant context must come from authenticated identity, not directly from query parameters or client-submitted fields.

### 9.1. Namespaces

Secrets should be organized by application, environment, and tenant:

~~~text
tenant-a/production/payment-api
tenant-b/production/payment-api
platform/production/artifact-signing
~~~

Namespace naming aids organization and governance, yet does not replace authorization. The secret manager must still check resource permissions.

### 9.2. Shared Workers

If a worker handles jobs for multiple tenants, it must receive a context restricted to each job. Never load all tenant secrets into worker memory and manually select based on input.

Short-lived tokens or delegated capabilities can be used to allow reading only the required secrets for the tenant currently being processed.

## 10. Secrets in Source Code and Repositories

Never write literal secrets in a DSL:

~~~text
connector database {
    username: "report_user"
    password: "real-password-value"
}
~~~

Instead:

~~~text
connector database {
    credential: secretRef("reporting-db-credential")
}
~~~

Practices:

- Never commit passwords, tokens, or private keys.
- Use secret references in source and configs.
- Add local secret files to appropriate ignore rules.
- Provide example files containing placeholders only.
- Use pre-commit or repository scanning to detect secrets.
- Never assume a file deleted from the working tree has vanished from Git history.

### 10.1. If a Secret Has Been Committed

Deleting the secret from the latest file is insufficient because the value may remain in commit history, forks, clones, build logs, or artifacts.

You must:

1. Revoke or rotate the credential immediately.
2. Identify where the secret was used and its permission scope.
3. Inspect audit logs for anomalous access.
4. Scrub repository history if required by policy.
5. Delete or replace artifacts containing the secret.
6. Update secret bindings and verify the service operates properly.
7. Document the incident and root cause.

Prioritize credential revocation because you cannot guarantee all historical copies have been erased.

## 11. Secrets in Generated Code and Artifacts

Compilers, code generators, and packagers must not accidentally embed resolved secrets into outputs.

Places to inspect:

- Generated source.
- Bytecode constant pools.
- Build metadata.
- Container image layers.
- Archive manifests.
- Debug symbols.
- Documentation samples.
- Error reports.

Artifacts should contain references or binding keys, never credential values. If a tool needs a secret during build, ensure the secret never appears in outputs, caches, or build logs.

### 11.1. Build Caches

Do not include literal secrets in cache keys if cache keys can be shared or observed. Nor should outputs containing secrets be cached.

If build output depends on a credential, redesign so the credential only authorizes dependency access and does not alter artifact contents. When unavoidable, isolate caches by security context with explicit policies.

### 11.2. Container Images

Never pass secrets through Dockerfile build arguments or store them in image layers where the build mechanism makes values retrievable. Use secret mounts or ephemeral credential mechanisms provided by the build platform.

The final image should contain only application artifacts and non-sensitive configuration.

## 12. Secrets in Workflow State and Event History

Workflow engines may persist inputs, outputs, retry states, and event histories to recover after restarts. If an activity output contains a token or password, the secret may persist longer than needed.

Principles:

- Do not place secrets into workflow variables if needed only within one activity.
- Do not persist access tokens in event history if they can be refreshed.
- Store secret references or credential handles instead of raw values.
- Mask sensitive fields in workflow inspection UIs.
- Restrict read permissions on history and execution payloads.
- Define retention and deletion policies.

Example:

~~~text
step callPartner {
    with credential = secretRef("partner-api")
    call partnerApi.submit(request)
}
~~~

The runtime can resolve the credential scoped to the activity without placing the value into persisted workflow state.

### 12.1. Replay

Workflow replay should not need to recover old secrets from event history. If a service call must be re-executed, the runtime should resolve current credentials according to policy and workflow version.

However, a new credential may have different permissions or semantics than the old one. Determine whether replay uses current bindings or snapshotted bindings, and check authorization before causing side effects.

## 13. Secrets in Logs, Traces, and Diagnostics

Secrets can leak through:

- Compiler error messages.
- Runtime exceptions.
- HTTP request/response logging.
- Debugger variable inspection.
- Workflow history viewers.
- Trace attributes.
- Crash dumps.
- Shell command output.
- Support bundles.

Principles:

1. Never log secret values.
2. Mask sensitive headers and fields in HTTP clients.
3. Never place tokens in exception messages.
4. Redact query parameters or workflow inputs before logging.
5. Restrict read access to traces and crash dumps.
6. Enforce retention policies and auditing on log stores.
7. Test redaction across libraries and connectors too.

Example safe log:

~~~text
secret_access:
  secret_id: production/payment-api
  version: 12
  principal: payment-worker
  result: allowed
  request_id: req-812
~~~

This log records access metadata without logging the secret value.

### 13.1. Masking and Redaction

Masking replaces part of a value for display, whereas redaction completely removes sensitive fields. For tokens and private keys, full redaction is usually preferred.

Do not rely solely on field names like `password` or `token`. Secrets can appear in URLs, query strings, nested JSON, stack traces, or custom headers. Redaction must be enforced at boundaries and tested using synthetic data with recognizable markers.

## 14. Secrets in IDEs and Developer Workstations

IDE plugins and language servers may run with developer user privileges. They can read workspaces, environments, processes, and configuration files.

Risks:

- Extensions reading files containing credentials.
- Debuggers displaying secrets in variable views.
- Language servers sending source or configs to unapproved services.
- Terminal tasks printing tokens to output.
- Local caches storing unencrypted credentials.
- Plugin telemetry collecting sensitive contents.

Controls:

- Restrict which extensions can be installed.
- Separate secrets from workspace source.
- Use OS credential stores or secret managers.
- Keep secrets out of cloud-synced editor settings.
- Mask debugger variables per schema.
- Control telemetry and support bundles.
- Restrict language servers to reading only needed files.
- Clear local credentials on logout or device revocation.

Developer workstations host many tools with broad access. Never assume every extension is trustworthy just because it is installed in the IDE.

## 15. Secrets in CI/CD

CI pipelines may need secrets to download private dependencies, access registries, sign artifacts, or deploy. These secrets are typically high-value and must be tightly restricted.

### 15.1. Per-Job Secret Scoping

Only jobs needing a secret should receive it. Jobs linting or parsing source do not need deployment credentials.

### 15.2. Untrusted Pull Requests

Builds from forks or unreviewed pull requests must not receive release secrets. A malicious script could print the environment or exfiltrate tokens.

### 15.3. Output Masking

CI should mask secrets in logs, yet masking does not replace avoiding printing secrets. Encoding or transforming values can defeat masking.

### 15.4. Short-Lived Tokens

Prefer short-lived tokens with restricted audiences over long-lived access keys. If the platform supports workload identity federation, use it to avoid storing static credentials in CI.

### 15.5. Signing Keys

Private signing keys should not be downloaded and stored on runners when a signing service or hardware-backed key can be used. The pipeline sends only the artifact digest to an authorized signing service.

## 16. Rotation

Rotation is the process of replacing a secret with a new value on a schedule or on demand. Rotation limits the window during which an exposed credential can be used.

A rotation workflow:

1. Create a new credential in the target system.
2. Store the new credential in the secret manager.
3. Update the alias or binding.
4. Transition workloads to the new credential.
5. Verify operation and audit.
6. Revoke the old credential.
7. Monitor for errors from clients still using the old value.

Alias example:

~~~text
secretRef("payment-api-key/current")
~~~

When the alias switches from version 11 to 12, source needs no changes. The runtime can pick up the new version on the next resolution.

### 16.1. Overlap Period

Some services allow two credentials to be valid simultaneously for a short window. Overlap enables safe rollout:

- Create the new credential.
- Deploy workloads using the new credential.
- Confirm no requests arrive from the old credential.
- Revoke the old credential.

Never let overlap periods last indefinitely. Record an explicit end time and check for clients still using the old credential.

### 16.2. Automated Rotation

Automated rotation reduces manual effort but must address:

- Are the secret manager and target service synchronized?
- How do workloads refresh credentials?
- Do connection pools need to be recreated?
- Are in-flight requests affected?
- If rotation fails, how does rollback work?
- Are there alerts when credentials near expiration?

## 17. Revocation and Handling Compromised Credentials

Revocation withdraws permission to use a secret. It must be performed when a credential is exposed, a user leaves the organization, a service is decommissioned, or permissions are no longer required.

An incident response may include:

1. Identify secret ID, version, and permission scope.
2. Revoke or disable the credential in the target system.
3. Rotate related secrets.
4. Revoke active tokens/sessions if needed.
5. Locate workloads and artifacts that used the secret.
6. Inspect audit logs and anomalous activity.
7. Delete or replace affected artifacts, caches, and configs.
8. Update bindings and verify services.
9. Document the incident, root cause, and preventive measures.

If a secret is leaked in a repository, log, or artifact, assume anyone with read access to those copies may have seen the value. Deleting the visible copy does not substitute for revocation.

## 18. Secret Caching and Memory Lifetime

Reading secrets from a manager on every request can increase latency and load. Caching improves performance yet creates a window where an old secret continues to be used after rotation or revocation.

Determine:

- Is the cache at the process, worker, or connector level?
- How long is the TTL?
- Is there proactive refresh before expiry?
- How does invalidation work upon revocation?
- Are caches isolated by tenant and identity?
- Can secrets be written to disk or snapshots?

For sensitive credentials, caches should have short TTLs and be protected in memory. If the secret manager supports notifications or version checks, the runtime can update early on rotation.

### 18.1. In-Memory Handling

Languages and runtimes may allocate multiple string copies on the heap. It is not always possible to reliably wipe every copy immediately, especially with immutable strings.

Exposure can be reduced by:

- Keeping secrets in short scopes.
- Avoiding unnecessary copies.
- Not retaining secrets in long-lived shared objects.
- Restricting heap dumps and core dumps.
- Using credential provider APIs instead of passing raw secrets across layers.
- Zeroing mutable buffers when supported by the platform.

Do not claim absolute memory zeroization if the runtime does not guarantee it.

## 19. Secrets and Cache/Build Artifacts

Secrets must not appear in:

- Build caches.
- Compiler intermediate outputs.
- Container layers.
- Package archives.
- Generated documentation.
- Test reports.
- Crash dumps.
- CI artifacts.

If a build step needs a secret to access a registry, the secret should exist only in that step's environment and not be inherited by unprivileged child processes.

Cache keys must also omit literal secrets. If caches must be partitioned by credential scope, use non-sensitive identity or scope IDs instead of token values.

## 20. Per-Environment Authorization

Development, staging, and production should have separate secrets:

| Environment | Example credential | Permissions |
|---|---|---|
| Development | Sandbox API key | Synthetic data |
| Staging | Test service credential | Testing environment |
| Production | Live API credential | Approved production workloads only |

Do not copy production secrets to developer machines for debugging convenience. To reproduce bugs, prefer synthetic data and narrowly scoped test credentials.

Deployment manifests should reference secrets via environment bindings. The runtime must verify environment identity before resolving.

## 21. Secrets and Policy-as-Code

A DSL can declare secret bindings or policies, yet authority to read secrets must be governed separately.

Example policy:

~~~text
policy paymentWorkerSecretAccess {
    allow secret.read("production/payment-api")
    when principal.workload == "payment-worker"
      and principal.environment == "production"
}
~~~

Policies should:

- Have an owner and version.
- Be reviewed before enforcement.
- Have tests for both permit and deny.
- Enforce least privilege.
- Be audited on change.
- Never allow a workload to grant permissions to itself.

If a policy compiler emits policy artifacts, those artifacts must be integrity-verified and deployed through an authorized process.

## 22. Secrets in Connectors and External Services

Connectors are where secrets are commonly used to call databases, APIs, or message brokers.

A connector contract should declare:

- Supported credential types.
- Secret reference or identity provider.
- Required scopes.
- Credential lifetime.
- Refresh mechanism.
- Authentication failure handling.
- Headers or fields to redact.

Example:

~~~text
connector analyticsDatabase {
    endpoint: config("analytics.endpoint")
    authentication: workloadIdentity()
    requiredScope: "analytics.read"
    connectionTimeout: 3 seconds
}
~~~

If the backend supports workload identity, static passwords may not be needed at all. If a credential is required, fetch it through a secret provider and keep it out of query text.

## 23. Secrets and Backup/Disaster Recovery

Secret manager backups require protection equivalent to the primary system. If backups are unencrypted or have overly broad read access, they become a major leak vector.

Determine:

- Which key encrypts the backups?
- Who is authorized to restore?
- How are encryption keys backed up and recovered?
- How long is secret version history retained?
- Upon restore, could revoked secrets be accidentally resurrected?
- Are restore operations audited?

Disaster recovery must balance recoverability against not reviving revoked credentials. A restore procedure may need reconciliation with current credential states at target systems.

## 24. Secret Scanning and Prevention

Secret scanning searches for credential-like values in source, commits, artifacts, or logs.

Integrations can include:

- Pre-commit scanners.
- Repository push protection.
- CI secret scans.
- Container/image scans.
- Artifact scans.
- Log scanning.
- Periodic scans of repository history.

Scanners can produce false positives and do not recognize every secret format. Therefore, maintain a triage process and never treat a clean scan as absolute proof of no secrets.

### 24.1. Test Markers

In tests, use a fake value with a distinct marker to verify redaction:

~~~text
TEST_SECRET_MARKER_9f4a2
~~~

Run it through compiler errors, runtime exceptions, traces, and CI logs; verify the marker never appears in stored output.

Never use real credentials to test masking.

## 25. Testing Secret Protection

Testing layers may include:

### 25.1. Source Scanning Tests

Verify source and generated files contain no literal secrets or forbidden credential patterns.

### 25.2. Authorization Tests

Unauthorized principals must be denied when resolving secrets. Test modifying references inside the DSL as well.

### 25.3. Tenant Isolation Tests

Tenant A workloads must not resolve tenant B secrets via aliases, paths, caches, or connectors.

### 25.4. Log Redaction Tests

Pass test markers through error, debug, HTTP logging, trace, and workflow history paths. Confirm markers are never persisted.

### 25.5. Rotation Tests

Switch an alias to a new version and verify workloads transition to the new credential; verify the old credential is revoked on schedule.

### 25.6. Revocation Tests

Revoke a credential and verify new requests can no longer use it, including through caches after the published invalidation window.

### 25.7. Artifact Inspection

Scan generated source, bytecode, packages, image layers, and build caches using fake secret markers.

### 25.8. CI Isolation Tests

Verify untrusted pull requests receive no release secrets and logs do not print environment credentials.

### 25.9. Recovery Tests

Restore backups in a test environment and confirm revoked credentials are not unintentionally reactivated.

## 26. Common Design Mistakes

### Writing Secrets Directly in the DSL

Source control and code reviews become credential stores. Use secret references and a secret manager.

### Treating References as Authorization

Callers change the secret name to attempt reading another resource. Check permissions in the secret manager on every resolution.

### Sharing Credentials Across Workloads

Hard to trace and revoke. Issue separate identities and credentials per service, environment, and tenant.

### Resolving Secrets at Compile Time

Values can be embedded in artifacts or caches. Resolve runtime secrets when the workload actually needs them.

### Writing Tokens into Workflow History

Secrets persist longer than needed and can leak via UIs or backups. Store references or handles.

### Relying Only on Default Log Masking

Custom connectors or exceptions can print secrets differently. Test redaction across all output paths.

### Rotating Without Revoking Old Credentials

Two credentials remain valid indefinitely. Enforce explicit overlap periods and revocation deadlines.

### Caching Secrets Too Long

Old credentials continue to work after revocation. Use short TTLs, refresh, and controlled invalidation.

### Passing Secrets via Container Build Arguments

Values can remain in layers or build metadata. Use secret mounts or workload identity.

### Granting Production Secrets to All CI Jobs

Untrusted scripts can extract credentials. Scope secrets per job and only for approved pipelines.

### Assuming File Deletion Resolves Leaked Secrets

Git history, forks, logs, and artifacts may still retain the value. Revoke/rotate first, then scrub copies.

## 27. Secret Management Process for a DSL

An operational process may include:

1. **Inventory secrets.** List credentials by application, environment, tenant, and owner.
2. **Classify.** Determine purpose, sensitivity, permissions, and lifetime.
3. **Select a secret manager.** Use a store with encryption, policies, versioning, and auditing.
4. **Design references.** Source holds only aliases or resource IDs.
5. **Assign workload identities.** Each service gets a distinct identity and minimal permissions.
6. **Resolve at runtime.** Fetch credentials close to usage time.
7. **Protect intermediate data.** Keep secrets out of artifacts, state, caches, and logs.
8. **Establish rotation.** Define schedules, overlap periods, and old-credential revocation.
9. **Establish revocation.** Maintain an emergency procedure for exposed secrets.
10. **Audit.** Record who read or modified secrets without recording values.
11. **Scan and test.** Scan repositories, artifacts, images, and logs.
12. **Review periodically.** Confirm owners, permissions, and whether credentials are still needed.

Every secret should have an owner, purpose, scope, expiry/rotation policy, and incident contact. Ownerless secrets or those without clear purpose should be investigated and safely removed.

## 28. End-to-End Example: Workflow Calling a Payment Service

Suppose a DSL workflow needs to call a payment API in production.

Workflow:

~~~text
workflow capturePayment {
    step charge {
        call paymentGateway.charge(
            orderId,
            amount,
            idempotencyKey = workflow.id
        )
    }
}
~~~

Connector binding:

~~~yaml
connector: paymentGateway
endpoint: https://payments.example
authentication:
  type: secretReference
  secretId: production/payments/api-key
~~~

Policy:

~~~text
allow secret.read("production/payments/api-key")
when principal.workload == "payment-worker"
  and principal.environment == "production"
~~~

Execution flow:

1. The workflow artifact is verified before loading.
2. The worker receives the job and workload identity from the platform.
3. The runtime verifies identity and tenant context.
4. The connector asks the secret manager to resolve the secret reference.
5. The secret manager checks policy and issues the current credential.
6. The connector calls the payment API over TLS.
7. The runtime does not write the credential into workflow state or logs.
8. Audit logs record secret ID, version, principal, and request ID.
9. On rotation, the alias moves to the new version and the worker refreshes the credential.
10. The old credential is revoked after the overlap period.

If the token is exposed, operators revoke the credential, inspect audit logs, create a new version, and verify workers have switched to the new credential. The workflow source does not need to contain or change the secret value.

## 29. Design Checklist Questions

**Inventory and Ownership**

- Which secrets are used by the compiler, build, runtime, and connectors?
- Who is the owner and what purpose does each secret serve?
- Are any credentials shared across environments or tenants?

**Storage and Access**

- Where are secrets stored and how are they encrypted?
- How is workload identity verified?
- Are least privilege and short-lived credentials enforced?
- Can a caller alter a reference to access a different secret?

**Lifecycle**

- Does rotation happen on a schedule or per event?
- When are old credentials revoked?
- Is there an emergency procedure if a secret leaks?
- Can backup restores resurrect revoked secrets?

**Exposure**

- Can secrets appear in source, artifacts, caches, or workflow history?
- Do compilers, connectors, and CI logs apply redaction?
- Do debuggers, traces, and crash dumps contain credentials?

**Verification**

- Are secret scanning and marker-based redaction tests in place?
- Are tenant isolation and authorization tested?
- Are rotation, revocation, and recovery tested?

## 30. Conclusion

Protecting secrets in a DSL ecosystem means managing the full credential lifecycle from creation through revocation. DSL source should reference secrets by identifier; the secret manager handles storage, versioning, authorization, and auditing; the runtime uses workload identity to resolve appropriately scoped credentials close to usage time.

Secrets must be separated by environment, tenant, and workload; granted minimal permissions; favor short-lived credentials; and never appear in generated artifacts, workflow history, caches, logs, or CI outputs. Rotation and revocation must have explicit processes, including handling existing copies when a secret leaks.

A secure design combines secret references, workload identity, a secret manager, least privilege, redaction, scanning, auditing, and testing. When these controls are enforced at the proper trust boundaries, a DSL can call services and process required data without turning source code or artifacts into credential stores.
