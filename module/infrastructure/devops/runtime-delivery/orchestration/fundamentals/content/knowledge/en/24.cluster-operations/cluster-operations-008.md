# Managing Certificates, Credentials, and Cluster Operational Configuration

Kubernetes relies on TLS certificates, tokens, kubeconfigs, and component configurations to protect the API, authenticate users, allow nodes to join the cluster, and let workloads communicate securely. When certificates expire, credentials leak, or configurations drift out of sync, the cluster can lose login capability, nodes can fail to reach the API server, controllers can stall, or applications can fail endpoint verification.

Cluster operational management therefore requires governing the lifecycle of three asset groups: **certificates and trust**, **credentials and identities**, and **control plane, node, and workload configurations**. Every change needs an owner, blast radius, effective window, verification method, and recovery path. Never wait until a certificate expires or a token leaks before figuring out how to rotate it.

## Identity and Certificate Map in a Cluster

A cluster typically involves multiple TLS connections and identity types:

| Component/Flow | Verified Identity | Common Mechanism |
|---|---|---|
| `kubectl` to API server | Client verifies server; API server verifies user/client. | Cluster CA bundle, client certificate, bearer token, or exec credential plugin. |
| Kubelet to API server | Node authenticates to the control plane. | Kubelet client certificate or bootstrap/rotation credentials. |
| API server to kubelet | API server verifies kubelet endpoint. | Kubelet serving certificate and matching trust configuration. |
| API server to etcd | Mutual client/server authentication per etcd config. | Etcd client certificate, peer certificate, and CA. |
| Control plane components | Components authenticate to the API server or each other per config. | Client certificates, service account identities, or dedicated credentials. |
| Pod to Kubernetes API | Workload authenticates using ServiceAccount identity. | Projected service account token, RBAC, and TLS server trust. |
| Pod to internal/external services | Client and server verify endpoints per application requirements. | TLS certificates, workload identity, Secrets, or mTLS/service mesh. |

Not all clusters follow the exact same model. Cloud-provider-managed clusters may retain control plane private keys and operate the CA outside user access. Self-managed clusters built with kubeadm typically hold PKI files on control-plane nodes. Identify your deployment model before running certificate administration commands.

```mermaid
flowchart TD
    A[Administrator / kubectl] -->|TLS + user credential| B[API server]
    C[Kubelet on node] -->|Client certificate/token| B
    B -->|TLS client identity| D[etcd]
    B -->|TLS client identity| E[Kubelet endpoint]
    F[Pod] -->|ServiceAccount token| B
    F -->|TLS / workload identity| G[Service or external API]
    H[CA and trust bundle] --> A
    H --> B
    H --> C
    H --> D
    H --> E
```

A certificate contains a public key, subject/identity, issuer, validity period, usage purposes, and CA signature. Clients must trust the CA or appropriate trust chain and verify that the server name matches a Subject Alternative Name (SAN). A valid-date certificate with the wrong SAN, an untrusted CA, or incorrect EKU can still cause TLS handshakes to fail.

## Distinguishing CA, Certificate, Private Key, and Kubeconfig

- **Certificate Authority (CA):** entity or system that issues and signs certificates. Root/intermediate CAs establish the trust chain.
- **Server certificate:** proves server identity to clients, typically carrying SANs for the DNS names/IPs used.
- **Client certificate:** authenticates a client to a server; in Kubernetes, certificate subject fields can map to username and groups.
- **Private key:** secret used to generate signatures or prove possession of the public key. Must never be shared like a public certificate.
- **CA bundle:** set of CA certificates clients use to verify peers.
- **Kubeconfig:** configuration containing cluster endpoints, user credentials, contexts, and default namespaces for Kubernetes tools.

A kubeconfig does not always embed certificates/keys directly. The `users` section may hold embedded client certificates/keys, bearer tokens, file paths to credentials, or an `exec` plugin fetching dynamic credentials. Because a kubeconfig can grant broad privileges, treat it as a sensitive asset.

Example kubeconfig structure with credentials omitted:

```yaml
apiVersion: v1
kind: Config
clusters:
  - name: production
    cluster:
      server: https://api.production.example.net:6443
      certificate-authority: /secure/cluster/ca.crt
contexts:
  - name: production-readonly
    context:
      cluster: production
      user: analyst
      namespace: monitoring
current-context: production-readonly
users:
  - name: analyst
    user:
      exec:
        apiVersion: client.authentication.k8s.io/v1
        interactiveMode: Never
        command: company-login
        args: ["get-token", "--cluster", "production"]
```

The `exec` plugin example illustrates dynamic credential issuance; command names, API versions, and flags must follow your organization's identity provider. Never store real tokens or private keys in documentation, repositories, or tickets.

## Managing Kubeconfig and Administrative Access

Kubeconfig determines the cluster, user, and context used by `kubectl`. A context combines a cluster, user, and namespace; picking the wrong context can execute destructive changes against production instead of development.

Basic inspection commands:

```bash
# List contexts
kubectl config get-contexts

# View current context
kubectl config current-context

# Switch context after verifying the target environment
kubectl config use-context production-readonly

# View the current context's default namespace and settings
kubectl config view --minify
```

Avoid running `kubectl config view --raw` in shared terminals or logged sessions, as depending on configuration it can print tokens, certificates, and private keys. When inspecting configs, extract non-sensitive fields and redact credentials before sharing.

### Access Granting Principles

- Issue distinct identities per user, workload, and automation; never share a single admin kubeconfig.
- Use RBAC `Role`/`RoleBinding` for namespace-scoped permissions; use `ClusterRole`/`ClusterRoleBinding` only when cluster scope is needed.
- Prefer least privilege by resource and verb; avoid `cluster-admin` for day-to-day work.
- Use short-lived credentials or `exec`/workload identity instead of long-lived tokens where supported.
- Bind permissions to identity provider groups/roles and revoke centrally when members leave.
- Log audit trails for mutations on critical resources.
- Separate human, CI/CD, operator, and node identities to contain blast radius if one credential leaks.

Check effective permissions of the current identity:

```bash
kubectl auth can-i get pods -n production
kubectl auth can-i patch deployments -n production
kubectl auth can-i '*' '*' --all-namespaces
```

The last command checks very broad permissions; use it only when auditing an identified principal. `can-i` evaluates authorization under RBAC and configured authorizers; it does not prove an operation will succeed if admission policies, quotas, or validation reject the request.

## Control Plane Certificates

In self-managed clusters, the control plane uses certificates for the API server, etcd, and related components. With kubeadm, files typically reside under `/etc/kubernetes/pki`, while control-plane component kubeconfigs typically reside in `/etc/kubernetes`.

Common certificate groups in a kubeadm setup:

| Group | Purpose |
|---|---|
| Kubernetes CA | Signs and verifies several cluster client/server certificates. |
| API server serving certificate | Lets clients verify the API server; SANs must match used endpoints. |
| API server client certificate | Authenticates the API server when connecting to services like kubelet/etcd depending on config. |
| Front-proxy CA/client certificate | Supports request-header authentication/proxying per API server configuration. |
| Etcd CA/server/peer/client certificates | Secures client-server and peer connections among etcd members. |
| Controller-manager/scheduler client certificates | Authenticates control-plane components to the API server in certificate-based setups. |
| Service account signing key | Signs and verifies service account tokens per control plane config; not a standard TLS CA. |

The exact list depends on topology and Kubernetes version. Never delete or replace a CA/private key simply because a leaf certificate is nearing expiration; replacing a CA is far more complex because every client and server must trust the new trust chain during transition.

### Checking Certificate Expiration

On kubeadm clusters, you can run:

```bash
sudo kubeadm certs check-expiration
```

This command shows expiration dates of certificates managed by kubeadm on the current node's configuration. It is not an inventory of every certificate in the cluster and excludes certificates managed by external CAs, cloud providers, cert-manager, or applications. Also monitor certificates for ingress, webhooks, service meshes, kubelet serving, and external endpoints.

You can inspect a specific PEM certificate:

```bash
openssl x509 -in /path/to/server.crt \
  -noout -subject -issuer -dates -ext subjectAltName
```

The path is illustrative. Never print or transmit private keys. Verify `notBefore`, `notAfter`, issuer, SANs, and intended usage; check system time too, since clock skew can make certificates appear not yet valid or prematurely expired.

### Renewing kubeadm Certificates

In kubeadm clusters using a local CA, `kubeadm certs renew` can renew kubeadm-managed certificates using existing subjects/SANs and the corresponding CA. Read the guide for your exact kubeadm version, confirm required CAs/private keys are present, and verify configs before executing.

Example command renewing all kubeadm-managed certificates on a control-plane node:

```bash
sudo kubeadm certs renew all
```

This is a mutating operation on a control-plane node, not a read-only check. Before running it, prepare a maintenance plan, back up configs and PKI, determine ordering across remaining control-plane nodes, and understand how static Pods restart on your deployment version. After renewal, control-plane components holding old certificates in memory may require controlled restarts to load the new files.

Renewing does not automatically distribute new certificates to all nodes or user kubeconfigs. In HA clusters, apply the workflow properly on each control-plane node per kubeadm docs and actual topology. With external CAs or managed control planes, follow the CA/provider workflow rather than mechanically running kubeadm commands.

## Kubelet Certificate Rotation

Kubelet must authenticate to the API server to register the node, report status, fetch Pod specs, and manage node operations. Kubelet can use bootstrap credentials to request a client certificate and subsequently rotate certificates automatically as configured.

Points to verify:

- Kubelet bootstrap kubeconfig and client certificate match the cluster/CA.
- Kubelet client certificate rotation is enabled and the CSR flow operates.
- The API server accepts CSRs with the proper signer.
- Node clocks are synchronized for accurate certificate validity checks.
- The node can reach the API server and access required endpoints.

Inspect CertificateSigningRequests:

```bash
kubectl get csr
kubectl describe csr <csr-name>
```

A CSR contains certificate issuance details. Approve CSRs only after verifying requester, signer, usages, subject, and node identity match policy. Never bulk-approve Pending CSRs just to make nodes Ready; attackers could abuse approval permissions to obtain unauthorized identities.

Kubelet serving certificates follow a separate flow from kubelet client certificates. Issuing serving certificates may require `serverTLSBootstrap` and a dedicated approver workflow; CSRs for signer `kubernetes.io/kubelet-serving` should not be auto-approved without verifying SANs and node identity. Successful kubelet client rotation does not mean serving certificates are also issued/rotated.

## ServiceAccount Tokens and Workload Identity

Pods calling the Kubernetes API typically use a ServiceAccount. A token is mounted into the Pod to authenticate with the API server. Modern setups use projected, bound service account tokens with expiration and tailored audiences instead of long-lived Secret-based tokens.

Example ServiceAccount and Pod:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-reader
  namespace: production
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: catalog-maintenance
  namespace: production
spec:
  serviceAccountName: catalog-reader
  automountServiceAccountToken: false
  containers:
    - name: task
      image: registry.example.com/tools/catalog-maintenance@sha256:<approved-digest>
      volumeMounts:
        - name: api-identity
          mountPath: /var/run/secrets/workload
          readOnly: true
  volumes:
    - name: api-identity
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: api-server-audience
              expirationSeconds: 3600
```

This Pod disables default auto-mounting and mounts only a projected token at `/var/run/secrets/workload/token`. `api-server-audience` is a placeholder and must be replaced with an audience accepted by the API server. The audience must match the API server or resource server validating the token. Projected tokens are refreshed by kubelet according to Kubernetes mechanics; applications must reload the token from disk rather than reading it once and caching it forever in memory. Never log tokens or forward them to unrelated services.

For cloud APIs, prefer the provider's workload identity mechanism to map a ServiceAccount to a least-privilege cloud identity. Exact mechanisms differ by platform. Avoid storing long-lived cloud access keys in images, ConfigMaps, or Secrets when safer identity federation exists.

## Secrets and Credential Management

Kubernetes Secrets store sensitive values like passwords, tokens, and private keys as objects. The `data` field uses base64 encoding; base64 is not encryption. Protecting Secrets requires combining:

- Encryption at rest for data stored in etcd.
- RBAC restricting who can `get`, `list`, `watch`, `create`, `update`, and `delete` Secrets.
- Network/TLS encryption in transit to the API server and external secret managers.
- Restricting Secret mounts to only the containers and namespaces that require them.
- Keeping Secrets out of images, source code, logs, events, shell history, and CI output.
- Rotating credentials, revoking old credentials, and verifying workloads loaded new values.
- Auditing Secret reads/changes per policy.

Simple Secret example:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: database-credentials
  namespace: production
type: Opaque
stringData:
  username: app_user
  password: REPLACE_WITH_SECRET_MANAGER_VALUE
```

Values in the example are placeholders. Never commit real passwords to Git. `stringData` lets you supply plaintext strings when creating an object, which the API server encodes into `data`; it does not encrypt data in etcd.

With GitOps, never store plaintext Secrets in repositories. Use Sealed Secrets, SOPS with KMS, External Secrets Operator, or equivalent secret manager integrations. Choose solutions based on trust boundaries, key management, auditing, and recoverability.

## Encryption at Rest for Secrets in etcd

Kubernetes Secrets are stored in etcd. To protect data if storage/backups are accessed improperly, the control plane can configure encryption at rest for sensitive resources. The API server performs this encryption on write and decryption on read; it does not replace RBAC and TLS.

Encryption configuration typically specifies providers and their ordering for encryption/decryption. Providers may use static keys, KMS plugins, or key management integrations. Design must include key rotation, key backups, auditing, and restore testing.

When enabling encryption for pre-existing resources, older objects may remain in their prior format in etcd until rewritten or processed via a supported storage migration workflow. Thus, enabling encryption config alone does not prove all old Secrets are encrypted. Verify migration status and re-encryption steps per your Kubernetes/provider version.

Losing an encryption key can make encrypted data unreadable. When rotating keys, keep the old provider in the decryption list until all objects have been re-encrypted with the new key and verified. Never remove the old key immediately upon adding a new key.

## Rotating Credentials With an Overlap Window

A safe rotation workflow typically uses an overlap window so clients switch to new credentials before old ones are revoked:

1. Identify the owner, all consumers, and every place the credential is used.
2. Create a new credential with least privilege and appropriate validity.
3. Update the secret manager or credential source.
4. Deploy/reload workloads to pick up the new credential.
5. Verify connections and audits confirm consumers are using the new credential.
6. Revoke the old credential after the overlap expires and no valid consumers remain.
7. Inspect auth logs, connection errors, and alerts post-rotation.
8. Record timestamps, owner, and completion evidence.

Do not rotate CAs, client certificates, server certificates, and tokens simultaneously unless necessary. Changing one trust domain at a time isolates faults and minimizes broad disconnect risks.

### CA Rotation Requires Dedicated Planning

Rotating a CA differs from renewing leaf certificates. During a CA rotation, clients and servers must trust both the old CA and the new CA across a transition period; only after all dependent certificates are re-issued and verified is the old CA removed from trust bundles.

High-level workflow:

1. Inventory every client/server trusting the old CA.
2. Distribute a trust bundle containing both old and new CAs.
3. Verify all components have loaded the new trust bundle.
4. Re-issue leaf certificates signed by the new CA.
5. Verify handshakes and identities across all connection paths.
6. Remove the old CA from trust bundles once no dependent certificates remain.
7. Revoke or destroy the old CA key per retention and investigation policies.

Removing the old CA too soon causes kubelets, API clients, etcd peers, or workloads to reject certificates still signed by that CA. Keeping a suspected-compromised CA too long leaves the trust boundary weak. Set overlap duration based on your threat model and how quickly all components can update.

## Application Certificates and cert-manager

Application certificates—such as HTTPS ingress, inter-service mTLS, or webhooks—have lifecycles separate from control plane PKI. `cert-manager` can automatically issue and renew certificates using configured Issuers/ClusterIssuers, internal CAs, or ACME providers.

Example `Certificate` resource:

```yaml
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: catalog-api-tls
  namespace: production
spec:
  secretName: catalog-api-tls
  dnsNames:
    - catalog.example.com
  issuerRef:
    name: production-issuer
    kind: ClusterIssuer
```

This requests `cert-manager` to issue a certificate and store the key/certificate in Secret `catalog-api-tls`. `production-issuer` must exist and be properly configured; this resource does not create a trusted CA by itself. Ingress/controllers or applications must reference that Secret and reload certificates when the Secret updates.

`cert-manager` does not automatically manage all API server, kubelet, etcd, or control-plane certificates. Do not confuse application `Certificate` resources with PKI managed by kubeadm or a managed Kubernetes provider.

Check status:

```bash
kubectl get certificates -A
kubectl describe certificate catalog-api-tls -n production
kubectl get certificaterequests -A
kubectl get challenges,orders -A
```

`CertificateRequest`, `Challenge`, and `Order` resources apply only to certain issuer flows like ACME; not every issuer uses all of those object types.

## Cluster Operational Configuration: Sources of Truth and Change Scope

Cluster configurations span multiple layers:

| Configuration Layer | Examples | Typical Management Method |
|---|---|---|
| Control plane | API server flags, admission, audit policy, controller-manager, scheduler, etcd. | Managed control plane API or versioned config files/manifests under change control. |
| Node/kubelet | Cluster DNS, cgroup driver, eviction thresholds, certificate rotation, image GC. | Node images/bootstrap, kubelet config files, or node management tools. |
| Network | CNI, IPAM, NetworkPolicies, Service dataplane, ingress/egress. | Helm/operator/provider configs and versioned policies. |
| Storage | CSI drivers, StorageClasses, snapshot classes, volume topology. | Operator/Helm/provider configs and storage policies. |
| Workload platform | Namespace defaults, quotas, admission, RBAC, priority classes. | GitOps or cluster config deployment pipelines. |
| Applications | ConfigMaps, Secret references, environment variables, probes, resource requests/limits. | Manifests/Helm/Kustomize and secret managers. |

Not every configuration can be altered via a ConfigMap. Some settings load only at component startup, some are read dynamically by the API server, and some can only be changed through a provider's dedicated control plane. Before editing, identify the source of truth, how changes apply, which components require restarts, and rollback options.

### ConfigMaps and Secrets for Workload Configuration

ConfigMaps suit non-sensitive settings; Secrets hold sensitive data. Example of an application reading config from a ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-api-config
  namespace: production
data:
  LOG_LEVEL: info
  REQUEST_TIMEOUT: 3s
  UPSTREAM_URL: https://inventory.internal
```

ConfigMaps can be mounted as volumes or injected as environment variables. Environment variables are set at container startup; updating a ConfigMap does not automatically update environment variables inside running processes. Volume projections can update files on disk after a delay, though applications must re-read those files. Certain mount types like `subPath` do not receive automatic updates in the same way.

To trigger a rollout when configuration changes, include a checksum of the ConfigMap/Secret in the Pod template or use a rollout management tool. Never place sensitive credentials in a ConfigMap.

## Managing Configuration Changes With GitOps and Change Control

Cluster configurations should live in repositories with reviews, versioning, and change history. GitOps controllers reconcile desired state in Git against the cluster and surface drift. For secrets, use encrypted manifests or external secret manager references.

A minimal change record should include:

- Objective and reason for the change.
- Affected cluster, environment, namespace, and components.
- Owner and approver.
- Before/after versions and artifact/config diff.
- Prerequisites, maintenance window, and dependencies.
- Rollout plan per node/zone or control-plane component.
- Success checks, metrics to watch, and stop criteria.
- Rollback/forward-fix plan and recovery limits.
- Evidence retention and audit period.

Avoid having multiple tools manage the same configuration field without ownership rules. For example, if both GitOps and operators edit a Deployment directly, the controller may repeatedly revert manual edits or leave drift undetected. For emergency changes, commit the diff back into the source of truth after resolving the incident.

## Kubernetes Version Upgrades and Configuration Compatibility

Upgrading a cluster can change API versions, default behaviors, feature gates, component flags, admission behavior, CNI/CSI compatibility, and supported version skew. Before upgrading:

1. Check versions of the control plane, kubelet, kubectl, CNI, CSI, and add-ons.
2. Read release notes and deprecated/removed API lists.
3. Verify manifests, CRDs, webhooks, and operators are compatible.
4. Verify etcd backups, encryption configs, and PKI per platform procedures.
5. Verify certificates have enough remaining validity for the maintenance window and rollback time.
6. Test upgrading in staging or a representative cluster.
7. Upgrade in the order and version skew policy supported by Kubernetes/the provider.
8. Monitor Node readiness, control-plane health, scheduling, DNS, storage, and workload SLOs.

Never upgrade kubelet beyond the supported version skew relative to the API server. For managed Kubernetes, certain control plane components and certificates are provider-managed; use the provider's upgrade workflow and avoid editing host/control-plane files directly outside supported boundaries.

## Backing Up PKI, Configurations, and etcd

Cluster backup is more than copying manifests. In self-managed clusters, recoverability can depend on:

- Consistent etcd snapshots and version/topology-appropriate restore procedures.
- CA certificates and private keys needed to preserve trust or reissue certificates.
- Encryption-at-rest configurations and key/KMS dependencies needed to decrypt data.
- kubeadm configs, control-plane manifests, kubelet configs, and node configurations.
- CNI/CSI configs, StorageClasses, snapshot classes, and provider settings.
- Manifests/Helm values/GitOps repositories and secret manager references.
- Endpoint lists, DNS, identity integrations, and emergency access credentials.

CA private keys and encryption keys are highly sensitive. Backups must be encrypted, access-restricted, stored off-cluster, and restore-tested. Never store private keys in the same public repository as manifests.

With managed clusters, providers typically handle etcd and control plane backups under service agreements. Still verify backup scope, retention, export/restore capabilities, RPO/RTO, and customer responsibilities for workload data, PVs, and secret managers.

A successful backup does not prove restore works. Run restore drills in an isolated environment to confirm etcd snapshots, encryption keys, CAs, kubeconfigs, and storage all fit together cleanly.

## Troubleshooting Certificate and Credential Failures

Common symptoms:

| Symptom | Possible Cause | Checks |
|---|---|---|
| `x509: certificate has expired or is not yet valid` | Expired/not-yet-valid certificate or clock skew. | Certificate validity dates, NTP/time sync, and node/client clocks. |
| `x509: certificate is valid for ... not ...` | SAN does not match the hostname/IP being accessed. | API endpoint, DNS, SANs, and load balancer addresses. |
| `unknown authority` | Client lacks the CA or trust bundle is wrong. | CA chain, kubeconfig `certificate-authority`, and rotation status. |
| `Unauthorized` / HTTP 401 | Invalid, expired, or wrong issuer/audience token/certificate. | Credential source, expiry, issuer, audience, and auth logs. |
| `Forbidden` / HTTP 403 | Authentication succeeded, yet RBAC/authorizer denies action. | User/group/ServiceAccount and `kubectl auth can-i`. |
| Node NotReady, kubelet fails to register | Faulty kubelet client certificate, bootstrap, networking, or kubelet config. | Kubelet logs, CSRs, API connectivity, and certificate rotation. |
| Webhook TLS handshake error | Serving certificate/CA bundle mismatch or Secret not reloaded. | Certificate SAN/issuer, webhook `caBundle`, Secret, and pod reload. |
| API server cannot connect to etcd | Etcd client/server cert, CA, endpoint, or etcd health error. | API server/etcd logs and certificates per topology. |
| App API calls fail after Secret rotation | Process did not reload new credentials or cached token. | Volume/env behavior, restart/reload, and auth logs. |

Never disable TLS verification or set `insecure-skip-tls-verify` to mask certificate errors in production. That skips server identity verification and opens the door to man-in-the-middle attacks. Fix the CA/SAN/endpoint/clock or issue proper certificates.

### Investigation Workflow

1. Record the exact client, endpoint, timestamp, and error message; do not collect tokens/private keys.
2. Identify which certificate/credential is used on that connection path.
3. Inspect expiration, issuer, SANs, EKU, and trust bundles with appropriate tools.
4. Check system clocks across clients, nodes, and servers.
5. Check RBAC if the error is Forbidden rather than TLS/authentication.
6. Check CSRs and certificate rotation if kubelet is involved.
7. Review recent changes: CA rotation, Secret updates, DNS/load balancers, cluster upgrades, or identity providers.
8. Test using the identified principal and endpoint; never mask permission errors using admin credentials.
9. Recover using tested procedures and verify both connectivity and effective permissions.
10. Document root cause, relevant public certificate serials/digests, owner, and next rotation deadline.

## Certificate Rotation Planning Runbook

A rotation plan should begin well ahead of expiration to allow time to catch stale clients or nodes that fail to update. Reference workflow:

1. Inventory certificates by issuer, subject, SAN, serial, expiry, consumers, and owner.
2. Classify leaf certificates, CAs, kubelet client/server, webhooks, ingress, and workloads.
3. Confirm whether the CA model is local, external, or managed, and which tool handles issuance.
4. Verify remaining validity, clock sync, PKI backups, and restore readiness.
5. Generate new certificates or renew via supported procedures; verify SANs, EKU, chain, and validity.
6. Update trust bundles first if changing CAs; maintain controlled overlap.
7. Roll out new certificates per client/server group and reload/restart components properly.
8. Verify handshakes, API access, node readiness, etcd health, and workload connectivity.
9. Revoke old certificates once no consumers remain; update inventory and alerts.
10. Rehearse the procedure and confirm the owner for the next rotation.

Do not rotate every certificate simultaneously in a production cluster without rehearsal. For CAs, etcd, and the control plane, follow kubeadm or provider documentation strictly because ordering and quorum are critical.

## Compromised Credential Response Runbook

When a token, kubeconfig, client certificate/private key, or Secret is suspected exposed:

1. Identify credential type, principal, permission scope, cluster, and potential exposure window.
2. Preserve audit logs and access evidence; avoid pasting credentials in tickets/chat.
3. Revoke or disable the credential via the appropriate issuer/identity provider/CA.
4. For client certificates, revoke via CA/trust mechanisms and reissue new identities; Kubernetes lacks a universal automatic CRL across all CAs.
5. For ServiceAccount tokens, revoke/rotate the token or ServiceAccount via appropriate mechanisms and review RoleBindings.
6. For cloud credentials, revoke keys/sessions and inspect cloud provider audit logs.
7. Find all workloads, pipelines, and kubeconfigs still using the old credential; update them to the new credential.
8. Audit for suspicious activity: Secret reads, RBAC edits, Pod execs, newly created workloads, and admission changes.
9. Verify the old credential no longer works and legitimate workloads have recovered.
10. Identify the leak source, tighten permissions, shorten lifetimes, and improve secret distribution.

If a CA private key or service account signing key is compromised, the impact is far broader than a single user credential. Follow dedicated incident response with control-plane owners/providers to replace trust/signing keys; do not simply delete one Secret and consider the incident closed.

## Common Pitfalls

- Sharing one admin kubeconfig across multiple people or pipelines.
- Assuming base64 in Secrets equals encryption.
- Storing tokens/private keys in Git, images, logs, or tickets.
- Failing to monitor certificate expiration and discovering it only after API/nodes disconnect.
- Confusing kubelet client certificates with kubelet serving certificates.
- Approving every CSR without verifying the requester and signer.
- Renewing leaf certificates but forgetting to restart components that must reload files.
- Running `kubeadm certs renew` on provider-managed or external-CA clusters without following the appropriate workflow.
- Rotating CAs without a trust overlap phase.
- Enabling encryption at rest without re-encrypting old objects or preserving encryption keys.
- Assuming ConfigMap/Secret environment variables auto-update inside running processes.
- Disabling TLS verification to work around CA/SAN errors.
- Treating a successful PKI/etcd backup as proof that restore works.
- Editing cluster configs live without updating the GitOps source of truth.

## Summary

Clusters depend on numerous certificates and credentials for the API server, kubelets, etcd, ServiceAccounts, webhooks, and workloads. A kubeconfig bundles endpoints, identity, and context, so it must be protected like a credential. RBAC limits permissions; Secrets require encryption at rest, access controls, and rotation; projected service account tokens/workload identities reduce long-lived credentials.

Monitor certificate expiry, verify SANs/issuers/EKUs, govern CSRs carefully, and rotate one trust domain at a time. Renewing leaf certificates differs from rotating CAs; CA rotation requires trust overlap. Cluster configurations need a source of truth, reviews, audits, backups, and rollback plans. When credentials leak, revoke at the right issuer, audit access scope, and confirm old credentials no longer work. Always rehearse PKI/etcd/encryption-key restores and rotations before needing them in a real incident.
