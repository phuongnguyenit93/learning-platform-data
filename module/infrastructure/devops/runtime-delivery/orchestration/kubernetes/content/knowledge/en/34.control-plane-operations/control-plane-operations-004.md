# Certificate Management, Expiration, and Credential Rotation

The Kubernetes control plane relies on many authenticated connections: `kubectl` calls the API server, the API server talks to etcd and kubelet, controllers access the API, and nodes must prove their identity to the cluster. If an X.509 certificate expires, credentials are exposed, or a signing key is no longer trusted, already-running workloads may keep serving briefly, yet **orchestration, Pod provisioning, status updates, and incident response** are severely impacted. Renewing certificates out of order can even break communication among control plane components.

This lesson belongs to the **Control Plane Operations** chapter of the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module. Across Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling, the goal here is managing **identity lifecycles** so controllers can continue converging actual state toward desired state. Learners will identify certificate or credential types in use, check expiration, plan renewals/rotations, verify post-change health, and recover safely during incidents.

## 1. Distinguishing certificates, keys, and credentials

The terms "certificate renewal" and "credential rotation" are often used interchangeably. They can be related, yet do not mean the same thing:

| Component | Nature | When action is needed |
| --- | --- | --- |
| **TLS/X.509 certificate** | Digital document containing a public key, identity, issuer, `NotBefore`, `NotAfter`, SANs, and CA signature | Nearing expiration, identity/SAN changes, private key compromised, or CA no longer trusted |
| **Private key** | Secret key proving certificate ownership or signing tokens/certificates | Compromised, weak, revoked, or per periodic key-rotation policy |
| **Certificate Authority (CA)** | Root/intermediate trust anchor used to sign other certificates | CA expiring, CA key compromised, or trust chain must change |
| **Kubeconfig client credential** | Client certificate, token, or plugin-based login in API access config | Certificate/token expired, account permissions changed, kubeconfig leaked, IdP changed |
| **ServiceAccount token** | Bearer token used by workloads to call the Kubernetes API, typically time-bounded and audience-scoped | Token expired, Pod changed, ServiceAccount permissions changed, signing key rotated |
| **Bootstrap token** | Temporary token allowing nodes to join the cluster during bootstrapping | Token expired, already consumed, needs invalidation or a new join batch |
| **ServiceAccount signing key** | Key pair for signing/verifying JWTs, **not** a standard TLS certificate | Key compromised, policy requires key change or token trust update |

**Renewal** issues a new certificate to replace an expiring one, possibly reusing the same CA and private key depending on tooling. **Key rotation** replaces signing/private keys and updates components that verify signatures. **CA rotation** is much broader: every party trusting the old CA and certificates signed by it may need multi-stage updates. Renewing a leaf certificate does not automatically invalidate copies of old certificates that remain within validity.

### Authentication paths in the control plane

```mermaid
flowchart TD
    U[kubectl, automation, or clients] -->|TLS and client credential| A[kube-apiserver]
    K[kubelet on node] -->|client TLS certificate| A
    A -->|TLS client certificate| E[etcd]
    A -->|client certificate| K
    C[kube-controller-manager] -->|kubeconfig or client credential| A
    S[kube-scheduler] -->|kubeconfig or client credential| A
    A -->|requestheader and front-proxy trust| X[Aggregated API server]
    T[Pod using ServiceAccount token] -->|Bearer token| A
    P[CA and trust bundles] -.verifies certificates.-> A
    P -.verifies certificates.-> E
    P -.verifies certificates.-> K
```

This diagram illustrates common connections; it does not imply every cluster shares the same CA, key distribution, or authentication mode. Self-managed **kubeadm** clusters, cloud managed clusters, and **external CA** environments differ in operational authority. Always confirm the real architecture before running any renewal command.

## 2. Inventorying certificates and their owners

In kubeadm-managed clusters, many control plane certificates and kubeconfigs reside under `/etc/kubernetes` on control plane nodes. Illustrative inventory:

| Certificate or credential | Role | Example path in kubeadm |
| --- | --- | --- |
| API server serving certificate | Proves Kubernetes API endpoint identity to clients | `/etc/kubernetes/pki/apiserver.crt` and `.key` |
| API server → kubelet client | Authenticates API server when calling kubelet API on nodes | `/etc/kubernetes/pki/apiserver-kubelet-client.crt` and `.key` |
| API server → etcd client | Authenticates API server to etcd via mTLS | `/etc/kubernetes/pki/apiserver-etcd-client.crt` and `.key` |
| etcd server/peer | Secures client connections to etcd and peer traffic between etcd members | `/etc/kubernetes/pki/etcd/server.crt`, `peer.crt`, and matching keys |
| etcd healthcheck client | Authenticates local etcd health checks | `/etc/kubernetes/pki/etcd/healthcheck-client.crt` and `.key` |
| Front proxy client and CA | Authenticates aggregation/requestheader flow to extension APIs | `/etc/kubernetes/pki/front-proxy-client.crt`, `front-proxy-ca.crt` |
| Control plane/admin kubeconfigs | Client identity for calling the API | `/etc/kubernetes/admin.conf`, `controller-manager.conf`, `scheduler.conf`; some versions add other kubeconfigs |
| Kubelet client certificate | Node identity `system:node:<node-name>` calling the API; usually auto-rotated by kubelet | `/var/lib/kubelet/pki/kubelet-client-current.pem` on standard kubeadm nodes |
| ServiceAccount signing keys | Signs/verifies ServiceAccount tokens; not validated as TLS certificates | `/etc/kubernetes/pki/sa.key`, `/etc/kubernetes/pki/sa.pub` in common kubeadm setups |

**Paths are kubeadm examples**, not universal standards across distributions. Managed Kubernetes may restrict control plane filesystem access; clusters with external etcd store CAs and certificates elsewhere. A kubeconfig may embed `client-certificate-data`, point to file paths, use tokens, or invoke `exec` auth plugins. Expiration management depends on the credential type actually used by each client.

### What attributes should be inspected?

For every certificate, record at minimum: owning component, file or endpoint in use, issuer/CA, `NotBefore`, `NotAfter`, Subject, SANs, private key location, renewal mechanism, approver, and how running processes pick up the new certificate. For non-X.509 credentials, record token lifetime, audience, RBAC scope, revocation method, and distribution targets.

| Observed condition | Diagnostic meaning |
| --- | --- |
| `NotAfter` close to current time | Certificate expiring soon; plan renewal ahead of warning threshold |
| `NotBefore` in the future relative to host clock | May trigger "not yet valid" errors; inspect NTP/clock skew |
| SAN lacks the DNS name/IP clients call | TLS hostname/IP verification may fail even if the certificate is unexpired |
| Issuer differs from CA trusted by client | Trust chain error or unsynchronized trust bundle distribution |
| File on disk is updated, yet endpoint serves old certificate | Process has not reloaded the cert, LB hits another backend, or update missed the target node |
| X.509 is valid, yet API returns `Unauthorized` | Likely invalid token, permissions, or client identity; do not assume TLS expiration |

## 3. Checking expiration while the control plane is still running

On a **kubeadm-managed control plane node** with administrative privileges, `kubeadm certs check-expiration` is a convenient starting point. It is an observation command, not a renewal command:

```bash
# Run on a control-plane node using the cluster's kubeadm version.
sudo kubeadm certs check-expiration

# Inspect a specific leaf (public) X.509 certificate.
sudo openssl x509 -in /etc/kubernetes/pki/apiserver.crt \
  -noout -subject -issuer -dates -ext subjectAltName

# Another example: local etcd peer certificate if using local etcd.
sudo openssl x509 -in /etc/kubernetes/pki/etcd/peer.crt \
  -noout -subject -issuer -dates
```

`kubeadm certs check-expiration` lists certificates/kubeconfigs managed by kubeadm and related CA status; it **does not** replace a full inventory covering external CAs, Ingress controllers, cert-manager, webhooks, kubelet, or service meshes. Certificates may be marked externally managed by kubeadm, and standard kubeadm renewal cannot run when the CA private key is outside kubeadm's scope.

While the API remains responsive, check kubeadm static Pods, endpoint status, and operational signals:

```bash
kubectl config current-context
kubectl -n kube-system get pods -o wide
kubectl get nodes -o wide
kubectl get --raw='/readyz?verbose'
kubectl get events -A --sort-by=.lastTimestamp
```

`/readyz` reports readiness for the API server serving that endpoint; if clients pass through a load balancer, a healthy backend can **mask** another failing backend. Check each control plane node via appropriate monitoring/runbook channels, especially in HA clusters.

### Checking the live certificate clients actually see

Certificates on disk are only half the picture; inspecting the live TLS endpoint confirms whether the running process has loaded the new certificate:

```bash
# Replace api.example.internal and port with the real API endpoint.
# This extracts leaf certificate details only; it does not verify the full trust chain.
echo | openssl s_client \
  -connect api.example.internal:6443 \
  -servername api.example.internal \
  -showcerts 2>/dev/null | \
  openssl x509 -noout -subject -issuer -dates -ext subjectAltName
```

Traffic may traverse a proxy/load balancer or encounter TLS termination at another layer depending on architecture. To **truly verify trust**, validate the chain against the CA trusted by clients and the hostname/IP used—for example via `kubectl`'s own TLS verification or OpenSSL against the appropriate CA bundle. Never rely solely on seeing a new expiration date to conclude all clients can connect.

### Checking the kubeconfig `kubectl` uses

```bash
# Read endpoint and credential type using commands returning selected metadata only.
kubectl config current-context
kubectl config view --minify \
  -o jsonpath='{.clusters[0].cluster.server}{"\n"}'

# If kubeconfig embeds client-certificate-data, inspect the embedded cert expiration.
# --raw accesses credential data, so print only the certificate-data field.
kubectl config view --minify --raw \
  -o jsonpath='{.users[0].user.client-certificate-data}' | \
  base64 -d | openssl x509 -noout -subject -issuer -dates
```

The final example applies only **when kubeconfig embeds a client certificate** on a machine with `base64` and `openssl`; tokens, `exec` plugins, or file-path `client-certificate` entries require different checks. Never paste full `kubectl config view --raw`, `admin.conf`, `.key` files, or kubeconfigs into tickets/logs: they can expose **private keys, bearer tokens, and high-privilege credentials**. Old kubeconfig copies on laptops/CI runners may still hold expired client certificates even after `/etc/kubernetes/admin.conf` on the node has been renewed.

## 4. Scheduling alerts before certificates expire

Do not wait until `NotAfter` to discover an issue. For each certificate group, configure alert thresholds aligned with actual change lead times (for instance 30-day warning, 14-day high priority, 7-day urgent—these are **operational examples**, not Kubernetes defaults). Monitor both live endpoint certificates and files read by components.

A periodic inventory process should record:

1. Cluster identity, control plane nodes, and where certificates and CAs are managed.
2. `NotAfter`, issuer, subject/SANs, owner, renewal method, and acceptable maintenance window.
3. Time sync/NTP status, disk space, etcd health, and out-of-band node access.
4. Verification date, post-renewal results, new expiration dates, and verifier.
5. Credentials distributed to dependent systems: user `kubectl`, CI/CD, webhooks, aggregators, monitoring, or external components.

**System clocks are a prerequisite.** `x509: certificate has expired or is not yet valid` can stem from clock skew even when certificates are valid. Verify UTC time, NTP, and clocks across API servers, etcd, nodes, and client hosts before deciding to rotate certificates.

## 5. Renewing kubeadm-managed certificates safely

`kubeadm certs renew` renews one or more **leaf certificates and kubeconfigs within kubeadm's scope**, using an existing valid CA. It **is not** a tool to automatically rotate all root CAs and every other credential in the cluster. Review the documentation for your Kubernetes version and architecture before running it.

### Pre-flight checks before changing

| Item to confirm | Why it matters |
| --- | --- |
| Self-managed kubeadm vs. managed/external CA | Certificate ownership and `kubeadm` applicability differ completely |
| Single control plane vs. HA, local etcd vs. external etcd | Restart strategy and availability/quorum constraints differ |
| Etcd healthy with verified recoverable snapshot/backup | Etcd or peer-trust failures can leave the cluster without a usable control plane |
| CA valid, CA private key present and protected if required | Tooling cannot sign new certs without a CA private key in standard kubeadm workflows |
| Out-of-band access to every node beyond the Kubernetes API | When the API breaks, `kubectl` cannot be used to recover |
| Plan to restart components to reload new certificates | Renewing files on disk does not mean running processes use them |
| List of external kubeconfigs/credentials using old certificates | Renewing on nodes does not update copies held by users/automation |

Gather evidence **before** changing certificates:

```bash
sudo kubeadm certs check-expiration

# If using local etcd and authorized to check from a control-plane node:
sudo ETCDCTL_API=3 etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/etc/kubernetes/pki/etcd/ca.crt \
  --cert=/etc/kubernetes/pki/etcd/healthcheck-client.crt \
  --key=/etc/kubernetes/pki/etcd/healthcheck-client.key \
  endpoint health
```

The etcd paths above apply only to certain **kubeadm local etcd** layouts, and `etcdctl` may not be installed on the host. With external etcd, get endpoints, certificates, and snapshot steps from that system's runbook. Never run checks using credentials from another environment or bypass TLS verification to "make the command work." Store etcd backups and PKI/config files in an encrypted, access-controlled location; never expose private keys or snapshots in public chat/logs.

### Renewing leaf certificates

Illustrative kubeadm command forms for an **approved runbook**:

```bash
# Observe before changing.
sudo kubeadm certs check-expiration

# State-changing commands: run only after backups and plan approval.
# Renew a single leaf certificate once the affected component is identified.
sudo kubeadm certs renew apiserver

# Or renew all certificates/kubeconfigs within current kubeadm command scope.
# Does not rotate CAs and does not fit every cluster architecture.
sudo kubeadm certs renew all
```

`kubeadm certs renew` typically relies on identity/configuration from the existing certificate; **do not assume it will add new SANs** simply because endpoint configs changed. If the API hostname/IP changed, plan certificate re-issuance with proper SANs per your version's supported procedure and redistribute updated trust/kubeconfigs accordingly. Do not run both `renew apiserver` and `renew all` casually: they are **two options** depending on scope.

### Loading new certificates into running processes

Kubeadm-deployed control planes commonly use **static Pods** read by kubelet from `/etc/kubernetes/manifests`. After renewing certificates on disk, components such as kube-apiserver, kube-controller-manager, kube-scheduler, or etcd may require a **controlled restart** to pick up new credentials. Replacing files on disk and seeing new dates there is not sufficient.

In HA clusters, proceed **one control plane node at a time** with health gates between nodes to avoid taking multiple API servers or etcd members offline simultaneously. For a single control plane node, expect a brief API interruption during the maintenance window; running workloads may continue serving, while cluster management is restricted.

Do not mass-move or delete static Pod manifests just to "restart faster": kubelet will delete/recreate those Pods and can break etcd quorum. Follow the restart method, rollout sequence, CA sync, and credential copy updates defined in the runbook for your version/installer. Re-verify every endpoint and component after each step before moving to the next node.

**Admin kubeconfig:** `/etc/kubernetes/admin.conf` after renewal may differ from a previously copied `$HOME/.kube/config`. When using client-cert kubeconfigs, update copies securely without overwriting multi-context operator configs. Admin kubeconfigs carry extremely high privileges; prefer short-lived identity credentials and least-privilege RBAC for day-to-day operations.

## 6. Kubelet client certificates and CSR rotation

Kubelet must authenticate to the API server to update node status, receive Pods, and report results. In many clusters, the **kubelet client certificate** is issued via a Kubernetes CertificateSigningRequest (CSR) and **auto-rotates** before expiration when bootstrap, signer, and CSR approval are properly configured. This is a **different flow** from `kubeadm certs renew all` on the control plane.

```bash
# Read node status from the control plane while the API works.
kubectl get nodes -o wide
kubectl get csr

# Inspect a specific CSR for signerName, usages, subject, and conditions.
kubectl get csr <csr-name> -o yaml

# On a node using standard kubeadm kubelet configuration:
sudo grep -nE 'rotateCertificates|serverTLSBootstrap' \
  /var/lib/kubelet/config.yaml

# When the active certificate resides at the standard kubeadm path:
sudo openssl x509 \
  -in /var/lib/kubelet/pki/kubelet-client-current.pem \
  -noout -subject -issuer -dates
```

`<csr-name>` is a placeholder; substitute a name returned by `kubectl get csr`. Paths and storage layouts vary across distributions; the kubelet client certificate is often a symlink to a versioned file. `rotateCertificates: true` governs automatic rotation of the **client certificate**; `serverTLSBootstrap` enables provisioning of the **kubelet serving certificate** and may require separate approval depending on cluster policy.

A `Pending` CSR does not mean you should blindly approve everything. Inspect `signerName`, `spec.request` (subject identity), `usages`, the requesting node, signer type, bootstrap history, and approval policy. Approving the wrong CSR can grant an invalid node/client identity. If client cert rotation fails, the node can eventually drop to `NotReady` or kubelet fail to update the API even while kubeadm control plane certs remain valid.

### Troubleshooting kubelet rotation failures

| Symptom | Hypothesis to verify | Remediation direction |
| --- | --- | --- |
| Node `NotReady`, kubelet logs show x509 errors | Kubelet client cert expired, CA/API trust changed, clock skew | Check active cert, time sync, signer, and API path |
| Many CSRs remain `Pending` | Approval workflow or controller/signer disrupted | Verify signer, approval permissions, kube-controller-manager health; never approve blindly |
| CSR `Approved` yet node still fails | Cert not issued/loaded, kubelet cannot read new credential, route/API failure | Check CSR status, actual file/symlink, and kubelet logs |
| Kubelet serving certificate expired | API → kubelet path or kubelet access tools failing | Inspect serving cert separately and `serverTLSBootstrap`/approval workflow |

Recovering a node whose kubelet client certificate has already expired may require **re-bootstrapping node identity** per distribution procedures. Avoid copying certificates/keys from a healthy node to a broken node: node identities are distinct, and copying keys can break the Node authorizer and increase security risk.

## 7. Rotating user, automation, and workload credentials

Not every Kubernetes authentication error is X.509-related. When changing credentials, ask **which credential is issued, where it is stored, who uses it, when it expires, who can revoke it, and what its RBAC scope is**.

### Kubeconfig client certificates and CI/CD tokens

- If kubeconfig contains a client certificate, check its expiration and issuer; issue a replacement from the authorized CA/IdP and distribute securely to clients.
- If kubeconfig uses tokens or an `exec` auth plugin, refresh depends on the identity provider; renewing `apiserver.crt` does not renew those tokens.
- Update secret stores/runners in sequence to avoid downtime; verify the new token works with **least privilege** before retiring the old credential.
- When a credential is compromised, merely "renewing a cert" **does not revoke** an unexpired old copy. Identify revocation mechanisms at the CA/identity provider/trust/RBAC layers. High-privilege admin certificates in particular may demand stricter trust/CA handling than simply removing an RBAC binding.

### ServiceAccount tokens inside Pods

For modern workloads, prefer short-lived **projected ServiceAccount tokens** issued by TokenRequest and refreshed by kubelet as needed. Tokens carry an `audience` and expiration; they are bearer credentials, **not TLS certificates**. Replacing ServiceAccount signing keys requires a trust overlap plan so unexpired tokens are not rejected abruptly.

```bash
# Inspect ServiceAccounts and RBAC in a namespace.
kubectl -n shop get serviceaccount
kubectl -n shop get rolebindings
kubectl get clusterrolebindings

# Request a temporary token for authorized test flows.
# Outputs a SECRET directly to stdout; do not log or share output.
kubectl -n shop create token deploy-bot --duration=10m
```

The final example is a **credential-creation command**, not a harmless read check; use it only in authorized environments and prevent the token from entering CI history/logs. `--duration` is a requested lifetime; the API server may enforce bounds. Legacy long-lived token Secrets lack projected tokens' automatic rotation guarantees. When a token is leaked, identify its issuer, audience/RBAC limits, expiration, and real revocation path rather than blindly restarting Pods.

### TLS Secrets for applications and Ingress

TLS certificates in `Secrets` for Ingress, admission webhooks, service meshes, or internal app traffic have lifecycles **separate** from control plane certificates. `cert-manager` or dedicated controllers may auto-renew configured TLS Secrets; whether an updated Secret takes effect immediately or requires a reload depends on the Ingress controller or application. Renewing `kubeadm` certificates does not renew Ingress TLS endpoints, and vice versa.

## 8. CA and signing-key rotation: phased trust changes

**Rotating a CA** is harder than renewing a leaf certificate because every client or server trusting the old CA must transition to the new CA without losing connectivity. Kubernetes can use several distinct CAs: Kubernetes API CA, etcd CA, and front-proxy CA in common kubeadm layouts, serving different authentication channels.

When a CA nears expiration, you typically prepare a **trust overlap** plan: configure verifiers to trust both valid certificates/keys during transition, reissue leaf certificates, update consumers, and only then remove old trust. Exact order and support **depend on each component and distribution**, especially for etcd peer mTLS, API aggregation, and kubelet. Do not treat this as a single `kubeadm certs renew all` command.

```mermaid
flowchart LR
    A[Inventory certs and where old CA is trusted] --> B[Backup and verify recovery path]
    B --> C[Prepare new CA and trust overlap scope]
    C --> D[Distribute new trust to verifiers]
    D --> E[Reissue and rotate leaf certs/keys]
    E --> F[Switch processes and clients to new credentials]
    F --> G[Test TLS/mTLS across all connection paths]
    G --> H[After transition window, remove old trust]
```

These steps are a **mental model**, not an execution script. Some components do not support dual CAs simply by concatenating files; follow the Kubernetes version's CA rotation guide and your chosen PKI tooling. In HA etcd, changing peer CAs/trust out of order can cause members to reject one another and lose quorum. Never copy CA private keys over chat, repositories, or between nodes unless required by architecture with an approved key-protection/transfer mechanism.

### ServiceAccount signing keys also have their own lifecycle

The API server may need to verify tokens signed with the old key while controllers begin **signing new tokens with the new key**. To avoid invalidating active tokens en masse, plan distributing the verification key, switching the signing key, observing new tokens, waiting out old token lifetimes, and then removing the old key from trust. Flag syntax and order depend on the distribution's signing/validation setup. **Unplanned manual rotation of `sa.key`/`sa.pub`** can break ServiceAccount authentication cluster-wide.

## 9. Common failure modes and diagnostic order

| Error/symptom | Do not jump to conclusions | Next check |
| --- | --- | --- |
| `x509: certificate has expired or is not yet valid` | Only that the cert expired | Compare `NotBefore`/`NotAfter`, UTC, and NTP on both client/server; check which cert is actually served |
| `x509: certificate signed by unknown authority` | That the API server must be renewed | Check CA/trust bundle, issuer, client kubeconfig, proxy/LB, and CA rotation state |
| `x509: certificate is valid for ..., not ...` | That the cert expired | Check SANs of the serving certificate and the DNS/IP endpoint clients call |
| `Unauthorized`/HTTP 401 | That the TLS server cert expired | Check bearer token, audience, kubeconfig client identity, OIDC/IdP, and token timestamps |
| `Forbidden`/HTTP 403 | That a certificate is broken | TLS/auth likely succeeded; inspect RBAC, Node authorizer, and admission for that action |
| `kubectl` fails yet Pods still serve | That the cluster is completely healthy | API/control plane may be degraded; inspect via node management path when API is unreachable |
| API server cannot reach etcd | That only etcd died | Check etcd health, logs, CA/peer/client certificates, network, hostname/SANs, and quorum |
| One control plane node fails while others stay ready | That no action is needed | Load balancer may have removed the failed backend; check each node and certificate/trust consistency |
| `kubeadm certs check-expiration` shows valid dates | That every credential is safe | Tool does not cover kubelet, external CAs, workload TLS, tokens, or off-node credentials |

### Diagnostic workflow

```mermaid
flowchart TD
    A[Control plane or client reports auth error] --> B{API server reachable?}
    B -->|Yes| C[Check context, client identity, readyz, exact error]
    B -->|No| D[Access control plane node via out-of-band channel]
    C --> E{TLS trust, time, or SAN error?}
    D --> F[Check kubeadm cert expiry, clocks, etcd, static Pods]
    E -->|Yes| G[Compare endpoint cert, issuer, trust, and SANs]
    E -->|No| H[Check token, RBAC, IdP, and client kubeconfig]
    F --> I{Certificate actually expired?}
    I -->|Yes| J[Backup, check CA, follow renew/restart runbook]
    I -->|No| K[Investigate health, network, storage, and logs]
    G --> L[Fix only affected components and trust]
    H --> L
    J --> L
    K --> L
    L --> M[Verify every control plane and from clients]
```

Similar symptoms can stem from non-certificate causes: etcd disk full, API server overload, firewall blocking ports, load balancer misconfiguration, or unsynchronized node clocks. Tie PKI changes to log and endpoint evidence rather than running "renew all" in every incident without identifying the failure type.

## 10. Practical scenarios

### Case A — Automation kubeconfig expires while API server stays healthy

**Context:** On the control plane node, checking the API server and `kubeadm certs check-expiration` shows serving certificates are valid. A CI/CD job running `kubectl` fails with `x509: certificate has expired or is not yet valid` tied to the **client certificate** in the runner's kubeconfig.

**Analysis:** The runner uses an older kubeconfig containing an embedded client certificate. Renewing certificates on the control plane **does not update copies** in secret stores/runners. Identify the certificate the runner sends and inspect its expiration, issuer, and context.

**Resolution:** Issue/deliver a new credential with appropriate identity and RBAC to the secret store, test from the runner with least privilege, and revoke or retire the old credential per the auth mechanism's capabilities. For privileged certificate-based admin kubeconfigs, limit pipeline usage and consider replacing them with scoped ServiceAccounts or IdP auth.

### Case B — API server becomes unreachable after certificate expiration

**Context:** `kubectl` fails from multiple workstations, while already-running Pods still respond through Services. Control plane hosts show `apiserver.crt` expired; kube-apiserver may also lose etcd connectivity if another certificate expired.

**Analysis:** Workload data paths do not require every request to hit the API server, whereas controllers/scheduler need a healthy control plane to create, delete, or recreate Pods. Applications serving HTTP do not mean the control plane is fine.

**Resolution:** Use out-of-band node access when the API is down; check UTC/NTP, `kubeadm certs check-expiration`, component statuses/logs, and etcd. After backing up and checking the CA, renew **only the affected certificates** per the kubeadm runbook, perform controlled restarts, and verify the TLS endpoint, API `/readyz`, etcd, scheduler/controller-manager, and kubelet/nodes. Under HA, proceed node by node to preserve quorum; if a CA expired or an external CA is used, follow the trust/CA procedure instead of repeating leaf renewals.

### Case C — Kubelet stops rotating its client certificate

**Context:** One node gradually transitions to `NotReady`; kubelet logs show TLS errors while the API server remains healthy. `kubectl get csr` shows multiple `Pending` CSRs or no new certificates issued.

**Analysis:** The problem lies in the kubelet CSR pipeline, approval/signer, bootstrap identity, or API reachability—relatively independent of scheduler/controller-manager certificates. Renewing every control plane certificate will not fix kubelet approval logic.

**Resolution:** Inspect CSR signer/usages/identity, node certificate status, `rotateCertificates` config, and kubelet/controller-manager logs. Restore the signing/approval pipeline per policy; if the certificate already expired to the point the node cannot authenticate, perform a safe re-bootstrap per distribution guidance. Never grant broad permissions or approve all CSRs blindly just to bring a node back quickly.

### Case D — CA key replaced without overlap, breaking etcd peer handshakes

**Context:** Following a CA rotation without a trust-overlap plan, the API server returns backend errors or `etcdctl endpoint health` fails; etcd peer logs report `unknown authority`.

**Analysis:** Some peers/clients switched to the new CA while others still trust only the old CA. For multi-member etcd clusters, peer mTLS failures can break quorum, preventing the Kubernetes API from reading or writing state consistently.

**Resolution:** Halt changes on unaffected nodes, rely on verified backups/trust bundles and the proper etcd/PKI recovery procedure. Restore peer trust while preserving quorum, then re-plan a multi-stage CA rotation. Never copy CA keys recklessly or wipe etcd data to "reset" certificates.

## 11. Post-renewal or rotation verification checklist

Verification must cover **credentials**, **running processes**, and **real serving capability**. In HA clusters, repeat checks against each backend rather than only through the load balancer:

1. Target certificates/credentials show the designed issuer, expiration, subject/SANs, and trust chain; system clocks are synchronized.
2. Live endpoints serve the **new certificate**, not just updated files on disk; valid clients complete TLS/mTLS handshakes.
3. API server `/readyz`, controller/scheduler components, and etcd are healthy; etcd quorum is intact and logs show no new certificate errors.
4. All nodes/kubelets can report status; legitimate rotation CSRs are signed per policy with no unexpected `NotReady` nodes.
5. `kubectl` from admin channels, user accounts, and required automation authenticate with **accurate RBAC**; no stale kubeconfigs remain in use.
6. Workloads needing ServiceAccounts obtain valid tokens and essential API calls succeed; Ingress/webhooks/aggregated APIs and dependent services have no trust errors.
7. Deployments/Services continue reconciling; run a safe test operation in an authorized environment and inspect logs/events/metrics and workload readiness.
8. Backups, configs, operational docs, owners, and new expiration dates are updated; old credentials are handled per revocation and secure storage policy.

### Safe operation principles

- **Distinguish "expiring cert" from "compromised key."** Renewing a leaf certificate addresses expiration, but does not revoke stolen credentials.
- **Never widen change scope over a generic x509 error.** Verify client/server, issuer, SANs, trust, and clocks first.
- **Never rotate a CA just because a leaf is expiring.** CA rotation impacts clients, etcd peers, kubelets, and trust bundles.
- **Never treat static Pod restarts as harmless.** Under HA, preserve quorum and restart sequentially; with a single control plane, expect temporary API downtime.
- **Never expose `.key` files, raw kubeconfigs, tokens, or etcd snapshots.** Treat them as sensitive credentials/data requiring encrypted backups and controlled transfer.
- **Never approve CSRs unconditionally.** A CSR requests identity and access and could be spoofed.
- **Always maintain a recovery path when `kubectl` is unavailable.** Out-of-band control-plane node access and verified backups are mandatory parts of the plan.

### Self-check questions

1. Why can `kubeadm certs check-expiration` report all certificates valid while CI/CD still fails with an expired client certificate?
2. How does renewing `apiserver.crt` differ from rotating the Kubernetes CA? Why must CA rotation deploy trust in multiple phases?
3. Certificate files on the control plane show a new `NotAfter`, yet the load-balanced endpoint still serves the old certificate. What do you check next?
4. Which component rotates the kubelet client certificate, and how do CSRs, signers, and approvals relate to it?
5. What is the difference between `x509: unknown authority`, a SAN mismatch, and HTTP 403?
6. Why cannot `kubeadm certs renew all` rotate ServiceAccount signing keys or fix expired OIDC kubeconfigs?
7. In an HA cluster with local etcd, why must per-node quorum/health be verified when renewing or restarting control plane components?
8. For a leaked admin kubeconfig, why is issuing a new certificate insufficient to invalidate the leaked copy?

### Official references

- [Kubernetes — Certificate Management with kubeadm](https://kubernetes.io/docs/tasks/administer-cluster/kubeadm/kubeadm-certs/): inspecting and renewing certificates, differences with external CAs.
- [Kubernetes — PKI Certificates and Requirements](https://kubernetes.io/docs/setup/best-practices/certificates/): certificate flows and foundational cluster PKI requirements.
- [Kubernetes — Manual Rotation of CA Certificates](https://kubernetes.io/docs/tasks/tls/manual-rotation-of-ca-certificates/): planning CA rotation and trust overlap.
- [Kubernetes — Kubelet Certificate Rotation](https://kubernetes.io/docs/tasks/tls/certificate-rotation/): CSRs and automatic kubelet certificate renewal.
- [Kubernetes — Certificate Signing Requests](https://kubernetes.io/docs/reference/access-authn-authz/certificate-signing-requests/): signers, usages, and CSR approval workflows.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): ServiceAccounts, tokens, and API access.
- [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/): client certificates, bearer tokens, and authentication methods.
