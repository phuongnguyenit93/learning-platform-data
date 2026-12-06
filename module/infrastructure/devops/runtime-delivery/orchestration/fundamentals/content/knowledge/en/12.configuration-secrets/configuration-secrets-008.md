# Coordinating Secret Rotation Between Applications and External Systems

In the DEVOPS_ORCHESTRATION_FUNDAMENTALS module, workloads on a cluster often require credentials to connect to databases, message brokers, cloud services, partner APIs, or TLS endpoints. Credentials may be passwords, API keys, tokens, private keys, or certificates. These values must be rotated periodically or immediately upon suspected exposure. Secret rotation is complete only when the external system accepts the new credential, every application replica has switched to using the new credential, and the old credential has been safely revoked.

Kubernetes Secrets help distribute sensitive data to Pods, yet a Secret itself neither rotates credentials on the target system nor guarantees the application is already using the new value. Applications must have mechanisms to re-read configuration, establish new connections, and close old ones. Credential-issuing systems must support a transition window or a controlled key-change workflow to avoid service disruption.

## 1. Secret Rotation Is a Coordinated Process

A secret typically involves at least two participating parties:

- **The system issuing or verifying credentials:** database, broker, cloud provider, partner API, or identity management system. This is where valid credentials are determined.
- **The application using credentials:** the workload in Kubernetes that reads the credential and uses it to authenticate when opening connections or calling APIs.

Kubernetes Secrets, external secret managers, or CSI drivers are distribution layers delivering values to workloads. They are not necessarily the authority verifying credentials. If you update only the value in a Kubernetes Secret without updating the external database or API, the application will present a credential the target system rejects. If you change the password on the target system before the application receives the new value, replicas still using the old password can lose connectivity.

A rotation workflow must answer four questions:

1. Where is the new credential created, and when does the target system begin accepting it?
2. How is the new value delivered to each replica?
3. How does the application detect the change and transition active connections?
4. When can the old credential be revoked without disrupting replicas or jobs still using it?

## 2. Credential Lifecycle and Transition States

A typical rotation cycle has these phases:

1. **Prepare:** generate new credentials or certificates on the target system; if possible, keep old credentials active during a transition window.
2. **Distribute:** update the secret manager or Kubernetes Secret with the new value.
3. **Reload:** the application reads the new value, validates its format, and creates new connections.
4. **Verify:** confirm all replicas and workers authenticate successfully using the new credential.
5. **Drain:** wait for old connections, transactions, jobs, or sessions using the old credential to finish.
6. **Revoke:** revoke the old credential on the target system.
7. **Audit:** record the credential version, change timestamp, verification results, and the actor or system executing the rotation.

~~~~mermaid
flowchart TD
    A[Create new credential in target system] --> B[Distribute new secret]
    B --> C[Application receives and reloads]
    C --> D[Replicas open connections with new credential]
    D --> E{All replicas verified?}
    E -->|Not yet| F[Keep old credential and handle failing replicas]
    F --> C
    E -->|Yes| G[Drain connections and jobs using old credential]
    G --> H[Revoke old credential]
    H --> I[Audit and close rotation]
~~~~

If the target system allows only one password at a time, you may need a maintenance workflow or two separate principals to create an overlap window. For certificates, you may need a phase trusting both the old and new CA before swapping certificates and then removing the old CA. Specific mechanics depend on the target system's capabilities.

## 3. Kubernetes Secrets Store and Distribute Sensitive Data

Secrets are namespaced resources used to hold data such as passwords, tokens, or certificates. Pods can receive Secrets via environment variables or mounted files. Example:

~~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-db-credential
  namespace: shop
type: Opaque
stringData:
  username: orders_app
  password: REPLACE_WITH_SECRET_FROM_APPROVED_SOURCE
~~~~

This example uses a placeholder string to illustrate structure; never put real passwords into manifests committed to Git. The `stringData` field lets you send plaintext strings to the API server, which Kubernetes then stores in the `data` field in Base64. Base64 is only a representation encoding, not security encryption.

A Pod can mount a Secret as files:

~~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: ghcr.io/example/orders-api:1.0.0
          volumeMounts:
            - name: database-credential
              mountPath: /var/run/secrets/orders-db
              readOnly: true
      volumes:
        - name: database-credential
          secret:
            secretName: orders-db-credential
            defaultMode: 0400
~~~~

The application reads username and password from the mounted files. Read-only mounts restrict containers from modifying Secret contents via the volume. File permissions must match the user running the process; verify security context and group settings against the actual image.

## 4. Updating a Secret Does Not Mean the Application Uses the New Value

Update behavior depends on how the Secret is supplied to the container:

| How Secret Enters Pod | When the Secret Changes | What the Application Must Do |
|---|---|---|
| Environment variable | Value inside running process does not change | Restart or roll out Pod for process to receive new value |
| Standard Secret volume | Kubelet updates volume contents via eventual synchronization | Application must re-read file and reload configuration |
| Secret volume via `subPath` | Does not receive automatic updates like normal volume mounts | Replace Pod or change mount method |
| External Secrets Operator syncing to Kubernetes Secret | Secret value updates on configured interval or refresh mechanism | Apply corresponding env/volume update behavior |
| Secrets Store CSI Driver | Refresh depends on driver, provider, and rotation settings | Application must re-read file; verify driver support and refresh interval |

Standard Secret volumes do not guarantee changes appear instantly. Kubelet takes time to sync and update the projection. If the application reads the file only at startup, the file may change on disk while the process continues using the old value in memory.

With environment variables, values are bound to the process environment when the container is created. Updating the Secret object does not alter the environment of a running process. New Pods must be created, typically via `rollout restart` or reliable rollout automation.

Avoid using `subPath` for Secrets that need in-place updates, as files mounted through `subPath` do not receive Secret updates via normal projected volume mechanics. If file-based rotation is needed, mount the entire Secret directory and design the application to re-read files.

## 5. Applications Must Support Safe Reloading

Applications must detect when credentials change and switch to the new version without breaking in-flight requests. A common pattern is:

1. Read the complete new credential set from the file or secret provider.
2. Validate that all fields are present, properly formatted, and unexpired.
3. Build a new connection pool or client with the new credentials.
4. Perform a health check or lightweight verification against the target system.
5. Route new requests to the new pool/client.
6. Stop sending new requests to the old pool and wait for active transactions and requests to complete.
7. Close the old pool and scrub old credentials from memory if the runtime permits.

If validating the new credentials fails, the application should continue using the old pool while old credentials remain valid, emit an alert, and retry with backoff. Never write passwords, tokens, or private keys into logs when reporting errors.

For Secret volume files, the application should reopen the file upon detecting changes. Because projected volumes swap symlinks to new internal directories, watchers tracking only a specific inode/file can miss updates. Implementations should watch the mount directory or re-read periodically, reopening the file path rather than keeping an old file descriptor open indefinitely. Test behavior on the real runtime and filesystem.

## 6. Rotating Database Passwords Without Service Disruption

Suppose three API replicas connect to PostgreSQL using one application account. If the database allows only one password and changing it immediately invalidates the old password, existing pooled connections might keep running briefly, while new connections from older Pods will fail. A safe process requires creating an overlap window.

One option is using two accounts with equivalent permissions during the transition:

- Create a new principal with the minimum permissions needed by the application.
- Issue a new credential and verify login works.
- Update the Secret or external secret provider.
- Have Pods reload or roll out to create new pools.
- Monitor connections by username, confirming no replicas still use the old principal.
- Drain old connections and revoke the old principal.

If the database or target system supports two concurrent passwords for the same principal, leverage that capability. If overlap is unsupported, establish a specific ordered credential swap plan, potentially requiring a brief maintenance window. Never assume every database supports two active passwords at once.

## 7. Example Rotation Sequence with Two Principals

Suppose the system has an old account `orders_app_v1` and a new account `orders_app_v2`. Deployment steps can be:

~~~~text
Phase 1: Database
  - Create orders_app_v2 with minimum required permissions.
  - Issue a new password and verify connectivity.
  - Keep orders_app_v1 active during the transition phase.

Phase 2: Secret provider
  - Write orders_app_v2 username/password to the secret store.
  - Sync to Kubernetes Secret or mount via CSI.

Phase 3: Application
  - Trigger reload or Pod rollout.
  - Each replica creates a connection pool using orders_app_v2.
  - Check auth errors, connection counts, and readiness status.

Phase 4: Verify
  - Confirm all replicas and workers use orders_app_v2.
  - Confirm no jobs or new connections use orders_app_v1.
  - Wait for active transactions using the old principal to complete.

Phase 5: Revoke
  - Disable or delete orders_app_v1.
  - Confirm no clients still depend on the old credential.
  - Record rotation outcome.
~~~~

The new account should hold least-privilege permissions and never share a database admin account. If the application includes multiple components or long-running workers, check every consumer, not only the API Pods.

## 8. Rotating External Service API Keys or Tokens

For external APIs, credential issuers often support multiple active keys simultaneously over a window. The workflow then mirrors the database case:

- Create a new key in the provider's portal or admin API.
- Update the secret manager and distribute the new value.
- Have the application build a new client or reload the token.
- Confirm new requests succeed and auth error metrics do not spike.
- Wait for in-flight requests and long jobs using the old key to finish.
- Revoke the old key and check provider-side audit logs.

Short-lived tokens usually require automated refresh workflows rather than manual replacement. Workloads can use workload identity or federation to fetch temporary tokens, reducing the need to store long-lived secrets. This still requires managing audiences, scopes, lifetimes, service account permissions, and refresh resilience when the provider is temporarily unavailable.

Never use one shared API key across all environments. Separating dev, staging, and production credentials limits impact if one environment is compromised.

## 9. Rotating TLS Certificates and CAs

Certificate rotation must coordinate both server/client certificates and trust stores. If you swap in a new certificate signed by a new CA before clients trust that CA, TLS handshakes will fail. If you remove the old CA too early, clients or backends not yet updated can no longer verify certificates.

A CA rotation workflow typically has two stages (plus cleanup):

1. **Expand trust:** update clients and servers to trust both the old CA and the new CA.
2. **Swap certificates:** issue and deploy new certificates; verify TLS handshakes and hostnames/SANs.
3. **Narrow trust:** once all old certificates expire or have been replaced, remove the old CA from trust bundles.

Private keys must be strictly protected. Never put private keys into images, source control, or logs. Monitor certificate expiry, refresh timestamps, and handshake errors to catch failed rotations before certificates expire.

For Secrets holding TLS certificates, the application or proxy must reload the certificate after files update. Some servers read certificates only at startup; those require a controlled Pod rollout. Verify both inbound and outbound directions if the application both serves and calls TLS services.

## 10. External Secret Managers and CSI

Instead of storing secret origins in manifests, organizations can use an external secret manager such as a cloud KMS/vault or internal vault. Kubernetes workloads retrieve credentials via one of these patterns:

- **External Secrets Operator:** a controller reads secrets from the provider and syncs them into Kubernetes Secrets. Refresh intervals, provider access permissions, and error handling depend on configuration.
- **Secrets Store CSI Driver:** mounts secrets from an external provider into Pods as volumes. Automatic refresh depends on the driver, provider, and rotation settings; not all providers behave identically.
- **Workload identity:** Pods use an identity bound to a ServiceAccount or workload identity to request temporary tokens from the provider without storing static access keys.

These patterns solve secret retrieval and distribution, yet the application must still load new values and replace active connections/clients. If an operator syncs Secrets every minute, upstream provider changes may not reach Pods right away. If the app does not reload, new values still go unused.

When selecting a solution, evaluate controller/CSI provider permissions, namespace scoping, audit logs, offline caching when the provider disconnects, refresh intervals, behavior when a secret is deleted, and Pod startup behavior while the secret provider is unavailable.

## 11. RBAC and Protecting Kubernetes Secrets

Secrets reside in the Kubernetes API. Anyone permitted to read Secrets in a namespace can retrieve sensitive data. Therefore:

- Restrict `get`/`list`/`watch` on Secrets by namespace and required ServiceAccounts.
- Never grant read access to all Secrets to every developer or workload.
- Avoid `list` on Secrets if only one specific Secret must be read; `list` can expose many values.
- Enable encryption at rest for Secret data in the datastore per cluster configuration.
- Protect transport to the API server with TLS and control API access.
- Never print Secrets into logs, terminal captures, events, annotations, or pipeline outputs.
- Restrict `exec` into Pods and node debugging privileges that can read mounted files.
- Use audit policies to track access and edits to sensitive resources.

Secret data appearing as Base64 in YAML does not mean data is encrypted. Encryption at rest must be configured separately for the datastore; manage encryption keys and key-rotation procedures per platform policy. API Secret read rights and etcd access must also be controlled.

## 12. Preventing Secret Leaks in Pipelines and Manifests

Never commit real credentials to Git, Dockerfiles, image layers, public Helm values, or CI logs. Never pass passwords via command-line arguments if they risk appearing in process lists or logs. Prefer secret managers, workload identity mechanisms, and controlled distribution paths.

Practical guidelines:

- Use placeholders in examples and sample manifests; inject values at runtime from approved sources.
- Separate permissions to create Secrets from permissions to deploy workloads where required by the security model.
- Restrict who can edit Deployments to mount Secrets; permission to edit PodSpec can indirectly allow reading any Secret a Pod can mount.
- Never place secret values into annotations, labels, or checksums easily reversed when secrets have low entropy.
- If local manifest files containing secrets must be used temporarily, protect file permissions, keep them out of Git, and delete them securely after use.
- Scan repositories and artifacts for committed credentials; when found, revoke the credential rather than merely removing it from a new commit.

## 13. Coordinating Rollouts When Secrets Are Passed via Environment Variables

If an application receives a password via an environment variable, existing Pods will not receive new values when the Secret object is updated. New Pods must be created. A common sequence is updating the Secret and running a Deployment rollout restart:

~~~~bash
kubectl apply -f orders-db-secret.yaml
kubectl rollout restart deployment/orders-api -n shop
kubectl rollout status deployment/orders-api -n shop
~~~~

These commands illustrate the workflow. In production, verify the target system already accepts the new credential before restarting, and configure appropriate readiness probes, `maxUnavailable`, and `maxSurge` to preserve capacity. Monitor authentication logs and replica status throughout the rollout.

Checksum annotations or dedicated controllers can trigger rollouts when Secrets change, though you must avoid putting raw secret values into annotations. If using hashes, weigh exposure risks for low-entropy secrets and store only an opaque change marker that cannot derive the secret.

## 14. Rotating File-Based Secrets Without Restarting Pods

If an application reads Secrets via a volume and supports reloading, Pod restarts may not be needed. Workflow:

1. Update the Secret object or external secret source.
2. Wait for kubelet/CSI provider to update files inside the volume.
3. The application detects the change or re-reads periodically.
4. The application verifies the new credential and builds a new client/connection pool.
5. Shift traffic to the new client, then drain the old client.
6. Verify metrics and logs before revoking the old credential.

Never assume files update the instant the API update succeeds. Measure actual sync times and configure a sufficiently long overlap window on the target system. If a provider or node experiences a partition, Pods may continue seeing old values; rotation workflows need timeouts, retries, and alerts when replicas fail to update.

## 15. Handling Failed Rotations and Rollbacks

Rotation can fail at many steps: the target system rejects the new credential, the secret provider fails to sync, Pods do not reload, the new pool fails to connect, or an old worker runs long. Never revoke the old credential the moment just one replica succeeds.

A rollback plan must clarify:

- How long does the old credential remain valid?
- Can we revert to the old credential without broadening permissions or creating vulnerabilities?
- If the old credential was exposed, how can we roll back without reactivating a compromised credential?
- How do we confirm every replica, cron job, worker, and background task uses the new credential?
- Who holds authority to halt rotation or revoke credentials?

If the old credential was compromised, never restore it merely for an easier rollback. Handle it as a security incident: revoke the compromised key, issue a clean new key, isolate blast radius, and accept degraded functionality or maintenance if needed.

## 16. End-to-End Rotation Observability

Track distribution status and credential usage status separately:

| Signal | What to Verify |
|---|---|
| Current Secret version | Which version are the provider and Kubernetes Secret on? |
| Refresh/sync timestamp | When was the Secret last synchronized? |
| Replica adoption | How many Pods have reloaded or rolled out to the new version? |
| Authentication success/failure | Does the target system accept the new credential? |
| Connection pool identity | Which principal or certificate are new connections using? |
| Old credential usage | Are any requests, connections, or jobs still using the old credential? |
| Certificate expiry/handshake errors | Is the new certificate loaded and verified properly? |
| Rotation duration | Did prepare-to-revoke stay within the expected window? |

Never record secret values or tokens in metric labels, logs, or traces. You can log non-sensitive version IDs, key IDs, or a rotation identifier to correlate events. Alerts should fire if a replica fails to update within deadline, authentication errors rise, certificates near expiry, or old credentials remain in use past the deadline.

## 17. Practical Workflow for Inspecting a Rotation

The following commands inspect Kubernetes state without printing Secret contents:

~~~~bash
# View Secret name and update marker without decoding data
kubectl get secret orders-db-credential -n shop \
  -o custom-columns=NAME:.metadata.name,UPDATED:.metadata.resourceVersion

# View running Pods and creation timestamps
kubectl get pods -l app=orders-api -n shop -o wide

# View rollout progress
kubectl rollout status deployment/orders-api -n shop

# View restart counts and container status
kubectl get pods -l app=orders-api -n shop

# View recent workload events
kubectl get events -n shop --sort-by=.lastTimestamp

# Check ServiceAccount permission on the Secret
kubectl auth can-i get secret/orders-db-credential \
  --as=system:serviceaccount:shop:orders-api -n shop
~~~~

`resourceVersion` changes when an object is updated, though it is not a provider-defined secret version ID. To verify the new credential is truly in use, check safe metrics or logs from both the application and target system; inspecting the Secret object alone is insufficient.

Do not run `get Secret` with YAML/JSON output in shared terminals or CI logs unnecessarily, as output contains Base64-encoded data. Never decode values solely to confirm a Secret exists; rely on metadata and application-level authentication checks.

## 18. Scenario: Rotating Database Credentials Across Three Replicas

A Deployment has three API Pods and a worker group sharing a credential to connect to a database. Operations needs to rotate the credential periodically without stopping the entire service.

First, the DBA creates a new principal with least privilege and verifies connectivity from a test environment. The new credential is written to the secret manager, and a controller syncs it to the Kubernetes Secret. The Deployment mounts the Secret as a file and the application supports reloading. Each Pod reads the updated file, builds a new pool, runs a health check, and shifts requests to the new pool.

During rollout/reload, the database continues accepting the old credential. The team monitors connections by principal and confirms all three API Pods and the workers have switched to the new principal. Old connections drain; long-running jobs finish or terminate by deadline. Once no usage of the old principal remains, the DBA revokes it and the team monitors for post-revocation auth errors.

If one Pod fails to update because its node lost connectivity to the secret provider, rotation is not complete. Keep the old credential valid while resolving the issue if it has not been compromised. The team can restore the failing Pod to healthy state, confirm reload, and only then proceed with revocation. If rotation was triggered because the old credential leaked, prioritize revocation per incident procedures and accept emergency cutover rather than prolonging overlap.

## 19. Secret Rotation Design Checklist

- Are the credential issuer and credential verifier clearly identified?
- Does the target system support two-credential overlap, or what principal swap sequence is required?
- Is the credential delivered via Secret volume, environment variable, CSI, or workload identity?
- Are the refresh mechanism interval and convergence time measured?
- Does the application reload and verify new credentials before swapping clients/pools?
- Are old connections, transactions, streams, and long workers drained before revocation?
- Can we verify that all replicas and consumers already use the new credential?
- Is rollback safe if the old credential has not been compromised?
- Are RBAC, encryption at rest, audit logs, and secret manager permissions restricted?
- Do logs, metrics, traces, and pipelines avoid leaking secret values?
- Are alerts configured for un-updated replicas, auth errors, and expiring certificates?
- Do revocation and post-rotation verification have a clear owner?

## 20. Key Takeaways

- Secret rotation is an end-to-end workflow spanning credential issuer, distribution layer, application, and credential verifier.
- Kubernetes Secrets only store and distribute data; they do not change database passwords or revoke provider API keys automatically.
- Secrets passed via environment variables require creating new Pods for processes to receive new values; Secret volumes update eventually and applications must reload files.
- Mounts via `subPath` do not receive Secret updates via normal projected volume mechanics.
- Applications must create and verify new connections/clients, switch requests, drain old connections, and only then finish rotation.
- Credential overlap enables zero-downtime transitions when supported by the target system; otherwise, use alternate principals or controlled maintenance windows.
- Certificate rotation requires coordinating trust bundles, new certificates, and when the old CA is removed.
- External secret managers, External Secrets Operator, and CSI drivers assist distribution; refresh depends on provider, driver, and configuration.
- Base64 is not encryption; least-privilege RBAC, encryption at rest, auditing, and pipeline controls are required.
- Revoke old credentials only after verifying all replicas, workers, connections, and jobs have transitioned, except during emergency incident revocation.

When coordinated properly between applications and external systems, credentials can be replaced under control, reducing the lifetime of old secrets and minimizing disruption during rollouts, reconnects, or active work.
