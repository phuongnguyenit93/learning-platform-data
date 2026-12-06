# GitOps Model

## Managing Secrets Outside Public Repository Content

GitOps uses Git as the declarative source for a system's desired state. Manifests, policies, and deployment configurations are reviewed, versioned, and synchronized into target environments by a controller. This creates a clear change history, yet imposes a critical requirement: repositories may be read by many people, pipelines, and tools, so plaintext secret values must never be placed in public or shared repository content.

Secrets—such as database passwords, API tokens, private keys, certificate private keys, signing keys, and cloud account credentials—can grant access to systems or sensitive data. If a secret is committed to Git, deleting the line or file in a later commit does not remove copies from commit history, clones, forks, caches, or previously built artifacts. Any exposed secret must be treated as compromised and revoked or rotated.

Secret management in GitOps must separate declarations from secret values. Git stores reference names, metadata, policies, and required configuration; a secret manager or controlled encryption mechanism holds the actual values. Controllers or workloads obtain secrets using authorized identities, at the right time, and with the narrowest scope.

### 1. Secrets Differ from Ordinary Configuration

Not every configuration value is a secret. Distinguishing them properly helps determine storage and access controls:

| Data type | Examples | Appropriate management approach |
|---|---|---|
| Public configuration | Log level, port, non-sensitive feature defaults | Git, ConfigMaps, or configuration systems |
| Routing information | Service name, internal endpoint, region | Git subject to information classification policy |
| Authentication secrets | Database password, API token, client secret | Secret manager, workload identity, or encrypted secrets |
| Cryptographic keys | Private keys, signing keys, encryption keys | KMS/HSM or dedicated key management system |
| Certificates | Certificate chain and private key | Certificate manager/secret manager; public certificates may be classified separately |
| Ephemeral credentials | Short-lived access tokens, session credentials | Dynamic issuance or federation, avoiding long-lived storage |

An internal endpoint is not necessarily a secret, though it may still be restricted under organizational disclosure policies. Conversely, a token that looks like a random string is still a secret if it grants access.

When classifying data, evaluate the capabilities it grants a holder: reading data, modifying resources, impersonating services, signing artifacts, or decrypting data. Broader permissions and longer lifetimes demand stricter protection, auditing, and rotation.

### 2. Why Shouldn't Plaintext Secrets Be Stored in Git?

Git is designed to preserve change history. A secret can persist in many places even after the current file is edited:

- Older commits and unmerged branches.
- Release tags and repository mirrors.
- Forks or clones on developer workstations.
- Pull request diffs, CI logs, and artifacts.
- Caches, backups, and review-system replicas.
- Images or packages built from files containing the secret.

Deleting a secret line from a new version only prevents it from appearing in current content. It does not revoke the credential on target systems or erase historical copies.

Never commit plaintext secrets in:

- YAML/JSON manifests, Helm values, or Kustomize overlays.
- Dockerfiles, build arguments, or image layers.
- Terraform variable files, state files, or unprotected plans.
- Pipeline definitions, shell scripts, and test fixtures.
- Documentation, issues, pull requests, or chat logs.
- `.env` files if those files are tracked or bundled into artifacts.

Adding paths to `.gitignore` is a helpful precaution, yet it does not protect files already tracked by Git, prevent secrets from appearing in logs, or replace secret scanning.

### 3. The GitOps Pattern: Git Holds References, Secret Store Holds Values

A common pattern is declaring a resource in Git that references an external secret. A controller running in the cluster or deployment environment uses workload identity to authenticate to the secret provider, fetches the value, and supplies it to the workload.

Conceptual flow:

~~~mermaid
flowchart TD
    A["Git repository: manifest + secret reference"] --> B["GitOps controller"]
    B --> C["Apply ExternalSecret / SecretProviderClass"]
    C --> D["Secret controller or CSI driver"]
    D --> E["Workload identity / federation"]
    E --> F["External secret manager"]
    F --> D
    D --> G["Supply secret to workload"]
    G --> H["Application uses credential"]
    F --> I["Audit, versioning, and rotation"]
    I --> D
~~~

Git stores metadata such as secret names, keys or paths, namespaces, refresh policies, and target workloads. Actual values reside in the secret manager. Retrieval must be scoped by service identity and resource boundaries.

Some systems sync values into Kubernetes Secrets; others mount secrets directly as files via a CSI driver or agent. Either way, trace where the secret appears in memory, filesystems, etcd, process environments, and logs to apply appropriate controls.

### 4. Common Secret Provisioning Patterns

There are several ways to connect GitOps with secret management systems:

| Pattern | How it works | Key considerations |
|---|---|---|
| External secret controller | Custom resource references a secret provider; controller fetches values and creates/updates a Kubernetes Secret | Values may be stored in etcd; requires encryption at rest and RBAC |
| Secrets Store CSI Driver | CSI driver mounts secrets from the provider into Pod filesystems | If syncing to Kubernetes Secrets is enabled, values are still stored in etcd |
| Agent/sidecar | Agent authenticates to the secret manager and writes or serves secrets to the app | Requires lifecycle, permission, resource, and refresh management |
| Runtime API retrieval | Application fetches secrets directly using workload identity at startup or runtime | Application must handle caching, refresh, timeouts, and provider outages |
| Encrypted secrets in Git | Values are encrypted before commit; controller or pipeline decrypts with an out-of-repo key | Ciphertext remains in Git; private/decryption keys must be protected separately |

No pattern is automatically secure merely by adopting a specific tool. Verify where plaintext values are decrypted, who can read them, how rotation propagates, and how logs are handled.

### 5. External Secret Controllers and Secret References

With an external secret controller, the repository stores a custom resource describing the secret to fetch. The controller uses a `SecretStore` or `ClusterSecretStore` to determine the provider and authentication method.

Illustrative example with External Secrets Operator:

~~~yaml
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: orders-api-database
  namespace: production
spec:
  refreshInterval: 1h
  secretStoreRef:
    name: production-secret-store
    kind: SecretStore
  target:
    name: orders-api-database
    creationPolicy: Owner
  data:
    - secretKey: username
      remoteRef:
        key: production/orders-api/database
        property: username
    - secretKey: password
      remoteRef:
        key: production/orders-api/database
        property: password
~~~

This illustrates one API version of External Secrets Operator; use the `apiVersion` and fields matching the version installed in your cluster. The file contains only the secret name and remote path/property—never the actual username or password.

`SecretStore` must define the provider and access identity. Prefer workload identity, cloud identity federation, or equivalent mechanisms over storing a long-lived access key in another Secret for the controller to read. If a bootstrap credential is unavoidable, minimize permissions, store it in a protected location, and plan to replace it.

Controllers can refresh secrets periodically or per provider policy. Understand refresh behavior, error reporting, and behavior when the secret provider is unreachable. Never assume every provider update immediately propagates into every running Pod.

### 6. Secrets Store CSI Driver and Direct Mounting

The Secrets Store CSI Driver lets Pods mount secrets directly from a provider into a volume. Applications read secrets from files in the container rather than requiring values committed or declared directly in manifests.

Benefits can include:

- No need to create a Kubernetes Secret when using volume mounts alone.
- Secrets can be updated via rotation mechanisms supported by the driver/provider.
- Applications can read the file and reload when contents change, if designed to do so.
- Access permissions can bind to workload identity and `SecretProviderClass`.

If syncing secrets into Kubernetes Secrets is enabled, values are stored in the Kubernetes API/etcd and must be protected like any other Kubernetes Secret. Distinguish mount-only mode from sync mode.

An updated volume does not guarantee an application automatically picks up new values. Applications may read files only once at startup; in that case, reload signals, watchers, or rollout restarts are needed. Verify exact driver, provider, and runtime behavior.

### 7. Encrypted Secrets in Git: SOPS and Sealed Secrets

Some organizations want both manifests and ciphertext in the same repository to review secret reference/version changes via Git. Encryption tools like SOPS or Sealed Secrets can be used, provided security boundaries are understood.

**SOPS** encrypts selected values within YAML, JSON, ENV, or supported formats. Decryption keys can be managed via cloud KMS, `age`, or PGP. The repository stores ciphertext; decryption permissions are restricted to authorized pipelines/controllers or users.

**Sealed Secrets** uses the controller's public key to encrypt a Kubernetes Secret into a `SealedSecret` safe to commit. Only the controller holding the corresponding private key can decrypt it. The controller's private key must be backed up and protected; losing the key can render historical ciphertext undecryptable.

General principles:

- Only ciphertext enters Git; never commit plaintext or decrypted temporary files.
- Decryption/private keys must reside outside the repository under separate RBAC.
- Decryption workflows must never print plaintext into logs or public artifacts.
- Audit who can trigger pipelines/controllers with decryption capability.
- Manage encryption key rotation and historical data decryption needs.
- Account for forks, clones, and ciphertext copies under security policies.

Encrypting secrets in Git protects values at rest in the repo, yet does not turn Git into a secret manager. It does not inherently provide credential rotation, runtime secret usage auditing, or dynamic credential issuance. When secrets rotate frequently or serve many workloads, an external secret manager may fit better.

### 8. Choosing a Secret Management Pattern

The choice depends on operational and architectural requirements:

| Criterion | External secret manager | Encrypted secret in Git |
|---|---|---|
| Primary value storage | External provider | Ciphertext in Git, keys outside Git |
| Rotation | Can leverage provider versioning/rotation | Usually requires encrypting and committing new ciphertext or custom workflows |
| Runtime access | Controller, CSI, agent, or app fetches secret | Controller/pipeline decrypts and provisions |
| Access audit | Provider typically logs API access and identity | Requires combining Git, KMS, and controller audits |
| Offline/air-gapped | Depends on provider reachability | Can fit if internal key management suffices |
| Bootstrap | Needs identity and provider access setup | Needs decryption key/controller setup |
| Primary risks | Provider access credentials, controller privileges, runtime plaintext | Compromised decryption key, plaintext in pipelines, or mismanaged ciphertext |

An organization can combine both: Git holds `ExternalSecret` references; the provider stores values; SOPS encrypts certain sensitive configs requiring versioning. Avoid having multiple systems own the same secret without synchronization rules.

### 9. Workload Identity and Authentication Without Long-Lived Keys

Controllers or applications need an identity to read secrets. If that identity is granted via static access keys stored in the cluster, the system merely creates another bootstrap secret to protect.

Workload identity lets workloads prove identity to cloud providers or secret managers without storing long-lived credentials in manifests. Mechanisms include:

- Kubernetes service accounts bound to cloud IAM roles.
- OIDC federation between the cluster and cloud identity providers.
- Platform managed identities.
- Vault Kubernetes auth or equivalent workload authentication methods.
- Automatically issued and rotated certificate/mTLS identities.

An identity configuration should restrict:

- Specific service accounts or workloads permitted to authenticate.
- Accepted namespaces, clusters, audiences, and subject claims.
- Secret paths/resource scopes the identity may read.
- Token lifetimes and renewal behavior.
- Network/TLS conditions when calling the provider.

Never grant every Pod in a cluster permission to read all secrets. If one workload is compromised, blast radius must be limited to the secrets that workload genuinely needs.

### 10. Secure Bootstrapping Workflow

GitOps controllers and secret controllers need initial permissions to start up. This is the bootstrap problem: how to provide initial credentials without putting them in Git?

A possible workflow:

1. Administrators or platform automation create an identity for the controller/cluster in the identity provider.
2. Configure trust relationships, audiences, and subjects so only authorized workloads receive tokens.
3. Grant least-privilege read permissions to the right secret paths or namespaces.
4. Install the secret controller/CSI driver from verified artifacts.
5. Create `SecretStore` or `SecretProviderClass` referencing the identity and provider.
6. Test with a non-sensitive test secret or narrowly scoped test secret.
7. Verify the controller reads the secret, the workload receives the right value, and audit logs record the right identity.
8. Remove temporary bootstrap credentials or revoke unneeded permissions.

If an initial credential must be used, provision it via a controlled channel, set a short expiration, and rotate it immediately once identity federation works. Never put bootstrap credentials in the repository just to initialize the secret controller itself.

### 11. Delivering Secrets to Applications

Once a secret is retrieved from the provider, there are several ways to expose it to workloads:

**File mount:** the secret appears as a file inside a volume. This often fits private keys, certificates, database credentials, or apps supporting file reads. Control file permissions, ownership, mount paths, and reload behavior.

**Environment variable:** convenient for apps or libraries reading config at startup. However, values can appear in process environments, diagnostic dumps, crash reports, or logs if an app prints its entire environment. Changing environment variables usually requires restarting Pods/processes to pick up new values.

**Runtime API retrieval:** the application calls the secret manager directly using workload identity. This supports dynamic credentials and refresh, though the application must handle timeouts, retries, caching, rotation, and provider failures.

| Delivery method | Pros | Controls needed |
|---|---|---|
| File mount | App reads files, works well with keys/certs | File permissions, refresh, reload, and volume exposure |
| Environment | Compatible with many frameworks | Process environment, dumps, restart on change |
| Runtime API | Supports short-lived credentials and dynamic refresh | Identity, retries, caching, provider availability, higher code complexity |

No single delivery method fits every application. Pick what the runtime supports best and restrict read access strictly to necessary containers/processes.

### 12. Credential Rotation and Lifecycle

Secrets should not live forever. Rotation reduces the window during which a leaked credential can be exploited and supports security compliance.

A typical rotation workflow:

1. Create a new credential in the provider or target system.
2. Update the version/value in the secret manager.
3. Allow both old and new credentials to remain valid during a transition window if supported.
4. Secret controller/CSI/app receives the new version.
5. Application reloads or restarts via the designed mechanism.
6. Verify new connections succeed and no consumers still use the old credential.
7. Revoke the old credential.
8. Record audit logs, timestamp, and rotation outcome.

If the target system allows only one active password at a time, design an appropriate cutover window or use dual principals to avoid downtime. Do not revoke the old credential before all workloads have switched, unless the credential was compromised and requires emergency containment.

For short-lived tokens, prefer dynamic issuance or federation over manual rotation. For certificates, manage expirations, renewals, trust chains, and application reloads.

### 13. Secret Updates and Application Rollouts

When a secret value changes, workloads do not necessarily pick up the new value immediately. Behavior depends on delivery method:

- A Kubernetes Secret updates, yet Pods using environment variables typically keep old values until the process/Pod is recreated.
- Volume mounts may update via Kubernetes/provider mechanisms, though applications must re-read the file.
- CSI drivers can support rotation, requiring configuration and version verification.
- Agents can write new files, requiring application reloads.
- Runtime APIs can fetch new credentials on the next refresh cycle.

A GitOps controller managing manifests does not automatically restart every workload when a secret changes. Checksum annotations, reloader controllers, controlled rollout restarts, or native application reload support may be needed. Avoid endless update loops if a controller continuously mutates annotations or secret metadata.

After rotation, verify in order:

1. Secret provider holds the new version.
2. Controller/driver read the new version.
3. Workload received the new value via the chosen mechanism.
4. Application uses the new credential successfully.
5. No replicas or jobs remain on the old credential.
6. Old credential is revoked.

### 14. Kubernetes Secrets Are Not Encrypted Automatically

A Kubernetes Secret is an API resource for distributing sensitive data to Pods. Data in manifests is commonly encoded in base64, yet base64 is only encoding, not encryption.

If Kubernetes Secrets are stored in etcd, configure encryption at rest for sensitive data and protect etcd backups. Additionally:

- Restrict RBAC `get`, `list`, and `watch` permissions on Secrets.
- Do not grant Secret read permissions to unnecessary service accounts.
- Restrict API server access and enable auditing.
- Protect nodes, kubelet, filesystems, and container runtimes.
- Avoid mounting secrets into every container in a Pod when only one container needs them.
- Control `exec`/debug access into containers holding secrets.
- Never print secrets into logs, events, or diagnostic output.

Encryption at rest does not protect a secret once an authorized principal reads it. Runtime, network, process, and log permissions still require control.

### 15. GitOps Ownership and Preventing Controllers from Overwriting Each Other

In GitOps, define which component owns each resource:

- The GitOps controller manages `ExternalSecret` or `SecretProviderClass` manifests.
- The external secret controller manages the Kubernetes Secret generated from the provider.
- The CSI driver manages volume mounts within the Pod lifecycle.
- Applications only read secrets via files, environment variables, or APIs as designed.

Never let the GitOps controller apply a static Kubernetes Secret from Git while an external secret controller updates that same Secret. Two controllers can overwrite one another or generate continuous drift.

When using `ExternalSecret`, GitOps should manage the custom resource reference; the specialized controller manages the target Secret. Check owner references, resource tracking, prune behavior, and sync ordering of your GitOps tool to avoid deleting generated Secrets or starting workloads before secrets are ready.

With Argo CD, Flux, or similar tools, specific configurations for health assessment, sync waves, ignore-differences, and resource tracking vary. Do not apply a generic annotation or ignore rule without verifying against your running version. The goal is ensuring only one controller has write authority over each resource.

### 16. RBAC, Secret Scope, and Environment Separation

Development, staging, and production secrets should be separated by environment, namespace, account, or project depending on the platform. Never share a single production credential across all environments.

Principles:

- A service reads only its own secrets unless explicitly required otherwise.
- Staging identities have zero permission to read production secrets.
- Separate `SecretStore` resources by namespace or appropriate scope.
- Avoid broad `ClusterSecretStore` access when namespace-scoped stores suffice.
- Use specific path/prefix policies in the provider.
- Separate secret read rights from create, edit, or delete rights.
- Restrict who can edit `ExternalSecret`, `SecretStore`, and identity bindings.
- Audit all read, write, rotate, and revoke operations.

Someone authorized to edit manifests to point a workload at a different secret can redirect where the app obtains credentials. Consequently, reviewing changes to secret references and identity policies is just as important as protecting secret values.

### 17. Secret Scanning and Handling Exposed Secrets

Secret scanning can run at multiple checkpoints:

- Pre-commit hooks on developer workstations.
- Pull request or CI checks.
- Scheduled repository scanning.
- Image/package scanning.
- Log and artifact scanning per policy.

Scanners detect tokens or private keys via patterns, entropy, or fingerprints. However, no tool guarantees catching every secret; combine scanning with developer guidance, restricted permissions, and incident response processes.

If a secret was committed or appeared in logs:

1. Treat the credential as compromised, not merely something to delete in a new commit.
2. Identify the secret type, permissions, resource scope, and possible exposure window.
3. Revoke or rotate the credential via emergency procedures.
4. Inspect audit logs of the provider, target systems, and repository.
5. Locate copies across branches, tags, forks, clones, artifacts, caches, and logs.
6. Remove the secret from storage locations per policy; if rewriting Git history is necessary, plan carefully and coordinate with repository users.
7. Verify the old credential no longer works.
8. Update the secret manager and workloads, then document the incident.

Rewriting Git history does not replace rotation. A clone or fork may still hold old commits; the old credential must be revoked so historical content can no longer grant access.

### 18. Logging, Pipelines, and Developer Tooling

Secrets can leak outside repositories if pipelines or applications print sensitive data:

- Enabling shell tracing or debug logs when environment variables hold secrets.
- Printing full rendered manifests after decryption.
- Passing tokens on command lines or in URLs.
- Saving outputs containing secrets into artifacts or test reports.
- Capturing environment dumps during crashes.
- Using production secrets in tests or local development.
- Caching decrypted files on shared runners.

Countermeasures:

- Mask secrets in logs while avoiding printing values in the first place.
- Use files, credential helpers, or identities instead of command-line arguments.
- Clean up temporary files after use and isolate runner workspaces.
- Never store plaintext in artifacts or caches.
- Use dedicated test secrets for CI.
- Restrict log read permissions and retention windows.
- Inspect outputs from decryption tools, template rendering, and debug commands.

Masking is only a supplementary defense. It can miss secrets that were transformed, split, or encoded. The safer path is keeping secrets out of outputs altogether.

### 19. Availability and Handling Secret Provider Outages

A secret manager is a deployment dependency and may also be a runtime dependency. Define how applications behave when the provider is unreachable:

- Are new workloads allowed to start using valid cached secrets?
- Do running workloads continue using current credentials?
- Does the controller retry with backoff and jitter?
- Are old secrets retained during a provider outage?
- Can previously issued short-lived credentials be used until TTL expiration?
- During rotation, is there a way to tell which version is currently applied?

Retaining old secrets in memory or volumes can improve resilience during a provider outage, yet it also prolongs the lifetime of older credentials. Policies must balance availability and security. For credentials revoked in an emergency, never keep using them merely to maintain availability.

Do not let controllers retry continuously without limits, overloading a failing provider. Use timeouts, backoff, retry caps, and alerts. When a required secret is unavailable, workloads should stay unready rather than booting with empty values or insecure defaults.

### 20. Backup, Recovery, and Rotation of Encryption Keys

When using SOPS, Sealed Secrets, or other encryption mechanisms, decryption keys are high-value assets. Losing a key can prevent decrypting historical ciphertext; leaking a key can expose all secrets encrypted with it.

Ensure:

- Keys/KMS/HSM are stored outside the repository.
- Least-privilege access and auditing for decrypt operations.
- Protected and tested backup/recovery procedures.
- Key rotation plans and re-encryption for needed data.
- Key revocation procedures if compromised.
- Separation between key administration rights and manifest editing rights.
- Controls over pipeline access to read or use keys.

When rotating encryption keys, determine whether older ciphertext must be decrypted and re-encrypted, whether the controller supports multiple keys during transition, and whether backups remain recoverable. Do not delete old keys before confirming every required secret has migrated and valid recovery copies exist.

### 21. Example: GitOps Provisioning Database Credentials for orders-api

Suppose `orders-api` runs in the `production` namespace and needs a username/password to connect to PostgreSQL.

**Provider preparation:** the secret manager contains `production/orders-api/database` with the required properties. The entry is owned by the database operations team and has a rotation policy.

**Identity:** the secret controller's or workload's service account is bound to an identity permitted to read only that specific secret path. Do not use a shared production access key across all namespaces.

**Git declaration:** the repository contains an `ExternalSecret` manifest specifying the `SecretStore` name, remote key, and properties. No password is present. Pull requests allow reviewing resource names, namespaces, refresh intervals, and reference permissions.

**Reconciliation:** the GitOps controller applies the `ExternalSecret`. The external secret controller authenticates to the provider via workload identity, fetches the secret, and creates the target `Secret` in the namespace.

**Workload delivery:** the Deployment mounts the `Secret` as a file or uses environment variables as required by the application. Only the container needing the credential has read access.

**Rotation:** the provider creates a new password version. The controller refreshes the target `Secret`. The application reloads or undergoes a controlled rollout restart. The team verifies new replicas connect successfully before revoking the old password.

**Observability:** provider audit logs show which identity read the secret; controller metrics show the last sync time and errors; the application logs connection status without printing passwords.

If the provider is temporarily unreachable, the controller reports a sync error status and retries with limits. The team does not treat the existence of `ExternalSecret` as proof the secret updated; conditions and synced versions must be checked before continuing rollouts.

### 22. Common Mistakes

**Committing plaintext secrets and deleting them in a later commit.** Git history and clones retain the value. Rotate/revoke first, then handle history and copies per incident processes.

**Assuming base64 is encryption.** Base64 is only encoding. Kubernetes Secrets need encryption at rest, RBAC, and runtime protection.

**Assuming `.gitignore` protects all secret files.** Already-tracked files still get committed; logs and artifacts can also leak secrets. Secret scanning and pipeline controls are needed.

**Using an overly broad bootstrap credential.** If leaked, an entire cluster or multiple environments can be affected. Use workload identity and narrow scopes.

**Letting GitOps and a secret controller manage the same Kubernetes Secret.** Two controllers can overwrite each other or cause continuous drift. Assign one owner per resource.

**Assuming secret rotation automatically updates applications.** Environment variables and apps that read files only at startup may retain old values. Trigger reloads/restarts and verify all replicas.

**Enabling CSI sync to Kubernetes Secrets without evaluating etcd.** Values get stored in the Kubernetes API and require encryption at rest and RBAC.

**Writing plaintext into CI logs or artifacts.** Decryption and template rendering can print values. Do not log secrets; restrict runners and temporary files.

**Using production secrets in tests.** Test reports, fixtures, or runners can expose credentials. Use dedicated least-privilege test secrets.

**Having no plan for provider outages.** Workloads may fail to start or continue using revoked credentials. Define caching, retries, fail-closed rules, and emergency processes.

### 23. Checklist for Secret Management in GitOps

Before onboarding a workload to GitOps, teams should verify:

- [ ] The repository contains only secret references or policy-approved ciphertext; zero plaintext.
- [ ] Secrets are classified with owners, scopes, lifetimes, or rotation policies.
- [ ] A secret manager/key provider is the authoritative source for values.
- [ ] Workloads/controllers use workload identity or short-lived credentials wherever possible.
- [ ] Identities read only the required secret paths, namespaces, and environments.
- [ ] Development, staging, and production use separate secrets and identities.
- [ ] External secret controllers, CSI drivers, or agents have managed versions and permissions.
- [ ] Whether secrets sync to Kubernetes Secrets/etcd or mount directly is explicitly decided.
- [ ] Kubernetes Secrets are protected with encryption at rest and appropriate RBAC.
- [ ] Only necessary containers/processes can read secrets.
- [ ] Rotation follows issuance, refresh, reload, verification, and revocation of old credentials.
- [ ] Applications have defined behavior when providers or controllers are unreachable.
- [ ] GitOps controllers and secret controllers never write to the same resource.
- [ ] Sync/prune/owner references are checked so controller-created secrets are not accidentally pruned.
- [ ] Pipelines never print plaintext into logs, artifacts, caches, or command lines.
- [ ] Secret scanning runs on pull requests and repositories per policy.
- [ ] An incident process exists for exposed secrets: revoke/rotate, audit, history handling, and verification.
- [ ] Encryption keys have backups, recovery, rotation, and audited decryption permissions.

### Conclusion

Secret management in GitOps requires keeping sensitive values outside public or shared repository contents while storing only the reference metadata needed for deployment in Git. External secret managers, controllers, CSI drivers, workload identities, or encrypted-secret workflows can suit different models, yet all require least privilege, auditing, rotation, and strict control over where plaintext appears. Clearly define resource ownership between GitOps and secret controllers, protect Kubernetes Secrets/etcd if syncing is used, plan for secret provider outages, and maintain a response process for compromised credentials. When the secret lifecycle is managed alongside the release lifecycle, GitOps maintains desired state without turning repositories, pipelines, or logs into credential stores.
