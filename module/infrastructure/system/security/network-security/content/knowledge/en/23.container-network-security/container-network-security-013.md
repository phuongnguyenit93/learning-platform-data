# Protecting Network Credentials in Container Runtime: Identity, Connection Secrets, and Secure Lifecycle

## 1. What Are Runtime Network Credentials and Why Protect Them?

An application running inside a container does far more than open TCP/UDP sockets. It must routinely **prove its identity** to APIs, databases, the Kubernetes API server, the cloud control plane, or peer services—and often **authenticate peers** before exchanging data. Those authentication materials are referred to throughout this lesson as **network credentials**: the tokens, private keys, certificates, login credentials, and shared secrets used to **establish network connections or obtain network access privileges**.

For instance, the **`orders`** service in a Kubernetes Pod needs to call **`payments`** over mTLS, access a database using short-lived credentials, and fetch config from a cloud secret manager. If a container suffers code execution or holds excessive privileges, an attacker can harvest credentials from **environment variables, mounted volumes, process memory, log files, crash dumps, or local sockets**, then pivot to another service. At that point, the blast radius escapes the initial container and threatens **other namespaces, clusters, cloud accounts, or Production data**.

Within the **SECURITY_NETWORK_SECURITY** module, credential protection bridges **network segmentation, firewalls, VPNs, IDS/IPS, TLS/mTLS, identity-based access control, traffic analysis, and cloud network security**. Transport encryption and NetworkPolicies matter greatly, yet **neither replaces identity and secret governance** if a stolen token remains valid at the target service.

**Scope of this lesson:** focuses on **workload runtime**, covering injection and consumption, file/socket/memory exposure, workload identity, authorization, rotation/revocation, monitoring, and incident response. Build-time secrets, image signing, and registry credentials appear only where they affect runtime rather than serving as the primary focus.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **workload credentials, public certificates, private keys, ServiceAccount tokens, OAuth access tokens, database secrets, and image pull credentials**.
2. Trace **secret paths** from identity providers and secret managers to processes, sidecars, and network peers, mapping trust boundaries.
3. Explain risks of passing credentials via **environment variables, filesystem mounts, Kubernetes Secrets, CSI drivers, sockets, and logs**.
4. Apply **workload identity and short-lived tokens** bound by issuer, audience, subject, and scopes instead of scattering static cloud keys.
5. Analyze **mTLS / SPIFFE / service meshes**, private key storage, SDS/agents, and the impact of sidecar or app compromise.
6. Combine **least privilege, NetworkPolicy/egress, RBAC/IAM, namespace isolation, and runtime hardening**.
7. Design **issuance, rotation, revocation, containment, and investigation** workflows per credential class.
8. Inspect manifests and run **offline Python policy checks** over synthetic config data without touching real secrets.

## 2. Taxonomy of Network-Related Credentials

| Material | Where Used | Inherently Secret? | Exposure Impact |
| --- | --- | --- | --- |
| **Bearer access token** (OAuth/JWT or opaque) | API calls, cloud APIs | **Yes**; any holder can present it within token rules | Access to APIs/resources permitted by scope and audience |
| **Kubernetes ServiceAccount token** | Kubernetes API; sometimes assertion for cloud STS | **Yes** | ServiceAccount RBAC permissions or federated cloud roles |
| **mTLS certificate (public)** | Identifies workload identity | Usually **no**; certificates are exchanged publicly | Public cert disclosure is not equivalent to private key theft |
| **mTLS private key** | Proves identity during TLS handshake | **Yes** | Workload impersonation while trust policy accepts it |
| **CA / root trust bundle** | Authenticates peers | Public CA certs usually **no** | **Unauthorized tampering** corrupts trust decisions |
| **Cloud short-lived credentials** | Cloud storage, databases, APIs | **Yes** | Cloud resources within IAM session/role grants |
| **Static API key / DB password** | APIs, databases, queues | **Yes** | Long-lived privileges; hard to revoke if shared |
| **Registry pull credential** | Node/kubelet/runtime pulling images | **Yes** | Registry/repo access; usually unneeded inside app containers |
| **Webhook / HMAC signing secret** | Signs or verifies payloads | **Yes** | Message forgery or false origin validation |
| **Secret manager access identity** | Retrieves or reads other secrets | Can be assertion/token/key | Exposes **access to many secrets**, not just one API |
| **TLS session traffic secret** | Encrypts one TLS session | **Yes** | Decrypts traffic belonging to that session |

### 2.1. Public Identity Differs from Authentication Secrets

**An X.509 certificate holds a public key, metadata, and signature** normally shared with peers; seeing a certificate never lets someone sign handshakes as that workload. The **corresponding private key** must stay secret. Likewise, a CA trust bundle can be distributed widely so workloads verify peers, yet **write permission over that trust bundle** is critical: injecting a rogue CA tricks workloads into trusting impersonated servers.

**JWTs are not encrypted by default:** a JWS-format JWT carries **signed `base64url`-encoded claims**, meaning anyone holding the token can decode its claims. Never pack PII or secrets inside claims assuming TLS hides them if the token leaks to logs. Treat every **bearer token** like a password across its active scope.

### 2.2. Pull Secrets Do Not Belong Inside Every App Container

In Kubernetes, **`imagePullSecrets`** are read by **kubelet and the container runtime** when pulling images. They are **not mounted into application containers**. Never place registry passwords in Pod environment variables just to pull images; separate **image pull authority** from **application runtime APIs**.

### 2.3. Secret Managers Do Not Eliminate Runtime Responsibility

A secret manager or KMS protects secrets **at rest**, audits reads, and automates rotation. Yet once an application uses a secret, it may exist **in memory, files, sockets, or network calls**. If an attacker compromises the process holding that credential, they can **use the credential or act under that identity** even when raw private keys are non-exportable. The practical objective is **minimizing lifetime, privilege scope, and blast radius**, rather than promising absolute secrecy against in-process compromise.

## 3. Threat Model: Which Boundaries Do Credentials Cross?

~~~mermaid
flowchart LR
    I["Identity provider / CA / Secret manager"] -->|"Token, cert, secret delivery"| A["Node agent / CSI / workload identity broker"]
    A -->|"Bound token / file / socket"| P["Application container"]
    P -->|"TLS/mTLS, Authorization"| S["Remote API / database"]
    P --> M["Local sidecar / service mesh proxy"]
    M -->|"mTLS + workload identity"| T["Remote service mesh proxy"]
    R["Cloud audit, K8s audit, eBPF/CNI / app logs"] -. "Bounded observation" .-> P
    R -. "Identity + policy events" .-> I
~~~

Typical attack and misconfiguration surfaces:

- **Source:** hardcoded secrets in images, Git, CI logs, Helm values, or ConfigMaps.
- **Delivery:** over-privileged agents/CSI drivers, shared secret stores, risky `hostPath` mounts.
- **Process:** RCE, world-readable files, debug endpoints, memory dumps, accidental logging.
- **Node boundary:** privileged Pods, `hostPID`/`hostNetwork`/`hostPath`, Docker/runtime sockets, node compromise.
- **Network:** plaintext hops, peer spoofing, SSRF to cloud metadata/secret services, unrestricted egress.
- **Identity plane:** over-scoped ServiceAccounts, loose federation trust bindings, overly broad token audiences.
- **Lifecycle:** long-lived tokens, unrotated secrets, lingering old certs, unrevoked tokens after Pod deletion.
- **Response:** diagnostic logs containing raw tokens; IR teams pasting secret files into shared tickets.

### 3.1. Separating Principals

| Principal | Typical Access / Data Held | Never Assume Blindly |
| --- | --- | --- |
| Application process | Credentials scoped to its own function | Automatically trusted across namespace/cluster |
| Sidecar / mesh proxy | Workload identity and inter-service routing | Completely isolated from sibling app containers in same Pod |
| Node / kubelet / runtime | Runs workloads, manages volumes and networking | Node compromise can expose all Pods on that node |
| Kubernetes API | ServiceAccounts, RBAC, Secrets, Pod specs | Must lock down who can create/patch Pods and read Secrets |
| Cloud STS / identity broker | Exchanges workload assertions for temporary cloud creds | Needs strict trust on issuer, audience, subject, and identity |
| Remote API / database | Verifies tokens/certs and enforces app authZ | Never authenticate solely by Pod source IP |
| SOC / observability | Logs, metrics, flow metadata for monitoring | Never entitled to view raw credentials by default |

### 3.2. Security Objectives Under STRIDE

| Category | Network Credential Example | Mitigation |
| --- | --- | --- |
| **Spoofing** | Stolen token impersonates a workload | Tight audience/scope/TTL, mTLS, and peer validation |
| **Tampering** | Attacker alters trust bundle or mount path | Read-only mounts, policy/attestation, file integrity |
| **Repudiation** | Unclear which workload misused a credential | Audit issuance/usage and correlate identities without raw secrets |
| **Information disclosure** | Bearer token leaks in env dumps, logs, artifacts | Secret handling, redaction, least privilege, retention |
| **Denial of service** | Broken rotation breaks all mTLS connections | Graceful overlap/rollout, health metrics, controlled rollback |
| **Elevation of privilege** | App Pod reads cluster-wide Secrets or cloud admin | Per-workload RBAC/IAM, scoped projected tokens |

**Crucial point:** network segmentation and firewalls restrict **where connections can open**, yet if a workload holds an over-privileged credential for an allowed API, compromising that workload lets attackers **abuse the permitted path**. Always pair **network allowlists with identity-aware authorization**.

## 4. Core Rule: Minimal, Short-Lived Credentials Bound to Exact Context

Design every credential around five questions:

1. **Who?** What is the workload identity/subject, and how is it attested?
2. **Where?** Which audience, service, tenant, namespace, and environment may accept it?
3. **What?** Which exact IAM roles, Kubernetes RBAC verbs, API scopes, or DB grants apply?
4. **How long?** What are its expiry, TTL, rotation overlap, and refresh flow?
5. **What if stolen?** How do verifiers revoke/block it, and which logs detect misuse?

| Design Choice | Risk | Recommendation |
| --- | --- | --- |
| One shared Production API key across microservices | Hard attribution and outage-prone revocation | Distinct identities/tokens per workload, service, and env |
| Static cloud keys in images or env vars | Long persistence; leaks via artifacts and debugging | Use workload identity + temporary credentials |
| Shared wildcard token audience across services | Tokens accepted by wrong services | Bind issuer, audience, subject, and resource policies |
| `cluster-admin` or cloud owner role on app token | Single container compromise owns the platform | Least-privilege RBAC/IAM and policy guardrails |
| Shared long-lived mTLS cert across many Pods | Poor attribution and huge blast radius | Per-workload identities and short-lived certificates |
| Missing refresh / revocation plan | Expiry outages or prolonged abuse post-leak | Engineer full lifecycle, monitoring, and response upfront |

### 4.1. What Short TTLs Help With—and What They Cannot Fix

**Short TTLs** shrink the window during which **one leaked copy** remains usable, provided verifiers strictly check expiry. However, an attacker controlling the live process **can request fresh tokens** or keep acting under that identity. Stop abuse by locking down **refresh paths**, revoking authority at issuers/verifiers, isolating the workload, and fixing root-cause compromise.

### 4.2. Do Not Confuse Expiry with Immediate Revocation

Token expiration differs from **instant revocation**. Signed JWTs stay valid **until expiry** unless verifiers enforce denylists, token introspection, or trust revocation. Short-lived certificates shrink exposure, yet **CRL/OCSP, trust bundles, and policy propagation** carry their own timing caveats. Never promise "rotating revokes every old token instantaneously."

## 5. Kubernetes Secrets: Runtime Delivery and Limits

A Kubernetes **`Secret`** stores sensitive configuration in the API, consumed by Pods as **environment variables** or **volume-mounted files**. Protection depends on **RBAC, node security, etcd encryption at rest, audit logging, admission controls, and app handling**.

### 5.1. Base64 Is Not Encryption

Secret manifests store `data` fields as **`base64`-encoded values**. Base64 is **encoding**, offering zero secrecy against anyone reading the YAML or API object. Protecting stored Secrets requires **API server / etcd encryption at rest**, integrated with **KMS, IAM, RBAC, and backup protections**—and even that never guards plaintext files or RAM once mounted into a Pod.

### 5.2. Environment Variables vs. Mounted Files

| Delivery Mechanism | Pros | Controls Required |
| --- | --- | --- |
| **Env var from Secret** | Simple for legacy apps | Exposed in crash/debug dumps and process inspection; **does not auto-update** in running processes on Secret edits |
| **Secret mounted volume** | File separation, scoped paths, read-only mounts | File permissions, update latency, path handling, sibling container access |
| **CSI / external secret mount** | Integrates external secret managers and rotation | Node driver/agent privileges, sync behavior, provider availability |
| **Agent / socket delivery** | Fetches identity-bound credentials dynamically | Unix socket ACLs, API auth, memory handling, agent hardening |
| **Workload identity + on-demand token** | Eliminates static secrets | Federation trust config, audiences, refresh paths, cloud IAM scoping |

**Linux Kubernetes Secret volumes generally use node-managed filesystems (often memory-backed `tmpfs` by volume driver)**, yet exact storage behavior varies by CSI driver and OS. Never assume a mounted Secret cannot touch disk or be read by node-level root administrators.

### 5.3. Secret Volume Updates Do Not Equal App Rotation

Kubernetes propagates Secret volume updates via kubelet sync intervals and caches; updates are **not instantaneous**, and **`subPath` mounts do not auto-update** like standard Secret volumes. Moreover, apps often **hold open file descriptors or stale TLS client contexts** without reloading. Effective rotation requires:

1. Updating credentials at **storage/mounts**.
2. **Reloading and reconnecting/rehandshaking** inside the app or sidecar.
3. Alerting on **upcoming expiry, reload failures, and stale credential usage**.
4. Staged overlap/rollback plans whenever peers haven't yet adopted new trust material.

## 6. ServiceAccount Tokens: Stop Auto-Mounting Unneeded Cluster Keys

Every Pod binds to a **Kubernetes ServiceAccount**. Depending on Pod/SA config, kubelet mounts an API token so workloads can call the **Kubernetes API**. If an app merely serves HTTP traffic and **never touches the Kubernetes API**, mounting an API token hands attackers an unnecessary pivot token upon container compromise.

### 6.1. Disable Auto-Mounting on Pods That Need No Kubernetes API

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: prod-apps
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: orders-api-example
  namespace: prod-apps
spec:
  serviceAccountName: orders-api
  automountServiceAccountToken: false
  containers:
    - name: api
      image: registry.example.org/orders:example
      ports:
        - containerPort: 8080
~~~

**This YAML illustrates only the setting, not a full production spec.** Setting `automountServiceAccountToken: false` blocks the default mount path, yet **does not remove explicit projected token volumes** or tokens fetched directly by apps. Verify first whether SDKs, mesh agents, or cloud tools legitimately rely on tokens before disabling.

### 6.2. Projected ServiceAccount Tokens Scoped by Audience and Expiry

Kubernetes supports **`serviceAccountToken` projected volumes**, issuing tokens scoped to an explicit **`audience`** and **`expirationSeconds`**, refreshed automatically by kubelet. Even then, tokens remain **bearer credentials**. Conceptual example for calling an internal identity broker:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: broker-client-example
  namespace: prod-apps
spec:
  serviceAccountName: orders-api
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
  containers:
    - name: client
      image: registry.example.org/broker-client:example
      volumeMounts:
        - name: broker-identity
          mountPath: /var/run/workload-identity
          readOnly: true
  volumes:
    - name: broker-identity
      projected:
        defaultMode: 0440
        sources:
          - serviceAccountToken:
              path: token
              audience: broker.example.org
              expirationSeconds: 3600
~~~

**Mandatory caveats:** this is a **conceptual pattern, not guaranteed portable untouched across every cluster**—supported minimum expirations, volume ownership, `fsGroup`/`defaultMode`, refresh timing, and paths vary by Kubernetes version and platform. Before production, **verify the container reads the file cleanly as UID 10001**, **the broker validates issuer, audience, subject, and expiry**, and the app **re-reads refreshed tokens**. Never configure external APIs to accept Kubernetes tokens generically simply because they are signed.

### 6.3. TokenRequest / Bound Tokens Over Legacy Static Tokens

Modern Kubernetes issues **time-bound, object-bound ServiceAccount tokens** via TokenRequest/projected volumes instead of auto-creating permanent Secret tokens. Legacy long-lived Secret tokens may still lurk in older namespaces or scripts—inventory and phase them out per version guidance. Deleting a Pod or ServiceAccount invalidates bound tokens for Kubernetes API verification, yet **does not automatically revoke downstream cloud STS sessions already exchanged**.

### 6.4. RBAC Governs What a Token Can Really Do

A token is only as safe as its **API permissions**. Never grant namespace- or cluster-wide **`get/list/watch Secrets`** to a workload needing one ConfigMap, nor bind `cluster-admin` to silence SDK errors.

Audit anyone permitted to **create Pods, patch Deployments, `exec` into Pods, or mount Secrets**: Pod-creation rights often unlock indirect Secret reading even when **`get secrets` is denied**. Review **RBAC verbs, admission controls, and Pod Security Standards** together.

## 7. Workload Identity and Cloud Federation: Keep Static Cloud Keys Out of Pods

Strong architectures authenticate workloads with **short-lived platform assertions** exchanged via federation for **temporary cloud credentials**, avoiding long-lived access keys inside images or env vars.

~~~mermaid
sequenceDiagram
    participant W as Workload in Pod
    participant K as Kubernetes / Token issuer
    participant I as Cloud identity service / STS
    participant C as Cloud API
    K-->>W: Bound workload token / assertion
    W->>I: Request temporary token with valid assertion
    I->>I: Verify issuer, audience, subject, trust binding, policy
    I-->>W: Scoped temporary credential with expiry
    W->>C: TLS + short-lived credential
    C->>C: IAM / resource authorization
    C-->>W: Response
~~~

### 7.1. Each Layer Enforces Its Own Trust Check

| Layer | Required Verification | Common Mistake |
| --- | --- | --- |
| Kubernetes issuer | Valid ServiceAccount/Pod identity and token | Sharing one ServiceAccount across all Pods |
| Federation trust | OIDC issuer, **audience, subject**, claim bindings | Trusting any ServiceAccount in the cluster |
| Cloud STS | Valid assertion, role policy, session lifetime | Granting broad cloud admin instead of targeted resources |
| Cloud resource | IAM, resource policies, network path | Assuming valid tokens authorize all buckets/databases |
| Application runtime | Refresh before expiry; scrub tokens from logs | Caching stale tokens or writing them to disk/logs |

**A token with the Kubernetes API audience is not automatically safe for cloud federation.** Configure dedicated **audiences and tight subject trust bindings** (e.g., exact cluster/namespace/ServiceAccount). Wrong audiences break apps; overly broad trust policies allow privilege escalation.

### 7.2. Cloud Provider Implementations Vary

Exact names and annotations depend on cloud platforms and versions:

- **AWS:** EKS workloads commonly use **IAM Roles for Service Accounts (IRSA)** or EKS Pod Identity per platform version—verify trust policies, SA-to-role bindings, audiences, and resource policies.
- **Azure:** **Microsoft Entra Workload ID** binds federated issuer/subject claims to managed identities or app registrations—verify namespace/SA claims and RBAC/resource roles.
- **Google Cloud:** **Workload Identity Federation for GKE** maps Kubernetes ServiceAccounts to IAM principals/roles—verify pool/provider mappings, KSA bindings, and IAM policies.

**Never copy YAML/annotations verbatim across cloud providers.** Patterns evolve across tiers, regions, plugins, and SDKs. Apply these **security invariants** alongside vendor documentation for your exact platform version.

### 7.3. Scope Workload Identities Along Privilege Boundaries

A ServiceAccount **`orders-reader`** needing one bucket should never be shared with other namespace workloads. When a Deployment autoscales from 2 to 20 replicas, each Pod fetches **temporary credentials** governed by that narrow **identity and resource policy**—never switch to a shared static admin key for scaling convenience.

**Shared-node caution:** isolating Pod identities still relies on **node/agent hardening, secure token delivery, metadata restrictions, and runtime confinement**. A root-level node compromise can expose credentials across co-located Pods; federation eliminates static key sprawl, not node compromise risk.

## 8. Service Mesh mTLS: Per-Workload Certs, Private Keys, and Peer AuthZ

**Mutual TLS (mTLS)** authenticates both endpoints and encrypts transport. Container meshes provide **workload identities**, a **CA/identity control plane**, **data-plane proxies**, and automated short-lived certificate/key distribution.

~~~mermaid
flowchart LR
    CA["Identity CA / control plane"] -. "Cert & identity material" .-> PA["Proxy/agent A"]
    CA -. "Cert & identity material" .-> PB["Proxy/agent B"]
    A["Orders application"] --> PA
    PA ==>|"mTLS + peer identity"| PB
    PB --> B["Payments application"]
    PB -. "Authorization policy" .-> AZ["Allow Orders -> Payments API"]
~~~

### 8.1. Where Does the Private Key Live?

Depending on architecture:

- **App-terminated mTLS:** private key resides in app memory or a mounted file.
- **Sidecar proxy mTLS:** key resides in **proxy memory, a secret-delivery Unix socket, or managed volume** per implementation.
- **Node/ambient proxy models:** secret paths and trust boundaries differ from per-Pod sidecars—review platform specs carefully.
- **External KMS/HSM signing:** private keys remain non-exportable, yet **who can request signing operations** still requires strict access controls.

**Never assume a sidecar completely isolates secrets from the app container.** Containers in one Pod **share a network namespace** and potentially volumes; true file/socket/process boundaries depend on runtime and mesh settings. Even without stealing the private key, a compromised app can send **arbitrary traffic out through its own legitimate sidecar**.

### 8.2. SPIFFE Identities and SVIDs

**SPIFFE** standardizes workload identity via **SPIFFE IDs**, proven via **SVIDs** (X.509 certificates or JWTs). **SPIRE** is a common implementation issuing SVIDs via node/workload attestation, though not every mesh uses SPIRE.

Conceptual identities:

~~~text
spiffe://corp.example.org/ns/prod-apps/sa/orders-api
spiffe://corp.example.org/ns/prod-apps/sa/payments-api
~~~

`payments` must enforce the caller's **SPIFFE ID / SAN / authorization policy**, rather than trusting every cert signed by the shared CA. Two workloads in one trust domain are **not automatically permitted** to invoke every RPC on each other.

### 8.3. Secret Discovery Service (SDS) and Rotation

Proxies using **SDS or similar secret-delivery APIs** require safeguarding:

1. **Identity verification** so servers/agents issue secrets strictly matching verified workloads.
2. **Local socket/API permissions** blocking access by unauthorized processes/containers.
3. **Log/metrics hygiene** so TLS private keys never enter access logs, labels, or debug dumps.
4. **Overlapping certificate renewal** and safe trust-bundle rollouts.
5. **Proxy reload/handshake telemetry** confirming new certs took effect.
6. **Quarantine/revocation** on compromise rather than waiting passively for expiry.

### 8.4. Two-Phase Trust Bundle and Certificate Rotation

Reordering CA changes breaks mTLS cluster-wide. A safe sequence:

1. Distribute the **new trust bundle** to all verifying peers while retaining overlap with the old CA.
2. Issue and rotate **workload certificates** onto the new CA.
3. Verify mTLS paths across clients, servers, east–west calls, canaries, and DR.
4. Once dependencies finish migrating and checks pass, **remove the old CA** from trust bundles per policy.

**Keeping old CAs indefinitely to dodge downtime risks** leaves revoked/compromised roots trusted. Schedule overlap deadlines and plan for CA key compromise.

## 9. Delivering Secrets into Containers: Scoping Access and Refresh

### 9.1. Never Hardcode Secrets in Images or Dockerfiles

~~~dockerfile
# WRONG: Never deploy like this.
# ENV ORDERS_API_TOKEN=real-production-token
# ARG CLOUD_SECRET_ACCESS_KEY=...

# TARGET PATTERN: image holds zero network credentials.
FROM registry.example.org/runtime/base:example
WORKDIR /app
COPY --chown=10001:10001 . /app
USER 10001:10001
ENTRYPOINT ["/app/orders"]
~~~

**Keep secrets out of Dockerfile `ARG`/`ENV`, image layers, build logs, artifact metadata, and tags.** Deleting a file in a later layer leaves bytes intact in **prior cached layers**. Runtime images should hold only code and dependencies, receiving identities and secrets dynamically at launch.

### 9.2. Mounting Files from an Existing Governed Secret

Example Pod consuming a Secret **pre-provisioned by an approved mechanism**, omitting raw secrets from documentation:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: payments-client-example
  namespace: prod-apps
spec:
  serviceAccountName: orders-api
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.org/orders:example
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: peer-credentials
          mountPath: /var/run/credentials/payments
          readOnly: true
  volumes:
    - name: peer-credentials
      secret:
        secretName: payments-client-creds
        defaultMode: 0440
        items:
          - key: tls.crt
            path: tls.crt
          - key: tls.key
            path: tls.key
~~~

**Prerequisites:** Secret **`payments-client-creds`** and its keys must pre-exist in the right namespace; the app must read that path with proper permissions; kubelet/CSI must support ownership settings. **Test `fsGroup` and file modes on live clusters**—this example illustrates intent rather than a universal production template. Apps/proxies must still implement reload logic or rolling restarts when certs rotate.

### 9.3. Mount Secrets Strictly into the Container That Needs Them

In multi-container Pods (app, sidecar, metrics, init), **never mount Secret volumes into every container** if only one proxy needs the TLS key. Sharing mounts with debug sidecars or init containers expands blast radius. Audit **every container's `volumeMounts`, `initContainers`, and `ephemeralContainers`**; declaring a volume in Pod spec does not require mounting it everywhere.

### 9.4. Secret CSI Drivers and External Stores

CSI drivers pull secrets from Vault or cloud secret managers into Pod volumes. Design reviews must verify:

- **Which identity** authenticates to the external secret store?
- Does the driver run **per node or per Pod**, and could a node compromise read other workloads' secrets?
- Are secrets **synced into Kubernetes `Secret` objects** (impacting etcd exposure) or mounted solely in-memory?
- What are **rotation poll intervals**, file update behavior, and outage behavior?
- If the external store fails, does the app **fail closed or serve cached secrets**, and for how long?
- Who holds RBAC rights to edit **`SecretProviderClass` configs, mount paths, or role bindings**?

**"External secrets" never means "zero node exposure."** Inspect storage paths, RAM/disk caches, node root access, and agent logs, and keep pairing **short-lived credentials** with least privilege.

## 10. Environment Variables, Logs, Core Dumps, and Process Memory

### 10.1. Why Environment Variables Require Caution

Passing tokens via env vars is convenient for SDKs yet exposes secrets through:

- **Stack traces, crash dumps, and debug/diagnostic pages** printing `env`.
- **Process inspection (`/proc/<pid>/environ`)** by other tools or sibling processes sharing PID/privileges.
- **Heap dumps, core dumps, profiling captures, and support bundles** shipped outside secure zones.
- **Child subprocesses** inheriting parent environments unnecessarily.
- **Ops tooling** displaying Pod specs if plaintext secrets slip into manifests.

**Using `envFrom`/`secretKeyRef` never hides values from the container process itself.** Worse, env vars **never update live inside running processes** when the Secret changes, forcing Pod restarts or explicit SDK refresh logic.

### 10.2. Rules Keeping Secrets Out of Logs

| Data Type | Log Raw? | Safe Alternative |
| --- | --- | --- |
| Raw bearer token, kubeconfig key, private key | **No** | Log credential type, verified issuer/subject, and a safe non-sensitive ID |
| HTTP `Authorization`, `Cookie`, `Set-Cookie` | **Never raw** | Redact pre-ingest across logs and traces |
| Public certificate serial / expiry | Yes, per privacy policy | Log expiry and public fingerprint for auditing |
| Service identity, audience / scope names | Yes, scoped properly | Exclude tenant PII/secrets from labels |
| Secret filesystem paths | Restrict sensitive details | Log load/refresh success without dumping contents |
| Token expiry / reload outcome | **High value** | Log timestamp, pass/fail, error code, and workload ID |
| TLS session keylog (`SSLKEYLOGFILE`) | **Never in Production absent extreme approved exception** | Use metadata and synthetic lab traffic |

**Never feed raw tokens into a generic hash and assume safety:** deterministic token hashes remain **sensitive correlators**, and low-entropy tokens risk guessing. Rely on **issuer-provided token IDs (like `jti`)** when supported, paired with log access governance.

### 10.3. Redaction Must Be Tested

Redacting `Authorization` JSON fields leaves **URL query strings, gRPC metadata, HTTP trailers, exception strings, tracing baggage, and framework debug dumps** exposed. Verify redaction end-to-end in staging using **easily spotted fake canary markers** across log sinks, APMs, tracers, alerts, and ticket exports.

### 10.4. Memory and Zeroization

In garbage-collected runtimes, objects are copied across heap compaction, so zeroing one string rarely clears every RAM copy. Focus on **minimizing copies, keeping lifetimes short, using supported secret/SDK APIs, disabling debug keylogs**, and enforcing **process isolation, disabled core dumps/swap, and OS memory protections** instead of inventing fragile custom crypto wiping.

## 11. Runtime Isolation: Guarding Credentials Against Pod Escape Paths

A Kubernetes Pod is not a hardened VM. Containers share a **network namespace** and can share **volumes, PID namespaces, or host paths**; **container boundaries do not resist host-root compromise**.

### 11.1. Settings That Widen Credential Exposure

| Setting / Weakness | Why It Threatens Credentials | Defense |
| --- | --- | --- |
| **`privileged: true`** | Grants broad host/kernel/cross-Pod access | Forbid for apps; tightly gate infra exceptions |
| **`hostPath` to secrets/kubelet/runtime** | Exposes host credentials and sibling Pod states | Ban sensitive `hostPath`; use CSI or supported SDKs |
| **Docker / CRI runtime socket** | Daemon control grants host-wide Pod/secret reach | Never mount sockets into app Pods |
| **`hostPID` / `shareProcessNamespace`** | Exposes sibling process memory, `/proc`, and env | Enable only with strict justification |
| **`hostNetwork`** | Shares host networking, firewalls, ports, metadata | Restrict strictly to required infra workloads |
| **`allowPrivilegeEscalation`** | Enables setuid/capability escalation paths | Set `false` everywhere feasible |
| **Extra Linux capabilities** | Enables raw sniffing, net admin, `ptrace` | `drop: ["ALL"]`, add back only proven needs |
| **Running as root** | Widens file/process reach inside containers | Enforce non-root UID/GID or rootless mode |
| **Writable root filesystem** | Aids staging tools and credential harvesting | Set `readOnlyRootFilesystem: true` + narrow writable mounts |
| **Unconfined seccomp / AppArmor / SELinux** | Leaves dangerous syscalls/file paths open | Enforce `RuntimeDefault` or custom profiles |
| **Shared writable volumes** | Lets sibling containers read/tamper token files | Use separate `readOnly` mounts with strict file modes |

### 11.2. Pod Security Standards and Admission Policies

Enforce **Pod Security Standards** (or Kyverno/Gatekeeper policies) blocking `privileged`, host namespaces, `hostPath`, excess capabilities, and privilege escalation in Production. Guardrails only protect against what they inspect—also restrict **who can edit Pod specs, attach ephemeral debug containers, approve exceptions, or move workloads across namespaces**.

### 11.3. The Docker Socket Is Not Merely "a Debug Port"

Access to a **container runtime socket** commonly grants host-level control over all local containers, exposing **secrets and workload identities across tenants**. Never mount sockets for logging or builds inside app Pods; run **isolated controllers/builders with strict RBAC**.

### 11.4. Node Compromise Reaches Beyond One Pod

Host-root node compromise exposes **runtime files, credential caches, mounted Pod secrets, node network traffic, and kubelet keys**. Mitigate with **node hardening, trusted OS images, timely patching, dedicated node pools for sensitive tiers, admission controls, cloud IAM segmentation, and node EDR**. Never claim mTLS or Secret volumes isolate workloads from a compromised host admin.

## 12. NetworkPolicy and Egress Control: Containing Credential Abuse

Even a valid stolen token can be abused broadly if compromised processes can dial **any endpoint**. Workload-scoped **egress allowlists** constrain **where credentials can be spent or exfiltrated**, complementing **API authorization and IAM**.

### 12.1. Separate Two Distinct Questions

- **Can workload A reach service B over the network?** — NetworkPolicy, firewalls, routing, CNI, mesh transport rules.
- **May identity A execute operation X on B?** — mTLS peer identity, OAuth scopes, SPIFFE authZ, app/resource policies.

**Opening a network path never authorizes API operations.** Conversely, never allow a privileged token to be presented from unexpected network zones when egress rules can block them.

### 12.2. Example NetworkPolicy for Calling an Identity Broker and DNS

Illustrative Kubernetes NetworkPolicy using hypothetical namespace/Pod labels—adapt selectors, DNS setup, and ports to live clusters. Requires **CNI NetworkPolicy support** and does not replace cloud VPC security groups.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-restricted-egress
  namespace: prod-apps
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: platform-security
          podSelector:
            matchLabels:
              app: identity-broker
      ports:
        - protocol: TCP
          port: 443
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
~~~

**Important:** this covers only **two illustrative targets**. Real apps needing **`payments`, databases, NodeLocal DNSCache, or external STS** require explicit matching rules—never widen egress to `ANY/ANY` to bypass troubleshooting. Native NetworkPolicy enforces neither **L7 FQDN allowlists** nor guaranteed metadata blocking across every CNI topology.

### 12.3. Cloud Metadata and SSRF

Applications fetching untrusted URLs risk **Server-Side Request Forgery (SSRF)** reaching metadata/identity endpoints or internal control planes. Protect Pods holding cloud identities:

1. Validate **trusted destination URLs** and never proxy arbitrary user URLs blindly.
2. Enforce **Pod/node/VPC egress controls** alongside provider metadata hardening.
3. Scope metadata/STS strictly to **each Pod's least-privilege workload identity**, never shared broad node roles.
4. Monitor **token issuance, IAM API access, unexpected metadata hits, and flows**.
5. Avoid breaking legitimate cloud workload identity flows when tightening metadata rules—understand provider internals first.

**Link-local metadata behavior varies by cloud.** Never assume NetworkPolicy blocks metadata across host-networked components or provider-special routing automatically.

### 12.4. Mesh Egress Gateways Help Yet Are Not Omnipotent

Egress gateways centralize **policy, mTLS origination, logging, and routing**, provided **workloads cannot bypass the gateway** via raw IPs, alternate DNS, `hostNetwork`, or secondary CNI paths. Combine **cloud firewalls/SGs, CNI policies, and identity** with negative deny tests.

## 13. Credential Provisioning Flow Before Network Calls Begin

### 13.1. Issue from Workload Identity Instead of Shared Passwords

Ideal flow for **`orders → payments`**:

~~~mermaid
sequenceDiagram
    participant O as Orders Pod
    participant I as Identity / Token service
    participant P as Payments API
    O->>I: Attest workload identity
    I->>I: Verify subject, namespace, env, and policy
    I-->>O: Short-lived credential for audience payments
    O->>P: mTLS + narrowly scoped read/create token
    P->>P: Verify issuer, audience, expiry, and authZ
    P-->>O: Authorized response
~~~

**Not every architecture needs both mTLS and bearer tokens**: sometimes **mTLS workload identity + app authZ** suffices, while user delegation calls for **OAuth tokens**. Match choices to your **trust model** and strip redundant credentials.

### 13.2. Ten Design Steps for Provisioning

1. **Identity inventory:** Pod/Deployment, ServiceAccount, namespace, cluster, and owner.
2. **Resource mapping:** exact APIs, DBs, buckets, methods, and resource scopes needed.
3. **Trust binding:** issuer, audience, subject, tenant/env, and root CA.
4. **Credential lifetime:** TTL, refresh trigger, clock-skew tolerance, outage fallback.
5. **Delivery mechanism:** projected tokens, identity SDK, CSI volumes, or agent sockets.
6. **Permissions:** RBAC/IAM, filesystem UID/GID, socket ACLs, namespace/Pod bounds.
7. **Networking:** DNS, endpoints, mTLS, egress allowlists, backend ingress.
8. **Observability:** issuance/refresh errors, cert expiry, auth denials, owner audits.
9. **Revocation:** narrowing permissions, disabling subjects/issuers, revoking/rotating secrets.
10. **Validation:** positive ALLOW checks for authorized apps and negative DENY checks for unauthorized callers.

### 13.3. Isolate Identities Across Environments

**Never share API keys, CA issuance roles, or broad ServiceAccounts across Dev and Prod.** A compromised Dev Pod must hold zero credentials accepted by Production payment APIs or databases. Enforce environment boundaries consistently across **trust policies, audiences, RBAC/IAM, resource policies, and network segmentation**.

## 14. Rotation: Updating Credentials Without Breaking Live Connections

**Rotation** replaces secrets or certificates with fresh versions to cap lifetime and blast radius—yet if apps fail to reload or verifiers lack updated trust bundles, rotations trigger outages.

### 14.1. Three Distinct Layers to Rotate

| Credential Class | Rotating Actor | Failure Risk |
| --- | --- | --- |
| **Bearer access tokens** | SDK / IdP / STS | Sudden HTTP 401s, retry storms, mismatched audiences |
| **TLS certs & private keys** | CA / mesh agent / CSI / app | mTLS handshake failures, trust-bundle skew |
| **Static shared secrets / passwords** | Secret manager, DB/API, consumers | Old/new skew, stale Pods, DB login failures |

### 14.2. Staged Overlap Rotation Model

~~~mermaid
flowchart LR
    A["Issue new secret / cert"] --> B["Update verifier trust / policy"]
    B --> C["Deliver new material to workload"]
    C --> D["Reload/reconnect; verify traffic"]
    D --> E["Stop using old credential"]
    E --> F["Revoke old material & cleanup"]
    F --> G["Audit complete: old still accepted?"]
~~~

**Exact sequencing differs** across shared secrets, asymmetric certs, and provider IAM tokens (e.g., JWT signing keys rely on JWKS cache overlap; DB secrets often alternate dual accounts; CA swaps demand trust-bundle overlap). Follow **protocol/provider docs** with **approved rollback plans**.

### 14.3. Stale Connection Traps

Applications hold **pooled TCP sockets** and long-lived **TLS/gRPC streams** authenticated at connect time. Rotating files on disk or IAM policies **does not cut existing established sessions immediately**. Design for:

- Bounded client token caches, connection max-lifetimes, and forced reauthentication.
- Protocol TLS rehandshake/reconnect behavior and long-lived HTTP/2/gRPC streams.
- Server-side revocation enforcement and short introspection/cache TTLs.
- Explicit session termination/quarantine during major incidents.

### 14.4. Rotation Health Metrics

| Metric | Meaning |
| --- | --- |
| Credential TTL remaining | Countdown before hard expiry |
| Last successful refresh | Timestamp of last workload update |
| Refresh error rate | Failures contacting secret managers or IdPs |
| mTLS handshake failures | Trust skew, expired certs, identity mismatches |
| 401/403 rate per workload | Expired/under-scoped tokens or policy mismatches |
| Old credential still active | Unreloaded instance or fallback path lingering |
| Secret delivery latency | Delay from rotation to workload adoption |
| Revocation propagation lag | Delay from revoke command until verifiers deny |

**Never log raw tokens to spot "old credentials still in use."** Track credential version IDs, public cert serials/fingerprints, or safe issuer audit IDs instead.

## 15. Revocation and Containment on Suspected Compromise

No single universal "kill switch" fits every credential type. Distinguish **bearer tokens, Kubernetes tokens, cloud STS sessions, database passwords, and mTLS certificates**:

| Credential Type | Available Containment / Revocation | What Never to Assume |
| --- | --- | --- |
| Kubernetes bound SA token | Quarantine Pod, strip SA/RBAC, recreate bound object where safe, audit issuer | Copied tokens vanished across all external verifiers instantly |
| OAuth opaque token | Revoke at authorization server / introspection | Resource servers drop caches instantaneously |
| Self-contained JWT | Disable subject/claims at verifiers or denylist; await short TTL; rotate signing key if warranted | Rotating issuer key for one token won't break sibling apps |
| Cloud STS temporary creds | Tighten/deny resource/IAM trust, quarantine Pod, revoke STS sessions per provider | Restarting the Pod automatically cancels active cloud sessions |
| mTLS cert + private key | Re-issue, block SPIFFE/peer identity, update trust/authZ policies, CRL/OCSP | Every peer enforces CRL/OCSP on every connection |
| Database password | Rotate DB account/password, terminate live DB sessions, trim grants | Password updates automatically kick active pooled connections |
| Shared HMAC secret | Issue new key, roll verifiers/consumers, drop old key | Editing one Pod env stops peers from accepting the old key |

### 15.1. Identity Revocation Differs from Network Address Changes

**Deleting a Pod** removes its Pod IP, yet **stolen tokens continue working** at external APIs until expired or revoked. **Blocking Pod egress** contains the running container, yet server-side **revocation/denial at verifiers and issuers** is essential once tokens leave the Pod.

### 15.2. Prepare Emergency Kill-Switch Mechanisms

Sensitive architectures need surgical ways to **disable one specific workload identity**, shrink IAM scopes, or revoke service creds **without halting the entire cluster**. Pre-verify **revocation owners, contacts, commands, blast radius, evidence capture, and recovery steps**. Never rotate cluster-wide root keys impulsively over one leaked app token without modeling collateral outages.

## 16. Runtime Credentials and Server-Side Authorization

Encryption and peer identity **never replace data authorization**. Even after `payments` validates `orders`' mTLS certificate, `payments` must still verify:

- May `orders` **create payments**, or only **read status**?
- Does the API enforce **tenant/order ownership** and end-user delegation?
- Should a Dev workload bearing a valid cert in a shared trust domain reach Prod?
- Does the token carry **`audience=payments`**, **`scope=payment.read`**, and valid expiry?
- Do requests arriving via **secondary/ingress paths** undergo identical identity checks?

### 16.1. Never Overload One Bearer Token for Everything

A **Kubernetes API ServiceAccount token** is not an **end-user access token**, nor proof an end user owns an order. Separate **workload identity** from **delegated user identity**, enforcing exact **issuer, audience, and scopes** to block **confused-deputy** bugs.

### 16.2. Never Derive Authorization from Pod IPs

Pod IPs rotate and recycle. Application IP allowlists break across CNI, NAT, sidecars, and autoscaling. Gate sensitive RPCs on **cryptographically verified workload identities** plus API authZ, retaining IP/subnet policies strictly as **defense in depth**.

### 16.3. Align Policies Across All Ingress and Egress Paths

Workloads may be reached over **ClusterIP, direct Pod IP, Ingress, mesh discovery, or NodePort**. Never enforce auth only at a reverse proxy while leaving **direct internal backend routes** open. Bind backend DB and cloud secrets to **server-side resource policies** so stolen credentials fail outside intended callers/scopes.

## 17. DNS, TLS, Proxies, VPNs, and Other Connection Secrets

**Credentials stay safe only when peers are properly verified.** Sending a short-lived token over HTTPS to an impersonated server while the client **skips certificate validation** hands credentials straight to attackers.

### 17.1. Enforce Proper End-to-End TLS Verification

- Use TLS/mTLS per threat model, verifying **CA trust, hostname/SANs, expiry, and peer identity**.
- Never deploy **`insecureSkipVerify`** or skip hostname checks in Production to mask certificate bugs.
- Strip **`Authorization` bearer headers** before following HTTP redirects to untrusted domains; verify HTTP client SDK defaults.
- Secure **egress proxy TLS termination**: authorized proxies inspect plaintext, requiring strict credential handling and log scrubbing.
- Treat every hop across CDNs, ingresses, sidecars, and reverse proxies as a **distinct trust boundary** needing peer verification.

### 17.2. DNS Spoofing and Service Discovery

DNS/service discovery steers connections, yet **resolved IPs never prove server identity**. Enforce mTLS/workload identities to block misdirected calls after DNS/routing shifts. Remember DNS logs miss **DoH, proxy CONNECT tunnels, and shared CDN IPs**.

### 17.3. IPsec / VPNs and Cloud Networks

Workloads behind an IPsec VPN or PrivateLink still need **per-workload credentials and app authorization**. VPNs encrypt segments rather than merging every Pod in a subnet into one trusted caller. If a token or mTLS key leaves the VPN subnet, **revoke it at the target service** rather than just editing VPN routes.

### 17.4. Ingress Credentials vs. Egress Credentials

Distinguish clearly:

- **Ingress server credential:** private key/cert proving server identity to callers.
- **Egress client credential:** token/cert presented by the Pod to upstreams.
- **Trust bundle:** CA/public keys authenticating remote peers.

Sharing **one keypair across all services** for both ingress and egress lets one compromised Pod impersonate multiple systems. Issue **per-service, per-role identities** with protocol-appropriate EKUs and scopes.

## 18. Monitoring Misuse and Detecting Runtime Credential Leaks

Network flow logs alone cannot spot stolen credentials: they record IPs, ports, bytes, and verdicts without knowing **which JWT or cert** rode inside TLS or which end user authenticated.

### 18.1. Correlate Multi-Layer Telemetry

| Source | Valuable Evidence | Blind Spots |
| --- | --- | --- |
| Kubernetes audit | Which SA/user called APIs or touched Secrets/Roles/Pods | Blind to external cloud/partner calls |
| Cloud IAM / STS audit | Role assumptions, subjects, services, resource calls | Misses stolen tokens until replayed against cloud APIs |
| Mesh / proxy mTLS logs | Verified workload IDs, peers, handshake results | Does not verify app-level tenant ownership |
| CNI / eBPF flow logs | Src/dst IPs, ports, unusual egress | Lacks bearer tokens; affected by sampling/gaps |
| App access logs | Routes, verified clients/users, 200/401/403 decisions | Leaks secrets if headers go unredacted |
| Secret manager audit | Who read/rotated secrets under which identity | Authorized reads don't show downstream misuse |
| EDR / runtime detection | Process/file reads, rogue `exec`/dumps, node events | Harder to tie directly to specific HTTP/JWT calls |
| CI/CD / admission audit | Image, mount, RBAC, and deploy policy diffs | Shows static config, not runtime compromise |

### 18.2. High-Signal Anomalies Worth Investigating

- Workload **needing zero Kubernetes API access** starts querying Secrets or listing namespaces.
- **ServiceAccount** gains new RoleBindings outside change tickets.
- Non-admin Pod unexpectedly contacts **metadata, identity brokers, or secret managers**.
- Service A's identity appears from an anomalous **network origin, region, cluster, or workload**.
- Spike in **mTLS handshake failures / unknown peer IDs** outside planned CA rollouts.
- Staging pipelines or scanners flag **canary marker leaks** or exposed live credentials.
- Containers trigger **unexpected `exec`, privilege escalation, `hostPath` mounts, or socket access**.
- Outbound flows to **new destinations** coincide with unexpected IAM token minting.

### 18.3. Avoid Jumping to "Stolen Token" Too Fast

A token presenting from an unfamiliar IP might simply reflect **NAT/LB scaling, DR failover, new regions, egress proxies, or valid routing changes**. Correlate **issuer logs, Pod UIDs, cloud role sessions, authenticated callers, NAT maps, control-plane edits, and baselines**. Label gaps honestly as **suspected misuse** pending proof.

### 18.4. Minimum Detection Metrics

| Metric | Operational Meaning |
| --- | --- |
| Cert / token time-to-expiry | Prevents expiration outages |
| Identity issuance failures | Catches broken credential fetching |
| Unusual identities reading Secrets | Flags access creep or probing |
| RBAC / IAM policy drift | Flags widening grants above baseline |
| mTLS peer authorization denials | Catches wrong/unapproved callers |
| API 401/403 grouped by service ID | Highlights audience/scope mismatch or abuse |
| Unexpected outbound egress targets | Flags potential exfiltration or drift |
| Runtime debug / keylog enabled | Flags raw traffic/key leak hazards |
| Secrets spotted in support artifacts | Flags logging/dump hygiene breakdowns |
| Revoked credentials still accepted | Exposes verifier cache or revocation gaps |

## 19. Runbook When Network Credential Exposure Is Suspected

**Objective:** halt unauthorized credential use, bound affected permissions and traffic, preserve evidence, restore clean services, and prevent recurrence. Never "fix" incidents by **deleting logs, renaming Pods, or merely restarting containers**.

### 19.1. Incident Roles

| Role | Responsibilities |
| --- | --- |
| Incident commander | Risk triage, containment trade-offs, coordination, timeline |
| SOC / DFIR | Evidence, timelines, identity usage, endpoint/network forensics |
| Platform / Kubernetes team | Pod/node quarantine, RBAC/admission fixes, clean rollouts, NetworkPolicies |
| IAM / PKI / Secret manager team | Revoke/rotate tokens/keys/certs, verify trust and blast radius |
| Application owner | Business SLIs, retry behavior, app AuthN/AuthZ, functional recovery |
| Cloud / network team | Cloud IAM/STS, SGs/firewalls/VPN/NAT/flow logs, closing bypasses |
| Data / privacy / legal | Data classification and regulatory/breach notifications |

### 19.2. Five Phases

~~~mermaid
flowchart TD
    A["Detect possible token/key exposure"] --> B["Identify secret class & identity"]
    B --> C["Isolate leak source, preserve evidence"]
    C --> D["Revoke/deny/rotate at verifiers & issuers"]
    D --> E["Correlate IAM, K8s, network, app logs"]
    E --> F["Rebuild workload from trusted source"]
    F --> G["Verify old credential denied & app healthy"]
    G --> H["Postmortem, hardening, retention & owners"]
~~~

**Ordering adapts during active exploitation.** Immediate revocation sometimes takes precedence over waiting for slow diagnostics, while still capturing **minimum forensic state** safely. Never let active abuse linger merely to collect extra telemetry.

### 19.3. Preserving Evidence Without Spreading Secrets

| Domain | Record Safely | Keep Out of Shared Tickets |
| --- | --- | --- |
| Kubernetes | Namespace, Pod UID, node, SA, RoleBinding, owner, timeline | Raw projected tokens, Secret payloads |
| Identity / STS | Issuer, audience, subject, role ID, issue time, policy rev | Raw bearer tokens or session secrets |
| mTLS / PKI | Public cert serial, fingerprint, expiry, trust domain | Private keys, TLS session keys |
| Cloud / secret manager | IAM access events, secret version IDs, rotation/object audits | API keys, database passwords |
| Runtime | Restart/`exec` events, image digest, mounts, privileges | Memory dumps with secrets outside locked evidence vaults |
| Network | Src/dst IPs, ports, NAT/LB, egress paths, VPN hops | Unsanitized packet payloads/tokens |
| Application | Request ID, verified identity, route, 401/403, resource verdicts | `Authorization`/`Cookie` headers, raw PII |

### 19.4. Playbook: Leaked JWT Access Token

1. Identify **issuer, audience, subject, scopes, expiry, token type, and all copy locations**; lock down any exposed logs immediately.
2. Enforce **denial/revocation** per verifier support (disabling principal/sessions, differentiating **stateless JWTs** vs. **introspected opaque tokens**).
3. Quarantine the leaking container/process, shut off unsafe log/debug exports, fix injection/policy flaws.
4. Audit **API usage by subject/token ID, tenant/resource hits, source regions, and timestamps** without indexing raw tokens into SIEMs.
5. Deploy clean workloads with fresh credentials, verifying exact audience/scope and SLIs.
6. Confirm **old token copies fail verification** via approved checks without logging raw secrets.

### 19.5. Playbook: Compromised mTLS Private Key

1. Identify **workload identity, cert serial, issuer/CA, expiry, and Pods/instances** using that key.
2. Isolate the compromised endpoint; rotate the key/cert and tighten **server-side authZ or trust policies** blocking the compromised identity.
3. Verify whether the **CA private key itself was exposed**. A single leaked leaf key does **not automatically** force rotating the whole CA; a compromised CA key triggers broader rotation.
4. Inspect **revocation enforcement and active TLS connections**—deleting Pods does not drop pre-established peer sessions elsewhere.
5. Verify every mesh/TLS hop continues validating peers strictly without lingering exceptions.
6. Audit unauthorized API/traffic history across **proxy logs, app auth, workload audits, and flow logs**.

### 19.6. Playbook: Over-Privileged ServiceAccount Token

1. Inventory all **Roles/ClusterRoleBindings**, groups, and cloud federation links tied to that SA.
2. Quarantine the workload and narrow **RBAC/IAM and federation bindings** to strict scope.
3. Search **Kubernetes API audits** for unusual SA calls—especially `get`/`list`/`watch secrets`, `create pods`, `exec`, and workload edits.
4. Inspect **bound token issuance, Pod UIDs, kubelet logs, and SA audit events** where recorded.
5. Redeploy with a **least-privilege SA**, disabling automount if unneeded or binding scoped projected tokens.
6. Test RBAC: legitimate calls **ALLOW**, secrets/admin calls **DENY**, and confirm SDK health.

### 19.7. Incident Closure Criteria

- Leak vector **fixed**; potentially compromised workloads/hosts rebuilt cleanly from trusted artifacts.
- Compromised credentials/grants **revoked/disabled** at verifiers, not merely swapped on disk.
- Each impacted identity/role has an **owner, resource impact list, and last authorized action**.
- **Logs, artifacts, and secrets** purged from insecure tickets/pipelines.
- Legitimate **TLS/mTLS/API/DB** paths pass SLOs while unauthorized retries return **DENY**.
- **Residual gaps** documented openly (un-revocable short-TTL tokens, active session windows, log sampling, external caches).
- Postmortem assigns **preventive guardrails, owners, deadlines, and regression tests**.

## 20. Case Study A: Pod ServiceAccount Token Logged to Observability Pipeline

**Hypothetical scenario:** An order-management app bundles a Kubernetes SDK even though business logic needs zero Kubernetes API access. The Pod auto-mounts the default SA token, and an exception handler logs full HTTP client headers carrying **`Authorization: Bearer ...`**, shipping them into a broadly readable log cluster.

### 20.1. Risk Assessment

| Question | What to Establish |
| --- | --- |
| Did the token actually land in logs? | Verify inside restricted evidence channels without pasting raw tokens |
| What token type was leaked? | Bound projected token vs. legacy static secret; issuer, audience, expiry |
| What can the ServiceAccount access? | `get`/`list`/`watch` Secrets, Pod `exec`, Deployments, bindings |
| Where did logs replicate? | Log agents, aggregators, archives, alerts, webhooks, downloads |
| Who can read those logs? | Internal IAM/RBAC, third-party SaaS vendors, support exports |
| Are there signs of misuse? | K8s audit, cloud STS federation logs, anomalous API calls |

### 20.2. Response Steps

1. Lock down access to affected logs and trace **full log replication lineage**.
2. Trim excessive SA RBAC grants immediately, quarantine affected Pods, verify token expiry/revocation options.
3. Since the app needs zero Kubernetes API access, **disable automount**, strip unneeded SDK dependencies, or split admin duties into a dedicated identity.
4. Fix **HTTP client/framework header redaction** and test with synthetic canary markers.
5. Rotate/revoke as supported, confirming **old credentials fail** while business traffic stays green.
6. Audit **indirect Secret exposure** via Pod-creation/mount rights rather than checking `get secrets` alone.

### 20.3. Lesson Learned

**Short-lived tokens cannot compensate for wide-open logging pipelines.** Whenever a workload needs no Kubernetes API access, the strongest fix is **never mounting the token at all**, paired with least-privilege RBAC and verified log redaction elsewhere.

## 21. Case Study B: mTLS Certificate Expires Because Sidecar Fails to Reload

**Hypothetical scenario:** A mesh issues short-lived certificates to **`payments`** Pods. The identity agent rotates the mounted cert file and logs `"rotation success"`, yet an older proxy build **keeps its old in-memory TLS context**. Once the old cert expires, RPCs from **`orders`** to `payments` fail.

### 21.1. Never Assume From Indirect Signals

- **Updated file timestamps** do not prove the proxy loaded the new private key.
- **CA issuing a new cert** does not prove every peer holds the updated **trust bundle**.
- **Readiness passing HTTP 200** does not prove workload-to-workload mTLS succeeds.
- **Gateway HTTP 503** does not prove the backend app process crashed.

### 21.2. Evidence and Remediation

| Source | Inspect |
| --- | --- |
| Identity / CA logs | Issue timestamps, serials, `notBefore`/`notAfter`, workload identity |
| Sidecar / agent | Secret delivery events, reload success/errors, SDS status |
| TLS metrics | Handshake errors: expired cert, unknown CA, identity mismatch |
| Kubernetes events | Pod restarts, image digests, volume mount updates |
| Application | RPC errors, retries, business SLIs, active pooled connections |
| Security policy | Allowed peer identities, trust bundle revisions, rollout status |

**Fix:** canary-reload or restart proxies safely, test live handshakes on permitted flows, coordinate overlapping CA rollouts, and verify **old certs are rejected** post-window. Never **disable peer verification** or accept wildcard trust domains just to silence expiry errors.

### 21.3. Lesson Learned

**Rotation has three halves (stages):** minting the credential, delivering it to runtime, and **actually serving it on live connections**. Keep SLOs steady with pre-expiry alerts and **end-to-end mTLS checks** rather than file-stat checks.

## 22. Case Study C: Cloud Identity Privilege Confusion via Shared ServiceAccount Names

**Hypothetical scenario:** Dev and Prod workloads live in separate namespaces yet reuse the same ServiceAccount name alongside an overly broad OIDC federation trust policy. A Dev Pod needing zero customer data requests temporary cloud credentials for a role reading Production object storage.

### 22.1. Why This Is an Identity Flaw, Not Just a Firewall Bug

**Cloud roles** evaluate **OIDC issuer/audience/subject** conditions and trust bindings. Over-broad trust bindings accept Dev assertions as Production callers. Even if NetworkPolicy initially blocks Dev egress, attackers can pivot via **allowed routes, shared proxies, or external callers** once they extract valid temporary cloud tokens.

### 22.2. Evidence and Mitigation

1. Audit **OIDC trust conditions** against exact cluster, namespace, and ServiceAccount subjects.
2. Review **IAM role and resource policies** to catch Dev identities reaching Prod storage.
3. Bind federation strictly to **distinct per-environment workload identities**, isolating Dev vs. Prod roles and resources.
4. Keep unneeded Pods from accessing cloud token brokers and enforce service/source boundaries.
5. Enforce **resource-level permissions, permission boundaries, and explicit denies**.
6. Correlate **STS audit logs, object-storage access logs, Pod identities, and flow telemetry**.
7. Test **Dev→Prod DENY**, valid Prod ALLOW, and unlisted workload DENY.

**Lesson learned:** **a ServiceAccount name only means something inside verified issuer, cluster, and trust bindings.** Matching names never prove identical authority—loose federation turns Dev tokens into unintended Production cloud access.

## 23. Offline Python Lab: Auditing Credential Configs and Lifecycles

This lab analyzes **purely synthetic in-memory Python data**—reading zero filesystems, opening zero sockets, calling zero Kubernetes/cloud APIs, generating/decoding zero real tokens, and modifying zero infrastructure. Its goal is to **flag configurations needing human review**, never to certify a workload safe or compromised.

### 23.1. Input Model

Each workload captures:

- **`namespace` and name** distinguishing environments.
- **`automount_service_account_token`** vs. actual API need (explicit projected tokens still require audience/role review).
- Whether **static credentials sit in environment variables**.
- **mTLS key mounts**, read-only volume settings, and permissions.
- **Privileged flags / runtime socket mounts** reflecting blast radius.
- Expected **credential audiences**.
- Hypothetical **days remaining until certificate expiration**.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Workload:
    name: str
    namespace: str
    needs_kubernetes_api: bool
    automount_service_account_token: bool
    static_token_in_env: bool
    tls_key_mounted: bool
    tls_key_volume_read_only: bool
    privileged: bool
    runtime_socket_mounted: bool
    cloud_role: str
    allowed_audiences: tuple[str, ...]
    cert_days_remaining: int | None


def review(workload: Workload) -> list[str]:
    """Các tín hiệu review; không đọc bí mật thật và không xác minh cluster."""
    findings: list[str] = []

    if (
        workload.automount_service_account_token
        and not workload.needs_kubernetes_api
    ):
        findings.append("UNNEEDED_K8S_API_TOKEN")

    if workload.static_token_in_env:
        findings.append("STATIC_TOKEN_ENV_RISK")

    if workload.tls_key_mounted and not workload.tls_key_volume_read_only:
        findings.append("TLS_KEY_VOLUME_NOT_READ_ONLY")

    if workload.privileged:
        findings.append("PRIVILEGED_RUNTIME")

    if workload.runtime_socket_mounted:
        findings.append("RUNTIME_SOCKET_EXPOSURE")

    if (
        workload.namespace.startswith("dev")
        and workload.cloud_role == "prod-storage-reader"
    ):
        findings.append("DEV_TO_PROD_CLOUD_ROLE")

    if len(set(workload.allowed_audiences)) > 1:
        findings.append("MULTIPLE_AUDIENCES_REVIEW")

    if (
        workload.cert_days_remaining is not None
        and workload.cert_days_remaining <= 7
    ):
        findings.append("CERT_EXPIRY_SOON")

    return findings


examples = [
    Workload(
        name="orders",
        namespace="prod-apps",
        needs_kubernetes_api=False,
        automount_service_account_token=False,
        static_token_in_env=False,
        tls_key_mounted=True,
        tls_key_volume_read_only=True,
        privileged=False,
        runtime_socket_mounted=False,
        cloud_role="none",
        allowed_audiences=("payments-api",),
        cert_days_remaining=45,
    ),
    Workload(
        name="legacy-debug",
        namespace="dev-tools",
        needs_kubernetes_api=False,
        automount_service_account_token=True,
        static_token_in_env=True,
        tls_key_mounted=True,
        tls_key_volume_read_only=False,
        privileged=True,
        runtime_socket_mounted=True,
        cloud_role="prod-storage-reader",
        allowed_audiences=("payments-api", "cloud-sts"),
        cert_days_remaining=2,
    ),
]

for workload in examples:
    print(workload.name, review(workload))

assert review(examples[0]) == []
assert "DEV_TO_PROD_CLOUD_ROLE" in review(examples[1])
assert "CERT_EXPIRY_SOON" in review(examples[1])
assert "RUNTIME_SOCKET_EXPOSURE" in review(examples[1])
~~~

Expected output:

~~~text
orders []
legacy-debug ['UNNEEDED_K8S_API_TOKEN', 'STATIC_TOKEN_ENV_RISK', 'TLS_KEY_VOLUME_NOT_READ_ONLY', 'PRIVILEGED_RUNTIME', 'RUNTIME_SOCKET_EXPOSURE', 'DEV_TO_PROD_CLOUD_ROLE', 'MULTIPLE_AUDIENCES_REVIEW', 'CERT_EXPIRY_SOON']
~~~

### 23.2. Why Is This Not a Full Security Audit Tool?

1. **Does not parse live manifests**, RBAC/IAM, PodSecurityAdmission, NetworkPolicies, or federation trusts.
2. **Automount** can be overridden across Pod vs. SA, explicit projected volumes, or sidecars; the toy script skips effective precedence.
3. **Empty findings never prove safety.** A benign-sounding role can still grant broad wildcard access, or verifiers may skip audience validation.
4. **`static_token_in_env`** is a synthetic boolean rather than scanning live runtime environments or leaks.
5. **`namespace.startswith("dev")`** is an educational heuristic; Production needs **namespace labels, cluster/account IDs, policies, and IdP trust assertions**.
6. **Certificate TTL** is a single metric: imminent expiry works smoothly under healthy auto-rotation, while a 45-day cert might already have a leaked key.
7. **`readOnly` TLS key volumes** still let a compromised process **read and copy the key**; restrict file permissions, identities, and mount scopes.
8. Real systems also require network tests, issuer checks, workload attestation, and live revocation verification.

### 23.3. Extension Exercises

1. Add **`service_account_name`, `projected_token_audience`, and `issuer`**, flagging tokens sent to mismatched service audiences.
2. Add UTC **`credential_expiry`** using timezone-aware timestamps and clock-skew tolerance.
3. Add **RBAC verbs/resources**, alerting when regular apps hold **`get/list/watch secrets`** or **create privileged Pods**.
4. Model explicit **environment/cluster/account** attributes rather than guessing from namespace prefixes.
5. Distinguish **static API keys** from **federated short-lived tokens**, scoring refresh and revocation readiness.
6. Add **`network_egress_destinations`** and policy mappings—narrow audiences still need review if `ANY/ANY` egress exists.
7. Simulate a staged **certificate rotation** test: old and new certs both pass during overlap, then old certs fail past cutoff.
8. Tag findings with **confidence levels** separating heuristics from provable config violations.

## 24. Runtime Credential Protection Test Matrix

Execute strictly in **labs, staging, or authorized systems**. Never harvest secrets from other workloads, run exploits, transmit real credentials to test targets, or test normal apps under `cluster-admin`. Tests modifying RBAC/IAM/NetworkPolicies or cutting traffic require **approval, scope, canary, and rollback**.

| Test ID | Scenario | Expected Outcome / Evidence |
| --- | --- | --- |
| NC-01 | Pod needs no Kubernetes API | No SA token auto-mounted in effective Pod state |
| NC-02 | Pod needs projected SA token | Token has scoped audience & expiry; app refreshes cleanly |
| NC-03 | Wrong-audience token presented | Target API / broker rejects |
| NC-04 | Expired token in lab | API rejects; workload refreshes cleanly without retry storms |
| NC-05 | SA lacks `get/list Secrets` | Kubernetes API returns DENY even with valid token |
| NC-06 | SA lacks privileged Pod creation | Kubernetes API denies escalation |
| NC-07 | User permitted to patch Pod specs | Audited indirect Secret-mount exposure and admission gates |
| NC-08 | Dev workload requests Prod cloud role | Cloud STS/IAM denies wrong subject/namespace/role |
| NC-09 | Valid workload requests temporary cloud cred | ALLOW scoped to exact audience, resource policy, and TTL |
| NC-10 | Zero static creds inside image/layers | Secret scans pass using synthetic checks without leaks |
| NC-11 | Registry pull credentials | Restricted to node/kubelet pull paths, omitted from app env |
| NC-12 | Runtime secret via env var | Logged in risk register; scrubbed from logs; restart policy clear |
| NC-13 | Mounted TLS private key | Mounted strictly in target container, read-only, tight mode |
| NC-14 | Secret file rotated | App/proxy actively loads fresh credential pre-expiry |
| NC-15 | Secret mounted via `subPath` in lab | Documented absence of automatic live updates |
| NC-16 | External CSI/secret store unreachable | Follows fail-closed/cache policy without unsafe fallbacks |
| NC-17 | Out-of-policy `privileged`/`hostPath` Pod | Rejected by admission/RBAC per environment |
| NC-18 | App Pod tries mounting runtime socket | Denied by policy; zero host control granted |
| NC-19 | Non-root, read-only rootfs, dropped caps | Workload functions normally under hardened security profile |
| NC-20 | Sidecar needs mTLS key only | App/debug containers lack access to key file/socket |
| NC-21 | Valid workload mTLS peer ID | TLS handshake and app authorization ALLOW |
| NC-22 | Mismatched mTLS peer ID / trust domain | DENY despite L3/L4 reachability |
| NC-23 | mTLS cert approaching expiry | Pre-expiry alert fires, auto-renews, new handshakes pass |
| NC-24 | Overlapping trust bundle / CA swap | Zero unintended outage; old CA cleanly retired post-cutoff |
| NC-25 | Revoked/blocked workload identity | New calls fail per supported revocation semantics |
| NC-26 | Existing sessions post-rotation | Session lifetimes and reconnect behavior verified explicitly |
| NC-27 | Container blocked from metadata service | Network/identity controls DENY while valid workload ID works |
| NC-28 | Synthetic SSRF probe in lab | App refuses unapproved targets and leaks zero tokens |
| NC-29 | Out-of-allowlist workload egress | NetworkPolicy/SG/eBPF DENY; bypass paths checked |
| NC-30 | DNS on egress-restricted workload | Required resolver ALLOW; unapproved resolvers DENY |
| NC-31 | Dev/Guest → Prod API or database | DENY across both identity and network policies |
| NC-32 | Fake `Authorization` canary sent to logs | Scrubbed across app, proxy, tracing, and alert sinks |
| NC-33 | Lab support bundle / core dump | Contains zero raw credentials shipped to tickets |
| NC-34 | Unusual Kubernetes API calls by workload | Audit/detections record identity/verb/resource without raw tokens |
| NC-35 | Cloud STS session from unexpected env | Caught by identity audits; policy denies/triages accurately |
| NC-36 | Secret manager permission change | Alerts on drift/access without logging raw secrets |
| NC-37 | Pod restart, scale, or node reschedule | Fresh identity issued properly without sharing stale tokens |
| NC-38 | Multi-region / DR identity rollout | Issuer, trust, audience, and grants stay consistent |
| NC-39 | Simulated emergency credential revocation | Unauthorized actor DENY; clean workload recovered |
| NC-40 | Leaf cert / key leak tabletop | Assesses identity, sessions, revocation, and logs without overselling PFS |
| NC-41 | Post-incident SA RBAC tightening | Confirms required ALLOWs pass while admin/secrets stay DENY |
| NC-42 | Kubernetes Secret encryption at rest | Verified KMS provider config and encrypted backup permissions |

### 24.1. Sample Evidence Record per Case

~~~text
TEST ID / CHANGE ID:
ENVIRONMENT / NAMESPACE / CLUSTER / NODE:
WORKLOAD NAME / POD UID / SERVICEACCOUNT:
CREDENTIAL TYPE / ISSUER / SUBJECT / AUDIENCE / TTL:
SECRET DELIVERY: projected file / CSI / broker / env / agent
KEY MATERIAL ACCESS: user/group/volume/container scope (NO SECRET VALUES)
RBAC/IAM + NETWORK POLICY REVISION:
EXPECTED APPLICATION ALLOW / FORBIDDEN DENY:
OBSERVED AUTH/TLS STATUS / K8S AUDIT / STS AUDIT:
ROTATION/REVOCATION OUTCOME / VALIDATION WINDOW:
LOG REDACTION CHECK:
OWNER / APPROVER / ROLLBACK / REMAINING RISK:
~~~

### 24.2. Three Layers of Proof

1. **Static:** Pod YAML, RBAC, IAM trust policies, admission rules, KMS/secret store config, and supply-chain checks.
2. **Runtime:** live mounts, UID/GID/RAM/agent permissions, token issuance, cert reloads, proxy sessions, and identity usage.
3. **End-to-end:** valid workload hits allowed APIs (**ALLOW**); wrong audience, identity, tenant, or zone fails (**DENY**), including post-rotation and failover.

**Clean `securityContext` YAML alone never proves runtime credential safety.** Ensure CNI, admission, and secret providers enforce controls, keep IAM tight, and test bypass paths.

## 25. Reference Architecture and Safe Deployment Process

A Production workload with strong credential security isn't the one using the most tools—it is the one that **receives strictly minimal credentials, sends them solely to verified peers, revokes effortlessly, and leaves complete non-secret audit evidence**.

### 25.1. Reference Architecture

~~~mermaid
flowchart LR
    U["User/API Client"] -->|"HTTPS"| E["API Gateway / Auth / WAF"]
    E --> O["Orders Pod: dedicated ServiceAccount"]
    K["K8s Token issuer"] -. "Bound token" .-> O
    I["Workload identity / STS"] -. "Scoped temporary access" .-> O
    C["Mesh CA / agent"] -. "Short-lived SVID / mTLS" .-> O
    O ==>|"mTLS, peer authZ"| P["Payments Pod"]
    O -->|"Restricted egress + IAM"| S["Cloud storage / broker"]
    O -. "Metadata + secure audit" .-> L["SOC: K8s/IAM/flow/app logs"]
    P -. "Peer auth/metrics" .-> L
~~~

Invariants to preserve:

1. **Zero shared Production static keys** inside images, ConfigMaps, Git repos, or debug logs.
2. **Orders' ServiceAccount** holds zero cluster-admin privileges absent approved need.
3. **Cloud roles** bind strictly to workload identity (issuer + subject + audience) with narrow resource grants.
4. **mTLS identities** verify calling services while Payments still enforces **operation/resource authorization**.
5. **Egress rules** open only functional services/ports, never relying on DNS/IP alone for identity.
6. **Short-lived keys/tokens** have tested refresh, alerting, on-call ownership, and revocation paths.
7. **Hardened Pods** restrict privileges, runtime sockets, rootfs writes, and secret mounts.
8. **SOC receives rich audit metadata** without ever ingesting raw bearer tokens or private keys.

### 25.2. Risk-Ordered Rollout Sequence

| Step | Change | Required Evidence / Gates |
| --- | --- | --- |
| 1 | Inventory credentials and owners | Secret types, issuers, consumers, TTLs, audiences, scopes |
| 2 | Assign dedicated workload identities | Kubernetes SA/RBAC and cloud IAM review |
| 3 | Eliminate static tokens where feasible | Broker/STS temporary credentials verified in staging |
| 4 | Harden secret delivery | Scoped file/CSI/agent permissions + confirmed app reload |
| 5 | Drop runtime privileges | PodSecurity, dropped caps, non-root, no runtime sockets |
| 6 | Lock down network egress | DNS, APIs, broker, DBs ALLOW; unlisted targets DENY |
| 7 | Enforce mTLS peer authorization | Verified identities, trust bundles, fail-closed tests |
| 8 | Verify rotation & revocation | New keys succeed; old keys fail per policy |
| 9 | Validate logging & redaction | Auth/K8s/IAM/flow/secret-manager audits scrubbed cleanly |
| 10 | Canary Production rollout | Watch SLOs, refreshes, 401/403s, latency, false positives |
| 11 | Live readback verification | Confirm live Pod specs, identity bindings, runtime behavior |
| 12 | Retire legacy credentials | Revoke old secrets, purge distributions, trim grants, update runbooks |

### 25.3. Sample Change Record

~~~text
CHANGE ID / OWNER / APPROVER:
SERVICE / CLUSTER / NAMESPACE / ENVIRONMENT:
CURRENT CREDENTIAL TYPE AND OWNER (NO VALUES):
TARGET IDENTITY: issuer, audience, subject, scopes, TTL
TRUST: CA, SPIFFE ID, IAM trust binding, API resource policy
DELIVERY: mounted file / CSI / agent / STS
RUNTIME: UID/GID, secret volume access, PodSecurity, node pool
NETWORK: required DNS, egress destinations, ingress peer IDs
ROTATION: overlap, reload, session reconnect, revoke plan
MONITORING: expiry, refresh, unauthorized use, audit sources
TESTS: ALLOW authorized / DENY unauthorized / DR / IPv6
CANARY + ROLLBACK: safe path, SLO triggers, affected clients
READBACK / REMAINING GAPS:
~~~

**Rollback never means restoring leaked secrets.** If a new credential rollout trips an outage, **fix forward or fall back to an uncompromised approved path**—never re-enable a retired static cloud admin key temporarily.

### 25.4. Periodic Audits Go Beyond Checking Expiry

Schedule risk-based audits covering:

- **Credential inventory drift:** new static tokens, unreviewed mounts, lingering legacy SAs/roles.
- **Identity entitlements:** over-privileged apps, Dev→Prod cross-grants, broad OIDC trusts.
- **Runtime exposure:** privileged Pods, `hostPath`/sockets, debug sidecars, writable rootfs.
- **Network reachability:** Pods reaching secret managers, metadata, or cloud APIs outside contract.
- **Rotation/revocation readiness:** expiring certs/tokens, verifiers still trusting retired secrets.
- **Log/artifact hygiene:** unredacted headers, TLS keylogs, core dumps, or support bundles.

**"All Secrets encrypted at rest" is never enough:** runtime mounts or over-scoped identities still leak data. Measure **over-privileged identities, static secrets remaining, secret read paths, and mean time to revoke**.

## 26. Common Misconceptions

| Misconception | Accurate Reality |
| --- | --- |
| "Kubernetes Secrets are base64, so they're encrypted." | Base64 is plain encoding; enable encryption at rest plus IAM/RBAC. |
| "Using a secret manager keeps secrets completely out of Pods." | Apps still hold active credentials in RAM, files, or sockets when using them. |
| "A ServiceAccount token works only inside its namespace." | Reach depends on RBAC bindings and external federation trust; inspect actual scopes. |
| "Disabling automount guarantees zero credentials in a Pod." | Explicit projected volumes, CSI, SDKs, or mounted files can still deliver credentials. |
| "Short-lived projected tokens can't be abused." | Stolen tokens work across their TTL, and live compromised processes can mint new ones. |
| "Deleting a Pod revokes all cloud tokens it fetched." | External STS sessions obey independent lifetimes and revocation controls. |
| "One default ServiceAccount per namespace fits all microservices." | Dedicated per-workload identities contain blast radius. |
| "Registry pull credentials belong inside app containers." | Kubelet/runtime consumes pull secrets before app containers launch. |
| "A TLS certificate is like a password." | Public certs are public; private keys require strict protection. |
| "With mTLS, any service sharing the same CA can call everything." | Peer identity authZ and operation/resource permissions remain essential. |
| "Service mesh sidecars isolate secrets completely from the app." | Shared Pod networking/volumes and live sidecar channels vary by platform. |
| "Rotating the cert file switches all live connections immediately." | Apps/proxies cache TLS contexts and keep established streams open. |
| "TLS encryption stops attackers from using a stolen token." | Channel encryption never stops presenting valid stolen bearer tokens. |
| "Env vars are always safer than mounted files." | Env vars leak in crashes, `/proc`, and debug dumps, and skip live rotation. |
| "`readOnly` Secret volumes mean nothing can steal the secret." | Read-only blocks writes—permitted processes still read and copy files. |
| "Non-root containers carry zero host-level escape risk." | Kernel bugs, capabilities, host mounts, and runtime sockets still pose host risks. |
| "NetworkPolicy blocks cloud metadata identically everywhere." | Behavior depends on CNI, node networking, and cloud routing. |
| "IP allowlists suffice to authenticate internal services." | Pod IPs rotate and recycle; use workload identities and API authZ. |
| "Workload identities don't need strict issuer/audience checks." | Loose bindings invite confused-deputy attacks and Dev→Prod escalation. |
| "Rotating an API key cuts every active session immediately." | Live sockets and verifier caches extend old-key acceptance. |
| "Flow logs reveal which JWT was presented." | Flow logs see L3/L4 metadata only; inspect identity and app audit logs. |
| "Zero 401/403 responses proves no secret leaked." | Attackers presenting valid stolen tokens get HTTP 200. |
| "Logging raw `Authorization` headers aids debugging safely." | That broadcasts live bearer credentials; log verified identity metadata instead. |
| "Denying `get secrets` stops users from reading Secrets." | Pod-creation, volume-mount, or `exec` permissions can yield indirect Secret access. |
| "Container isolation shields secrets from host root." | Host compromise exposes everything on the node; harden hosts and dedicate pools. |
| "Short TTLs replace monitoring and incident response." | Compromised processes keep refreshing tokens until contained. |
| "Blocking outbound Internet eliminates credential exfiltration." | Compromised workloads still abuse internal APIs/proxies without strong authZ. |

## 27. Review Questions and Capstone Exercise

1. **What are network credentials?** Materials used to prove identity, secure channels, or authenticate calls to network APIs and databases.
2. **How do public certificates differ from private keys?** Certificates are shared publicly; private keys prove identity ownership and must stay secret.
3. **Why is a bearer JWT secret even when its claims are readable?** Anyone possessing it can replay it across its permissions; signatures do not prevent copying.
4. **Must image pull credentials reside inside app containers?** No; kubelet/runtime consumes them at image pull time.
5. **Why keep credentials out of Dockerfiles?** Secrets persist across image layers, build caches, logs, and artifacts.
6. **Is base64 in Kubernetes Secrets encryption?** No; configure etcd/KMS encryption at rest and RBAC.
7. **When should `automountServiceAccountToken` be disabled?** Whenever a Pod needs no Kubernetes API access, after auditing agent integrations.
8. **Which three claims/fields matter most on projected tokens?** Subject, issuer, and audience—paired with short lifetime and Pod bindings.
9. **Why is workload federation safer than static cloud keys?** Cuts secret sprawl and grants short-lived scoped sessions, provided trust bindings stay narrow.
10. **What does mTLS protect?** Peer authentication plus transport confidentiality/integrity—not resource authorization by itself.
11. **What are SPIFFE IDs used for?** Naming workload identities inside trust domains for peer verification and authorization.
12. **Why isn't checking `tls.crt` timestamps sufficient post-rotation?** Proxies may retain stale TLS contexts/keys, or peers may lack updated trust bundles.
13. **Do Secret volume updates propagate instantaneously?** No; kubelet sync lags, apps must reload, and `subPath` mounts skip auto-updates.
14. **Does `readOnlyRootFilesystem` stop processes from reading mounted TLS keys?** No; it stops rootfs writes, while read ACLs and process identity remain decisive.
15. **Why is the Docker socket risky?** Daemon access typically grants host-level container control, exploding blast radius past one app.
16. **Can NetworkPolicy replace OAuth scopes?** No; it governs network paths, not API operations or resources.
17. **Why is SSRF toward metadata dangerous?** It tricks apps into hitting identity/credential services unintended by callers.
18. **Where does Dev-to-Prod cloud role leakage usually happen?** Over-broad OIDC federation trust policies, IAM roles, or missing environment boundaries.
19. **Why doesn't deleting a Pod revoke copied tokens?** Stolen tokens and STS sessions follow independent lifetimes at verifiers/issuers.
20. **Why can't an unfamiliar source IP alone prove token theft?** NAT, proxies, DR failovers, routing, and collectors shift observed IPs.
21. **If APIs still return HTTP 200, are secrets safe?** No; stolen valid credentials succeed silently until revoked.
22. **How must IR distinguish leaf key leaks from CA key leaks?** Blast radius and revocation impact differ vastly; avoid knee-jerk root CA rotations for single leaf leaks.
23. **Why avoid hashing raw tokens freely into logs?** Deterministic hashes create linkable sensitive correlators; prefer governed telemetry IDs.
24. **Which two directions must every credential test prove?** Right identity with proper scope gets **ALLOW**; wrong audience/scope/zone gets **DENY**.

### End-of-Chapter Exercise

An enterprise runs **Dev, Staging, and Prod** on Kubernetes where **`orders`** calls **`payments`** and cloud object storage. `orders` uses temporary cloud credentials, `payments` uses mesh mTLS, a legacy CronJob holds a static API key, and all Pods previously shared the default ServiceAccount. The cluster uses egress NAT, CNI NetworkPolicy, centralized logging, and a secret manager.

Produce an architecture specification covering:

1. **Data flows and trust boundaries:** token issuers, key locations, `orders ↔ payments`, cloud STS, NAT, and secret manager paths.
2. **Credential inventory:** owners, subjects, issuers, audiences, scopes, TTLs, delivery, refresh, and revocation.
3. **Dedicated identities:** SA/RBAC and cloud roles separated cleanly across Dev/Prod with zero shared static keys.
4. **Runtime-hardened manifests:** automount controls, `securityContext`, minimal Secret mounts, zero runtime sockets.
5. **Network rules:** scoped ALLOWs for DNS, `payments`, STS, and storage; explicit DENYs for rogue egress, admin, and Dev→Prod.
6. **mTLS authorization:** `payments` accepts strictly `orders`' verified workload identity and approved API methods.
7. **Rotation design:** TTLs, refresh triggers, CA bundle overlap, app/proxy reload, and active connection cleanup.
8. **Observability:** Kubernetes API audit, cloud IAM/STS, mTLS logs, CNI flows, secret-manager audits, and verified log redaction.
9. **Incident tabletop:** handling a token leaked to central logs—containment, revocation, and recovery without wider leaks.
10. **At least 12 test cases** covering ALLOW/DENY, failovers, expired tokens, stale certs, SSRF, and secret redaction.

**Grading criteria:** designs must not merely "hide secrets safely," but prove **least privilege, exact process delivery, verified peer binding, tested refresh/revocation, and zero cross-boundary lateral paths on container compromise**.

## 28. Runtime Network Credential Security Checklist

- [ ] Inventoried all **tokens, API keys, mTLS keys, certificates, DB passwords, HMAC secrets, and pull credentials**.
- [ ] Distinguished **public certs / trust bundles** from **private keys / bearer credentials**.
- [ ] Assigned distinct **identities, owners, and minimal grants** per workload and environment without shared admin creds.
- [ ] Eliminated static production secrets from **images, Dockerfiles, ConfigMaps, Git, CI logs, and debug bundles**.
- [ ] Enforced **strict RBAC**, encryption at rest, KMS, and encrypted backups on Kubernetes Secrets.
- [ ] Reviewed indirect access via **`get/list/watch secrets`, Pod creation, `exec`, Deployment edits, and Secret mounts**.
- [ ] Disabled **`automountServiceAccountToken`** on Pods needing no Kubernetes API access.
- [ ] Switched API-calling workloads to **projected/bound tokens** with narrow audiences and TTLs where supported.
- [ ] Configured brokers/verifiers to check **issuer, audience, subject, expiry, bindings, and policy**.
- [ ] Constrained cloud workload federation with **tight trust conditions** and resource-scoped IAM.
- [ ] Eliminated **Dev/Staging/Prod sharing** of cloud roles, ServiceAccounts, and API keys outside approved exceptions.
- [ ] Restricted **mTLS private keys** strictly to exact target containers/sidecars or volumes.
- [ ] Enforced **peer/workload authorization**, not just trusting shared CAs.
- [ ] Verified `readOnly` mounts, UID/GID ownership, and tight file modes on mounted secrets.
- [ ] Audited **node privileges, sync timing, caching, and rotation** on CSI/agent secret drivers.
- [ ] Verified apps/proxies **actively reload** updated tokens/certs rather than merely checking disk timestamps.
- [ ] Enabled alerts for **cert expiry, refresh errors, mTLS handshake failures, and stale key usage**.
- [ ] Tested **verifier/issuer revocation**, not relying solely on Pod restarts.
- [ ] Accounted for live pooled sessions, copied tokens, and active cloud STS sessions during incident plans.
- [ ] Excluded raw **`Authorization`, `Cookie`, bearer tokens, private keys, and TLS keylogs** from Production logs.
- [ ] Applied **redaction, retention limits, and strict access controls** on dumps, traces, debug endpoints, and bundles.
- [ ] Hardened Pods with **non-root, read-only rootfs, dropped capabilities, and seccomp/AppArmor/SELinux**.
- [ ] Restricted and audited exemptions for **`privileged`, `hostPID`, `hostNetwork`, `hostPath`, and runtime sockets**.
- [ ] Maintained separate **hardening, IAM, and auditing** for nodes, kubelet, meshes, and secret managers.
- [ ] Enforced egress policies covering **brokers, APIs, DNS, metadata, and external targets** per function.
- [ ] Tested **SSRF / metadata blocking** safely without breaking legitimate workload identity.
- [ ] Verified live **CNI / SG / NetworkPolicy enforcement**, not merely YAML manifests.
- [ ] Collected correlated **K8s audit, cloud STS/IAM, mTLS, CNI flow, app auth, and secret manager** telemetry.
- [ ] Tuned detections to separate **identity misuse** from benign NAT/LB/region shifts.
- [ ] Validated **ALLOW for valid callers and DENY for wrong audience, scope, tenant, or zone** post-rollout.
- [ ] Tested **scaling, restarts, node rescheduling, multi-region/DR, cert renewals, and retired-key rejection**.
- [ ] Maintained runbooks naming **owners/ICs, secret classes, blast radius, containment, revocation, evidence, and safe rollback**.
- [ ] Retired and audited legacy credentials past approved deprecation windows.

**Conclusion:** protecting **network credentials in container runtime** requires far more than tossing strings into Kubernetes Secrets or flipping on mTLS. Combine **attested workload identities, short-lived tokens/certificates, minimal audiences and permissions, container-scoped delivery, memory/file/log hygiene, runtime isolation, egress segmentation, peer authorization, and verified rotation/revocation**. During incidents, determine **which secret leaked, which verifiers still accept it, and which resources are exposed**, correlating Kubernetes, IAM, app, and network evidence cleanly without leaking additional secrets. A mature architecture proves that **authorized workloads reach authorized targets, unauthorized callers fail everywhere, and retired credentials stop working past revocation**.
