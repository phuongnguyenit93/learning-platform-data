# Securing Configurations, Certificates, and Runtime Data Directories

> **Module Context:** This lesson belongs to the **Host Protection** chapter of **DEVSECOPS_CONTAINER_SECURITY**. The module aims for container security across image design and build, vulnerability scanning, SBOM generation, registry protection, Linux privilege restriction, secrets management, Pod/Kubernetes policies, runtime monitoring, and incident response. Here, the protected targets are **configuration files, cryptographic identities, and runtime state residing on the host**—assets capable of affecting multiple workloads simultaneously.

CVE scanning and image signing control artifacts prior to deployment, yet do not guarantee node security if an unauthorized party can edit container runtime configs, read kubelet's private key, or access a management socket. In that case, an attacker can alter how the node operates or use node-assigned identities without ever changing application images. **Configuration integrity, private key confidentiality, and runtime data access control are three related goals that cannot be solved with a single mechanism.**

## 1. Learning Objectives

After this lesson, learners can:

1. Identify critical configurations, certificates/keys, and runtime directories on Linux hosts running containers or Kubernetes.
2. Distinguish **certificates**, **private keys**, **CA trust stores**, **kubeconfigs**, **service-account tokens**, **runtime sockets**, and **snapshots/backups**, along with the consequences when each is leaked or altered.
3. Evaluate ownership, file modes, ACLs, users/groups, parent directory paths, mounts, and MAC policies before proposing hardening.
4. Design configuration integrity controls, TLS/PKI lifecycles, socket/runtime data access limits, backup protection, and drift detection.
5. Execute **read-only** inventories on a lab host; handle hypothetical scenarios involving compromised private keys, tampered runtime configs, or overly permissive runtime directories.
6. Plan recovery around **affected identities + modified configs + related workloads/data**, rather than merely changing file modes or restarting daemons.

## 2. Why Are Host-Level Assets More Dangerous Than Typical Config Files?

On a Kubernetes worker, an app running in a Pod relies on the host's kernel, kubelet, container runtime, CNI, CSI, node identity, and certificate infrastructure. Host paths may be mounted into privileged Pods or read by high-privilege services.

~~~mermaid
flowchart TB
    S["Source / Dockerfile / SBOM / CI"] --> R["Registry: image + provenance"]
    R --> K["Kubernetes API / Deployment"]
    K --> L["Kubelet on worker"]
    L --> C["Container runtime / CRI"]
    C --> P["Pods and containers"]
    X["Host configurations"] --> L
    X --> C
    I["CA, certs, private keys, kubeconfig"] --> L
    I --> C
    D["Runtime data, volume mounts, logs, sockets"] --> C
    D --> P
    M["Audit / IAM / monitoring"] -. "Evidence" .-> X
    M -. "Evidence" .-> I
    M -. "Evidence" .-> D
~~~

**One bad change at the host layer** can impact multiple images/Pods on the same node; **one leaked private key** can let an attacker authenticate as a trusted identity depending on cert scope; **one abused runtime socket** can allow controlling containers on the node using daemon privileges. Conversely, access to a single path does not automatically prove an attacker owns the entire cluster: inspect **actual permissions, protective controls, and evidence of actions**.

### 2.1. Three Distinct Security Objectives

| Asset Group | Primary Property | Example Incident | What to Verify |
|---|---|---|---|
| **Configurations** | **Integrity**: only authorized people/workflows may modify | Runtime config altered to swap registry endpoints, policies, or debug mode | Modifying actor, diff, baseline, daemon state post-reload |
| **Certificates and keys** | **Confidentiality of private keys**, integrity of trust roots, PKI availability | Private key exfiltrated, or untrusted CA added to store | Cert role, expiry, scope, key storage location, revocation path |
| **Runtime directories/sockets** | Integrity, confidentiality, and availability depending on contents | Another container reads mounted secret files, wipes image cache, calls runtime API | UID/GID, ACLs, mounts, service owner, daemon scope, access logs |

Distinguish **loss of confidentiality** from **loss of integrity**: public certificates are typically designed to be shared, yet tampering with **certificates/CA trust stores** can trick services into trusting the wrong identity. Conversely, a private key can be copied without modifying file contents; checksum checks alone will not reliably detect silent theft.

## 3. Asset Map: Paths Worth Knowing

The locations below are **common examples**, not fixed standards across every distro, `kubeadm`, K3s, RKE2, OpenShift, managed cloud Kubernetes, or runtime. Always obtain real paths from **service configs, unit files/arguments, vendor docs, and live node state** rather than treating an absent file as a security flaw.

| Asset | Example Path or Path Group | Security Significance |
|---|---|---|
| Docker Engine config | `/etc/docker/daemon.json`, service/drop-in files | Controls daemon, endpoints, logging, registry, and networking per version capabilities |
| `containerd` config | `/etc/containerd/config.toml` and related configs | Snapshotters, plugins, registries, CRI/runtime, and daemon policies |
| CRI-O config | `/etc/crio/crio.conf`, `/etc/crio/crio.conf.d/` | OCI runtime, storage, and registry settings |
| Kubelet config | `/var/lib/kubelet/config.yaml`, kubelet flags/unit, kubeconfig | Node identity, Pod management, authn/authz, and runtime endpoint |
| `kubeadm` control-plane PKI | `/etc/kubernetes/pki/` and kubeconfigs in `/etc/kubernetes/` | CAs, service/client certificates; sensitivity varies by node role |
| Kubelet client/server PKI | Often `/var/lib/kubelet/pki/` | Node keys and certificates; some certificates support rotation |
| Kubelet runtime state | Often `/var/lib/kubelet/` and subdirectories | Pod states, volume configs, mount paths, and potentially sensitive data |
| Container runtime state | E.g., `/var/lib/containerd/`, `/run/containerd/` | Image/content store, snapshots, metadata, runtime state |
| Docker state (if Docker used) | E.g., `/var/lib/docker/`, `/run/docker.sock` or `/var/run/docker.sock` | Image/layer/volume metadata and daemon API socket |
| CRI-O storage/runtime | Often `/var/lib/containers/storage/`, `/run/crio/` | Storage, overlays, and container state per config |
| Container/Pod logs | E.g., `/var/log/pods/`, `/var/log/containers/` | Logs may hold tokens, PII, or investigative records |
| Etcd data/control plane | Configured etcd path, often `/var/lib/etcd/` on `kubeadm` | Holds Kubernetes cluster state and Secrets; extreme sensitivity |
| System CAs | E.g., `/etc/ssl/certs/` or distro trust store | Determines trusted CAs system-wide; modifying trust anchors is highly sensitive |
| Backups/snapshots | Per backup system, volumes, object stores | Can copy keys/configs/state off-node and outlive the node |

**Docker vs. Kubernetes note:** Modern Kubernetes typically uses CRI runtimes like `containerd` or `CRI-O`; never assume kubelet uses Docker Engine directly. A host running Docker for other workloads still has its own Docker state/socket needing protection. On managed Kubernetes, providers manage part of these directories and update paths under the **shared responsibility** model.

### 3.1. Classify by Sensitivity, Not File Extension

| Content | Secret? | Core Controls |
|---|---|---|
| Public CA certificate | **Usually not secret** | Integrity, trusted CA origin, update/revocation workflow |
| Public server/client certificate | **Usually not secret** | Authenticity, expiry, SAN/EKU/chain, identity mapping |
| Private key (`.key` or inside `.pem`) | **Yes** | Prevent unauthorized reads, never log/publicly back up, rotate on leak |
| Kubeconfig | **Depends on contents**: may embed client key/token or `exec` auth plugin | Treat as sensitive until inspected; protect integrity as well |
| CRI/Docker/kubelet config file | **Integrity-sensitive**; occasionally holds credentials | Only valid admins/automation edit; detect drift; separate secrets |
| Runtime socket | Does not hold secrets as data | Anyone able to **connect to the socket** may gain strong API power |
| Etcd snapshot / host backup | **Can hold secrets, tokens, state** | Encryption, read permissions, retention, restore tests, auditing |
| Host/Pod logs | Depends on logged contents | Privacy, ACLs, retention, redaction, evidence protection |

A `.pem` file can hold a **certificate, private key, chain, or multiple objects**. Never judge safety by filename regex, and **never print suspected private key contents to shared logs/terminals**.

## 4. Threat Model: How Attackers Reach Host Assets

Suppose service `orders-api` runs inside a Pod using an approved image digest, while node admins rely on an automation tool holding an account with permission to edit runtime configs.

### 4.1. Threat Actors and Preconditions

- **Compromised Pod process:** Normally constrained to container privileges. Host impact depends on mounts, capabilities, user namespaces, ServiceAccounts, and runtime/kernel bugs.
- **Compromised host account:** Can modify files, alter services, or read keys within actual UID/GID/`sudo`/`polkit` bounds.
- **Automation/CI account:** If high-privilege tokens or agents leak, unapproved configs can be pushed across many nodes.
- **Compromised supply-chain component:** OS images, package repos, drivers, node bootstraps, or runtime updates can deliver unintended changes.
- **Over-privileged insider:** Uses valid rights to access data or misconfigure systems; audits must track authorized changes too.

### 4.2. Conceptual Attack Chains

~~~mermaid
flowchart TD
    A["Compromised credential or workload"] --> B{"Which host asset is reachable?"}
    B --> C["Config / service unit"]
    B --> D["Private key / kubeconfig / token"]
    B --> E["Runtime socket or state directory"]
    C --> F["Alter daemon behavior / trust / logging"]
    D --> G["Impersonate identity per credential scope"]
    E --> H["Read / modify / control via daemon privileges"]
    F --> I["Impact multiple workloads or destroy evidence"]
    G --> I
    H --> I
    J["File ACLs + MAC + IAM + admission + audit"] -. "Boundary controls" .-> B
    K["Baseline + cert rotation + immutable rollout"] -. "Impact reduction" .-> I
~~~

This is a **control-placement diagram**, not an intrusion guide. Not every read right on runtime state allows controlling containers; credential usability depends on certificate/token **purpose and scope**; every hypothesis requires evidence.

### 4.3. Concrete Threat Statements

| ID | Condition | Potential Incident | Consequence | Control Point |
|---|---|---|---|---|
| HP-01 | Automation can edit runtime config across multiple nodes | Config modified to change registry endpoint or daemon settings outside change tickets | Alters image distribution, lowers security, or disrupts nodes | Config review, least-privilege writes, signed rollouts, drift alerts |
| HP-02 | Client private key file read without authorization | Attacker obtains key and corresponding client cert | Identity impersonation until cert expires or trust is revoked if accepted | DAC/ACLs, key storage, rotation, authentication audits |
| HP-03 | Pod mounts host runtime socket with connection rights | Code inside Pod invokes runtime API with daemon privileges | Controls containers, impacts workloads/node | Block `hostPath`/sockets, isolate admin workloads, RBAC/admission |
| HP-04 | `/var/lib/kubelet` or etcd backup stored in public bucket | State/credentials exfiltrated via backup channel | Leaks state, Secrets, and metadata beyond Pod lifetimes | Backup classification, encryption, IAM, retention, auditing |
| HP-05 | Log directory or config file writable by overly broad group | Audit logs wiped/altered or configs tampered | Loss of forensics or integrity | Restrict ownership, ship logs independently, detect drift |
| HP-06 | Node certificates not rotated across lifecycle | Certs expire or old keys remain valid | Node disconnect or stale identity stays valid | Expiry monitoring, rotation workflows, node replacement |

## 5. Distinguishing Three PKI Objects: Certificate, Private Key, and Trust Anchor

### 5.1. Certificates Are Not Secrets; Private Keys Are

An X.509 certificate normally contains identity attributes, public key, issuer, validity dates, extensions, and the issuer's signature. A pure certificate **does not contain the matching private key**. The private key proves possession of the identity or creates signatures; a leaked private key is a serious incident even while the certificate remains within its validity window.

~~~text
Trusted root CA (configured in trust store)
       |
       +-- Service / kubelet / client certificate
               |
               +-- Public key: shareable
               +-- Private key: restrict reads and copying
~~~

**Practical link:** During TLS verification, the verifier checks the chain, validity period, intended purpose, names/identifiers (e.g., SANs), and related policies. A certificate being "unexpired" or "signed by a valid CA" **is insufficient** if identity, EKU, revocation/policy, or peer verification fails.

### 5.2. Certificates Commonly Involved in Kubernetes

| Type | Used By | Risk if Key Leaks | Operational Notes |
|---|---|---|---|
| Kubernetes API serving cert | API server proving identity to clients | Server impersonation under suitable network/trust conditions | Check SANs, issuer, trust bundle, rotation, API endpoints |
| Kubelet client cert | Kubelet authenticating to API server | Impersonate node identity if accepted and other checks pass | Node scope, Node authorizer/RBAC, cert rotation |
| Kubelet serving cert | Kubelet serving inbound connections | Impersonate kubelet server depending on callers and network path | Check signing/approval method, SANs, expiry |
| Etcd peer/server/client certs | Protecting etcd communication and identities | Peer/client impersonation per assigned privileges | Separate PKI roles, network limits, data/snapshot security |
| Control-plane client cert | Components or admins authenticating to API | Very high risk if holding admin rights | Keep only on required nodes/locations; guard admin kubeconfigs |
| Registry/mTLS cert | TLS to registries or management clients | Loss of trusted identity or broken access to image sources | Verify registry CAs; never disable TLS verification |

**Do not assume:** Every certificate file grants identical rights. Actual privileges of an identity depend on Kubernetes authorizers, RBAC, Node authorizer, admission, networking, and target service configuration.

### 5.3. Kubeconfigs Can Be Dangerous for Two Reasons

A kubeconfig stores more than cluster URLs. It may contain:

- Client certificates and **client private keys** embedded as base64 data or referenced as file paths.
- Bearer tokens, credential plugins, or `exec` commands to fetch credentials.
- CA bundles and context/user/cluster definitions.

If a kubeconfig is **read without authorization**, an attacker may use embedded credentials or referenced paths. If a kubeconfig is **tampered with**, it can steer users/tools to a rogue endpoint or invoke unintended authentication plugins. Protect both **confidentiality and integrity**, and never execute an untrusted kubeconfig as harmless input.

A kubeconfig containing only paths to cert/key files might not work if copied to another machine without those files. Always inspect **its structure and credential sources** rather than equating every kubeconfig with an "admin key."

### 5.4. CA Trust Stores: Public Yet Integrity-Critical

A CA root certificate does not need secrecy like a private key. The primary risk is **unauthorized additions or edits to trust anchors** tricking clients into trusting rogue identities. Govern CA distribution through config management, signed/trusted package sources, tight write permissions, and auditing.

Do not flag a `0644` file in a CA trust store as a leak merely because everyone can read it. Focus on **who can add/edit/delete** files and whether services reload trust stores safely.

## 6. File/Directory Permissions: Design Around Principals and Operations

### 6.1. DAC Is the First Layer, Not the Only Layer

The Linux kernel evaluates UID/GID, ownership, mode bits, and ACLs; LSMs like AppArmor/SELinux, mount flags, user namespaces, and capabilities can alter outcomes. A root-owned `0600` file blocks non-root reads under basic DAC, yet root or broad capabilities or special policies can bypass that barrier.

**Directory permissions matter as much as file permissions:** To traverse to `/etc/kubernetes/pki/client.key`, a process needs traverse (`x`) permission on ancestor directories. To replace or unlink an entry, parent directory write permissions also matter; read-only file modes alone do not prevent file replacement.

### 6.2. No Single Mode Fits Every File

| Asset | Desired Access Control | Directional Example, Not a Universal Mandate |
|---|---|---|
| Host/server/client private keys | Readable only by owning process/identity; block unneeded groups/others | `0600` proper owner, or `0640` with tightly governed service group if genuinely needed |
| Public certificates | Broadly readable; modifiable only by admins | Often `0644`; path integrity outweighs secrecy |
| Kubeconfigs with embedded creds | Restrict both read and write; keep out of uncontrolled home/shared folders | Restricted mode per product, owned by appropriate daemon/admin |
| Runtime configs | Editable only by admins/provisioning; readable by daemon if needed | Root-owned, no group/other write; inspect for embedded secrets |
| Runtime state directories | Operable only by corresponding runtime/kubelet/agents | Vendor-defined owner/group; never `0777` to silence errors |
| Runtime Unix sockets | Only kubelet or approved admin group needing connection | Controlled owner/group/mode; never grant broad app groups |
| Logs/audits | Written by daemons, read by investigators per authorization | Never writable by workloads; ship to independent permissioned store |
| Backups/snapshots | Accessible only to backup jobs and authorized restorers | Encryption and IAM alongside file/object permissions |

**Avoid dangerous "quick fixes":** Never run `chmod -R 777` or `chown -R root:root` across `/var/lib/kubelet`, `/var/lib/containerd`, `/var/lib/docker`, or `/var/lib/etcd`. Those trees hold files, sockets, mountpoints, runtime-managed UIDs/GIDs, data volumes, and critical state; mass permission resets can break services, corrupt data, or open excess access.

### 6.3. Runtime Socket Access Groups Are High-Privilege Groups

A Unix socket often lives under `/run`. Having **no open TCP port** does not make it safe if a user/Pod can read/write the socket via the filesystem and send requests to the daemon. With **rootful Docker Engine**, daemon control translates into very high host capability; members of a socket-permitted group are rarely "low-privilege users" just because they avoid `sudo`.

For kubelet/CRI runtimes, evaluate socket permissions against the actual API and daemon. Block `hostPath` socket mounts on regular workloads; if a node agent genuinely needs access, isolate its namespace/identity, restrict nodes, and enforce review, logging, and policy.

## 7. Runtime Directories: Do Not Treat Every Folder as "Cache"

### 7.1. Common Data Categories on Hosts

| Data Type | Example | Risk | Recovery Note |
|---|---|---|---|
| Content store, image layers | Runtime storage per config | Can expose private code/artifacts; out-of-band edits break integrity | Never edit manually; use runtime tools and rebuild workflows |
| Runtime metadata | Container IDs, snapshots, runtime state | Desynchronization if altered/deleted outside daemon | Clean node replacement beats ad-hoc "repair" |
| Kubelet Pod directories | `/var/lib/kubelet/pods/...` | May hold volume mounts and configs/secrets presented to Pods | Do not copy/back up blindly; assess sensitive contents |
| CSI/volume mounts | Per plugin, PVC, device | Holds application data; mount ACLs/permissions sensitive | Separate durable data volumes from recreatable state |
| Runtime sockets | `/run/...sock` | Controls daemon per granted rights | Recreated when service starts; not a backup artifact |
| Ephemeral PIDs/state | `/run`, `/tmp` per service | Info leaks or temporary path attacks | Control permissions, lifetimes, and mount flags |
| Container/Pod logs | `/var/log/pods`, `/var/log/containers` | May contain secrets/tokens and forensic data | Rotation/retention, central shipping, and redaction |
| Etcd data/snapshots | Control-plane datastore | Holds Kubernetes Secrets and cluster resources | Tested backups/restores, encryption, strictly limited access |

**Never manually delete runtime state to "free space"** while the daemon/kubelet is running. Registry/image garbage collection, pruning, and container cleanup must use vendor-supported tools with awareness of workloads, volumes, and recoverability.

### 7.2. Secret Volumes and Sensitive Info in Kubelet Data

Kubernetes Secrets are presented to Pods via kubelet volume mounts; on Linux, Secret volumes typically reside on memory-backed filesystems (e.g., `tmpfs`), lowering exposure on persistent block storage. However:

- Secrets remain readable by **authorized processes in the Pod** or principals holding corresponding host rights.
- Pod logs, core dumps, tracing, temp files, or unguarded backups can spill secrets elsewhere.
- Kubelet data directories and mount namespaces can expose paths different from inside-container paths.
- Storage, runtime, and version behaviors must be verified; never assume everything under `/var/lib/kubelet` is either harmless or exclusively Secrets.

Do not blindly back up the entire kubelet tree and ship it to object storage or laptops. Backups must classify **what needs recovery**, exclude recreatable state, and encrypt/restrict genuinely required sensitive data.

### 7.3. `/run` Paths Are Ephemeral

On many distros, `/run` is a `tmpfs` or runtime filesystem recreated on boot, with `/var/run` often symlinked to `/run`. Sockets, PIDs, locks, and short-lived state live here.

- Never place durable private keys inside ephemeral directories lacking lifecycle management.
- Never back up a Unix socket as an artifact to "restore" daemon operation.
- Never broaden `/run` or subdirectory permissions globally; let the service manager/runtime create paths with proper ownership.
- For investigations, collect **metadata/logs** per playbook; touching live runtime files can destroy evidence or trigger race conditions.

### 7.4. Etcd and Control-Plane Data

On self-managed clusters running etcd, its datastore holds Kubernetes resources and Secrets submitted through the API. **Encryption at rest** for configured resource types must be evaluated separately; never assume etcd data/snapshots are encrypted merely because the API uses TLS.

Distinguish:

1. TLS protects **connections** to etcd/API.
2. Encryption at rest protects **stored data** when enabled and key-managed properly.
3. Snapshots/backups are copies holding sensitive data and require IAM, encryption, KMS, and retention controls.
4. File permissions on etcd data/snapshots are only **one layer**; cloud/storage rights and decryption access also govern safety.

Never practice dumping/snapshotting production etcd in labs without authorization, data-handling safeguards, and official playbooks.

## 8. Configuration Management: Protecting Integrity from Source to Process

### 8.1. Configurations Need a Clear "Source of Truth"

Changes to `containerd`, `kubelet`, or registry configs can originate from:

- Built and signed/approved node images.
- Configuration management systems (e.g., IaC, GitOps where appropriate, automation).
- OS/cloud provider management APIs.
- Manual edits via SSH/console.
- Package updates or bootstrap scripts.

An **approved config source** tracks version, approver, rationale, node scope, rollout time, and rollback path. Storing `config.toml` in Git is insufficient if nodes allow manual edits without drift detection or reconciliation.

### 8.2. High-Risk Configuration Changes

| Setting Group | Changes Worth Investigating | Why |
|---|---|---|
| Docker/runtime API endpoints | Enabling remote listeners or widening Unix socket rights | Can open daemon management paths |
| Registry trust/transport | Adding untrusted registries, disabling TLS verify, unapproved mirrors | Artifacts may arrive from unexpected sources |
| Kubelet authn/authz | Enabling anonymous auth or weakening access control improperly | Opens access to node functions |
| Logging/auditing | Disabling audits, changing log levels/sinks, cutting retention | Blinds investigations |
| Runtime isolation | Altering seccomp/cgroup/LSM, widening privileges | Weakens workload-to-host boundaries |
| PKI/CA | Adding trust anchors or swapping certs/keys out of process | Alters trust chains and identities |
| Volumes/storage | Changing data roots, mounts, or permissions | Risks data integrity or availability |

Never assume every change in this table is malicious; valid migrations can swap endpoints or certs. **Legitimacy** must be backed by change tickets, approvers, provenance, and post-deploy verification.

### 8.3. Multi-Layered Configuration Hardening

1. Permit edits only by exact authorized services, admins, or automation.
2. Restrict on-node edits: prefer image-based rollouts / immutable nodes where supported.
3. Version-control configurations with code review; **never commit private keys/tokens**.
4. Record checksums/hashes of non-secret configs from trusted sources; alert on baseline mismatches.
5. Monitor file integrity events, systemd unit/drop-in edits, and service reload/restart events.
6. Correlate findings with runtime versions, OS images, node pools, and change tickets.
7. Test compatibility and rollback before rolling cluster-wide.

**Checksum limits:** A file modified and reverted between scan intervals can evade periodic hash scans; silently reading a private key changes zero hashes. Pair FIM with audits, IAM, session logs, and runtime telemetry.

## 9. Certificate Lifecycle: Issuance, Storage, Verification, Renewal, and Revocation

### 9.1. Complete TLS/PKI Workflow

~~~mermaid
flowchart LR
    A["Identity + scope + policy"] --> B["Generate key securely"]
    B --> C["CSR / issue certificate"]
    C --> D["Distribute to exact host/daemon"]
    D --> E["Verify chain + SAN/EKU + expiry"]
    E --> F["Use / monitor"]
    F --> G{"Near expiry or incident?"}
    G -->|"Scheduled renewal"| B
    G -->|"Suspected key leak"| H["Revoke/rotate + investigate"]
    H --> B
~~~

Key points:

- **Key generation:** Private keys should be generated/held by trusted components with least-privilege access; use KMS/HSM/TPM where platform and workload fit.
- **Issuance:** CAs and approval flows must bind identity to exact purpose; avoid issuing overly broad client certs to nodes or automation.
- **Distribution:** Target exact node/daemon over protected transit with strict file modes/owners and logging; never paste keys into chat, tickets, or public artifacts.
- **Verification:** Check subject/SANs, issuer/chain, EKU/KeyUsage, validity window, hostname/identity, and the trust root actually used by clients.
- **Rotation:** Maintain schedules, advance expiry warnings, dry runs, synchronized cert/key swaps, and verified service reloads/restarts.
- **Revocation:** On suspected key compromise, verify how the CA/cluster enforces revocation; never assume all Kubernetes clients enforce CRL/OCSP uniformly.

### 9.2. Kubelet Certificate Rotation

Kubelet supports bootstrapping and **client certificate rotation** in compatible Kubernetes configurations; exact behavior and paths depend on cluster setup and provider. Additionally, **serving certificate rotation** has separate configuration/signing/approval rules—never conflate it with client rotation.

Audit questions:

1. Who signs and approves kubelet certificates? Could node identities be altered out of process?
2. Are active certs valid and scoped to the right purpose?
3. Is monitoring active for expiration dates and renewal failures?
4. Where do old and new key files reside; how are old keys retired per policy?
5. When a node is compromised, what is the workflow to **retire node identity/replace the node** and assess related credentials?

**Never fix cert errors by disabling TLS verification**, disabling kubelet authentication, or copying key files from a healthy node onto another—that creates duplicate identities and breaks trust boundaries.

### 9.3. Inspecting Public Certificate Metadata (Read-Only)

On a lab host with OpenSSL, targeting a **file containing only a public certificate** that you are authorized to read:

~~~bash
# Read X.509 certificate metadata; never prints private keys.
openssl x509 -in /path/to/public-cert.crt -noout \
  -subject -issuer -dates -fingerprint -sha256

# Inspect extensions if format/version matches.
openssl x509 -in /path/to/public-cert.crt -noout -text
~~~

`-text` prints extensions and the public key; ensure the file is strictly a **public certificate**, not just judging by `.pem` suffix. If certificate metadata is sensitive internally, protect command output per policy. Where OpenSSL is absent or another PKI format is used, use vendor-supported tools.

**Note on fingerprints:** Fingerprints confirm a certificate matches an independently distributed trusted value. Two files pulled from **the same suspected compromised host** having matching fingerprints prove nothing about authenticity.

### 9.4. Context-Aware CA and Endpoint Checks

Conceptual verification example:

~~~bash
# Example only with a CA bundle from a trusted source.
openssl verify -CAfile /path/to/trusted-ca.crt /path/to/server.crt
~~~

`openssl verify` needs chain/purpose flags suited to each certificate type. For live TLS connections, also verify **endpoint SAN/hostname** and mTLS/identity per client rules; a chain check returning `OK` does not confirm application TLS configuration is sound.

## 10. Runtime Sockets: How Filesystem Rights Become API Privileges

### 10.1. Why Sockets Differ from Data Files

Images or logs are opened to read/write bytes. A Unix domain socket is a **connection endpoint to a live process**. If a client can connect and the daemon accepts requests, the client invokes supported daemon operations subject to authn/authz rules.

Example:

~~~text
App inside Pod
       |
       | (if host socket mounted and connection permitted)
       v
Host runtime Unix socket
       |
       v
Container management daemon
       |
       v
Containers, images, volumes, and actions within daemon scope
~~~

No TCP listener is needed for risk to exist. Controls:

- Never mount `/run/containerd`, `/var/run/docker.sock`, or management sockets into normal application Pods.
- Treat socket group membership as a **privileged entitlement**; audit who joins that group.
- Use admission policies / Pod Security Standards to restrict `hostPath` and privileged workloads per platform capability.
- For node agents truly requiring container management, isolate namespaces/identities, scope duties, and log actions.
- Never place sockets in world-writable folders or widen modes globally to silence permission errors.

### 10.2. When a Workload Needs Runtime API Data

A scanner or log collector may need container metadata, yet **observation needs** do not justify full runtime control. Prefer read-only/metrics APIs or telemetry exposed by kubelet/CRI where supported; if granular authz is unavailable, treat socket access as high-risk and design isolation accordingly.

Never treat an "internally written node agent" as permanently trusted. Assess image provenance, patching, RBAC, host mounts, ServiceAccounts, network egress, secret protection, and revocability.

## 11. Read-Only Inventory of File Permissions and Mounts on Linux Hosts

The commands below are strictly for **authorized lab hosts or audit-approved nodes**. They alter no files; some paths may differ or be absent depending on provider. **Never run `cat`, `grep`, `tar`, or copy verbatim private keys, kubeconfigs, or secrets** into lab reports.

### 11.1. Verify Paths and Owner/Mode

~~~bash
# Metadata only: file type, mode, numeric owner:group, and path.
stat -c '%F %A %a %u:%g %n' \
  /etc/kubernetes \
  /var/lib/kubelet \
  /etc/containerd \
  /var/lib/containerd \
  /run/containerd 2>&1

# Only when the path exists and you are authorized to inspect:
namei -l /etc/kubernetes/kubelet.conf
~~~

`No such file or directory` is a prompt to **check the actual architecture/runtime**, not automatic proof of misconfiguration. `namei -l` exposes ancestor directory permissions; results represent **metadata only** and do not evaluate ACLs, AppArmor/SELinux, or mount options.

### 11.2. Find Broadly Writable Files in Authorized Config Trees

~~~bash
# GNU find reference: locate files with group/other write bits set.
# Run only when authorized to inventory this config tree.
sudo find /etc/containerd -xdev -type f -perm /022 -print
~~~

With `-perm /022`, GNU `find` matches files having **at least one** write bit set for group or others; not every match is a flaw. A file owned by a tightly controlled admin group differs from a world-writable file. In real audits, **record scan errors too**, because failing to traverse directories does not mean the tree is safe.

Never turn that snippet into `find / -exec chmod ...`. **Bulk host permission rewrites can break runtimes, CSI/volume mounts, or OS policies.**

### 11.3. Inspect ACLs, Mounts, and Barriers Beyond Mode Bits

~~~bash
# When tools exist and read access is granted:
getfacl -p /etc/containerd/config.toml

# Observe node-related filesystems/mounts.
findmnt -T /var/lib/kubelet
findmnt -T /var/lib/containerd
~~~

On SELinux hosts, check labels/policies and denials with admin tools; on AppArmor hosts, inspect process profiles/modes. On read-only mounts, a `w` mode bit does not make the filesystem writable. On network filesystems, server/export permissions and UID/GID squashing also determine access.

### 11.4. Inspect Sockets Without Calling Management APIs

~~~bash
# Inspect metadata of existing sockets (example).
stat -c '%F %A %a %u:%g %n' /run/containerd/containerd.sock

# Kernel-recorded Unix domain listeners.
sudo ss -xlpn
~~~

Avoid interactive runtime API commands during read-only inventory unless authorized by playbook, as some commands **alter state**. `ss` shows listeners and processes within observer privileges, yet does not fully define who can connect without checking DAC/ACL/LSM and namespaces.

### 11.5. Cross-Check Service Identity and Deployed Config

~~~bash
# Observe systemd unit and drop-ins without editing config.
systemctl status containerd.service --no-pager
systemctl cat containerd.service

# View service metadata reported by systemd.
systemctl show containerd.service \
  -p User -p Group -p FragmentPath -p DropInPaths
~~~

Run only on systemd hosts with matching services. **Unit files may hold sensitive parameters**; do not share raw output with unauthorized parties. Services may also be configured by node images or other managers, so systemd checks are not exhaustive.

## 12. Protecting Logs, Backups, and Forensic Evidence

### 12.1. Logs Are Sensitive Assets Too

Container/process logs can contain:

- Accidentally logged access tokens, credentials, or HTTP headers.
- Connection strings, backend addresses, account metadata.
- Application errors leaking paths, configs, and service names.
- Personal data or transaction payloads.

Reduce leaks at the source via redaction and avoiding secret logging; pair with ACL/IAM, encryption, retention, policy-driven deletion, and monitoring access controls. Never let workloads freely delete/edit audit logs meant to monitor those same workloads.

### 12.2. Classify Backups by Recoverability

| Data Type | Needs Backup? | Protection Requirements |
|---|---|---|
| OS images, runtime packages, declarative configs | Usually **recreatable** from approved artifacts; keep versions/metadata | Protect source of truth, signatures, and artifacts |
| Active managed private keys | Per PKI policy, via appropriate KMS/HSM backups | Encryption, strict permissions, audited access/recovery |
| Etcd/cluster state | Often critical in self-managed clusters | Secure snapshots, encryption, restore drills, consistency checks |
| PVCs / application data | Per RPO/RTO and app backup workflows | Consistent backups, encryption, restore tests, role separation |
| Image cache / runtime snapshots | Usually recreatable from registry depending on offline needs | Avoid blindly backing up data that may harbor secrets |
| Audit logs | Retain per retention and investigative mandates | Off-node permissions, integrity protection, access auditing |
| Sockets & ephemeral PIDs | **Never** as restorable backup data | Recreated by daemon/service manager |

### 12.3. Four Commonly Overlooked Backup Gaps

1. Host image backups pushed to an overly readable object bucket.
2. Snapshots holding old keys still trusted for authentication after hosts are replaced.
3. Unencrypted etcd snapshots containing Secrets, or keys managed outside provisioning controls.
4. Tightly secured backups paired with **restore permissions** allowing unauthorized users to clone and decrypt state.

Real protection governs **permissions to create, read, decrypt, copy, delete, and restore backups**, not just host file modes.

### 12.4. Restore Testing Is a Security Control

Backups mean nothing if they cannot be restored safely. In drills:

- Restore into an isolated environment without mixing lab and production identities.
- Verify data/config integrity and versions.
- Ensure keys/CAs/tokens from backups **are never activated accidentally**.
- Verify real RPO/RTO, API/etcd/node recovery sequence, and workload impact.
- Clean up temporary restored data per procedure and retain reports without keeping stray secret copies.

## 13. Detecting Configuration Drift and Anomalous Access

### 13.1. Signals to Observe

| Signal | Possible Interpretation | Additional Evidence to Collect |
|---|---|---|
| Runtime config hash changes outside rollout window | Out-of-band edit or undocumented valid update | Actor, redacted file diff, ticket, unit reload/restart |
| Runtime socket ACL or group widened | Potential expansion of daemon callers | Before/after ACLs, group membership, Pod `hostPath` mounts |
| Private key read by off-baseline process | Credential exposure risk | PID/UID/process lineage, audit, destination, binary origin |
| Unfamiliar CA added to trust store | Trust chain expanded without approval | CA source hash, package/update records, client config diffs |
| Cert near expiry or expired | Availability loss or TLS errors | Expiry inventory, rotation logs, client/server errors |
| Kubelet disconnects post-cert swap | Chain, SAN, key/cert mismatch, or clock skew | Kubelet logs, API audit, CA/trust, node config |
| Runtime data root unexpectedly shrinks/loses files | Valid GC or out-of-band deletion | Runtime events, disk metrics, update jobs, storage errors |
| Audit/log forwarding stops | Loss of visibility—security or ops incident | Agent health, log pipeline, host resources, node reboots |
| Backups downloaded to unusual location/identity | Potential exfiltration | Object storage access logs, IAM, sessions, approvals |

**Do not auto-conclude:** Hash edits are **indicators**; automatic cert renewals legitimately change files. Key-read audit events are valuable, yet scheduled backup/PKI agents may read keys too. Always correlate with baselines and actors.

### 13.2. Key Log and Evidence Sources

- Linux Audit/eBPF/EDR per OS capability: file access, metadata changes, process exec, sockets, privilege changes.
- `systemd` journal/service manager: daemon restarts/reloads, config parse errors, certificate loads.
- Kubelet/CRI logs: Pod startup errors, runtime connections, image pulls, volume mounts.
- Kubernetes audit: node/client identity behavior and anomalous API calls.
- IAM/cloud audit: node admin sessions, security policy edits, snapshot access.
- Artifact configs: Git commits, automation runs, signed node images, config digests, and approvers.

Correlate by **node ID, Pod UID, container ID, process, identity, digest, and timestamp**. Time synchronization is critical when assembling timelines.

### 13.3. Proactive Controls

1. Versioned config baselines, key/cert inventories, and paths per node role.
2. File integrity monitoring on stable critical configs rather than noisy, constantly mutating runtime trees.
3. Audit key reads and management socket connections within acceptable telemetry/cost budgets.
4. Alert ahead of cert expiration; track successful rotations rather than waiting for node disconnects.
5. Block sensitive `hostPath` and unauthorized privileged workloads via admission policies.
6. Govern admin/automation accounts and kubeconfig/CA changes with review.
7. Maintain backup integrity, retention, restore drills, and unusual backup-access alerts.

## 14. Automating Hardening Without Breaking Kubelet/Runtime

### 14.1. "Privilege Reduction" Must Follow Service Identity

Changing file ownership from root to a daemon UID can be right or wrong depending on the service. A runtime may need to read its config without owning write rights over its config source; conversely, a state directory may require the daemon to create/delete metadata.

Classify by behavior:

| Area | Who Needs Read? | Who Needs Write? | Approach |
|---|---|---|---|
| Declarative configs | Daemon, read-only admins per role | Approved config management/admins | Root-owned/immutable workflow, file integrity |
| Private keys | Owning identity process, PKI automation | Rotation agent/PKI per policy | Secret storage, ACLs/LSM, exclude from logs |
| Public CA trust store | TLS-verifying clients | Approved OS/package/config management only | Integrity controls and trust review |
| Runtime data root | Daemon and designed helpers | Runtime/kubelet per lifecycle | Never recursively change owner/mode outside vendor playbooks |
| App data volumes | Pods/ServiceAccounts as needed | Apps or CSI per scope | Storage permissions, `fsGroup` if supported, RBAC |
| Runtime sockets | Kubelet/required admin agents | Socket-managing daemon | Restrict groups/mounts; block regular workloads |
| Logs/audits | Authorized collectors/admins | Logging/audit agents | Central access with separated permissions |

### 14.2. `systemd` Sandboxing for Custom Organizational Helper Services

For **an organization's own custom helper service**, consider systemd directives such as `User=`, `Group=`, `UMask=`, `ProtectSystem=`, `ReadWritePaths=`, `StateDirectory=`, `RuntimeDirectory=`, and `NoNewPrivileges=`, depending on systemd version and service needs.

**Conceptual illustration** for a custom service `orders-audit-exporter`—**not** for `kubelet`/`containerd`/`CRI-O`:

~~~ini
[Service]
User=orders-audit
Group=orders-audit
UMask=0077
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
StateDirectory=orders-audit
RuntimeDirectory=orders-audit
ReadWritePaths=/var/lib/orders-audit /run/orders-audit
ExecStart=/usr/local/bin/orders-audit-exporter
~~~

Meaning: the helper service runs as a dedicated user, blocks writes across most system paths, receives manager-owned state/runtime directories, and opens write paths solely where expected. **Verify the executable, cert files, and actual I/O paths**: misplaced config, socket, or log paths will break the service if mis-sandboxed.

**Never paste these directives directly onto `kubelet`, `containerd`, CSI, or vendor agent units.** Those daemons often require kernel, mount, cgroup, network, and filesystem privileges; improper sandboxing can break the entire node. Rely on vendor baselines, staging/canary nodes, and functional monitoring.

### 14.3. Never Use `chmod`/`chown` as an Uncontrolled "Auto-Migration"

Proper workflow:

1. Record before/after owner/mode/ACLs, service identity, and rationale.
2. Identify whether targets are regular files, symlinks, sockets, or mountpoints.
3. Predict impact on kubelet, runtime, CSI, ACLs/LSM, and legitimate readers.
4. Test on a lab node matching OS/runtime version and storage type.
5. Apply via reviewed config management with rollback and health checks.
6. Verify **authorized callers still work** and **unauthorized callers are blocked**.

A mode change that looks "compliant" on paper yet blocks kubelet from reading renewed keys is still a **security failure in availability**.

## 15. Kubernetes: Preventing Pods from Reaching Host Configs and Data

### 15.1. `hostPath` Is Not a Normal Application Volume

`hostPath` mounts host files/folders into Pods. A Pod with writable `hostPath` access to configs or runtime state poses major risk. Avoid mounting `/etc/kubernetes`, `/var/lib/kubelet`, `/run/containerd`, Docker sockets, `/var/lib/etcd`, or host trust stores into application Pods.

**Additional defense layers:**

- Pod Security Admission (Baseline/Restricted where appropriate) or custom admission policies restricting `hostPath` and privileged workloads.
- Dedicated node groups for privileged agents genuinely needing host access; restrict namespaces, identities, image provenance, and config edits.
- Limit cloud instance roles and Kubernetes ServiceAccount RBAC; in-Pod credentials provide attack paths even without `hostPath`.
- Use CSI, projected Secrets/ConfigMaps, and supported mount mechanisms rather than manually managing secret files on hosts.
- Read-only root filesystems, non-root UID/GID, minimal capabilities, seccomp, and LSM per platform capability.

### 15.2. Sample Manifest Requiring No `hostPath`

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.org/team/orders-api@sha256:<approved-digest>
          securityContext:
            allowPrivilegeEscalation: false
            privileged: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: temp
              mountPath: /tmp
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
      volumes:
        - name: temp
          emptyDir:
            sizeLimit: 64Mi
~~~

This is a design pattern **avoiding sensitive host mounts**—not a complete production Deployment. Replace the digest placeholder, verify the image runs non-root with a read-only rootfs, and configure egress, secrets, probes, storage, and admission policies separately.

### 15.3. Pods Without Socket Mounts Still Require Privilege Limits

Avoiding `hostPath` is good, yet a malicious image can still read legitimately mounted Secrets, call Kubernetes/cloud APIs with its identity, or access networks. Never let "no host mounts" justify skipping secrets governance, RBAC, NetworkPolicies, runtime detection, or image provenance.

## 16. Response Drills: Tampered Config or Leaked Private Key

### 16.1. Scenario A — Anomalous Runtime Config Drift

Suppose monitoring detects `/etc/containerd/config.toml` changed hash outside maintenance windows; 10 minutes later a new Pod starts on the node.

**Workflow:**

1. Record timeline, node identity, file metadata, baseline hash source, service/reload status, and approved config version.
2. Check whether the edit came from valid config management, OS updates, or an unauthorized actor.
3. Capture **secret-redacted** diffs, unit/drop-in files, and audits per playbook; never paste sensitive configs into public chat channels.
4. Check whether the daemon actually loaded the modified config; disk state vs. live process state can diverge.
5. Scope image pulls, runtime events, and Pods created during the suspicious window.
6. Upon confirming impact or ongoing risk, isolate the node/halt rollouts per playbook; restore configs/images from trusted sources, test, and replace the node if needed.
7. Find root cause: loose file rights, leaked automation token, missing reviews, or node compromise; remediate before returning the node to service.

**Do not:** Simply run `chmod 600` and close the incident. If configs were edited and loaded by the daemon, assess actual runtime impact.

### 16.2. Scenario B — Suspected Private Key Exfiltration

Suppose audits catch an off-baseline process reading kubelet's client private key file. The cert still has 60 days before expiration.

**Workflow:**

1. Verify the event, process lineage, UID/GID, timestamp, path, and whether the process is an approved PKI/backup agent.
2. If suspicion is reasonable, **treat the key as potentially compromised** even though file hash and expiry remain unchanged.
3. Identify the cert's identity, API/node scope, sibling certs sharing that key, trust/CAs, and acceptance rules.
4. Coordinate with PKI/Kubernetes admins: rotate/reissue and execute revocation/invalidation/trust removal or node replacement per platform capability and playbook. Never assume issuing a new cert automatically invalidates old ones in every system.
5. Hunt for matching auth/API activity, assess exposed workloads/secrets, and rotate related credentials where needed.
6. Close the leak vector (ACLs, host users, agents, backups, `hostPath`), monitor the new identity, and verify normal node connectivity.

**Special note:** If the key belongs to a **signing CA**, blast radius differs drastically from a single node client key. Classify accurately before revoking or rotating trust roots.

### 16.3. Scenario C — Widened Runtime Socket Permissions

Suppose `/run/containerd/containerd.sock` permissions unexpectedly change so an unapproved user group can connect.

1. Preserve metadata, group membership lists, the actor behind the permission edit, and service timelines.
2. Determine which users/groups **actually could and did use** the socket from logs/telemetry.
3. Restrict permissions back per host policy and vendor procedures; never delete the live socket file.
4. Review runtime operations, containers/images/volumes, and Pods created/edited during the suspicious window.
5. Fix baselines, unit/daemon socket ownership, IAM, and admission to prevent recurrence.

Widened socket permissions alone do not prove unauthorized admin commands occurred. Yet when logs are incomplete, document the **uncertainty gap** explicitly in the report.

## 17. Hands-On Practice in Authorized Environments

Labs focus on reading evidence, evaluating permissions, and designing protections; **never generate production keys, copy real Secrets, or modify real node permissions**.

### Lab A — Classifying Assets by Security Requirements

Given hypothetical data:

~~~text
A  /etc/ssl/certs/org-ca.crt               0644 root:root
B  /var/lib/kubelet/pki/kubelet-client.key 0644 root:root
C  /etc/containerd/config.toml             0666 root:root
D  /run/containerd/containerd.sock         0660 root:container-ops
E  /var/log/pods/demo/api/current.log      0640 root:log-readers
F  backup/snapshot-etcd.db                 private object-storage bucket
~~~

1. Which files are likely **secrets**, and which are primarily **integrity-sensitive**?
2. If `container-ops` holds 50 users, what is the risk on D?
3. Why may A's mode be acceptable while B and C are concerning?
4. Can F be declared safe solely because the bucket is "private"? What else must you ask about encryption, IAM, and restores?
5. After spotting B's overly broad mode, how must you check **access history and credential exposure** before merely changing file modes?

**Hint:** A is a public CA cert—broad read is normal, while integrity needs protection. B is a private key—`0644` allows world reads. C is a world-writable runtime config—integrity risk. D is a high-privilege socket—audit group membership. E may hold sensitive logs—restrict reader group. F needs ACL/IAM, encryption, retention, restore permissions, secret presence, and access log review.

### Lab B — Read-Only Inventory and Evidence Recording

On an authorized lab node or learning machine with a matching runtime, run permitted **read-only commands**:

~~~bash
cat /etc/os-release
uname -r
stat -c '%F %a %u:%g %n' /etc/containerd /var/lib/containerd
findmnt -T /var/lib/containerd
sudo ss -xlpn
~~~

**Expected deliverable:** A table showing asset, actual path, exists/absent, `owner:group`, mode, mount, principals needing access, expected baseline, findings, and next verification step. If `/etc/containerd` is absent due to a different OS/runtime, record "N/A per verified architecture"—**never create it manually**.

### Lab C — Inspecting a Certificate Without Reading Private Keys

Given a mock public certificate inside your team's lab folder (containing no private key), determine:

- Do subject and issuer match approved identities/CAs?
- Do `notBefore` and `notAfter` align with system time?
- Are SANs valid for the endpoint and EKU/KeyUsage valid for client/server roles?
- Was the trust root obtained from an independent trusted source?
- If the certificate has not expired yet the private key leaks, what is required?

**Hint:** Expiry metadata is only one check. Key leaks require incident response and rotation/invalidation per trust model without waiting for `notAfter`.

### Lab D — Evidence-Driven Drift Triage

Hypothetical timeline:

~~~text
08:00 node-1: config hash = H1, daemon version = V1
08:35 automation A logs an update run, ticket not yet approved
08:40 node-1: config hash = H2
08:41 runtime daemon restart
08:47 new Pod order-worker starts
08:50 audit: node identity calls Kubernetes API above baseline
~~~

Build a timeline and distinguish:

1. Which items are **observed events** vs. **hypotheses**?
2. What proves config H2 was loaded by the daemon and changed behavior?
3. Which logs do you gather from IAM, automation, runtime, Kubernetes, and networking?
4. What containment preserves evidence and availability?
5. Post-recovery, what criteria allow returning the node to service?

**Hint:** Hash changes and daemon restarts show change, not automatic compromise. Inspect tickets, actors, redacted diffs, runtime startup logs, API audits, Pod images/digests, and behavioral differences; verify via canary rollout/rollback before concluding.

### Lab E — Designing Least Privilege for a Non-Root Service

Suppose an internal node exporter only reads select kernel metadata and writes its own state under `/var/lib/node-inspector`, needing neither Docker/CRI sockets nor private keys.

Propose:

- Dedicated UID/GID, state directory mode, and config file mode.
- Suitable `systemd` sandbox directives (if systemd is used).
- Log shipping mechanism and metrics read permissions.
- Paths that must never be mounted/granted to the exporter.
- Two **valid functional tests** and two **permission-denied negative tests**.

**Hint:** Grant writes only to its dedicated state folder rather than host-wide; omit from Docker/runtime groups; separate metrics reading from daemon management; prefer aggregated output over direct secret reads.

## 18. Misconceptions and Counterexamples

| Misconception | Accurate Understanding |
|---|---|
| "A `.crt` file needs mode `0600` to be safe." | Public certs are broadly readable; integrity, trust chains, and the paired private key are what matter. |
| "`.pem` is not secret because it sounds like a cert extension." | PEM is an encoding format; it may hold private keys, certificates, or chains. |
| "The private key hasn't expired, so a leak doesn't need action yet." | Key exposure is independent of expiry; assess and rotate/invalidate per trust model. |
| "Every kubeconfig carries `cluster-admin` rights." | Rights depend on identity and RBAC; still inspect for embedded tokens, keys, or `exec` plugins. |
| "CA certificates are secret data." | CA certs are normally public; unauthorized edits to trust anchors are the major integrity risk. |
| "`chmod 600` on runtime config is a complete fix." | Must also verify service owner, ACLs/LSM, automation, auditing, source of truth, and loaded daemon state. |
| "`0600` blocks root or privileged capabilities from reading." | DAC does not stop root/capabilities, LSM exceptions, backups, or host admins. |
| "Checksums prove a key wasn't stolen." | Reading/copying a key changes zero bytes and leaves checksums intact. |
| "A socket opens no network port so it needs no protection." | Unix sockets can expose powerful daemon APIs to any connecting client. |
| "`/var/lib/containerd` is just cache and safe to delete." | Holds runtime metadata, snapshots, and state; out-of-band deletion can break workloads/nodes. |
| "Node backups should copy all of `/var/lib/kubelet`." | Contains sensitive mounts/secrets/state; classify first and avoid needless secret sprawl. |
| "API TLS means etcd snapshots are encrypted." | TLS protects transit; snapshots require separate at-rest encryption and backup IAM. |
| "`tmpfs` Secret volumes guarantee secrets can't leak." | Privileged processes/host access can still read them, and apps can leak them into logs/dumps/backups. |
| "Kubelet cert rotation rotates every cert automatically." | Client and serving certs have separate mechanisms/conditions; inspect live config and telemetry. |
| "Fixing file mode closes a config tampering incident." | Investigate prior actions, potential credential theft, and whether the runtime loaded bad config. |

## 19. Checklist for Securing Host Configs, PKI, and Runtime Data

- [ ] Inventoried configs, private keys/certs, kubeconfigs, runtime sockets, state directories, and backups by **actual node role and runtime**.
- [ ] Classified every asset by integrity, confidentiality, availability, and unauthorized-access impact.
- [ ] Runtime/kubelet configs have proper owner/group/mode/ACLs, approved config sources, and change controls.
- [ ] Private keys are never world-readable; accessible only to required principals; excluded from logs, images, backups, and tickets.
- [ ] CA trust stores protect **write/modification rights** with verifiable update sources.
- [ ] Kubeconfigs assessed for embedded credentials/tokens/`exec` plugins and locked down for read/write.
- [ ] Certificate inventory tracks issuer, subject/SAN, EKU, expiry, owner, rotation, and compromise response.
- [ ] Kubelet/PKI rotation verified on target cluster version; expiry alerts and node connectivity tests active.
- [ ] Runtime sockets enforce least privilege, audited groups, and zero mounting into normal app Pods.
- [ ] Kubelet/runtime/etcd data roots never suffer arbitrary recursive `chmod`/`chown`/deletes; storage/mounts classified.
- [ ] Pod Security Admission / `hostPath` policies keep out-of-scope workloads off host assets.
- [ ] Audits correlate file changes, credential reads, daemon restarts, runtime ops, and Kubernetes API events.
- [ ] Logs/backups encrypted as needed, restricted via IAM/ACLs, with retention and restore drills.
- [ ] File integrity monitoring covers stable config areas; dynamic runtime state uses data-appropriate baselines.
- [ ] Config/OS/runtime updates roll out via canary/rolling stages with health checks and rollbacks.
- [ ] Playbooks exist for private key leaks, config drift, unauthorized socket access, and runtime data loss.

## 20. Summary

**Host protection does not stop at patching the kernel or disabling unused services.** Daemon/Kubernetes configs, PKI identities, and runtime data dictate who controls the node, what the node trusts, and which data can be read or altered. These three asset groups require three questions: **who may edit configurations, who may use private keys, and who may read or control runtime state?**

In **DEVSECOPS_CONTAINER_SECURITY**, connect the evidence chain from **image provenance and digest → approved node config → PKI/trust identities → runtime sockets/data → running Pods → auditing/incident response**. Combine file permissions, ACLs/LSM, IAM, admission, encryption, rotation, backups, and monitoring—always verifying against the **actual OS, runtime, and cluster**, never applying a single default `chmod` or path list across all platforms.

## References

1. [Kubernetes — Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/): host, component, and workload boundary controls.
2. [Kubernetes — kubelet configuration](https://kubernetes.io/docs/reference/config-api/kubelet-config.v1beta1/): kubelet config fields by API version.
3. [Kubernetes — TLS bootstrapping](https://kubernetes.io/docs/reference/access-authn-authz/kubelet-tls-bootstrapping/): kubelet bootstrapping and client certificates.
4. [Kubernetes — Certificate Rotation](https://kubernetes.io/docs/tasks/tls/certificate-rotation/): kubelet client certificate renewal mechanics.
5. [Kubernetes — PKI certificates and requirements](https://kubernetes.io/docs/setup/best-practices/certificates/): cert types, keys, and Kubernetes PKI roles.
6. [Kubernetes — Encrypting Confidential Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/): protecting resource data stored in etcd.
7. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): storage, mounts, and Secret access risks.
8. [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): mounts, `hostPath`, and volume type limits.
9. [Docker Engine — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): daemon/API protection, TLS, and access controls.
10. [Docker — Docker daemon configuration](https://docs.docker.com/engine/daemon/): configuration paths and platform daemon management.
11. [containerd — Configuration](https://github.com/containerd/containerd/blob/main/docs/man/containerd-config.8.md): `containerd` config; check against installed version.
12. [Linux man-pages — credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html): UID/GID, effective IDs, and process credentials.
13. [Linux man-pages — path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html): directory permissions and path traversal rules.
14. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): layered container, host, registry, and runtime protection.

> **Practical Note:** Exact paths, file modes, PKI mechanics, rotation, default runtimes, and backup workflows vary by distro, Kubernetes distribution, cloud, CRI, and node role. Example commands are strictly for **observation** in authorized environments; before changing configs, permissions, or certificates, consult vendor docs, capture evidence, test in canary, assess impact, and prepare recovery paths.