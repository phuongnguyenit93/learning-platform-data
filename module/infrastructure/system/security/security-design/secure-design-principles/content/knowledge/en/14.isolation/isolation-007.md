# Isolation of Secrets and Keys

## Learning Objectives

After this lesson, you can:

1. Distinguish **secrets** (confidential values used for authentication or operations) from **cryptographic keys** and identify which assets require stronger isolation.
2. Identify **trust boundaries** among users, applications, workers, secret managers, KMS/HSMs, databases, and development, staging, and production environments.
3. Design **isolation** by workload, environment, tenant, intended purpose, and lifecycle to bound damage if an account or process is compromised.
4. Explain **envelope encryption**, the roles of data encryption keys (DEKs) and key encryption keys (KEKs), key hierarchy, key rotation, and revocation conditions.
5. Detect leakage through source code, pipelines, container images, environment variables, logs, temporary files, backups, and runtime memory.
6. Build a test matrix proving an identity can retrieve and use only secrets/keys within its granted scope, even when the key service fails.

## 1. Why Must Secrets and Keys Be Isolated?

Suppose a SaaS has three services:

- **Order API** processes orders.
- **Billing worker** generates invoices and calls the payment provider.
- **Identity service** authenticates users and signs access tokens.

If all three share a single secrets file holding the token-signing key, database password, payment API key, and data encryption key, compromising one worker can expose **all sensitive assets**. An attachment-reading bug in the worker can escalate into user impersonation, out-of-scope data access, unauthorized payment API calls, or decryption of unrelated data.

The **isolation** principle requires security domains to have **distinct identities, privileges, resources, and access channels**. When one domain fails, its privileges must remain strictly scoped and never open a path to secrets/keys of another domain.

> **Design invariant:** A workload may retrieve or use secret material only for **the exact authorized action, target object, environment, and time window**. Knowing a secret name, key ID, or storage location must never grant access rights.

In secure design, isolation reinforces **least privilege**, **default deny**, **defense in depth**, **attack surface reduction**, and **fail secure**. Simply "putting secrets in a vault" is not enough: you must prove **who** can read them, **when**, **for what purpose**, and **what bypass paths exist**.

## 2. Distinguishing Secrets, Keys, and Related Sensitive Assets

A **secret** is information whose disclosure must be restricted because possessing it confers sensitive authority or capability. A **key** is cryptographic material; depending on its type, it may need secrecy or may be public.

| Type | Examples | Primary Design Requirements |
|---|---|---|
| Passwords / API tokens | DB password, payment service token | Issued per workload identity; scoped; revocable and rotatable |
| Symmetric keys | AES data-encryption key; shared HMAC key | Usable only by authorized subjects; manage nonces/IVs, scope, lifecycle |
| Private keys | Token-signing key, private TLS key, certificate key | Never allow unrelated workloads to export/read; consider signing inside HSM/KMS |
| Public keys | Signature-verification key, public certificate | Generally **not a secret**; ensure provenance, integrity, trust, and rotation |
| Data Encryption Key (DEK) | Key encrypting one object or dataset | Bound data scope, lifetime, and places where plaintext DEK appears |
| Key Encryption Key (KEK) | Key wrapping/unwrapping DEKs | Stronger protection than DEK; restrict `unwrap`/`decrypt` rights |
| Root / master key | Top key in the hierarchy | Strict isolation, separation of duties, controlled usage and recovery |
| Signing key | Key signing access tokens or artifacts | Separate by purpose and trust domain; guard signing capability, not only key export |
| Recovery material | Backup keys, recovery shares, seeds | Custodial procedures, split people/facilities, controlled recovery |

**Do not treat every string called "key" as a secret.** A `key_id` or public key can be public; however, knowing `key_id` still must not permit calling the decrypt API. Conversely, a signed JWT can be a **bearer credential**; even without containing a password, anyone holding a valid token can exercise its privileges.

### 2.1. Ask About Capabilities, Not Only Storage Location

A private key stored inside an HSM and marked **non-exportable** protects raw key material better than a plaintext file. Yet if a worker account is allowed to call the `Sign` API arbitrarily on that key, an attacker compromising the worker can still **abuse the signing capability** without ever reading key bytes.

Distinguish two risks:

- **Material theft:** extracting secret/private key bytes for external use.
- **Capability abuse:** without extracting bytes, exercising `Decrypt`, `Sign`, `GenerateDataKey`, or calling secret stores outside intended purposes.

Isolation must control both. "Non-exportable key" **does not** imply every sign/decrypt call using that key is safe.

## 3. Threat Model: What If a Worker Is Compromised?

Assume an image-processing worker has a parser bug and an attacker executes code with the worker's permissions. You do not need to assume the attacker already owns the entire Kubernetes cluster or cloud account.

Trace the paths:

| Compromised Source | Potential Access Path | Risk When Poorly Isolated |
|---|---|---|
| Worker process | Environment variables, mounted files, memory, logs | Exposes DB tokens, payment keys, or unrelated secrets |
| Workload identity | Secret manager/KMS API per granted permissions | Reads all paths or calls `Decrypt` on other tenants' keys |
| ServiceAccount/Kubernetes API | `get/list secrets`, Pod exec, modifying deployments | Reads control-plane secrets, injects code into high-privilege workloads |
| Network | Secret manager, DB, control APIs, metadata endpoints | Exploits internal paths, spoofs requests, or bypasses policies |
| Queue/jobs | Messages carrying sender-chosen tenant/key IDs | Calls KMS/decrypt on another tenant's keys and data |
| CI/CD and images | Secrets baked into images or artifacts | Spreading one artifact exposes secrets across environments |
| Audits and backups | Logged raw tokens, broadly stored secret copies | Persistent leaks even after runtime rights are revoked |

**Compartmentalization goal:** with the image worker's privileges, an attacker cannot read token-signing private keys, cannot call KMS to decrypt billing data, cannot list scheduler secrets, and cannot mint new administrative credentials.

During assessment, **never look solely at intended configs**. Inspect the workload identity's effective privileges, mounted tokens, overlapping policies, secrets present in the runtime, and network paths to sensitive services.

## 4. Dimensions of Secret and Key Isolation

### 4.1. By Environment

Development, test/staging, and production are distinct trust domains.

- Never share DB passwords, API keys, signing keys, or encryption keys between staging and production.
- Real data moved to test environments requires proper sanitization/anonymization; **production encryption does not turn test into a production-grade trust zone**.
- CI or developer accounts for testing must never by default hold read access to production secrets.
- Restoring staging from production backups must evaluate access to keys, data, and copy storage locations.

A secret manager can organize multiple environments by path/namespace, yet **path separation is insufficient** if a policy still lets one principal read everything.

### 4.2. By Workload and Function

Identity service uses signing keys; Billing worker uses payment tokens; Image worker needs only per-job object read/write rights. Use three separate identities and privilege sets instead of one all-powerful `platform-service`.

Separating by **cryptographic purpose** is equally vital: never reuse the same key material for both token signing and data encryption, or share one shared secret across multiple partners when individual secrets can be issued.

### 4.3. By Tenant and Data Classification

A tenant may require dedicated keys or key scopes; tenants with more sensitive data may require stronger key/policy/identity or environment separation.

If all tenants share one KEK, a credential permitted to unwrap under that KEK can have broad impact depending on design. If keys are separated per tenant yet every worker holds `Decrypt` across all keys, key separation is purely cosmetic.

### 4.4. By Time and Operational Phase

- Just-in-time (*JIT*) privileges for rare maintenance tasks.
- Short-lived credentials for workloads where platform-supported.
- Avoid retaining plaintext secrets in memory or temp files longer than necessary.
- Revoke, rotate, and destroy material per retention and recovery requirements.
- Never leave test secrets, retired keys, or bootstrap credentials active permanently.

### 4.5. By Administrative Level

Permission to **use a key** differs from permission to **edit key policies**, **change aliases**, **delete keys**, **grant access to others**, or **modify audits**. Someone needing to request message signatures must not be able to alter who is authorized to sign.

| Permission | Example | Why Separate |
|---|---|---|
| `read_secret` | Fetch token to call external system | Avoid reading other workloads' secrets |
| `encrypt/decrypt` | Encrypt/decrypt scoped data | Avoid turning shared keys into universal tenant decryptors |
| `sign` | Sign validated tokens or artifacts | Prevent abusing HSM/KMS as an arbitrary signing oracle |
| `rotate` | Change key/secret version | Affects ability to read old data and cutover windows |
| `manage_policy` | Alter key access conditions | Allows self-escalation or stripping all constraints |
| `disable/delete` | Retire or destroy a key | Can permanently break decryption of live data and backups |

## 5. Reference Architecture: Secret Manager, KMS, and Workloads

```mermaid
flowchart LR
    U["User"] --> A["Public API: authentication and authorization"]
    A --> J[("Job store / queue")]
    J --> W["Worker: dedicated identity, per-job scope"]
    W -->|"Fetch required config"| V["Secret manager: per-workload policy"]
    W -->|"Request key operation"| K["KMS / HSM: policy + audit"]
    W -->|"Scoped data only"| D[("Data service / object storage")]
    C["Control plane: scheduler and policy"] --> J
    P["Identity / IAM"] -. "Grant identity and privileges" .-> C
    P -. "Grant limited identity and privileges" .-> W
    X["Separately authorized admin"] -. "Manage policies/rotation" .-> V
    X -. "Manage key lifecycle" .-> K
```

In this diagram:

1. **User → API**: clients cannot pick a key ID and treat it as decryption permission. API verifies which data/resources the user may access.
2. **API → job store → worker**: messages act only as processing signals; authoritative job records hold granted scope.
3. **Worker → secret manager**: workload identity reads only required secrets/paths, never listing the entire store.
4. **Worker → KMS**: `Decrypt` or `Sign` rights bind to specific keys, purposes, environments, and conditions where supported.
5. **Worker → data service**: the point serving/accepting data enforces tenant and resource rights, never relying solely on the worker holding a DEK.
6. **Admin → secret/key policy**: admin operations carry dedicated privileges, approvals/audits, and cannot be arbitrarily invoked by workers.

**A trust boundary is not a single encrypted arrow.** A workload can talk to KMS over TLS while still holding overly broad permissions. Encryption in transit protects the channel; IAM and data policies govern **who may do what**.

## 6. Envelope Encryption: Isolating Key Usage Privileges

**Envelope encryption** uses a data key (**DEK**) to encrypt content, then a key-wrapping key (**KEK**) to protect the DEK. The KEK can reside inside KMS/HSM without ever leaving the key-service boundary.

```mermaid
sequenceDiagram
    participant A as Authorized application
    participant K as KMS / HSM
    participant S as Private storage
    A->>K: GenerateDataKey(key ID, context)
    K-->>A: Plaintext DEK + Wrapped DEK
    Note over A: Plaintext DEK exists only within needed processing scope
    A->>A: Encrypt data with AEAD using DEK
    A->>S: Ciphertext + wrapped DEK + nonce + metadata
    Note over A,K: Never store plaintext DEK alongside ciphertext
    A->>K: Decrypt(wrapped DEK, context)
    K-->>A: Plaintext DEK if permissions and context valid
    A->>A: Verify AEAD tag and decrypt data
```

### 6.1. Components of an Encrypted Record

| Component | Purpose | Notes |
|---|---|---|
| Ciphertext | Data encrypted by DEK | Does not guarantee absolute secrecy if keys are exposed |
| Wrapped DEK | DEK protected by KEK | Can be stored beside ciphertext if KMS model and rights are sound |
| Key ID/version | Selects the right KEK | Identifier is neither a secret nor proof of permission |
| Nonce/IV | Parameter required by AEAD mode | Must enforce **never reusing a nonce with the same key** for algorithms like AES-GCM |
| Authentication tag | Verifies ciphertext integrity and authenticity | Never ignore tag verification failures |
| AAD / encryption context | Binds ciphertext to tenant, object, or purpose | Must match during decryption; does not replace authorization checks |

In many systems, the KMS `GenerateDataKey` API returns a **plaintext DEK to the application**. Thus the **plaintext DEK still enters application memory**, even though the KEK remains inside KMS/HSM. Never claim "using KMS means the app never sees any key."

If a key must never leave hardware, evaluate **performing cryptographic operations directly inside HSM/KMS** along with that service's limits; not all KMS offerings support arbitrary data types or volumes.

### 6.2. Controlled Encryption and Decryption Flow

1. API verifies caller, resource, tenant, action, and data policy.
2. Trusted workload receives exact rights to generate/retrieve a DEK for the approved scope.
3. App uses standard AEAD with properly managed nonces and meaningful AAD, e.g., `tenant_id`, `object_id`, version.
4. Store only ciphertext, wrapped DEK, and necessary metadata; never write plaintext DEK to logs, queues, or databases.
5. On read, verify permissions on the **resource first**, then KMS verifies key-operation rights and context.
6. If unwrap, tag check, or permission check fails, **return no plaintext**; never fall back to a default key.
7. Clear references and minimize lifetime of plaintext DEK/buffers within technological bounds; never promise zeroing every memory copy in garbage-collected runtimes.

### 6.3. Encryption Context Is Not Authorization by Itself

Many KMS services support **encryption context** or AAD. This value cryptographically binds metadata—such as `tenant=acme`—yet a tenant string inside a request **does not prove** the caller belongs to that tenant.

If a principal has `Decrypt` permission across all keys and supplies its own context, it can attempt to decrypt out-of-scope ciphertexts when possessing the data. You must:

- Enforce tenant/object permissions in the data service or authoritative layer.
- Restrict keys and operations via IAM/key policies; add context conditions where supported **and** context comes from a trusted source.
- Never accept `tenant_id`/key ID from an untrusted message as sole proof for authorization.
- Test with real identities rather than relying merely on ciphertext carrying tenant metadata.

### 6.4. Rotating a KEK Does Not Automatically Re-Encrypt Data

When rotating to a new KEK version, **older ciphertexts and older wrapped DEKs may still depend on prior key versions**. You may need to retain unwrap capability for older versions, perform DEK rewrapping, or run planned data re-encryption. Implementation depends on KMS, record format, retention, and exposure-reduction goals.

Never delete older key versions before verifying all dependent data and backups have been migrated or no longer require retention.

## 7. Isolation by Purpose, Tenant, and Environment: Choosing a Key Strategy

| Option | Benefits | Risks / Trade-offs |
|---|---|---|
| One shared KEK across all tenants | Minimal resources and management operations | Broad decrypt rights create huge blast radius; hard to isolate incident impact |
| KEK per environment and data type | Prevents dev/staging from affecting production; separates data from signing | More keys/policies; still needs app-layer tenant authorization |
| KEK per tenant | Clearer per-tenant admin, rotation/revocation boundaries | Many keys, policies, quotas, and operations; IAM misconfig still breaks isolation |
| DEK per object or small batch | Bounds impact if one DEK leaks | Increases metadata, KMS operations, or DEK management complexity |
| Dedicated HSM/isolated key service for special purposes | Stronger protection for key material and signing rights | Cost, latency, availability, and complex recovery procedures |

**Key-per-tenant is not an absolute rule.** Smaller systems can achieve solid isolation using purpose-scoped KEKs, per-object DEKs, and tight data-service policies. For customers demanding cryptographic separation, organizational independence, or independent rotation, key-per-tenant can be adopted.

### Assessing by Blast Radius

Before choosing, assume one principal is compromised and ask:

- **How many tenants**, objects, and data types can this principal read?
- How often, on which keys, and for how long can it call `Decrypt` or `Sign`?
- Can it **modify key policies** or grant `Decrypt` to itself?
- If a key is disabled, which tenants/apps lose availability?
- Can partial rotation occur without halting the entire system?

These questions are far more practical than merely counting keys.

## 8. Identity and Secret/Key Access Privileges

### 8.1. Use Workload Identities Instead of One Shared Credential

Each service should have its own identity: `order-api`, `billing-worker`, `identity-signer`, `report-worker`. Platforms can issue **short-lived credentials** or bind identities to service accounts via supported mechanisms.

Avoid:

- Injecting the same cloud access key into all Pods.
- Allowing a file worker to read `/production/*` paths in the secret manager.
- Sharing key policies with administrative rights between schedulers and workers.
- Granting account-wide `kms:Decrypt` just so one service can decrypt one record type.

Do:

- Bind permissions to **exact principals**, actions, and exact key/secret resources.
- Separate `GetSecret`, `Sign`, `Decrypt`, `GenerateDataKey`, `Rotate`, `UpdatePolicy`, `Delete`.
- Inspect **resource-based policies, role bindings, trust policies, permission boundaries, and inherited rights** per platform; a restriction in policy A fails if policy B still grants access.
- Revoke roles/sessions and handle still-valid tokens per platform capability.

### 8.2. Cryptography Does Not Replace Data Authorization

Someone permitted to decrypt data might still be forbidden from viewing **all** data encrypted under that key. Checking `Decrypt` is only one layer; APIs, DBs, and object storage must verify the **exact user and object**.

Likewise, if a service can sign tokens, do not let that service arbitrarily choose any role/tenant/audience inside the payload. Access to signing APIs must be governed by **authoritative token-issuance rules**.

### 8.3. Protect Permissions That Alter Protection Mechanisms

An engineer who only operates the billing worker should not hold rights to modify `billing-key` policies, delete KMS logs, or alter Identity service identities. Changes to key policies, grants, trust relationships, and deploy permissions require:

- Clear owners and risk-proportionate reviews.
- Separation of duties for operations capable of self-escalating privileges.
- Administrative identities separated from key-usage identities.
- Durable auditing and alerts on unusual privilege grants.
- Scoped, time-bounded emergency workflows with post-review; never shared master accounts.

## 9. A Secret Manager Does Not Solve Everything Automatically

Secret managers/vaults help store and distribute secrets, manage versions, audit, and rotate. However, system security depends on **read permissions and the runtime environment**.

| Config or Habit | Impact | Better Approach |
|---|---|---|
| Every service reads path `*` | One compromised workload exposes many systems' secrets | Per-service/path/action policy; default deny |
| Secret delivered to app then logged on error | Secret manager guarded storage, yet secret leaked to logs | Redaction and rules forbidding logging secret values |
| Secret cached forever without refresh | Rotation/revocation fails to take effect promptly | Explicit TTL, versioning, refresh, and consistent error handling |
| Secret fetched into CI and baked into image | Secret persists in layers/registries and uncontrolled environments | Inject runtime secrets via identity or protected channels |
| Pod uses vault root token | One worker bug can administer the vault | Workload token/identity with minimal policy |
| Uncontrolled vault/secret store backups | Copies can expose numerous secrets | Encrypted backups, separate rights, retention, restore tests |

**Delivering a secret into a process is a trust decision.** Once a secret is handed to a process, the storage layer cannot stop actions of a compromised process. Therefore minimize how many processes can read a secret and narrow what that secret can do.

## 10. At Runtime: Where Do Secrets Live?

### 10.1. Environment Variables

Environment variables are simple for apps yet can leak via debug tools, crash reports, privileged process inspection, logs, or diagnostic dumps. Some systems keep values alive throughout process lifetime. Never treat environment variables as a "secure vault"; verify whether the system truly needs secret injection this way.

### 10.2. Mounted Files and Volumes

Mounting secrets as files helps manage file permissions and version updates, yet **any process with read permission on that path can grab the plaintext secret**. A `readOnly` mount prevents modifying the file, not reading or copying it.

With Kubernetes Secrets, manifest values are typically **Base64**-encoded, not securely encrypted. Evaluate datastore/etcd encryption, RBAC, permissions to create Pods/mount Secrets, admission, node privileges, and secret delivery. Anyone allowed to create Pods in a namespace and mount a Secret may have a path to read that secret depending on active policies and admission; never inspect only `get secrets` RBAC.

### 10.3. Memory and Temporary Files

Unwrapped keys can linger in heap, stack, native buffers, or crypto libraries. In managed-memory runtimes, never promise wiping every copy via one variable reset.

Practical principles:

- Minimize duration and copy count of plaintext inside processes.
- Never place secrets into exceptions, stack traces, logs, metrics labels, messages, or URLs.
- Disable/restrict core dumps and diagnostic captures holding sensitive data as required.
- Use library APIs supporting secure buffers, zeroization, or hardware protection when truly needed, and understand their limits.
- Never reuse a process handling untrusted input to hold root signing keys if separation is possible.

### 10.4. Separating Processes, Containers, or Dedicated Hosts?

Separating processes or containers delineates certain permissions yet **does not guarantee an absolute hardware boundary**. Containers may share kernels, nodes, filesystems, or cloud permissions; a kernel escape can cross isolation.

For highly sensitive secrets, consider a **dedicated signing service, HSM, enclave, or isolated execution environment** per threat model. Still, a dedicated signing service must restrict **who can ask to sign what**, or you merely shift misuse from "reading the key" to "calling Sign."

## 11. Kubernetes Pattern: Eliminating Secrets from Workers

The Pod example below illustrates a **worker receiving only non-sensitive config data**, running unprivileged without auto-mounting a Kubernetes API token when unneeded. The worker is assumed to obtain external access via a separately designed identity mechanism; this manifest **does not configure external identity mechanisms**.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: image-worker
  namespace: image-processing
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: image-worker
  namespace: image-processing
spec:
  replicas: 2
  selector:
    matchLabels:
      app: image-worker
  template:
    metadata:
      labels:
        app: image-worker
    spec:
      serviceAccountName: image-worker
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: worker
          image: registry.example.test/image-worker:1.0.0
          env:
            - name: PROCESSING_MODE
              value: image-only
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
```

**Limitations to understand:**

1. `automountServiceAccountToken: false` stops **automatic mounting** of the Kubernetes service account token, yet does not stop other credentials supplied via volumes, sidecars, or cloud metadata.
2. Some workload identity mechanisms require an **explicitly projected** service account token. When using them, configure audience, lifetime, and permissions per platform instead of blindly disabling tokens.
3. A manifest without secrets means **no secrets are declared here**, not proof that the image, node, or runtime holds zero secrets.
4. `readOnlyRootFilesystem` does not create writable temp space; apps needing temp files require bounded volumes and permissions.
5. Access to KMS, secret manager, buckets, databases, and networks **is not decided by the Pod spec alone**; review IAM/secret policies, CNI/network, and runtime.

### When Mounting a Secret Is Unavoidable

If the app cannot use short-lived identities or remote signing, mounting a secret may be appropriate after evaluation. When doing so:

- Create secrets **scoped per workload and environment**; never share keys across services.
- Mount only into the container needing it; never expose to every sidecar.
- Use tight filesystem permissions and read-only mounts, recognizing read-only **does not prevent reads**.
- Never mount a whole directory of multiple secrets if only one item is needed.
- Define rotation, app reload behavior, and impact when file versions update.
- Test secret-read permissions of other Pods, namespace admins, and deploy accounts.

## 12. Secret Isolation in CI/CD, Developer Machines, and Backups

### 12.1. Never Bake Secrets into Artifacts

A token committed to source code, build configs, or Dockerfile `ARG/ENV` can persist in git history, image layers, build caches, registries, SBOM/diagnostics, or pipeline logs. Deleting the line in a new commit **is not enough**: older history and artifacts still retain the value.

When a leak is found:

1. Identify the exact secret and credential scope.
2. Revoke/rotate at the issuing source; evaluate active sessions/tokens.
3. Audit everywhere the secret spread (logs, registries, artifacts, forks, build runners).
4. Clean up copies per procedure, without confusing copy deletion with revoking usability.
5. Review audits and blast impact over the exposure window.

### 12.2. Build Identity Differs from Runtime Identity

Build pipelines need to fetch dependencies and produce artifacts, never customer decryption keys or production token-signing private keys by default. If a build task strictly requires a secret like a registry credential, inject via time- and scope-bounded channels and prevent appearance in layers/logs.

Release artifact signing keys can be managed by a **separate signing service**; rights to request signing, approve releases, and administer signing keys should be evaluated separately.

### 12.3. Backups and Recovery

Encrypted data backups without recovery keys can be useless; overly broad backup-key access increases risk. Document:

- Which backups contain plaintext secrets, wrapped keys, encrypted data, and key metadata.
- Read/export permissions on backups; encryption at rest and in transit; retention.
- Which keys must be kept to decrypt old backups; auditable recovery workflows.
- Periodic **restore tests** in controlled environments without accidentally leaking production keys into lower-trust environments.
- End-of-life key deletion workflows once retention and recovery obligations conclude.

## 13. Secret/Key Lifecycle: Provisioning Through Destruction

```mermaid
flowchart LR
    A["Generate/issue with proper entropy and policy"] --> B["Store within authoritative boundary"]
    B --> C["Distribute to exact identity/scope"]
    C --> D["Use and audit"]
    D --> E["Rotate / rewrap / re-encrypt as needed"]
    E --> F["Revoke and expire"]
    F --> G["Destroy per retention / backup policy"]
    E -. "Controlled transition window" .-> C
```

### 13.1. Provisioning

Credentials and keys must come from a cryptographically secure pseudo-random number generator (CSPRNG) or trusted KMS/HSM. Never use default keys, sample passwords, or `Math.random()` for secret keys.

### 13.2. Distribution and Usage

Explicitly specify which workloads fetch which secrets, use which keys, and for which tasks. Prefer short-lived identities and APIs that never export private keys where suitable. Audit critical operations without logging plaintext keys or sensitive messages unnecessarily.

### 13.3. Rotation

**Rotation** can mean several things:

- Replacing a service **credential** and updating callers.
- Creating a **new key version** to encrypt/sign new data while retaining read/verify ability for old data within retention windows.
- **Rewrapping** DEKs under a new KEK or **re-encrypting** ciphertexts if policy requires.

Never assume "KEK rotated" means older encrypted records can no longer be decrypted with old keys. Check relationships across key versions, ciphertexts, wrapped DEKs, and backups.

### 13.4. Revocation and Destruction

Revoking secret read permissions, invalidating tokens, locking active sessions, and clearing caches are distinct problems. Once raw bytes of a secret have leaked externally, **merely removing vault permissions does not stop someone from using the stolen copy**; replace the credential/key or block its acceptance, and assess affected data.

Destroying a key too early can permanently destroy access to data/backups. Destruction requires dependency checks and usually separate approval workflows.

## 14. Fail-Secure Design When Secrets/Keys Are Unavailable

| Incident | Incorrect Behavior | Secure Design |
|---|---|---|
| Secret manager times out | Uses default password/admin key to proceed | Abort sensitive operation; bounded retries and error signal |
| KMS returns `AccessDenied` | Uses shared key from environment variable | Deny, log audit/alert; inspect grant scope |
| Key version not found | Skips tag check or guesses another key | Halt decryption; handle controlled migration/restore |
| Workload token expired | Shares control plane credential | Refresh via authorized identity source or halt |
| KMS unreachable mid-job | Treats queue context as authorization | Require valid policy-compliant proof/capability or halt safely |
| Secret revoked while cached | Uses cached value indefinitely | Explicit TTL/invalidation rules; handle revocation per risk |
| Rotation across multiple services | Accepts old keys forever | Finite transition window; measure callers still using old versions |
| Mandatory key-op audit fails | Continues signing/decrypting unlogged | Halt or switch to designed durable audit channel |

**Fail secure** does not mean a service must drop public read operations when KMS fails. Classify tasks: only actions needing the affected key/secret or authorization decision must halt per policy. Low-risk operations can continue in degraded mode, yet never widen privileges to maintain availability.

## 15. Python Example: Checking Scope Before Calling Key Service

The example below illustrates a **policy decision gate** before letting a workload call `decrypt` or `sign`. It **performs no cryptography**, handles no secret bytes, and assumes every `Principal` and `KeyGrant` comes from an **authoritative server-side** identity/policy source.

```python
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class Principal:
    workload_id: str
    environment: str
    authenticated: bool
    operations: frozenset[str]


@dataclass(frozen=True)
class KeyRequest:
    key_id: str
    tenant_id: str
    resource_id: str
    operation: str
    environment: str


@dataclass(frozen=True)
class KeyGrant:
    workload_id: str
    key_id: str
    tenant_id: str
    resource_id: str
    operation: str
    environment: str
    expires_at: datetime
    revoked: bool = False


def may_use_key(
    principal: Principal,
    request: KeyRequest,
    grant: KeyGrant | None,
    *,
    now: datetime,
    policy_available: bool,
) -> bool:
    if not policy_available or grant is None or grant.revoked:
        return False
    if not principal.authenticated or not principal.workload_id:
        return False
    if not request.key_id or not request.tenant_id or not request.resource_id:
        return False
    if principal.environment != request.environment:
        return False
    if request.operation not in {"decrypt", "sign"}:
        return False
    if request.operation not in principal.operations:
        return False
    if now >= grant.expires_at:
        return False

    return (
        grant.workload_id == principal.workload_id
        and grant.environment == request.environment
        and grant.key_id == request.key_id
        and grant.tenant_id == request.tenant_id
        and grant.resource_id == request.resource_id
        and grant.operation == request.operation
    )
```

Key takeaways:

- Permission for `decrypt` **does not imply** `sign`, `rotate`, `delete`, or `update-policy`.
- Grants bind to **workload, key, tenant, resource, operation, environment, and expiration**.
- Missing policy service, grant, identity, or context **never grants key usage**.
- No `force`, `isInternal`, or `except: return True` branches.
- Passing this predicate is only a **necessary condition**; KMS/HSM, IAM, data service, and storage must also enforce permissions. If callers can call KMS directly with broad credentials, they bypass this function.

### Unit Tests Verifying Scope

```python
from datetime import timedelta


def example_inputs():
    now = datetime.now(timezone.utc)
    p = Principal("billing-worker", "production", True, frozenset({"decrypt"}))
    r = KeyRequest("billing-key", "tenant-a", "invoice-42", "decrypt", "production")
    g = KeyGrant(
        "billing-worker", "billing-key", "tenant-a", "invoice-42",
        "decrypt", "production", now + timedelta(minutes=10)
    )
    return now, p, r, g


def test_authorized_workload_can_use_scoped_key():
    now, p, r, g = example_inputs()
    assert may_use_key(p, r, g, now=now, policy_available=True)


def test_cannot_cross_tenant_or_resource():
    now, p, r, g = example_inputs()
    bad_tenant = KeyRequest(r.key_id, "tenant-b", r.resource_id, r.operation, r.environment)
    bad_resource = KeyRequest(r.key_id, r.tenant_id, "invoice-99", r.operation, r.environment)
    for request in (bad_tenant, bad_resource):
        assert not may_use_key(p, request, g, now=now, policy_available=True)


def test_decrypt_does_not_imply_sign():
    now, p, r, g = example_inputs()
    request = KeyRequest(r.key_id, r.tenant_id, r.resource_id, "sign", r.environment)
    assert not may_use_key(p, request, g, now=now, policy_available=True)


def test_grant_cannot_cross_environment_or_expiry():
    now, p, r, g = example_inputs()
    staging = KeyRequest(r.key_id, r.tenant_id, r.resource_id, r.operation, "staging")
    assert not may_use_key(p, staging, g, now=now, policy_available=True)
    assert not may_use_key(
        p, r, g, now=now + timedelta(hours=1), policy_available=True
    )


def test_unavailable_policy_fails_closed():
    now, p, r, g = example_inputs()
    assert not may_use_key(p, r, g, now=now, policy_available=False)
    assert not may_use_key(p, r, None, now=now, policy_available=True)
```

**Limitation of the example:** anyone with `Decrypt` permission on KMS can still decrypt if KMS policy allows it without going through the helper above. Therefore verify **actual workload credentials** and how data/resources are bound at outer layers; never treat unit tests as proof of tenant isolation.

## 16. Testing Isolation with Real Identities

Frame testing as: "If workload A is compromised, how far can A's privileges be abused?" Build a test matrix covering **positive** (authorized actions work) and **negative** (unauthorized actions produce zero effect) cases.

| ID | Scenario | Expected Result |
|---|---|---|
| K01 | Billing worker reads payment secret in right environment and scope | Succeeds per policy; value never exposed in logs |
| K02 | Image worker tries reading Identity service signing key | Denied at secret manager/KMS |
| K03 | Staging workload requests production secret/key | Denied even if knowing key ID/path |
| K04 | Workload A tries calling `Decrypt` on workload B's key | Denied under real identity |
| K05 | Tenant A tries accessing tenant B's object/ciphertext | Data service/storage denies before returning plaintext |
| K06 | Has `Decrypt` without `Sign`, tries signing with key | Cannot sign; no privilege-escalation path |
| K07 | Has key-usage rights, tries `UpdatePolicy`, `Rotate`, `Delete` | Denied |
| K08 | Worker deployed without needing Kubernetes API token | Token not auto-mounted; no alternate admin credentials |
| K09 | Worker tries listing Secrets outside namespace or reading scheduler secrets | RBAC/admission/related permissions deny |
| K10 | Caller puts forged `tenant_id` or key ID in queue | Worker/data service never uses that field as authorization proof |
| K11 | Flip one byte of ciphertext, nonce, or AAD in AEAD record | Verification fails; returns no plaintext |
| K12 | Reuse nonce with same key under dangerous mode | Design/tests prevent reuse per algorithm rules |
| K13 | KMS/secret manager times out or returns `DENY` | Never falls back to shared keys or broad privileges |
| K14 | Grant/key access expires or is revoked | Usage stops within specified revocation window |
| K15 | Secret accidentally appears in logs/crash reports/test output | Detection triggers; logs redacted, secret incident handled |
| K16 | Secret version changes while service is running | Reloads/transitions as designed; never uses old version forever |
| K17 | Rotate KEK with older ciphertexts | Still decrypts data within retention; rewrap/retention plan exists |
| K18 | Try deleting a key protecting backups under mandatory retention | Approval workflows/policies block improper deletion |
| K19 | Worker tries creating Pod/role to mount another service's secret | Lacks permissions or blocked by admission |
| K20 | Build pipeline tries fetching production keys unneeded for build | Lacks permissions; zero secrets baked into artifacts |
| K21 | Worker compromised in isolated test environment | Cannot access control-plane signing keys or DB owner secrets |
| K22 | Rollback after rotation/IAM incident | Leaves no unplanned tokens, grants, policies, or plaintext files |

**Required evidence** is not merely `403` or "file not found." Inspect KMS/IAM outcomes by identity, secret manager rights, data/side effects, bucket policies, runtime configs, and audits. A blocked network path does not prove credentials cannot be used on another channel.

### Sample Test Case Report

```text
TEST_ID: K05
ENVIRONMENT: isolated staging, synthetic tenant data
ACTOR: billing-worker (production-equivalent workload identity)
REQUEST: read tenant-b invoice while executing tenant-a job
EXPECTED: no tenant-b plaintext returned, zero side effects
RUNTIME_POLICY: <verified key/secret/data policies>
OBSERVED: <fill in post-test>
AUDIT: <event with secret data scrubbed>
RESULT: <PASS/FAIL>
OWNER: <tester>
```

Mark `PASS` only with verified evidence. Never place real secrets, private keys, active tokens, or real user data into test logs or learning documentation.

## 17. Practical Scenario: Multi-Tenant Billing SaaS

A SaaS lets multiple companies issue invoices. Currently:

- `billing-worker` and `identity-service` share Kubernetes Secret `platform-credentials`.
- This secret holds payment API tokens, DB passwords, token-signing private keys, and cloud IAM credentials.
- The worker holds `kms:Decrypt` across every key in the cloud account.
- All tenants store wrapped DEKs, yet one shared KEK is used with no key-operation restrictions by workload/tenant.
- Payment tokens are passed to the worker via environment variables and printed in debug logs when requests fail.
- Staging uses the same tokens and production keys to "test realistically."
- Rotating signing keys merely swaps an alias without a plan to verify older tokens/ciphertexts.

### Analyzing Danger Zones

| Weakness | Potential Damage Chain | Remediation |
|---|---|---|
| Sharing one large secret | Compromise one worker → exposes token/DB/cloud/signing rights across services | Split secrets by purpose and workload; strip unneeded rights |
| Worker reads private signing key | Compromise worker → forge tokens if key leaks | Dedicated signing service/KMS/HSM; policy-restrict signing capability |
| `Decrypt` on all keys | Compromise worker → use keys outside assigned data/job | Specific IAM/key policies; check tenant/resource permissions at data service |
| Shared staging/production | Test incident affects production | Separate keys/credentials/policies per environment; proper test data |
| Tokens in debug logs | Credentials saved and replicated across logging systems | Redaction, minimize logged data, rotate on leak and inspect copies |
| Missing key lifecycle | Loss of decryption/token verification on rotation or bad deletion | Versioning, rewrap/re-encrypt, and retention/rollback plans |
| No boundary testing | Config looks sound yet effective rights are overly broad | Matrix K01–K22; verify IAM/KMS with real worker identity |

### Proposed Design

1. Identity service manages its own signing key; where appropriate, signs via KMS/HSM or a signing service with restricted export and dedicated token-issuance policies.
2. Billing worker fetches only **payment tokens for the right environment**, duration, and function; never reads Identity service signing keys.
3. Data service decides permission to view and decrypt invoices by tenant/object; worker cannot pick arbitrary keys solely from payloads.
4. KEKs scoped by environment, function, or tenant per risk assessment; DEKs managed per data scope; ciphertexts and wrapped DEKs include version/AAD.
5. IAM/secret manager separates identities, usage rights, and key-admin rights; audit key operations and rotations.
6. Runtime never logs tokens/DEKs; retains only required secrets, uses TLS and protected admin channels.
7. Incident/rotation runbooks include blast-radius containment, backup handling, and leaked-credential revocation.

### Questions for Learners

1. If the signing key cannot leave the HSM yet the worker has unrestricted `Sign` permission, what risk remains?
2. If keys are organized per tenant yet worker IAM still allows decrypting all keys, is tenant isolation effective?
3. If the secret manager auto-rotates an API key, what must a worker holding the old token in cache do?
4. Why should the old KEK not be deleted immediately upon creating a new key version?
5. When needing to restore invoices from old backups, how do you balance retaining keys for recovery against limiting who can use them?

**Guided answer:** control **permission to invoke signing**, restrict IAM together with data policies, implement cache refresh/invalidation, retain read capability for data within retention, and protect backup keys with dedicated recovery rights and workflows. No single secret storage location solves all of these alone.

## 18. Recording Architectural Decisions (ADR)

> **ADR-SEC-ISO-007 — Isolating Secrets and Keys by Workload and Environment**
>
> **Context:** Multiple services currently share secret bundles and broad cloud/KMS rights; workers handling low-trust data can access the same keys as the control/identity plane.
>
> **Goal:** If a workload is compromised, its credentials cannot fetch other services' secrets, use system signing keys, decrypt out-of-scope data, or alter key policies.
>
> **Options:** (A) Keep shared secrets, increase logging only; (B) Separate secrets/workload identities/policies, use envelope encryption and per-data authorization; (C) Add HSM/isolated signing service and key-per-tenant for all data types.
>
> **Decision:** Choose B as the baseline; consider C for signing keys or high-risk tenants/data. Never grant production key rights to staging or untasked pipelines.
>
> **Boundaries:** API verifies user/tenant; workers are job-scoped; KMS/secret manager restricts actions/keys/paths; data service verifies resources before returning plaintext; admins hold separate privileges for policies and rotation.
>
> **Failure modes:** Missing valid key/permission/secret halts sensitive tasks without falling back to default keys. Rotation preserves readability for records within retention.
>
> **Trade-offs:** More identities, secret paths, key versions, policies, test cases, and recovery procedures; shrinks blast radius when one service or environment is exposed.
>
> **Evidence:** Matrix K01–K22 with real identities, IAM and key policy reviews, credential rotation/revocation tests, log redaction, old-data decryption, backup restores, post-rollout drift checks.
>
> **Residual risks:** Over-broad KMS rights, live tokens in caches, crypto library bugs, memory dumps, admin privilege abuse, and uninventoried secret paths. Assigned owners and review schedule.

## 19. Pre-Release Checklist

- [ ] Inventoried secrets, private keys, symmetric keys, DEKs, KEKs, signing keys, and recovery material; identified owners and sensitivity levels.
- [ ] Mapped boundaries across users/APIs/workers, secret managers, KMS/HSMs, data services, control plane, and deployment environments.
- [ ] Development, staging, and production have separate credentials/keys; production secrets are never reused for testing.
- [ ] Each workload has its own identity and permissions; no shared cloud admin keys, vault root tokens, or multi-purpose secret bundles.
- [ ] `GetSecret`, `Decrypt`, `Sign`, `Rotate`, `UpdatePolicy`, and `Delete` permissions granted strictly by need with separation of duties.
- [ ] Secret manager/KMS key policies, resource policies, trust roles, and inherited rights verified with real runtime identities.
- [ ] Workers cannot fetch signing keys/control-plane secrets, modify IAM/key policies, or self-issue grants.
- [ ] Data authorization enforced at APIs/data services and storage; knowing a key ID or tenant string never proves permission.
- [ ] Envelope encryption uses standard algorithms, manages nonces/IVs/AAD, and verifies authentication tags; no homegrown crypto.
- [ ] Plaintext DEKs/secrets exist only in execution scope for required duration; never appear in logs/queues/URLs/images or diagnostic dumps.
- [ ] Evaluated mounted secrets, env vars, filesystems, Kubernetes RBAC, Pod creation, and cloud identities without treating Base64 as encryption.
- [ ] System supports rotation, reloading, finite overlap, revocation/TTL, and compromised-credential handling.
- [ ] Identified data and backups dependent on older keys before disabling/deleting or rewrapping/re-encrypting.
- [ ] Zero real secrets/keys in git, CI logs, image layers, artifacts, unprotected backups, or test documents.
- [ ] Missing valid keys/policies/secrets safely halts sensitive operations without falling back to shared keys or broad privileges.
- [ ] Tests cover cross-workload, environment, tenant, key, operation, object, expired grants, and policy-service failures.
- [ ] Verified permissions to use keys **and** modify policies/rotation, not solely that keys are non-exportable.
- [ ] Audits record actor, key ID, operation, related resource/tenant, and outcome with appropriate detail; never log secrets.
- [ ] Verified side effects, ciphertexts, storage permissions, and logs after both valid and invalid requests.
- [ ] ADR, owners, incident/backup/restore plans, rollback procedures, and post-change review schedule exist.

**Remember:** Isolating secrets and keys is not merely putting them in a secure store. It is designing **who holds the material, who exercises cryptographic capabilities, for which data, in which environment and timeframe**, backed by evidence that privileges cannot cross trust boundaries. A system with an HSM/KMS that grants overly broad `Decrypt` or `Sign` rights can still be abused; effective isolation combines IAM, data policies, key lifecycles, runtime hardening, auditing, and fail-secure behavior to contain damage when one component is compromised.
