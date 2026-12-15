# Secret

## Learning objectives

After this lesson, you can:

- Distinguish secrets from ordinary configuration and identify credential types needing protection in containers/Kubernetes.
- Describe the secret lifecycle from creation, storage, distribution, usage, and rotation to revocation and deletion.
- Explain Kubernetes Secrets, Base64 encoding, encryption at rest, and associated trust boundaries.
- Design RBAC, namespaces, service accounts, and workload identities following least privilege.
- Choose appropriate methods to inject secrets into containers while limiting leaks through environments, filesystems, logs, and image layers.
- Integrate external secret managers, CSI drivers, or identity federation without creating unnecessary credential copies.
- Protect secrets across source control, CI/CD, image registries, backups, and multi-tenant environments.
- Monitor access, detect leaks, and respond to secret compromise incidents.

## 1. What is a Secret in containers and Kubernetes?

A **Secret** is sensitive information used to authenticate, sign, encrypt, or authorize access to a system or resource. Examples include passwords, API keys, access tokens, private keys, TLS certificates, database credentials, registry credentials, and signing keys.

In container/Kubernetes environments, secrets are commonly consumed by applications, sidecars, init containers, controllers, or deployment pipelines. A secret can traverse multiple layers: secret manager, CI/CD, Kubernetes API, etcd, kubelet, volume mounts, container filesystems, and process runtime.

The attack surface is not solely the secret value itself. It also includes who can create, read, list, modify, distribute, mount, log, back up, or use the secret; where the secret is stored; and how it is revoked during an incident.

### 1.1. Secrets vs. ordinary configuration

Configuration usually describes application behavior such as ports, feature flags, or service names. Secrets grant access or prove identity, so they require stricter controls.

Not every sensitive value is named "secret." An internal endpoint, customer identifier, or connection configuration can be sensitive in context even without being a credential. Conversely, a variable named `API_KEY` does not by itself prove the contents are securely protected.

### 1.2. Common secret types

- **Authentication credentials:** passwords, API keys, client secrets.
- **Tokens:** access tokens, refresh tokens, service tokens, bootstrap tokens.
- **Cryptographic keys:** private keys, signing keys, encryption keys, HMAC keys.
- **TLS material:** certificates, private keys, and CA bundles.
- **Database credentials:** username/password or temporary credentials.
- **Registry credentials:** pull credentials for private registries.
- **Cloud credentials:** static keys or tokens issued via workload identity.
- **Application secrets:** webhook signing secrets, encryption keys, or third-party service credentials.

Each type has a different lifecycle and usage pattern. Certificates have expiration and rotation; passwords may need periodic changing; tokens have audience/scope and expiry; encryption keys require version management and decryption capability for older data.

## 2. Threat model and secret path

A secret can pass through the following components:

~~~text
Secret manager / Secure provisioning
                |
                v
          CI/CD or operator
                |
                v
          Kubernetes API
                |
                v
              etcd
                |
                v
             kubelet
                |
                v
         Pod volume / runtime
                |
                v
          Application process
                |
                v
       External service / database
~~~

This is a generalized model; actual architectures may use CSI drivers, external secret operators, workload identity, or other distribution mechanisms.

### 2.1. Trust boundaries

Identify the boundaries:

- Administrators or pipelines creating secrets.
- Secret manager issuing values to workloads.
- Kubernetes API authenticating and authorizing requests.
- etcd storing objects.
- Control plane and nodes distributing secrets to pods.
- Container processes reading or using secrets.
- Applications passing credentials to target services.
- Logs, backups, telemetry, and support tooling able to view data.

Each boundary requires appropriate identity, authorization, encryption, auditing, and a resource owner.

### 2.2. Questions to answer

- Who creates and approves the secret?
- Is the secret stored in source, manifests, CI variables, images, or tickets?
- Which principals can `get`/`list`/`watch` the secret?
- Who can create pods or workloads permitted to mount the secret?
- Is the secret shared across namespaces, tenants, or environments?
- Does the application read the secret from a file, environment variable, or API?
- Are rotation and reload verification mechanisms in place?
- Can the secret be revoked without rebuilding the image?
- Can logs, crash dumps, backups, and debug endpoints contain the secret?

### 2.3. Classification and ownership

Every secret must have a technical owner, business owner, purpose, resource scope, environment, expiration, issuing source, and revocation method. Do not share one credential across multiple applications if it can be separated per workload.

## 3. The Kubernetes Secret object

Kubernetes provides the `Secret` resource to store sensitive data and supply it to pods. A Secret can hold data in fields such as `data` or `stringData`, depending on API and declaration style.

### 3.1. Base64 is not encryption

Values in the `data` field are Base64-represented. Base64 is merely encoding to represent bytes as text; anyone holding the data can decode it. Base64 must never be treated as encryption or a security mechanism.

Illustrative example with non-credential placeholders:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: app-credential
  namespace: payments
type: Opaque
data:
  username: <BASE64_PLACEHOLDER>
  password: <BASE64_PLACEHOLDER>
~~~

Never put real secrets into manifests, examples, documentation, or repositories. For sensitive data, create or sync secrets from an approved management system and protect read permissions.

### 3.2. Encryption at rest

Kubernetes `Secret` objects are stored in the control plane's backing store, usually etcd. Verify that encryption at rest is configured for `Secret` data using an appropriate provider/key and with an encryption key rotation procedure.

Encryption at rest protects stored data if the backing store or disk is accessed unauthorizedly in certain scenarios. It does not prevent authorized principals from reading secrets via the Kubernetes API, nor does it protect a secret once an application receives its value.

### 3.3. API server and TLS

Connections to the Kubernetes API must be protected with TLS and proper client authentication. Enforce RBAC and admission policies; do not expose the API server wider than needed. Protect audit logs because they can contain metadata about secret access, though raw secret values should not be logged.

### 3.4. Immutable Secrets

Kubernetes supports immutable Secrets to prevent updating an object's data after creation. This helps reduce accidental modifications, though it does not replace rotation. When a value must change, the workflow can create a new version/object and update workload references in a controlled rollout.

## 4. RBAC and Secret access permissions

Kubernetes API permissions are one of the most critical boundaries for Secrets.

### 4.1. Sensitive verbs

Verbs such as `get`, `list`, and `watch` on the `Secret` resource can expose values. `create`, `update`, `patch`, and `delete` can allow altering credentials, creating access paths, or disrupting applications.

Permissions to create pods, deployments, jobs, or workloads in a namespace must also be examined: someone permitted to create workloads can try to make that workload consume Secrets in the namespace, depending on configuration and other controls. Therefore, reviewing only direct Secret read permissions is insufficient.

### 4.2. Least privilege

- Do not grant `cluster-admin` to standard applications or pipelines.
- Avoid `list`/`watch` on Secrets if only one specific object needs to be read.
- Use namespace-scoped `Role`/`RoleBinding` rather than broad `ClusterRoleBinding` when appropriate.
- Separate Secret management rights from workload deployment rights.
- Separate production secret read access from staging/development.
- Do not share a single service account across multiple applications.
- Review permissions of controllers, operators, and CI runners.

### 4.3. Service accounts

Each workload should use a clearly purposed service account. Do not automatically grant a service account read access to all Secrets in a namespace just so one application can fetch one credential.

Inspect `RoleBinding`, `ClusterRoleBinding`, group mappings, and inherited permissions. Effective permissions may be broader than what appears in a single standalone manifest.

### 4.4. Namespaces are not absolute security boundaries

Namespaces organize resources and apply policies, but do not automatically provide complete isolation. Cluster-wide permissions, node compromise, privileged pods, or workload creation rights can cross isolation expectations.

Combine RBAC, Pod Security, network policies, admission control, node isolation, and workload identity according to the threat model.

## 5. Service account tokens and projected tokens

Pods can receive a service account token to call the Kubernetes API or services supporting token verification.

### 5.1. Automount

If a workload does not need to call the Kubernetes API, consider disabling automatic service account token mounting at the service account or pod level. This reduces the number of workloads holding API access credentials.

If an application needs a token, issue appropriate permissions and audience rather than using a broadly capable token.

### 5.2. Bound, short-lived tokens

Projected service account tokens can be time-bound and audience-restricted, and bound to a specific workload context. This reduces the risk of long-lived, broadly usable tokens.

- Use an appropriate token lifetime.
- Select a specific audience.
- Ensure the application reloads the token when refreshed.
- Never copy tokens into images or persistent volumes.
- Never write tokens to logs or traces.
- Revoke or disable permissions when the workload no longer needs them.

### 5.3. Legacy tokens

Older environments or compatibility configurations may still have long-lived service account tokens stored in Kubernetes Secrets. Long-lived Secret-based tokens carry higher risk than short-lived bound tokens because credentials persist longer and copies are harder to track.

Inventory legacy tokens, identify consumers, migrate workloads to `TokenRequest`/projected tokens where compatible, and revoke old tokens through a controlled process. Newer Kubernetes versions changed automatic creation of Secret tokens; inspect actual cluster version and configuration.

## 6. Delivering Secrets into containers

How a secret is delivered affects exposure via processes, filesystems, logs, and debugging tools.

### 6.1. Environment variables

Environment variables are convenient, but can be exposed via:

- Process inspection depending on permissions and OS.
- Diagnostic dumps or crash reports.
- Debug endpoints and support tooling.
- Logs where applications print the entire environment.
- Child processes inheriting the environment.
- CI/CD or orchestrator metadata.

If using environment variables, inject only required variables, restrict process read permissions, avoid logging the environment, and avoid passing secrets to unnecessary child processes.

### 6.2. Mounted files

Mounting secrets as files lets applications leverage file permissions and platform-supported updates. However, files can still be read by processes with matching permissions or copied into logs, temporary files, or backups.

- Mount read-only whenever possible.
- Restrict paths and file permissions.
- Mount only into containers that need them.
- Do not mount an entire Secret into every container in a pod.
- Avoid mounting into web roots or publicly downloadable directories.
- Determine whether the application reloads automatically when the file updates.

### 6.3. Init containers and sidecars

Init containers may retrieve or transform secrets before the main app runs; sidecars may refresh credentials. Inspect service account permissions, shared volumes, logs, images, and each container's ability to read secrets.

Do not assume containers in the same pod share the same trust level. Pod-level shared networking and volumes can create cross-access paths.

### 6.4. Do not bake secrets into images

Never put secrets into Dockerfile `ARG`, `ENV`, build context, source layers, or the image filesystem. Deleting a secret in a subsequent layer does not ensure it disappears from earlier layers.

Use BuildKit secret mounts or the platform's build secret mechanism for build steps requiring credentials, ensuring secrets are not written into output images or logs. Runtime secrets should be supplied when the workload runs.

## 7. External secret managers

External secret managers provide centralized storage, access control, rotation, and auditing. Examples include cloud provider secret management services or systems like HashiCorp Vault.

### 7.1. Integration patterns

- Application calls the secret manager directly using workload identity.
- External Secrets Operator syncs values from the secret manager into Kubernetes Secrets.
- Secrets Store CSI Driver mounts values from the provider into pods.
- An agent/sidecar fetches and refreshes credentials per policy.

Each model carries trade-offs around data copies, API permissions, availability, rotation, and how the application reloads.

### 7.2. Advantages and limitations

A secret manager can provide centralized access policies, auditing, versioning, rotation, and short-lived secrets. However, if values are synced into Kubernetes Secrets, they still exist in the Kubernetes API/etcd and require corresponding protections.

CSI mounts can reduce the need to store copies as Secret objects, though mounted files and nodes/plugins still require protection. Applications can also still leak values after reading them.

### 7.3. Workload identity

Prefer workload identity or federation so workloads authenticate to the secret manager without bootstrapping via static cloud keys. Trust policies must bind strictly to the cluster, namespace, service account, audience, and environment.

Never grant a single identity permission to read all secrets across all workloads.

### 7.4. Availability and caching

If the secret manager is temporarily unavailable, applications may fail to start or refresh credentials. Explicitly define caching, retries, timeouts, and failure behavior. Do not write credentials to unprotected caches solely to maintain availability.

## 8. Rotation, versioning, and revocation

Secrets require a manageable lifecycle. A secret with no owner or no revocation mechanism becomes a persistent risk.

### 8.1. Rotation

Rotation replaces a credential value with a new version and transitions workloads to use it. The workflow must coordinate with target systems to avoid downtime.

Typical steps:

1. Create a new credential with appropriate permissions.
2. Update the secret manager or distribution source.
3. Have workloads receive and reload the new version.
4. Verify connectivity using the new credential.
5. Revoke the old credential.
6. Check logs and consumers still using the old version.

### 8.2. Atomic rollouts

For multi-replica workloads, avoid partial states where some replicas use the new credential and others use the old credential when the target system does not support both concurrently. Use versioning, rollout strategies, and readiness checks for safe transitions.

### 8.3. Automated rotation

Database passwords, API tokens, or certificates can be rotated automatically if supported by provider and application. Verify whether applications re-read files/tokens or read them only once at startup.

### 8.4. Revocation

When a secret is compromised:

- Revoke the credential at the issuing system.
- Invalidate active sessions/tokens if supported.
- Replace keys and update consumers.
- Purge copies in controllable storage locations.
- Inspect logs, images, backups, and artifacts.
- Verify the old credential no longer works.

Deleting a Secret object from Kubernetes does not revoke the credential in the database, cloud API, or external service. Revocation must occur at the system accepting the credential.

## 9. TLS certificates and cryptographic keys

TLS certificates and private keys are commonly distributed as Secrets or via CSI/secret managers.

### 9.1. Certificates and private keys

Public certificates generally do not require secrecy like private keys, yet integrity and issuing source remain vital. Private keys must be protected from unauthorized reading and never placed in images or repositories.

### 9.2. Certificate lifecycle

- Issue from a trusted CA.
- Bind subjects/SANs to workloads and hostnames.
- Set reasonable validity periods.
- Rotate prior to expiration.
- Monitor renewal failures.
- Revoke or update trust if a key is compromised.
- Verify all replicas received the new certificate.

### 9.3. Encryption keys vs. application credentials

Encryption keys may need to retain decryption capability for historical data over long periods. Rotation may require envelope encryption, key versions, and re-encryption. Never casually overwrite a key and render data unrecoverable.

### 9.4. HSM and KMS

For high-value signing/encryption keys, consider KMS or HSM to restrict raw key exportability. Applications can invoke sign or decrypt operations via API without ever reading the raw private key. KMS invocation permissions also require least privilege and auditing.

## 10. CI/CD and GitOps

Pipelines often require credentials to pull dependencies, push images, deploy to clusters, or access secret managers. This is an easy leak path if permissions and logs are not restricted.

### 10.1. Source control

- Never commit plaintext secrets.
- Never place secrets in examples, test fixtures, or issues.
- Use secret scanning and pre-commit controls.
- If a secret is committed, revoke/rotate first; scrubbing history does not replace revocation.
- Protect repositories, branches, deploy keys, and CI configuration.

### 10.2. CI/CD variables

- Use the platform's built-in secret store.
- Scope variables by project, environment, and job.
- Never expose secrets to pipelines triggered from forks or untrusted pull requests.
- Log masking does not guarantee every transformation is masked.
- Never enable shell tracing or debug output when handling secrets.
- Use short-lived credentials and workload federation where supported.

### 10.3. GitOps and encrypted secrets

If using SOPS, Sealed Secrets, or equivalent mechanisms, inspect key management, decryption boundaries, and controller permissions. Encrypted files in Git still require protecting decryption keys and review processes.

Never place plaintext in rendered manifests, artifacts, or pipeline diffs.

### 10.4. Build and deploy identities

Separate permissions to build images, push to registries, and deploy workloads. Runners should not have permission to read all production secrets. Use per-job short-lived identities, audit actions, and isolate runners from untrusted jobs.

## 11. Container images, registries, and backups

### 11.1. Image layers

Secrets can be retained in image layers, build caches, artifacts, or metadata. Scan images and build contexts; inspect layer history during incidents. If a secret ever resided in an image, publish a clean image and rotate the credential.

### 11.2. Registry credentials

Use `imagePullSecret` or the platform's registry identity mechanism. Grant pull permissions only to required namespaces/workloads; never use credentials with push/admin rights solely to pull images.

### 11.3. Backups and snapshots

etcd backups, persistent volumes, secret manager exports, and cluster backups can contain secrets. Protect them with encryption, access controls, retention, and auditing. Check who has permission to restore or download backups; restored environments must preserve secret controls.

### 11.4. Artifacts and support bundles

Diagnostic bundles, helm render outputs, support archives, and crash dumps can contain secrets. Redact before sharing; restrict access and retention periods. Never send full bundles over unapproved channels.

## 12. Multi-tenancy and environment separation

### 12.1. Namespace and tenant boundaries

Separate Secrets by namespace and service. Apply appropriate RBAC, network policies, admission policies, and node isolation. Separate namespaces do not automatically protect if principals hold cluster-wide privileges or can create arbitrary workloads.

### 12.2. Production vs. non-production

Never share production credentials with development/test environments. Provision separate secrets per environment and restrict production data in test environments.

### 12.3. Shared services

If multiple workloads share a secret, revocation and investigation become harder because consumers are harder to trace. Separate credentials per workload or tenant whenever possible; if sharing is unavoidable, document the owner and consumer inventory.

### 12.4. Tenant-controlled workloads

If tenants can deploy pods or jobs, treat each tenant as a separate trust boundary. Restrict ability to mount secrets from other namespaces, create privileged pods, use `hostPath`, or access node credentials.

## 13. Admission control and policy guardrails

Admission control helps prevent dangerous configurations before resources are saved in the API server.

### 13.1. Policies to consider

- Prohibit plaintext secrets in manifests or annotations per policy.
- Restrict pod service accounts and token automounting.
- Prohibit privileged containers, `hostPath`, or host namespaces outside exceptions.
- Restrict secret mounts via allowlist.
- Require images from approved registries.
- Mandate security contexts and read-only filesystems where appropriate.
- Govern namespaces and labels used for workload identity.
- Prohibit env/log/debug configs that could expose credentials.

### 13.2. Policies do not replace RBAC

Admission policies evaluate resources on create/modify; RBAC determines who can call the API. Both must be combined. Even a strong policy can be disabled if principals hold permission to edit or turn off the policy.

### 13.3. Exceptions

Exceptions must have an owner, justification, scope, expiration, and review. Avoid bypass labels that workload deployers can self-assign unless protected by admission control.

## 14. Logging, monitoring, and auditing

### 14.1. Never log secret values

Never log passwords, tokens, private keys, certificate private material, or Secret contents. Field-name masking is insufficient if applications log entire objects or secrets get encoded/transformed.

### 14.2. Events to monitor

- Secret create/update/delete and API access.
- RBAC/`RoleBinding` changes related to Secrets.
- New pods mounting sensitive secrets.
- Service account token issuance and anomalous access.
- Secret manager reads/rotations/revocations.
- CI variable or deploy identity changes.
- Images with secret scan findings.
- etcd encryption config or KMS key policy changes.
- Backups/restores and secret exports.
- Admission policies modified or disabled.

### 14.3. Alert signals

- A principal reading numerous Secrets outside its workload.
- A service account beginning to `list`/`watch` secrets.
- New pods using `hostPath` or privileged mode.
- Secrets accessed from an unexpected namespace/environment.
- Old credentials still used post-rotation.
- Tokens appearing in logs or support bundles.
- Pipelines from forks/untrusted branches holding production access.
- Secret manager access spikes or off-hours access.

### 14.4. Audit logs

Kubernetes audit policies should record enough actor, verb, resource, namespace, and object reference details to investigate, while avoiding logging raw request/response bodies of Secrets. Audit logs also need access control, retention, and integrity protection.

## 15. Scoped Secret testing

Testing must define cluster, namespace, workload, secret manager, repository, pipeline, and environment. Use minimal-privilege test credentials; never read or extract production secrets outside approved scope.

| Group | Verification scenario | Expected result |
|---|---|---|
| Storage | etcd encryption at rest | Secrets encrypted per baseline |
| Encoding | Kubernetes Secret Base64 data | Base64 not treated as encryption |
| RBAC | Principal without need for `get`/`list`/`watch` | Denied |
| Workload creation | User creating pod using out-of-duty Secret | Blocked by policy |
| Service account | Workload not needing API token | Automount disabled |
| Token | Projected token audience/lifetime | Scoped to workload |
| Delivery | Secret mounted into container | Delivered only to needed container |
| Environment | Process/log/debug output | No credentials exposed |
| Image | Secrets in Dockerfile/layers/build cache | No secrets in artifacts |
| External manager | Workload identity and secret access | Reads only authorized secrets |
| Rotation | Credential swap and app reload | Transition without unexpected outage |
| Revocation | Old credential post-revocation | No longer usable |
| CI/CD | Fork/untrusted job accessing prod secret | Prevented |
| Backup | etcd/volume/secret backups | Encryption and access control in place |
| Multi-tenancy | Tenant A workload reading tenant B secret | Denied |
| Admission | Privileged/`hostPath` pod or out-of-policy mount | Denied or requires exception |
| Logging | Secret appearing in logs/traces/support bundles | Redacted or omitted |
| Incident response | Secret compromise | Revoke, rotate, and re-verify workflow exists |

### 15.1. Testing after changes

Re-evaluate when:

- Adding new Secret types or workloads.
- Changing RBAC, service accounts, or namespaces.
- Enabling/disabling encryption at rest or rotating KMS keys.
- Changing external secret managers, CSI drivers, or operators.
- Changing how secrets are injected into containers.
- Changing CI/CD, GitOps, or image build pipelines.
- Changing rotation, token lifetimes, or workload identity.
- Changing backup, audit, or admission policies.

Link every finding to a secret identifier (never record the value), workload, namespace, principal, environment, policy, evidence, and re-verification result.

## 16. Example: provisioning database credentials to a workload

An application running in Kubernetes needs to connect to a database. It only needs read and write permissions on its business schema.

### 16.1. Risky design

- Database password committed into the repository.
- Dockerfile injects the password into image environment variables.
- Multiple applications share one database admin account.
- Kubernetes service account has `list` across all Secrets.
- Secret is mounted into every container in the pod.
- Application logs the full connection string on connection failure.
- No rotation or revocation process exists.

If the repository, image, or pod is accessed unauthorizedly, the credential can be stolen and used outside the original workload.

### 16.2. Safer design

- Database provisions a dedicated credential for the workload with privileges limited to the required schema.
- Credential is stored in a secret manager.
- Workload uses identity federation to authenticate to the secret manager.
- CSI driver or appropriate mechanism mounts the secret read-only into only the container needing it.
- Service account has no Secret API read rights if unneeded.
- Helper containers without credential needs do not receive the mount.
- Application reads the file and never logs values or full connection strings.
- Versioned rotation: application reloads and tests connectivity before revoking the old credential.
- Secret access is audited and alerts fire on anomalous access.

### 16.3. Layered controls

| Layer | Control |
|---|---|
| Source/CI | Never commit secrets; scan repositories and build contexts |
| Identity | Dedicated workload identity; explicit audience and trust conditions |
| Secret manager | Per-workload policy, versioning, and auditing |
| Kubernetes | Minimal RBAC, namespaces, and admission policies |
| Delivery | CSI/read-only mount, only to required container |
| Application | No logging, reload/rotation, and connection handling |
| Database | Dedicated credential, schema-level privilege, and TLS |
| Operations | Rotation, revocation, monitoring, and incident response |

## 17. Common mistakes

- **Treating Base64 as encryption:** anyone with the data can decode it.
- **Assuming Kubernetes Secrets are automatically encrypted in etcd:** verify encryption at rest and key provider.
- **Granting broad Secret `list`/`watch`:** can expose many credentials simultaneously.
- **Overlooking pod creation permissions:** principals can indirectly consume Secrets in the namespace.
- **Sharing service accounts:** makes separating and revoking privileges difficult.
- **Mounting Secrets into every container:** expands the number of processes able to read credentials.
- **Putting secrets in environment variables without evaluation:** can leak via processes, debugging, or child processes.
- **Baking secrets into images:** secrets can linger in layers and caches.
- **Believing an external secret manager solves everything:** secrets can still be copied or leaked once received by the workload.
- **Never rotating:** compromised credentials remain usable long-term.
- **Deleting only the Kubernetes Secret during an incident:** the credential at the target system may remain valid.
- **Not separating production and non-production:** test credentials can open paths into production.
- **Logging connection strings:** can include usernames/passwords or tokens.
- **Not protecting etcd backups:** backups can contain all Secret objects.
- **Not governing pipelines:** CI runners may access far more secrets than applications.
- **Treating namespaces as absolute isolation:** cluster-level permissions and node compromise cross boundaries.

## 18. Secret review checklist

- [ ] Secrets classified by purpose, sensitivity, owner, and environment.
- [ ] Inventory exists of consumers and storage locations for each secret.
- [ ] No plaintext secrets committed in source, manifests, or documentation.
- [ ] Kubernetes Secret Base64 is not treated as encryption.
- [ ] Encryption at rest for etcd is configured and verified.
- [ ] KMS/encryption keys have owners, rotation, and recovery plans.
- [ ] RBAC `get`/`list`/`watch`/`create`/`update`/`patch`/`delete` are restricted.
- [ ] Workload creation rights are evaluated as capability to consume namespace Secrets.
- [ ] Dedicated service accounts with token automount disabled when unneeded.
- [ ] Projected tokens have appropriate audiences and lifetimes.
- [ ] Secrets mounted only into required containers and read-only where possible.
- [ ] Environments, filesystems, debugging, crash dumps, and child processes do not leak secrets.
- [ ] Secrets absent from image layers, build caches, and artifacts.
- [ ] External secret managers use workload identity and least-privilege policies.
- [ ] CSI/External Secrets integrations control copies, caches, and rotation.
- [ ] Rotation is tested; applications can reload new versions.
- [ ] Revocation is executed at the credential-issuing system.
- [ ] TLS/private keys and encryption keys have separate lifecycles.
- [ ] CI/CD, GitOps, registries, and runners do not hold overly broad permissions.
- [ ] Backups, etcd snapshots, and support bundles are encrypted, access-controlled, and retained appropriately.
- [ ] Namespaces/tenants and production/non-production are separated.
- [ ] Admission policies block dangerous configurations and exceptions have owners.
- [ ] Logs, traces, and audits never record raw secret values.
- [ ] Alerts exist for anomalous access, RBAC drift, and stale credentials.
- [ ] Incident response, revocation, rotation, and re-verification procedures exist.

## Conclusion

Secrets are credentials and keys capable of unlocking access to applications, clusters, and cloud services. In containers/Kubernetes, risk spans source control, CI/CD, Kubernetes API, and etcd down to nodes, volumes, processes, logs, and backups. Effective protection requires RBAC least privilege, workload identity, encryption at rest, controlled distribution, rotation/revocation, and auditing. A Kubernetes Secret is only a storage and delivery mechanism; Base64 is not encryption, namespaces are not absolute boundaries, and external secret managers do not remove responsibility for protecting values once received by workloads. When every secret has a clear owner, consumer list, scope, and lifecycle, organizations reduce credential leaks and limit impact when a workload or pipeline is compromised.
