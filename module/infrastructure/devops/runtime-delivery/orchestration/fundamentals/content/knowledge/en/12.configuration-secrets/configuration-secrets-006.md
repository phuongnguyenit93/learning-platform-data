# Managing Keys, Certificates, and Credentials Across Their Lifecycle

Workloads in Kubernetes often need credentials to call databases, access APIs, pull private images, or authenticate with other services. They may also need TLS certificates to protect connections and cryptographic keys to sign, encrypt, or decrypt data. These assets have their own lifecycle: they are created, distributed, used, rotated, revoked, and deleted.

Kubernetes provides `Secret` to deliver sensitive data into Pods, yet `Secret` is only one part of a secret management workflow. Administrators still need to configure RBAC, encryption at rest, node access controls, credential delivery methods, rotation schedules, and verification that applications have stopped using old values. For larger systems, an external secret manager or certificate management service typically handles issuance and rotation.

## 1. Distinguishing Configuration, Credentials, Keys, and Certificates

These types of data are often passed into containers in similar ways, but their purposes and protection requirements differ.

| Type | Examples | Purpose | Suitable Management Approach |
| --- | --- | --- | --- |
| Regular configuration | Service name, port, feature flag, log level | Adjust application behavior | ConfigMap or external configuration |
| Credentials | Username/password, API token, database password | Prove identity or access rights | Secret, external secret manager, workload identity |
| Cryptographic keys | Private signing key, encryption key, key-encryption key | Sign, encrypt, or decrypt | KMS/HSM or secret manager with access controls and rotation |
| Digital certificates | TLS certificate, CA certificate | Authenticate identity and establish TLS connections | PKI, cert-manager, or certificate issuance service |

`ConfigMap` is for non-sensitive configuration. `Secret` is for sensitive data, though the resource type name alone does not guarantee that data is encrypted or that user access is restricted. Never put passwords, private keys, or tokens into ConfigMaps, images, source repositories, or logs.

## 2. How Do Kubernetes Secrets Store and Supply Data?

A `Secret` is an API object in a namespace containing key-value pairs. Pods can reference a Secret to inject values into environment variables, mount them as files, or use them as `imagePullSecrets` to pull images from private registries.

Common Secret types:

| Type | Purpose |
| --- | --- |
| `Opaque` | General-purpose Secret with user-defined key-value pairs |
| `kubernetes.io/tls` | Contains TLS certificate and private key, typically using keys `tls.crt` and `tls.key` |
| `kubernetes.io/dockerconfigjson` | Registry authentication credentials in the `.dockerconfigjson` key |
| `kubernetes.io/service-account-token` | Legacy-style token bound to a ServiceAccount; should not be newly created for typical workloads |

### Base64 Data Does Not Mean Encryption

The `data` field in a Secret uses Base64 representation to transmit binary data through the API. Base64 is only an encoding; anyone holding the value can decode it without a key. `stringData` lets you declare plaintext values when creating or updating an object, though the API server converts the data into `data` upon storage.

Illustrative Secret structure example (the values below are placeholders, not real credentials):

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-db-credentials
  namespace: commerce
type: Opaque
stringData:
  username: <database-username>
  password: <database-password>
```

Do not commit Secrets containing real values into Git. Even when using `stringData`, manifests can expose secrets through pull requests, Git history, build artifacts, or pipeline logs. Create objects from a secret manager or controlled security workflow.

### Injecting Secrets into a Pod

Individual keys can be passed into environment variables:

```yaml
env:
  - name: DB_USERNAME
    valueFrom:
      secretKeyRef:
        name: orders-db-credentials
        key: username
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-db-credentials
        key: password
```

Or Secrets can be mounted as files:

```yaml
volumes:
  - name: db-credentials
    secret:
      secretName: orders-db-credentials
      defaultMode: 0400
containers:
  - name: orders
    image: example.com/commerce/orders:1.0
    volumeMounts:
      - name: db-credentials
        mountPath: /var/run/credentials
        readOnly: true
```

The application can read username and password from `/var/run/credentials/username` and `/var/run/credentials/password`. Read-only mounts and minimal file permissions help reduce accidental modification or unintended reading; verify the container's UID/GID to ensure legitimate processes can still read the files.

### Environment Variables or Mounted Files?

| Delivery Method | Advantages | Limitations to Know |
| --- | --- | --- |
| Environment variable | Easy integration with apps that read env vars | Values are captured when the container starts; child processes or debug tools may read the environment |
| Secret volume | Application reads files; volume can be updated via projection | Application must re-read or reload; updates are eventual consistency |
| CSI secret volume | Can mount directly from an external secret provider | Depends on CSI driver, provider, and rotation configuration |

Standard Secret volumes are updated by kubelet after a Secret changes, though not instantaneously. Mounts using `subPath` do not receive automatic updates. Values already injected into environment variables do not change when a Secret is updated; restarting the container or Pod is required to receive new values. Even after a volume updates, the application must still re-read files or reload configuration to use the new values.

## 3. Protecting Secrets in the Control Plane and on Nodes

Secrets are stored in etcd alongside cluster state. In a default Kubernetes configuration, Secret data is not automatically encrypted at the etcd storage layer. Consequently, restricting read permissions and enabling encryption at rest are two critical defense layers.

### Encryption at Rest

Administrators can configure an encryption provider on the API server to encrypt sensitive resources when written to etcd. The provider may use a local key or integrate with an external KMS. When using a KMS, the master encryption key is managed and protected by the KMS service; key backup, rotation, and recovery procedures must be in place.

Checklist items to verify:

- Secrets are covered by the API server's encryption provider configuration.
- Encryption keys are protected and have a recovery procedure when rebuilding the control plane.
- Older data has been re-encrypted after changing encryption configuration; merely changing configuration does not automatically re-encrypt all existing objects in etcd.
- Etcd snapshots/backups are also protected, since backups can contain sensitive data.
- KMS access permissions are restricted to the control plane and genuinely necessary components.

Encryption at rest protects data stored in etcd or backups. It does not stop users with permission to read Secrets via the Kubernetes API, processes with mounted Secrets, or administrators with root access on nodes from reading decrypted data.

### RBAC and the Principle of Least Privilege

`get`, `list`, or `watch` permissions on Secrets can expose secret contents. In particular, namespace-scoped `list`/`watch` allows reading more Secrets than a single workload requires. Scope by namespace, resource name, and verb.

Example granting a ServiceAccount `get` permission on exactly one Secret in a namespace:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-app
  namespace: commerce
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-orders-db-credentials
  namespace: commerce
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["orders-db-credentials"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-app-read-db-credentials
  namespace: commerce
subjects:
  - kind: ServiceAccount
    name: orders-app
    namespace: commerce
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-orders-db-credentials
```

Pod using that ServiceAccount:

```yaml
spec:
  serviceAccountName: orders-app
  containers:
    - name: orders
      image: example.com/commerce/orders:1.0
```

If a Secret is only referenced in the Pod spec, kubelet retrieves the Secret to mount it or populate environment variables; the application does not necessarily need API permissions to read Secrets. Do not grant `get/list/watch secrets` to a ServiceAccount if the application does not directly call the API to read them.

Namespaces help partition resources and Role scopes, but are not an absolute security boundary. Anyone with `cluster-admin`, etcd access, or root on a node may be able to access sensitive data. Protect the control plane, nodes, and operational workflows alike.

### Reducing Access to ServiceAccount Tokens

Pods typically receive a projected ServiceAccount token to call the Kubernetes API. If a workload does not need the API, disable automatic mounting:

```yaml
spec:
  automountServiceAccountToken: false
  containers:
    - name: app
      image: example.com/apps/app:1.0
```

When a workload must authenticate to the API server, use a projected bound token with an appropriate lifetime, audience, and RBAC permissions. Kubelet can refresh tokens projected into volumes. Avoid creating legacy long-lived tokens in Secrets or copying tokens into images and configuration files.

## 4. TLS Certificates and Private Keys

TLS protects data in transit and authenticates the remote peer. A server certificate typically contains a public key, identity (Subject/SAN), issuer, validity period, and CA signature. The corresponding private key must be kept secret.

In Kubernetes, a `kubernetes.io/tls` Secret usually contains:

- `tls.crt`: the server certificate, optionally accompanied by the certificate chain.
- `tls.key`: the corresponding private key.

Example creating a Secret from files stored securely on an administrative machine:

```bash
kubectl create secret tls shop-tls \
  --cert=/secure/path/tls.crt \
  --key=/secure/path/tls.key \
  --namespace=commerce
```

Paths in this example are placeholders. Never put private key contents into logged terminal transcripts, shell history, tickets, or chats. Use secure file transfer workflows and remove temporary copies per policy after creating the Secret.

An Ingress or Gateway can reference a TLS Secret to terminate TLS at the entry point. Applications inside the cluster can also mount certificates to establish mTLS or TLS connections to other services. Having a Secret of type TLS does not automatically validate that the certificate matches the hostname, is unexpired, or is trusted by clients; verify the chain, SANs, expiration, and that the private key matches the public key.

### Issuing and Renewing Certificates

Kubernetes provides the `CertificateSigningRequest` API, though approval and issuance require supporting components. A common solution is cert-manager or an internal PKI:

1. The application or Ingress declares a certificate requirement.
2. An Issuer/ClusterIssuer identifies the CA or ACME provider authorized to issue certificates.
3. The controller generates or manages the private key and submits the signing request.
4. The certificate is stored in the target Secret.
5. The controller monitors expiration and renews automatically before expiry per configuration.
6. The workload or Ingress controller reads the new certificate and reloads when needed.

Renewing the Secret does not guarantee every process is already using the new certificate. An Ingress controller may watch the Secret and reload automatically; an application managing its own TLS listener may require a reload signal or Pod restart. Verify actual consumer behavior.

## 5. ServiceAccounts, Workload Identity, and Cloud Credentials

A workload may need to call cloud object storage, a secret manager, a message queue, or cloud APIs. A simple yet risky approach is storing a long-lived access key in a Secret. When supported, use **workload identity** or federation so the workload receives short-lived credentials tied to its ServiceAccount identity.

High-level flow:

1. The Pod runs with a designated ServiceAccount.
2. The workload receives a projected token with an appropriate audience.
3. The provider validates the token or exchanges it via OIDC federation.
4. The provider issues short-lived credentials carrying permissions bound to the workload identity.
5. The SDK or agent refreshes credentials before expiration.

This reduces the need to store static access keys in Secrets. However, you must accurately configure trust relationships, audiences, subject mappings, cloud IAM permissions, and token lifetimes. If a workload does not need cloud access, do not assign an identity or role broader than required.

## 6. External Secret Managers and CSI Drivers

When credential counts grow large or centralized rotation is needed, organizations can use an external secret manager outside Kubernetes. Two common integration patterns differ in how they store and distribute data.

| Integration Method | How It Works | Security and Operational Notes |
| --- | --- | --- |
| External Secrets Operator or similar controller | Reads secrets from the provider and syncs them into Kubernetes Secrets | Applications use familiar Secrets; copies still reside in etcd so RBAC and encryption at rest remain required |
| Secrets Store CSI Driver | Mounts secrets from the provider into Pods via a CSI volume | Can avoid creating Secret copies in the API if sync is disabled; verify driver, provider permissions, and rotation |
| Direct workload identity | Application obtains short-lived credentials from an identity provider | Avoids static credential storage; application/SDK must support token exchange and refresh |

External Secrets Operator typically creates Kubernetes Secrets from an external source periodically or via refresh mechanisms. Both the upstream secret manager and the Kubernetes copies must be protected.

The Secrets Store CSI Driver can mount contents directly into Pods from a provider via `SecretProviderClass`. Automatic mount updates depend on rotation settings and the driver; if syncing to Kubernetes Secrets is enabled, those copies are subject to normal Secret protection requirements. Pods must be granted an appropriate identity for the CSI provider to authenticate.

Do not treat an external manager as automatically secure. Restrict read permissions per workload, enable auditing, protect connections to the provider, manage caching, and verify behavior when the provider is unreachable.

## 7. Rotation: Replacing Keys and Credentials Without Service Disruption

**Rotation** means replacing credentials, private keys, or certificates on a schedule or when risk is suspected. The goal is to limit how long any secret remains valid and reduce impact if exposed.

A safe rotation workflow typically includes these steps:

1. **Prepare new value:** generate the new credential/key/certificate and store it in the secret manager or target Secret.
2. **Allow transition:** if supported by the system, allow both old and new values concurrently for a window so replicas can switch over.
3. **Update distribution:** update the Kubernetes Secret, external secret reference, or certificate resource.
4. **Load new value into workloads:** applications re-read files, reload configuration, or roll out Pods per supported mechanisms.
5. **Verify:** check all replicas, dependency connections, TLS handshakes, authentication error logs, and metrics.
6. **Revoke old value:** invalidate the old credential at the issuing system after confirming no consumers remain.
7. **Record audit trail:** record the version, timestamp, actor/method, and outcome without writing secret values to logs.

### Example: Database Password Rotation

If the database permits two credentials to coexist, create a new password with equivalent permissions, update the Secret, wait for Pods to load the new password, and confirm successful connections—then revoke the old password. If the database only allows a single password per user, use an alternate user or a planned cutover window to prevent some Pods from continuing to use the old value.

When a Secret is updated:

- Environment variables do not change automatically; restart containers/Pods.
- Secret volumes update with eventual consistency, except when mounted via `subPath`; the application must re-read files.
- With External Secrets Operator, sync timing depends on the refresh interval or event mechanism.
- With a CSI driver, verify rotation support and whether consumers re-read mounts.

### Rotating TLS Certificates and CAs

For certificates, begin renewal well ahead of expiration to handle issuance failures or rollout delays. For CA rotation, clients may need to trust both the old CA and new CA during transition. The usual sequence is distributing the new trust bundle first, swapping server certificates, verifying client connections, and only then removing the old CA.

### Rotating Data Encryption Keys

Keys used to encrypt long-lived data require a different workflow from password rotation. If older data was encrypted with an old key, the system still needs to decrypt it. Use a key version or key ID to track which key encrypted each record; new data is encrypted with the new key while old data is re-encrypted on schedule. Delete the old key only after migrating data, checking backups, and confirming no ciphertext still depends on it.

## 8. Revocation and Responding to Compromised Credentials

Deleting a Kubernetes Secret does not revoke credentials at the database, cloud provider, or external API. If a credential is exposed, disable it at the issuing system and block old consumers as soon as possible.

An incident response workflow may include:

1. Scope the incident: credential type, workloads, namespaces, providers, and suspected exposure window.
2. Revoke or disable the credential at the source; for certificates, revoke via CA processes if systems and clients check revocation.
3. Issue a new value and distribute it to legitimate workloads.
4. Restart/reload consumers to purge old values from process memory and connection pools.
5. Inspect audit logs, API access, database logins, and anomalous activity.
6. Remove unneeded copies per retention policy; protect backups and logs that may hold sensitive data.

You cannot guarantee a secret has vanished completely simply by deleting a Secret object. Values may persist in process memory, logs, backups, caches, temporary files, or external controller copies. Revocation at the source matters more than deleting the object.

## 9. Immutable Secrets and Version Management

A Secret can be declared `immutable: true` to block data updates after creation. This helps prevent accidental edits and reduces watch load for infrequently changing Secrets. When rotation is needed, create a new Secret with a new name or version and update the Pod template to reference the new version.

Example Pod template referencing a versioned Secret:

```yaml
spec:
  containers:
    - name: orders
      image: example.com/commerce/orders:1.0
      envFrom:
        - secretRef:
            name: orders-db-credentials-v2
```

Versioned Secrets make rollouts observable and reversible, though a cleanup process is needed to delete old versions once you are sure no Pods use them. If using a fixed name and updating in place, know clearly whether the application can reload or must restart.

## 10. Lifecycle Workflow from Issuance to Retirement

| Stage | Actions Required | Required Controls |
| --- | --- | --- |
| Issue | Generate credential/key/certificate via a suitable provider | Use reliable entropy sources and tools; restrict who/what roles can issue |
| Store | Store in KMS, HSM, secret manager, or Kubernetes Secret as needed | Encryption at rest, protected backups, auditing, and retention |
| Deliver | Supply to the right Pod or workload | Least-privilege RBAC, namespaces, workload identity, read-only mounts |
| Consume | App reads files/tokens or uses SDKs | No logging of values, limit process access, check permissions and expiry |
| Monitor | Track expiry, access timestamps, auth errors, and anomalies | Auditing, expiration alerts, clear inventory and ownership |
| Rotate | Replace with new value, update consumers, and verify | Controlled overlap, rollout/reload, check all replicas |
| Revoke | Disable old value at issuer/provider | Confirm consumers switched over, check lingering sessions/connections |
| Retire | Delete unused Secrets, key versions, or certificates | Follow retention policy, protect backups, confirm no data still needs decryption |

Every credential needs an owner, purpose, permission scope, issuer, consumer locations, expiration/rotation policy, and emergency procedure. Lacking an owner or not knowing which workloads use a credential poses major risk when rotation is urgent.

## 11. Troubleshooting Configuration and Secret Incidents

When an application cannot authenticate or a TLS handshake fails, isolate whether the error lies in delivery, access permissions, Secret contents, reloading, or the issuing system.

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Pod fails to start because Secret is not found | Wrong namespace/Secret name/key or object not yet created | `kubectl describe pod`; verify Secret name and namespace without printing values |
| Container misses new env var after rotation | Environment is read only when container starts | Check Pod template and rollout/restart status |
| Secret volume changed but app uses old password | App did not re-read file or mount uses `subPath` | Check mount path, reload mechanism, and app logs |
| `Forbidden` reading Secret via API | ServiceAccount lacks permission or RoleBinding is in wrong namespace | `kubectl auth can-i get secret/orders-db-credentials --as=system:serviceaccount:commerce:orders-app -n commerce` |
| TLS reports expired certificate or hostname mismatch | Certificate expired, wrong SAN, or consumer holds stale cert | Check certificate chain, SANs, validity dates, and Secret referenced by controller |
| TLS reports unknown authority | Missing CA bundle or incomplete CA rotation | Check trust store and CA/certificate rollout sequence |
| External secret fails to sync | Provider auth error, refresh interval, IAM, or controller/CSI error | Check custom resource status and controller/provider logs without dumping payloads |
| Old credential still works after deleting Secret | Credential not revoked at issuer or still cached in process | Revoke at provider, reload consumer, and inspect active sessions/tokens |

Safe inspection commands:

```bash
# Check Secret existence and metadata without printing contents
kubectl get secret orders-db-credentials -n commerce
kubectl describe secret orders-db-credentials -n commerce

# Check Pod and rollout
kubectl describe pod <pod-name> -n commerce
kubectl rollout status deployment/orders -n commerce
kubectl get pods -n commerce -o wide

# Check permissions without reading Secret values
kubectl auth can-i get secret/orders-db-credentials \
  --as=system:serviceaccount:commerce:orders-app -n commerce

# Inspect public certificate presented by an endpoint
openssl s_client -connect shop.example.com:443 \
  -servername shop.example.com -showcerts
```

Avoid running `kubectl get secret -o yaml` or `kubectl get secret -o json` in logged terminals unnecessarily; output may contain encoded sensitive data. If contents must be inspected, do so in a protected environment and omit values from reports.

## 12. Common Misconceptions

- **Secrets are encrypted by default:** incorrect. Base64 is encoding; configure encryption at rest for etcd and protect backups.
- **Only the Secret creator can read a Secret:** incorrect. RBAC permissions, control plane access, and node permissions govern who can access it.
- **If a Pod references a Secret, the app needs `get Secret` permission:** not necessarily. Kubelet distributes Secrets per the Pod spec; grant API permissions only if the app reads Secrets directly via the API.
- **Updating a Secret updates running environment variables:** incorrect. Container/Pod restarts are needed; volume mounts update with eventual consistency, though apps must reload.
- **Deleting a Secret revokes the credential:** incorrect. Revoke at the database, CA, cloud provider, or issuing system.
- **Every TLS Secret holds a valid certificate:** incorrect. Check the chain, SANs, expiration, private key, and trust store.
- **External secret managers eliminate all risks in Kubernetes:** incorrect. If a controller syncs into Kubernetes Secrets, data still sits in etcd and remains subject to RBAC/encryption policies.
- **Rotation only means changing the Secret value:** incorrect. Consumers must load the new value, verify operation, and the old credential must be revoked.
- **ServiceAccount tokens in Secrets are best for calling the API:** incorrect for modern workloads. Use short-lived projected bound tokens and grant them only when needed.
- **Deleting an old key immediately after creating a new one is always safe:** incorrect for data encrypted with the old key or clients still trusting an old CA; maintain a transition window and verify first.

## Self-Check

**Scenario 1:** A Secret holding a database password was updated, yet Pods keep authenticating with the old password. Explain the difference between using environment variables and Secret volumes, then propose remediation steps.

**Scenario 2:** An application group only needs to read the `orders-db-credentials` Secret. Why should you avoid granting `list` across all Secrets in the namespace? Propose least-privilege permissions.

**Scenario 3:** An Ingress uses a TLS Secret that is about to expire. Describe the process to issue, distribute, and verify the new certificate, including what to check on the consumer.

**Scenario 4:** A static cloud access key was exposed. Why is deleting the Kubernetes Secret insufficient, and what actions are required?

**Scenario 5:** A database encrypts long-lived data using an older key version. Why cannot the old key be deleted immediately after creating a new key?

Suggested Answers:

1. Environment variables are captured at container startup, requiring a restart/rollout. Secret volumes update with eventual consistency unless mounted via `subPath`, though the app must re-read or reload files. Verify all replicas use the new password before revoking the old one.
2. `list` can expose many unrelated Secrets. Grant `get` on the exact resource name in a namespace Role bound to a dedicated ServiceAccount; if the app does not call the API directly, do not grant Secret read permissions.
3. Issue a new certificate from the Issuer/PKI, update the target Secret, check that the Ingress/Gateway controller reloaded it, verify chain/SAN/expiry via a TLS handshake, and retire the old certificate only after consumers operate stably.
4. Disable/revoke the credential at the cloud provider, issue a new identity/credential, update workloads, reload/restart consumers, inspect audit logs, and delete unneeded copies. Deleting a Secret does not deactivate cloud keys.
5. Existing ciphertext still requires the old key for decryption. Retain the old key version during transition, re-encrypt necessary data and backups with the new key, verify restore capability, and only then retire the old key.

Managing secrets across their lifecycle requires controlling storage, access permissions, distribution, and revocation simultaneously. Kubernetes Secrets deliver sensitive data to workloads, while RBAC, encryption at rest, workload identity, secret managers, PKI, and rotation procedures ensure credentials and certificates remain properly scoped throughout the workload lifecycle.
