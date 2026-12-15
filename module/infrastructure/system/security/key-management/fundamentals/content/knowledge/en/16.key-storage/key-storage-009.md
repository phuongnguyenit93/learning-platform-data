# Secret Managers in Key Storage: Securely Storing, Delivering, and Controlling Secrets

> **Chapter:** Key storage  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS

A payment application needs to connect to a database, sign webhooks, call partner APIs, and decrypt selected data. If developers place database passwords, API tokens, and private keys into `application.yml`, unprotected environment variables, or source repositories, those secrets can leak through source control, container images, logs, and config read permissions. Even when data is encrypted with strong algorithms, systems can still be compromised via **how secrets are stored and distributed**.

A **secret manager** is a system for managing **secrets**—values kept confidential to authenticate, authorize, or support security operations—under controls including protected storage, workload identity, access policies, versioning, rotation, expiration, auditing, and revocation. Depending on the product, it may manage **static secrets**, **dynamic credentials**, short-lived certificates, or integrate with KMS/HSM to protect data-encryption keys.

A secret manager **does not automatically keep a secret safe once returned to the application**. Any workload permitted to read a plaintext secret can still leak it via memory dumps, logs, or malware. Therefore, trust boundaries must be designed across **creation → storage → delivery → usage → rotation → revocation → destruction**, not merely by installing a "vault."

Within **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, this lesson connects secret managers to **cryptographic key lifecycle management**, symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing. The focus is knowing **which secrets belong where, who may read or use them, what constitutes proof of protection, and when to prefer non-exportable KMS/HSM keys**.

After this lesson, you will be able to:

- Distinguish **secrets, credentials, cryptographic keys, certificates, key references, and non-secret configuration**.
- Explain the role of a **secret manager versus KMS/HSM, application configuration, and keystores**.
- Design secret delivery paths built on **workload identity**, least privilege, authentication, encryption in transit/at rest, and auditing.
- Distinguish **static secrets**, **dynamic credentials**, **leases/TTLs**, versioning, rotation, and revocation.
- Analyze the **bootstrap problem**, caching, secret injection, deploy/restore failures, and multi-node scenarios.
- Understand **DEK/KEK and envelope encryption** boundaries, especially the risk of exporting raw private keys or KEKs from HSMs.
- Apply a Java 17 model illustrating temporary secret usage without logging contents.
- Build runbooks, checklists, testing matrices, and incident workflows for suspected secret leaks.

## 1. What Is a Secret Manager?

A **secret** is information whose disclosure grants another party the ability to authenticate, impersonate, or access resources. Common secrets include:

- Database passwords and usernames/passwords for external services.
- API tokens, bearer tokens, refresh tokens, OAuth client secrets.
- Webhook signing secrets or HMAC keys.
- Private keys in PEM/PKCS#8 format **when architecture permits applications to hold material**.
- SSH private keys, TLS private keys, or certificate/key bundles in certain deployment models.
- Encryption key material **when exportability/storage is strictly required** by an approved design.
- Bootstrap/recovery credentials, password peppers, and selected signing credentials.

**Not every configuration string is a secret.** Hostnames, public certificates, public keys, key IDs/ARNs, schema names, and port numbers usually do not become secrets merely by sitting beside passwords. Nevertheless, some metadata (tenant mappings, HSM endpoints, infrastructure layouts) may still warrant **read access controls** for security reasons.

### 1.1. Core Capabilities

Depending on the vendor, a secret manager may provide:

| Capability | Objective |
|---|---|
| **Secure storage** | Protect secrets at rest; keep plaintext out of repositories and images |
| **Authentication** | Accept requests only from authenticated workloads/users |
| **Authorization** | Constrain by secret path/ID, operation, environment, tenant, role |
| **Retrieval / delivery** | Supply secrets via APIs, sidecars, agents, or protected volume/file injection |
| **Versioning** | Manage pre/post-rotation values and controlled rollouts |
| **Rotation** | Create/update secrets and consumers across valid sequences |
| **Dynamic issuance** | Mint short-lived credentials where backends support it |
| **Lease / TTL / revocation** | Limit credential validity and support backend-scoped revocation |
| **Auditing & monitoring** | Record who accessed what, when, which secret ID/version, and outcome |
| **Replication / recovery** | Maintain availability per service model and DR requirements |

Never assume **every product** offers all of these capabilities. A simple key/value secret store and a service minting dynamic database credentials differ substantially in complexity and guarantees.

### 1.2. Basic Secret Retrieval Flow

```mermaid
sequenceDiagram
    participant A as Application / workload
    participant I as Identity provider / workload identity
    participant S as Secret manager
    participant B as Database / partner
    participant L as Audit
    A->>I: Prove workload identity
    I-->>A: Time-bounded identity assertion / token
    A->>S: Request secret ID + identity token
    S->>S: Authenticate, check policy and secret version
    S-->>L: Secret read event (metadata, no secret value)
    S-->>A: Secret value or leased credential
    A->>B: Use credential over protected channel
    Note over A,B: Plaintext secret may exist inside runtime A
```

Critical data flow: a secret manager protects secrets on the server and over TLS, yet once it **returns a secret value**, safeguarding secrecy extends to the **application, memory, host, containers, logs, and target backend**.

## 2. How Does a Secret Manager Differ from KMS/HSM?

Terminology gets conflated because both "manage keys" or "store secrets." Yet their core functions differ:

| Criterion | Secret Manager | KMS | HSM |
|---|---|---|---|
| **Typical goal** | Store, deliver, and rotate secrets and credentials | Manage keys and expose API-driven cryptographic operations | Protect key material and run operations inside a hardware boundary |
| **Target objects** | Passwords, tokens, API keys, certificate bundles, secret bytes | KEKs, signing keys, key references, data-key APIs | Root/master keys, KEKs, private signing keys, HSM objects |
| **Can it return plaintext secrets?** | Usually **yes**, to authorized principals | API-dependent: may return plaintext DEKs, yet typically never exports managed KEKs/private keys | Attribute/API-dependent: non-extractable keys never return raw bytes |
| **Direct operations** | Primarily read/write/lifecycle management; optional crypto helpers | `Encrypt`/`Decrypt`, `Wrap`/`Unwrap`, `Sign`/`MAC`, or `GenerateDataKey` per provider | `KeyGen`, `Sign`, `Decrypt`, `Wrap`, `Derive` per HSM mechanisms |
| **Risk on runtime compromise** | Secrets readable by runtime can be copied | Runtime can abuse granted APIs even without raw keys | Non-exportable keys can still act as oracles under broad permissions |
| **Rotation** | Secret values and consumer/backend credentials | Key versions/material, key hierarchies per feature set | Material/attributes and operational ceremonies |
| **Auditing** | Secret reads/writes/leases/rotations | Key usage and policy modifications | Key access and cryptographic operations per module |

**A KMS can provide the underlying data encryption for a secret manager**, yet one is not a **functional substitute** for the other. Designs often pair both:

1. The secret manager holds database passwords or client secrets encrypted at rest.
2. A KMS/HSM holds the **KEK** protecting secret storage.
3. Authenticated applications read specific secrets via IAM/policies, while **lacking administrative rights over the KEK**.

### 2.1. Secret Values Differ from Key Handles

Example:

```text
secretId = "prod/orders/db-password"
  -> Secret manager can return plaintext password to orders-service.

keyId = "kms://prod/orders/kek-v4"
  -> App calls KMS for Encrypt/Decrypt/GenerateDataKey.
  -> Key ID is NOT the plaintext KEK.

signingKeyId = "hsm://prod/signing/invoice-v3"
  -> Signing service sends approved message/digest to Sign API.
  -> Private signing key can stay inside the HSM unexported.
```

If an application needs only to **sign messages**, evaluate calling a **KMS/HSM `Sign` API** via a key handle rather than fetching a PEM private key from a secret manager. If an application needs a database password, a secret manager fits better than pure KMS key APIs.

### 2.2. "Encrypted in the Secret Manager" Is Not Enough

Even if a secret sits AES-256-GCM encrypted in the store, the system must still prevent:

- An IAM principal in the wrong tenant reading the secret.
- Workloads holding read rights across all production secrets.
- Secret API tokens leaking into logs or core dumps.
- Old secrets remaining unrevoked post-rotation.
- Secrets baked into container images or Git before vault adoption.
- Admins or backups holding overly broad rights over decrypted data.

**Encryption at rest** covers part of the threat model; it does not replace **authentication, authorization, lifecycle governance, auditing, and endpoint security**.

## 3. Classifying Secrets to Choose the Right Storage

| Type | Example | Typically Suitable Choice | Watch Out For |
|---|---|---|---|
| **Static credential** | Partner password, non-expiring API key | Versioned/rotated secret manager | Must rotate at target backend too, not only inside the vault |
| **Dynamic credential** | TTL-scoped DB account, cloud role session | Secret manager/identity broker integrated with backend | TTL/lease/revocation semantics and backend availability |
| **OAuth client secret / refresh token** | App authentication | Secret manager if runtime export needed | Client scopes, refresh/rotation, permissions |
| **HMAC signing secret** | Webhook MAC | Secret manager or HSM/KMS MAC API | Any holder of the raw key can generate MACs |
| **Non-exportable signing key** | Root CA, invoice-signing private key | KMS/HSM key object | Never copy raw PEM merely for deployment convenience |
| **KEK/root wrapping key** | Key protecting other DEKs | KMS/HSM under key policy | Never send plaintext KEKs to every service |
| **Per-object DEK** | AES key for order records | KMS `GenerateDataKey`/KeyGen; store wrapped DEK with record | Usually avoid creating a secret-manager entry per DEK |
| **TLS certificate + private key** | HTTPS server identity | Certificate manager/HSM or secret manager per architecture | Public cert vs. secret private key; expiry/trust |
| **Password pepper** | Secret combined with password verifiers | Secret manager or HSM/HMAC service | Needs versioning and verification/migration plans |
| **Password salt** | Per-verifier random salt | Store with verifier | Salts are normally non-secret |
| **Public key/JWKS** | Verification keys | Authenticated trust registry/PKI/config | Secrecy unnecessary, yet **authenticity** must be protected |

### 3.1. Values Not to Force Mechanically into a Secret Manager

A secret manager is not a replacement for **all configuration**. Fetching hostnames or feature flags as secrets adds latency and complexity without reducing risk. Classify data before picking storage.

However, "public config" such as internal endpoint layouts may still be **sensitive metadata**; match protection to the threat model rather than merely asking "is it a password?"

### 3.2. Dynamic Credentials Are Temporary Secrets, Not Mere Strings

When a secret manager issues a TTL-scoped database account, it must orchestrate **creating the real DB credential, tracking lease metadata, delivering it to the app, and revoking/expiring it at the backend**. Attaching an `expiresAt` field in JSON **does not expire a database password** if the backend still accepts it.

## 4. Threat Model for Secret Management Systems

No "vault" eliminates every risk. Prior to deployment, understand what attackers may control.

| Threat | Attack Vector | Priority Controls |
|---|---|---|
| **Source/repository exposure** | Committed `.env`, YAML with passwords | Secret scanning, history remediation, secret-free code |
| **CI/CD exposure** | Pipelines printing env vars, artifacts, or logs | Runtime identity, job scoping, redaction, ephemeral runners |
| **Workload identity compromise** | Pod uses token to read another pod's secrets | Identity binding, least privilege, audience/TTL, network policies |
| **Backup read access** | Snapshot holds encrypted secrets + KEK or plaintext dumps | Encrypt/segregate backups, IAM, key separation, restore policies |
| **Secret values logged** | Debug logs print HTTP headers/JDBC URIs/tokens | Redaction, prohibit secret logging, log tests and monitoring |
| **In-memory secret leakage** | Core dumps, heap dumps, `/proc`, debuggers, malware | Runtime hardening, minimal lifetimes, dump policies, fewer secret-holding processes |
| **Overly broad IAM wildcards** | `ReadSecret` across all prod secrets | Path/key-level grants, tenant/environment isolation, periodic reviews |
| **Old secrets unrevoked** | Vault rotated while backend still accepts old credentials | Coordinated target/backend rotation, revocation, verification |
| **Replication/restore bugs** | Stale replica overwrites new version | Versions/epochs, source of truth, reconciliation |
| **Service unavailability** | Secret manager outage blocks app restarts | Availability/DR, controlled caching, failover design |
| **Vault admin insider** | Reads/exports all secrets or edits policies | Separation of duties, JIT admin, independent auditing |
| **Trust misconfiguration** | App sends tokens to a rogue endpoint | TLS validation, issuer/audience/pinning where suitable |

### 4.1. Secret Managers Can Concentrate Risk

Centralization simplifies **rotation, auditing, and policy**. Yet if one admin account can read every secret, compromising that credential creates a **massive blast radius**. Therefore:

- Partition vaults/namespaces by environment or security domain where appropriate.
- Scope grants by secret ID/prefix/path, principal, purpose, and time.
- Separate policy-management rights from secret-value read rights.
- Maintain audit trails independent of vault modifiers.
- Protect APIs, tokens, backups, and the secret manager's own key hierarchy.

### 4.2. Security and Availability Can Conflict

If apps **cannot start or run when the vault disconnects**, DR/availability engineering is needed. If apps **cache secrets endlessly to tolerate network blips**, stale/revoked secret windows and memory exposure grow. Designs must specify availability targets and conditions permitting **cached credentials**, rather than unbounded caching or failing open.

## 5. Protecting Secrets at Rest, in Transit, and in Use

A secret manager should protect secrets **at rest**, **in transit**, and **during access sessions**. These three layers raise distinct concerns:

### 5.1. At Rest: Encrypted Storage

A conceptual architecture using envelope encryption:

```mermaid
flowchart TD
    VALUE["Plaintext secret submitted over approved channel"] --> ENC["AEAD Encrypt with DEK"]
    NONCE["Nonce and AAD matching scheme"] --> ENC
    GEN["CSPRNG / KMS supplies DEK"] --> ENC
    GEN --> WRAP["Wrap DEK with KEK"]
    KMS["KMS/HSM holds KEK"] --> WRAP
    ENC --> CT["Encrypted secret + nonce + tag"]
    WRAP --> WDEK["Wrapped DEK + KEK reference"]
    CT --> STORE["Access-restricted storage/backups"]
    WDEK --> STORE
```

The **DEK** encrypts secret values while a KMS/HSM-protected **KEK** wraps DEKs. This is a **reference model**, not a claim that every secret manager uses AES-GCM or identical hierarchies; some use multi-layered encryption/seal keys.

Key point: if an attacker obtains **both ciphertext and `Unwrap`/`Decrypt` capability**, encryption at rest stops nothing. Protect **IAM, KMS key policies, audits, and backup locations** together.

### 5.2. In Transit: TLS and Endpoint Trust

- Use TLS with hostname verification, certificate chain checks, and configured trust anchors.
- Validate the exact **secret manager endpoint**; never disable certificate verification to silence errors.
- Protect tokens/credentials calling the secret manager; keep them out of URL query strings and HTTP header logs.
- With mTLS or workload identity, safeguard client private keys and identity bindings.
- Never assume TLS protects a secret once the response enters application memory.

### 5.3. In Use: Plaintext Inside Workloads

Once retrieved:

- Keep secrets inside necessary processes only; avoid passing them over IPC or to downstream services.
- Avoid **command-line arguments**; `argv`/process inspection and logs expose them.
- Never write secrets to stdout, metric labels, exception messages, tracing spans, or error reports.
- Restrict memory/core dumps, debugger attachments, and node admin rights.
- Close connections/leases when done; clear byte/char buffers where feasible while **never claiming every heap copy is gone**.

In Java, `String` is immutable and copies cannot be actively zeroized; `char[]` or `byte[]` helps wipe owned buffers, though libraries/network stacks may still keep copies. **Memory clearing lowers risk—it is not proof of unrecoverability.**

## 6. The Bootstrap Problem: Getting Permission to Read the First Secret

To fetch secrets from a vault, an application must **authenticate to the vault**. Hardcoding a "vault password" in a file to unlock other passwords merely shifts the initial secret from one spot to another.

### 6.1. Prefer Workload Identity

Designs typically leverage platform-issued identities:

- IAM roles/service identities attached to instances/containers/serverless runtimes.
- Kubernetes service account identities with tokens carrying vetted **issuers/audiences/TTLs** validated by the secret manager.
- mTLS client identities or workload identity federation within a trust domain.
- Short-lived platform/CI identity assertions exchanged for brief secret-read permissions.

```text
Workload runtime
  -> platform attaches workload A identity (no hardcoded vault password)
  -> authenticates with secret manager
  -> policy: workload A may read only prod/orders/db-credential
  -> receives short-lived credential / target version
  -> connects to database with credential's privileges
```

**Workload identity is not immune if the runtime is compromised.** Attackers controlling workload A can exercise A's identity while valid. Minimize readable secrets and restrict target credential privileges accordingly.

### 6.2. Avoid Bootstrap Cycles

If a secret manager relies on KMS to unseal data while KMS demands credentials stored **inside that same secret manager**, a **circular dependency** arises. Establish a clear root of trust: platform identity, HSM/KMS grants, unseal/recovery workflows, or dedicated out-of-band credentials.

Plan cold recovery after total power/session loss; **break-glass** procedures need dedicated governance, auditing, and approvals.

## 7. Authentication, Authorization, and Separation of Duties

A workload needs **two distinct permission layers**:

1. Permission to **read the secret from the secret manager**.
2. Permissions that **the secret grants on the target backend**—database, partner API, or service.

If service A reads a password granting `SUPERUSER` in the database, vault read rights indirectly hand A sweeping DB power. Apply least privilege at **both ends**.

### 7.1. Policies by Principal, Path, and Action

Conceptual policy rule:

```text
Principal: service-account/orders-reader-prod
Secret path: prod/orders/db/readonly
Allowed operations: read-current-version
Denied operations: update, delete, read-other-tenants, list-all-prod
Conditions:
  workload environment = production
  trusted identity audience = secret-manager
  secret purpose = orders-read
  lease/identity token not expired
```

This is a **conceptual policy**, not universal product syntax. Verify how your provider evaluates resource policies, identity policies, path permissions, explicit denies, and auditing.

Even seemingly benign actions like `ListSecrets` across production leak **metadata about service names, customers, and integrations**. Never grant broad listing when only a single secret ID needs reading.

### 7.2. Boundaries Between Administrative and Usage Roles

| Role | Typical Permissions | Should Not Have by Default |
|---|---|---|
| **Secret owner** | Define purpose, backend, rotation, consumers, retention | Read all organizational secrets |
| **Secret administrator** | Configure namespaces, policies, backends, lifecycles per approval | Retrieve all plaintext secrets simply as admin |
| **Rotation controller** | Create/update versions; coordinate with designated backends | Grant wildcard rights to all workloads |
| **Application workload** | Read required secrets for its exact purpose | Update/delete secrets or grant itself extra rights |
| **Security approver** | Approve high-risk grants, exceptions, policies | Directly exercise API tokens or private keys |
| **Auditor** | Read metadata and protected logs | Read raw secrets to prove audits |
| **Incident responder** | Revoke/contain under emergency rights and runbooks | Bulk-export all secrets for inventory |

True separation depends on **effective permissions**, not job titles. Some products allow privileged admins to read secrets; where unavoidable, acknowledge the limit and mitigate with **JIT access, approvals, independent audits**, and domain segmentation.

### 7.3. Scoping Secrets by Environment, Tenant, and Purpose

Never share one API token across **dev, staging, and production** purely for deployment simplicity. A dev secret leak must never unlock production.

For multi-tenancy, consider **dedicated secrets per tenant/partner** or isolated scopes per threat model. One shared secret protecting many customers inflates blast radius on exposure. Whenever sharing is unavoidable, review backend privileges, blast radius, and revocation plans.

### 7.4. Never Let Applications Use Client-Chosen Paths

An API like:

```text
GET /secrets?path=prod/tenant-B/payment-token
```

is dangerous if it checks only "caller logged in" and then queries the vault using a service credential able to read all secrets. Backends must **bind requesters to verified tenants/resources/purposes**, deriving or validating secret paths server-side rather than trusting client input.

## 8. Static Secrets: Distribution and Lifetimes

A **static secret** is a relatively long-lived value, such as an external integration password. Even when dynamic issuance is unsupported, govern:

- **Owner and purpose:** which service needs it, target backend, actual privileges.
- **Versions:** active value and staged value during rotation.
- **Access policy:** which principals can read it and in which environments.
- **Expiry/review:** backend-permitted lifetime or scheduled rotation/review cadence.
- **Dependencies:** pods, jobs, partners, deployments still using old versions.
- **Revocation:** how credentials are disabled at the **backend that actually authenticates them**.

### 8.1. Changing Vault Values Does Not Revoke Old Passwords

Suppose an operator creates `pwd-v2` and updates the secret manager; the database still accepts `pwd-v1` until updated on the DB itself. If an attacker holds `pwd-v1`, apps switching to `pwd-v2` do not stop the attacker from using `pwd-v1`.

Proper rotation coordinates both:

```text
Source of truth: secret manager records + target backend

1) Generate credential v2 per policy.
2) Make target backend accept v2 (if supported).
3) Save version v2 securely; verify connection permissions.
4) Roll consumers to v2 and monitor.
5) Disable v1 at the backend; verify v1 fails authentication.
6) Retire/delete version v1 per retention and auditing.
```

**Step order depends on backend capabilities.** If a backend permits only one active password, use coordinated switching, dual users, or maintenance windows. Never claim zero-downtime rotation if the backend forbids overlapping credentials.

### 8.2. Passwords, Tokens, and Keys Have Distinct Semantics

Database passwords rotate in the database. API tokens revoke at the API provider. HMAC keys require both **producer and verifier** to synchronize versions. Copied private keys **cannot be revoked merely by swapping a pointer in a vault**; replace keys/trust and assess prior outputs.

## 9. Dynamic Secrets and Leases

**Dynamic secrets** are credentials minted on demand with narrower permissions and shorter lifetimes than static ones. For instance, a secret manager creates a dedicated database username/password for a workload and returns a **lease** with a TTL.

```mermaid
sequenceDiagram
    participant A as Workload A
    participant S as Secret manager
    participant D as Database
    A->>S: Authenticate + request readonly DB credential
    S->>D: Create readonly-scoped DB principal
    D-->>S: Username/password and backend state
    S-->>A: Credential + lease ID + expiresAt
    A->>D: Connect to DB using temporary credential
    Note over A,D: DB privileges can be restricted to tables/schemas
    A->>S: Renew lease if permitted
    S->>D: Check/extend lease per capability
    S->>D: Revoke/drop credential on expiry or revocation
```

### 9.1. A Lease Is a Governed Lifecycle, Not Mere Cache TTL

Lease metadata commonly includes:

| Field | Meaning |
|---|---|
| `leaseId` | Issuance identifier for renew/revoke/audit |
| `issuedAt` | Credential issuance timestamp |
| `expiresAt` | Published expiration timestamp |
| `renewable` | Whether renewal is permitted and under what conditions |
| `principal`/`backendRole` | Workload and actual credential privileges |
| `revocationStatus` | Whether backend revocation was requested/completed |

On some backends, **revocation is not instantaneous**: open connections may keep running until closed or policy-blocked. Thus `lease expired` in the vault does not automatically guarantee all backend sessions terminated. Runbooks must verify **effective revocation** per target system.

### 9.2. Overly Short vs. Overly Long TTLs

Short TTLs shrink the window where a leaked secret stays valid, yet increase issuance frequency and vault/network outage sensitivity. Long TTLs improve cache resilience while widening stolen-credential windows.

Select TTLs based on:

- Credential sensitivity and privilege scope.
- Backend renewal/revocation mechanics and connection pooling.
- Job or request durations.
- Network/secret-manager reliability.
- Issuance quotas, caches, and operational cost.

No single "universal" TTL fits API tokens, DB passwords, and mTLS certificates alike.

### 9.3. Dynamic Credentials Are Not Dynamic Key Material

A temporary database credential generated by a secret manager **is not a cryptographic DEK**. Workloads holding it can query data; never treat credential issuance as equivalent to KMS `KeyGen` or an HSM key ceremony.

## 10. Rotation: Changing Secrets Without Leaving Gaps

Rotation replaces **secret values or credential/key versions**, updates consumers, and removes older versions' privileges. It is a distributed workflow—not a single `PutSecretValue` call.

### 10.1. Rotation Typically Spans Multiple States

```mermaid
flowchart LR
    PLAN["Plan + approval"] --> CREATE["Create pending version"]
    CREATE --> TARGET["Update/issue credential at backend"]
    TARGET --> TEST["Test pending version permissions"]
    TEST --> READY{"Consumers ready?"}
    READY -->|"No"| HOLD["Hold; keep old version"]
    HOLD --> READY
    READY -->|"Yes"| CUT["Promote current + roll out"]
    CUT --> OBS["Observe usage, errors, caches"]
    OBS --> REVOKE["Revoke old backend credential"]
    REVOKE --> VERIFY["Verify old is denied"]
    VERIFY --> RETIRE["Retire old secret metadata/version"]
```

This sequence is **conceptual**; backends may require updating the secret store before or after backend credential changes. What matters is keeping the workflow **recoverable without losing authentication**.

### 10.2. Overlapping Dual Credentials for Zero Downtime

To avoid disruption, maintain **two active database principals or API tokens** across a transition window:

```text
Initial:
  DB accepts credential-v1
  app uses secret version v1

Prepare:
  DB accepts both v1 and v2 (backend-supported)
  secret manager stores v2 as pending

Cutover:
  app switches to v2; verify all instances run v2

Revoke:
  DB disables v1; verify v1 login fails
  vault retires version v1 and cleans caches
```

Never let overlaps stretch indefinitely. If the backend disallows concurrent credentials, use **alternative plans** like dual DB users, transaction-safe updates, or maintenance windows.

### 10.3. Secret Rotation Can Break Connection Pools

A Java service holds pooled database connections authenticated with the old password. When the secret version changes, **open connections** may stay alive while new connections using the old password begin failing.

Runbooks must specify:

- Where and when credentials change.
- How pools reload/reconfigure or perform controlled restarts.
- Whether backends terminate old sessions immediately upon revocation.
- Testing both **new connections** and live business requests.
- When old credentials can be deleted post-overlap.

Updating the vault and hoping apps "auto-detect" without refresh support often causes outages.

### 10.4. Key Rotation Differs from Secret Rotation

**KMS KEK rotation** changes wrapping key material/versions without altering an API token in a secret manager. **Secret rotation** of a password updates database credentials without altering ciphertexts or KEKs. Keep their dependencies and policies distinct even when workflows intersect.

## 11. Versioning, Labels, and Rollback

When multiple secret versions exist:

```text
Secret ID: prod/orders/db/readonly
Version v14: OLD / revoked at backend
Version v15: CURRENT / in active app use
Version v16: PENDING / under verification
```

Labels like `CURRENT`, `PENDING`, `PREVIOUS`, or `latest` vary by product; **they carry no universal semantics**. Explicitly manage:

- Immutable version IDs.
- Controlled workflows for shifting labels/aliases.
- Which backend credential maps to which version.
- Which version each consumer uses by environment/region/pod.
- Retention and handling of revoked versions.
- App behavior if `CURRENT` shifts mid-request or mid-job.

### 11.1. Pin Versions or Follow `CURRENT`?

| Strategy | Advantages | Risks |
|---|---|---|
| **Pin version** | Controlled rollouts, reproducible state | Risks running stale secrets if updates lag |
| **Follow `CURRENT`** | Picks up new versions on refresh | Cache/refresh races; secret flips mid-job |
| **Fetch per operation** | Minimal version-sync lag | Vault load/latency/availability and higher exposure frequency |
| **Sidecar/agent refresh** | Decouples app code from vault APIs | Must secure files/sockets, refresh semantics, process reloads |

**No single choice fits every workload.** Long batch jobs may require one stable lease throughout execution; web services may cache and refresh before expiry.

### 11.2. Rollback Is Safe Only If the Old Credential Remains Safe

Rolling `CURRENT` back from v16 to v15 fails if the backend already revoked v15. If v15 was compromised, **never re-enable it** to fix errors. Safe recovery means **issuing v17** or restoring access per incident-response decisions.

### 11.3. Events and Concurrency

When two pipelines rotate simultaneously:

```text
Expected currentVersion = v15
Create pendingVersion = v16
Promote if currentVersion == v15 (CAS/expected version)

If currentVersion already changed to v17:
  -> halt/reconcile
  -> never overwrite CURRENT with v16 from stale plan
```

Providers differ in label-update semantics; if native CAS is missing, use a **coordination/registry layer** with equivalent locking and transactions. "PUT succeeded" does not rule out concurrent rotations.

## 12. Caching, Refresh, Availability, and Fail-Closed

A secret manager sits on the **startup and request-handling dependency path**. Sound designs balance availability against secret memory lifetime.

### 12.1. Caches Are Not Permanent Secret Stores

A cache should enforce:

- TTL bounds tied to **secret version/lease expiry**.
- Isolation by secret ID/tenant/principal and needed privileges.
- No spilling to disk/memory dumps outside policy.
- Pre-expiry refresh with jitter/backoff to avoid **thundering herds**.
- Invalidation hooks on rotation/revocation signals.
- Concurrency controls so parallel refreshes never mix tenants/versions.

**Never give a cache a TTL longer than the credential's TTL and assume the credential stays valid.** Longer caching only holds stale bytes; it never extends backend permissions.

### 12.2. What If the Vault Goes Down?

Distinguish scenarios:

| Case | Appropriate Behavior |
|---|---|
| Workload holds a **valid, unexpired cached credential** | Continue using within approved bounds; monitor |
| Workload lacks secrets and needs to start | Fail closed; never fall back to secrets in source |
| Lease expired but network errors delayed backend revocation | Never assume continued authorization; follow policy and risk tier |
| Secret value confirmed compromised | Never reuse stale cache even during vault outage |
| Critical system needs emergency access | Approved, audited, time-bounded break-glass—never hardcoded master passwords |

**Fail closed** does not automatically require wiping valid unexpired caches on brief network drops; organizations define permitted cache windows, especially for critical paths. Yet **never relax authorization** when identity or policy cannot be verified.

### 12.3. When Secrets Are Revoked at the Backend

The secret manager may lag behind backend credential revocation if events drop. Detect **backend authentication errors** and trigger cache refresh and bounded retries. Never retry expired credentials endlessly, causing lockouts or DoS—many backends rate-limit or lock accounts on repeated bad passwords.

### 12.4. Multi-Region and Disaster Recovery

When replicating secrets across regions, evaluate:

- Ordering and consistency guarantees for versions/rotation events.
- Which secrets/KEKs replicate and **DR decryptability**.
- Whether DR IAM policies match without widening permissions.
- Whether DNS/endpoint failover passes strict TLS verification.
- Whether snapshot recovery **rolls back secret versions/lease states**.
- Whether older credentials in backups remain active at backends.

**Restoring an older backup must never silently promote a revoked secret to `CURRENT`** or reinstate privileges for disabled workloads.

## 13. Secret Delivery Patterns: API, Sidecar, File, or Environment?

No delivery method into an application is completely risk-free.

| Delivery Pattern | Advantages | Limitations / Required Safeguards |
|---|---|---|
| **Runtime API fetch** | Direct control over TTL, refresh, and leases; detailed audits | App must handle client auth, caching, errors, and TLS |
| **Sidecar/agent via IPC** | Decouples vault SDK/provider; supports refresh | Protect sockets/processes and sidecar invocation permissions |
| **Mounted file/volume** | Easy file reading across runtimes | File permissions, mounts, atomic replacement, reloads, backup/log hygiene |
| **Environment variables** | Simple deployment; broad runtime support | Exposed via process metadata, dumps, logs, child processes; hard to refresh |
| **Build-time injection** | App needs no runtime fetch | Secrets trapped in artifacts/container images; hard rotation |
| **Container/orchestrator native Secret** | Aligns with deployment tooling | **Not equivalent** to a dedicated vault or enabled encryption/access layers |

### 13.1. Kubernetes Secrets Are Not an End-to-End Solution

A Kubernetes `Secret` delivers sensitive values via the cluster API, yet **Base64 is encoding, not encryption**. Verify control-plane/etcd encryption at rest, RBAC, namespace/service-account scoping, mount/injection settings, node access, and auditing.

An external secret controller **syncing** vault secrets into Kubernetes Secrets centralizes updates yet creates **cluster copies**. If your threat model forbids storing secrets inside the control plane, evaluate direct agent/API patterns instead.

### 13.2. When Using File Mounts

When agents update mounted files:

- Enforce strict file permissions/ownership; never place in public paths or static assets.
- Use **atomic replacement** so consumers never read half-written files.
- Verify whether apps **reload** files or read only once at startup.
- Never log file contents while debugging.
- Verify host backups/snapshots do not capture secret mounts.

An updated file on disk does not guarantee connection pools or HTTP clients picked up the new credential.

### 13.3. When Using Environment Injection

Environment variables simplify legacy services, yet are **inherited by child processes** and exposed via logs, crash reports, and admin inspection. They also do not auto-refresh inside processes that read env vars once at startup. Never treat env vars as secure vaults; if used, constrain host/process access, logging, and rotation intervals.

## 14. Secret Managers in CI/CD and the Supply Chain

Build/test/deploy pipelines need secrets for artifact registries, cloud APIs, test databases, release signing, and deployments. CI/CD is a top leak source because logs capture commands, env vars, and artifacts.

### 14.1. Prefer Short-Lived Identities Over Static CI Tokens

Example:

```text
CI job in trusted repository / branch / workflow
  -> obtains identity assertion from CI platform
  -> identity federation exchanges for short-lived role session
  -> role reads prod/deploy/partner-api-token only if job needs it
  -> no master vault token placed in repository secrets
```

Bind assertions to **issuer, audience, repository/project, workflow/ref/environment**, and provider-trusted conditions; never let untrusted forks/PRs claim production permissions.

### 14.2. Pipeline Checks

- Never embed secret values in **build arguments, container layers, or artifact metadata**.
- Never print entire environments, HTTP headers, or rendered YAML manifests containing secrets.
- Separate secret scopes across **dev/staging/prod**; build jobs must not read prod by default.
- Separate deployment privileges from **release signing**, protecting signing private keys in KMS/HSM where supported.
- Manage ephemeral runners, job token TTLs, and rotation/revocation.
- Fetch secrets **just in time**, never caching copies into codebases.
- If logs leak credentials, execute compromise response; **deleting logs does not revoke copied credentials**.

**CI secret masking** is only a risk reducer. Secrets transformed, Base64-encoded, split, printed in stack traces, or sent externally evade masking. Never rely solely on redaction.

## 15. Secret Managers for Certificates, HMACs, and Signing Keys

### 15.1. Certificates Differ from Private Keys

TLS/public certificates can generally be shared publicly; **matching private keys** must remain secret. If apps terminate TLS locally and load private keys, secret managers can deliver key bundles under policy, provided you:

- Protect retrieval paths and post-load memory/files.
- Manage chains, **SANs/hostnames, KU/EKU, `notBefore`/`notAfter`**.
- Support reloads/restarts on key/certificate rotation.
- Never treat `certificate.notBefore` as the private key's generation timestamp.
- Plan trust recovery if certificates are revoked or private keys leak.

Where supported, keeping private keys inside **HSM/KMS/PKCS#11** for remote `Sign` removes plaintext private key copies from workloads.

### 15.2. HMAC / Webhook Secrets

HMAC uses a shared secret to generate and verify MACs:

- Any party holding the **raw HMAC key** can forge MACs; calling an app "verify-only" does not enforce cryptographic separation once bytes are delivered.
- Separate keys by **partner, tenant, purpose**, and version.
- Coordinate rotation across producer and verifier with bounded grace windows when required.
- HMAC does not prevent **replay**; protocols need timestamps/message IDs/nonces or equivalent checks.
- If KMS/HSM supports **`GenerateMac`/`VerifyMac`** on non-exportable keys, prefer permissioned API calls over distributing raw keys.

### 15.3. JWT Signing and Verification

Private JWT signing keys can reside in a secret manager if raw PEM delivery is unavoidable, though HSM/KMS signing APIs suit high-assurance needs better. For verifiers:

- Public keys/JWKS must come from **configured trusted issuers/registries**.
- Verify **issuer, audience, algorithm allowlist, token lifetime, and purpose**.
- `kid` is a lookup hint, **not** proof the issuer minted that public key.
- Distinguish routine rotation from compromise; grace periods may be unsafe after a private-key leak.

Never share one private key across **JWTs, code signing, and invoice signing** merely because all use the same signature algorithm.

### 15.4. Password Peppers

A **pepper** is an optional secret added to password hashing/verification. When storing peppers in a secret manager:

- Permit only authentication services to read/use exact pepper versions.
- Never store peppers in the password verifier database or logs.
- Plan pepper rotation without locking out users.
- If a pepper leaks alongside the verifier database, assess offline guessing risk and execute remediation.

Password **salts** are generally public and stored per verifier—not secret-manager entries requiring pepper-level confidentiality.

## 16. Key Material in a Secret Manager: When Reasonable, When to Avoid?

Not every cryptographic key belongs in a store designed for **plaintext-readable secrets**.

### 16.1. When a Secret Manager Fits

A partner may support only shared HMAC secrets or APIs requiring local PEM private keys and crypto libraries. When KMS/HSM execution is infeasible, a secret manager improves on hardcoded files by providing:

- At-rest/in-transit encryption, IAM, and auditing.
- Scoped, time-bounded secret delivery to authorized workloads.
- Versioning/rotation coordinated with backends/partners.
- Fewer hosts, processes, and humans reading raw material.

Yet this remains an **intentional trade-off**, never proving non-exportability.

### 16.2. When to Prefer Key Handles and KMS/HSM

- Root CA/private signing keys or code-signing keys requiring **non-exportability**.
- Root KEKs or master keys protecting many DEKs.
- Workflows where `Sign`/`Decrypt`/`GenerateMac`/`Decapsulate` can run inside an HSM boundary.
- Audit models needing **per-operation key usage** bound to principals and approvals.

Dumping raw KEKs into a secret manager readable by all microservices discards **KMS key policies, non-exportability, and centrally audited key operations**.

### 16.3. Can a Secret Manager Hold Wrapped DEKs?

Storing **wrapped key blobs** as secrets or metadata is possible, though often suboptimal. In per-record envelope encryption, wrapped DEKs belong **with ciphertext records**, referencing KMS/HSM key IDs/versions for authorized unwrapping. Creating **billions of secret-manager entries—one per DEK**—adds overhead without security gains.

Keep boundaries clear:

```text
Data record:
  ciphertext + nonce + tag + wrappedDEK + kekKeyId + AAD metadata

KMS/HSM:
  KEK key object, cryptographic operations, IAM/grants

Secret manager:
  DB passwords, external API credentials, OAuth client secrets,
  or secret bytes distributed under an explicit design.
```

### 16.4. Rewrap vs. Re-encrypt

Rotating a **KEK** may trigger **DEK rewrapping** without changing data ciphertext. Changing a **DEK** requires re-encrypting data per scheme (updating nonces/tags/AAD metadata). Never claim "the secret manager rotated our encryption keys" when only a KMS login password or an unused alias changed.

## 17. Policy-as-Code for Secret Lifecycles

Configuration can declare secret-management **intent**:

```yaml
# Illustrative configuration, NOT provider-specific syntax.
schemaVersion: 1
secretId: "production/orders/db/readonly"
ownerService: "orders-service"
purpose: "database-readonly"
environment: "production"
source: "DYNAMIC_DATABASE_CREDENTIAL"

access:
  principals:
    - "workload/orders-reader-prod"
  operations: ["READ_CREDENTIAL"]
  allowedTenants: ["orders-internal"]
  requireWorkloadIdentity: true
  denyWildcardAdminRead: true
  auditEveryRead: true

lease:
  requestedTtl: "PT15M"  # Example; must match backend and risk policy.
  renewable: true
  maxTtl: "PT1H"
  revokeOnWorkloadTermination: true

delivery:
  method: "RUNTIME_API"
  tlsRequired: true
  allowEnvInjection: false
  cacheMaxTtl: "PT10M"
  preventSecretLogging: true

rotation:
  backendCapability: "DYNAMIC_ROLE_ISSUANCE"
  verifyRevocationAtBackend: true
  requireOwnerForException: true

audit:
  fields:
    - "secretId"
    - "versionOrLeaseId"
    - "callerIdentity"
    - "operation"
    - "result"
  includeSecretValue: false
```

**YAML does not enforce permissions by itself.** Every field must translate into real IAM/policy/backend role/lease configurations. A flag like `preventSecretLogging: true` will not stop app code from accidentally logging credentials without code controls and tests.

### 17.1. Separate Declared Policy from Effective Access

Verify three layers:

1. **Declared policy:** docs/config stating who may read what.
2. **Effective secret manager policy:** which APIs and paths callers can actually invoke.
3. **Effective backend credential scope:** what privileges the retrieved credential actually holds on the DB/API.

If vault policy lets `orders-reader` read only one secret yet that credential carries DB admin rights, **least privilege fails**.

### 17.2. Policy Versioning and Modification Rights

Never let a secret-consuming workload hold both `READ` and rights to grant itself `READ_ALL` or alter rotation roles. Manage policy edits through approvals, version-controlled sources, and audits; emergency changes need JIT/TTL and post-incident review.

## 18. Java 17: SecretLease Model and Using Secrets Without Logging

This demo does not connect to a real secret manager; it illustrates **code structure** to:

1. Separate **secret references** from raw secret values.
2. Simulate identity/purpose validation at the secret provider.
3. Receive secrets with **version and expiry**.
4. Use secrets inside a callback and attempt to wipe owned buffers.
5. Keep secrets out of stdout and error messages.

In production, implement `SecretProvider` using **official SDKs/APIs with TLS verification, workload identity authentication, permissions, retries, and auditing**. The stub below lacks those guarantees—never use it in production.

```java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Arrays;

public final class SecretManagerDemo {
    record SecretRef(String id, String purpose) {}
    record WorkloadIdentity(String service, String environment) {}

    @FunctionalInterface
    interface SecretAction<T> {
        T apply(byte[] secret) throws Exception;
    }

    static final class SecretLease implements AutoCloseable {
        private final String version;
        private final Instant expiresAt;
        private final byte[] material;
        private boolean closed;

        SecretLease(String version, Instant expiresAt, byte[] raw) {
            this.version = version;
            this.expiresAt = expiresAt;
            this.material = raw.clone();
        }

        String version() {
            return version;
        }

        Instant expiresAt() {
            return expiresAt;
        }

        <T> T use(SecretAction<T> action) throws Exception {
            if (closed) {
                throw new IllegalStateException("Lease closed");
            }
            byte[] transientCopy = material.clone();
            try {
                return action.apply(transientCopy);
            } finally {
                Arrays.fill(transientCopy, (byte) 0);
            }
        }

        @Override
        public void close() {
            if (!closed) {
                Arrays.fill(material, (byte) 0);
                closed = true;
            }
        }
    }

    interface SecretProvider {
        SecretLease fetch(
                WorkloadIdentity caller,
                SecretRef secret,
                Instant now);
    }

    // Fake provider for demo: does not persist secrets stably,
    // verify real identities, or call a real vault.
    static final class FakeProvider implements SecretProvider {
        private final SecureRandom random = new SecureRandom();

        @Override
        public SecretLease fetch(
                WorkloadIdentity caller,
                SecretRef secret,
                Instant now) {
            if (!"webhook-signer".equals(caller.service())
                    || !"test".equals(caller.environment())
                    || !"test/webhook/hmac".equals(secret.id())
                    || !"webhook-auth".equals(secret.purpose())) {
                throw new SecurityException("Secret access denied");
            }
            byte[] demoSecret = new byte[32];
            random.nextBytes(demoSecret);
            try {
                return new SecretLease(
                        "demo-version-1", now.plusSeconds(300),
                        demoSecret);
            } finally {
                Arrays.fill(demoSecret, (byte) 0);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T09:00:00Z"),
                ZoneOffset.UTC);
        WorkloadIdentity caller =
                new WorkloadIdentity("webhook-signer", "test");
        SecretRef reference =
                new SecretRef("test/webhook/hmac", "webhook-auth");
        SecretProvider provider = new FakeProvider();

        try (SecretLease lease =
                     provider.fetch(caller, reference, clock.instant())) {
            if (!clock.instant().isBefore(lease.expiresAt())) {
                throw new IllegalStateException("Secret expired");
            }

            byte[] tag = lease.use(secret -> {
                Mac mac = Mac.getInstance("HmacSHA256");
                SecretKeySpec key =
                        new SecretKeySpec(secret, "HmacSHA256");
                mac.init(key);
                return mac.doFinal(
                        "test-message".getBytes(
                                StandardCharsets.UTF_8));
            });
            // Never print secret or tag; report only control status.
            System.out.println("HMAC operation completed");
            System.out.println("Secret version: " + lease.version());
            Arrays.fill(tag, (byte) 0);
        }
    }
}
```

### 18.1. What Does This Code Guarantee?

Within demo scope, no secret is hardcoded as a fixed password or logged; leases track version and expiry; `AutoCloseable` wipes code-owned byte arrays. Workload and secret reference checks occur prior to issuing the simulated secret.

### 18.2. What the Demo Does **Not** Guarantee

- `WorkloadIdentity` is a plain record, **not an authenticated identity**; production must verify assertions from an identity provider at the secret manager.
- `FakeProvider` generates a fresh secret every call; **it does not model static vaults, backend leases, or real rotation**.
- `byte[]` buffers can be copied by callbacks or libraries; `SecretKeySpec` and crypto providers may retain material elsewhere. **`Arrays.fill` cannot wipe every secret copy.**
- Lacks mTLS/TLS, vault IAM, auditing, rate limits, concurrency, caching, revocation, and backend checks.
- Expiry is checked at invocation time, yet backends may **revoke early**; handle API errors and refresh per policy.
- For non-exportable keys, production should call **KMS/HSM `GenerateMac`/`Sign`** rather than reading raw keys and running `Mac` in-app when supported and appropriate.

**This illustrates interface/lifecycle design, not instructions to roll your own vault.** Real secret protection demands trusted SDKs/backends and full operational controls.

## 19. Case Study: Database Credentials for a Multi-Tenant SaaS

Suppose a SaaS platform runs:

- `orders-reader` reading order records.
- `orders-writer` updating orders.
- A database enforcing schema/role permissions and connection authentication.
- A secret manager issuing workload credentials via identity federation.
- KMS/HSM managing KEKs for stored ciphertexts.

### 19.1. Incident-Prone Design

```text
Secret ID: production/shared/root-db-password
Consumers: orders-reader, orders-writer, reporting, ETL, support tools...
Database role: superuser
Rotation: none; password unchanged for years
```

If a reporting pod is compromised, the attacker steals the root password and reads/alters data well beyond reporting scope. Encrypting that password in a vault **does not constrain privileges** once a pod is allowed to read it.

### 19.2. Improved Design

Separate privileges:

```text
orders-reader-prod:
  dynamic database role = orders_readonly
  permitted objects/tenants = verified scope
  lease = short-lived, renewable per policy

orders-writer-prod:
  dynamic database role = orders_write
  least privilege on needed schemas/tables
  lease = short-lived

reporting-prod:
  separate readonly role, controlled data views

secret manager admin:
  manages policies/backends
  not a DB superuser reading production data by default
```

**Tenant isolation** does not magically appear just because a role is named `orders_readonly`. If one credential spans all tenants, the DB still requires row-level security, schema isolation, object authorization, or equivalent controls. Workloads reading secrets must know **which resources they may query**, not rely solely on secret paths.

### 19.3. Zero-Disruption Credential Rotation

When migrating from static DB credentials to dynamic credentials:

1. Prepare least-privilege readonly/write roles.
2. Configure the secret manager to mint **short-lived** credentials via trusted identity.
3. Update app pools to refresh credentials ahead of expiry; review session reuse.
4. Canary a slice of traffic, verifying new connections and actual DB privileges.
5. Remove the static root password from apps once all consumers migrate.
6. Verify **old credentials fail login**, revoke privileges, and scrub copies from CI/config.

If a backend lacks dynamic users or reliable revocation, you can still use **rotated static credentials/dual users** with strict IAM; never label systems "dynamic" in docs while DBs use fixed passwords.

### 19.4. Secret Manager Outage at Peak Load

Existing pooled connections may keep running, yet new connections fail if apps must fetch credentials during a vault outage. Choose policies accordingly:

- Cache valid unexpired leases and configure retries with backoff.
- Limit concurrency so pods do not stampede the vault upon recovery.
- Never fall back to credentials from old build files as a "permanent" secret workaround.
- Monitor connection failures, lease expirations, vault latency, and auth errors.
- Distinguish transient outages from credentials revoked due to compromise.

No universal HA recipe fits all setups: verify behavior across your secret manager, database, and session lifetimes.

## 20. Case Study: Webhook Secret Leaked in Logs and Incomplete Rotation

A service uses an HMAC key to sign partner webhooks. The secret lives in a vault, yet middleware logs full HTTP headers and request metadata. Investigation discovers the **HMAC secret appearing in a worker's debug logs**.

### 20.1. Initial Assessment

- Vault encryption at rest **was not broken**, yet the secret leaked via runtime logs.
- Unauthorized parties holding the secret can **forge valid MACs**.
- If webhooks lack timestamps/message IDs/replay protection, attackers can **replay** old messages even without crafting new ones.
- Merely deleting logs does not prove attackers lack copies.

### 20.2. Remediation Workflow

1. Restrict log access and preserve forensic evidence per policy.
2. Scope affected **partners, secret IDs/versions, time windows, and workloads**.
3. Generate a new HMAC key, distribute it securely to verifiers, and confirm both sides handle the new version.
4. Switch the producer to the new key; monitor partner verification errors.
5. Distrust and revoke the old key **at verifiers** after a risk-appropriate transition window; for severe compromises, cut off immediately per incident plans despite brief errors.
6. Fix logging middleware, add negative tests preventing secret logs, and update redaction rules.
7. Audit messages accepted during the exposure window, replay/idempotency protections, and resulting business actions.

**Updating the secret in the vault while verifiers still accept the old HMAC key does not complete revocation.**

### 20.3. Scope Lesson

If all partners share one HMAC secret, every partner must rotate together. If each partner has its own key, the blast radius shrinks. **Key/secret separation by purpose and partner** must be designed upfront.

## 21. Auditing, Inventory, and Monitoring

A secret manager must answer:

**"Which principal read/wrote which secret version, when, via what path, and why was it permitted?"**

Most systems audit **read attempts, writes, policy edits, and lease issue/renew/revoke**. However, the secret manager cannot automatically observe every **post-retrieval usage**. Correlate **vault access events** with **backend operation events**.

### 21.1. Illustrative Audit Event

```json
{
  "eventType": "SECRET_ACCESS",
  "timestamp": "2026-11-28T09:15:30Z",
  "callerIdentity": "workload/orders-reader-prod",
  "secretId": "production/orders/db/readonly",
  "requestedVersion": "CURRENT",
  "resolvedVersion": "v15",
  "operation": "READ",
  "policyId": "orders-secrets-v3",
  "decision": "ALLOW",
  "requestId": "req-7021",
  "result": "SUCCESS",
  "secretValueLogged": false
}
```

Never log secret values, bearer tokens, DB passwords, raw HMAC keys, private PEMs, or refresh tokens in audits. Even secret IDs and tenant metadata can be sensitive; enforce tight IAM/retention on audit stores.

### 21.2. Signals to Monitor

| Signal | Risk or Question |
|---|---|
| Abnormal spike in secret reads | Credential exfiltration or infinite workload retry loops |
| Unknown principal reading prod secrets | Misconfigured policy or compromised identity |
| CI accounts reading secrets outside deploy windows | Bypassed pipeline controls |
| Many new leases with few renewals/revocations | Backend leaks/orphan credentials, overload |
| Rotation pending too long | Consumers/backends stalled or broken workflow |
| Consumers still using old credentials | Stale caches/versions, incomplete revocation |
| Secret version changed without change ticket | Unauthorized admin action or automation drift |
| Rising vault `AccessDenied` / latency | Misconfiguration, outage, quota exhaustion |
| Secret data appearing in logs/artifacts | Runtime leak, missing redaction |
| Spike in vault-backend KMS `Unwrap`/`Decrypt` | KEK privilege risk, backend workload abuse |
| Untested backups/restores | Risk of unrecoverable failure or reverting to stale credentials |

### 21.3. Inventory Metadata

A secret inventory can record:

| Group | Appropriate Fields |
|---|---|
| Identity | Secret ID/path, version, backend type |
| Ownership | Owner service, environment, tenant/purpose |
| Provenance | Generated/imported/partner-supplied, `createdAt`, source |
| Lifecycle | Current/pending/previous, rotation status, expiry/lease |
| Consumption | Workloads/roles, dependent jobs, last observed read |
| Protection | Storage encryption/key reference, policy version, audit requirements |
| Recovery | Backup/DR reference, restore test date, revocation procedure |

**Secret inventory is not a plaintext copy of all secret values.** Creating an Excel sheet holding every password "for inventory" just builds a prime attack target.

### 21.4. Read Counts Alone Can Mislead

An app caching a secret for 30 minutes can run millions of database queries while generating only a few vault read events. An attacker compromising the app can abuse cached credentials **without triggering new vault reads**. Correlate vault access logs with **backend auth logs, query audits, and workload telemetry** during investigations.

## 22. Incident Response When a Secret May Be Exposed

When a secret turns up in source, logs, a compromised host, or a misconfigured policy, prioritize **containment and backend revocation**—never merely moving the value into a vault.

```mermaid
flowchart TD
    DETECT["Leak / anomalous access detected"] --> SCOPE["Identify secret ID/version, principal, backend, timeframe"]
    SCOPE --> CONTAIN["Restrict permissions, isolate workload/logs"]
    CONTAIN --> TYPE{"Secret type and revocation mechanism?"}
    TYPE -->|"DB/API credential"| REVOKE["Mint replacement credential, revoke at backend"]
    TYPE -->|"HMAC/signing private key"| TRUST["Rotate key/trust, assess issued MACs/signatures"]
    TYPE -->|"KEK/DEK"| CRYPTO["Assess ciphertexts/DEKs/rewrap/re-encrypt"]
    REVOKE --> DEP["Update consumers, caches, sidecars/CI"]
    TRUST --> DEP
    CRYPTO --> DEP
    DEP --> VERIFY["Negative tests: old credential/key no longer trusted"]
    VERIFY --> REVIEW["Audit, root cause, and policy improvements"]
```

### 22.1. Step 1 — Scope Impact

- Which service, tenant, and environment own the secret?
- Which **versions** leaked? Are they in backups/images/logs?
- What privileges does the target backend grant? Is the credential still valid?
- Who read the secret, and is audit coverage complete?
- Must any dependent tokens/secrets rotate too?

Never assume "nobody used the secret" simply because the vault shows no odd reads; attackers may have pulled copies from logs or runtimes.

### 22.2. Step 2 — Stop Continued Usage

- Revoke IAM/sessions for compromised principals.
- Disable credentials at the **backend** if feasible, prioritizing credential replacement to sustain service per risk.
- For HMAC/signing keys, stop trusting old keys at verifiers/trust registries when compromised and policy demands.
- For DEKs/KEKs, evaluate encrypted data and all material copies; changing aliases or key policies **does not revoke exposed plaintext**.
- Control and preserve logs/forensic artifacts without creating more secret copies.

### 22.3. Step 3 — Replace Secrets and Roll Out

Generate **independent new values**, assign tight permissions, rotate across backends/consumers, and confirm all instances use the new version. Never reuse a compromised secret under a different name.

If the leaked secret was a **refresh token, OAuth client secret, or certificate private key**, review provider revocation/token-invalidation mechanics, trust distribution, and session lifetimes.

### 22.4. Step 4 — Verify Remediation

An incident is incomplete if:

- The vault shows v2 `CURRENT` while the backend/API still accepts v1.
- App pods still hold v1 in env vars/cached files and keep authenticating.
- CI artifacts/container images still contain the secret.
- Another role retains read rights to the revoked secret.
- Verifiers still trust a compromised signing key when policy requires distrusting it.

Measure **effective revocation**, not merely label state inside the secret manager.

### 22.5. Recovering from Accidental Access Loss

Never grant `read-all-secrets` to workloads just to clear `AccessDenied` errors. Check exact principals, paths, policy versions, identity assertions, TTLs, environments, and secret states. For emergency reads, use **approved, time-bounded, audited break-glass**—never create permanent master tokens for troubleshooting.

## 23. Secret Manager Operational Runbook

A runbook should map **create → access → rotate → revoke → recover** with clear owners.

### Phase A — Register and Classify

1. Identify secret type, owner, purpose, environment, tenant, and target backend.
2. Evaluate **eliminating static secrets** via workload identity, dynamic credentials, or KMS/HSM key handles.
3. Assign secret ID/namespace, rotation policy, versioning, retention, and auditing.
4. Define who holds **create/read/update/delete/rotate** permissions and who approves.
5. Confirm secrets do not sit in repositories, images, logs, or shared configs before onboarding.

### Phase B — Provision and Deliver

6. Generate secrets/credentials from proper entropy sources; never promote tutorial defaults to production.
7. Configure encryption at rest/KMS integration per provider, TLS, and access policies.
8. Grant permissions via workload identity or scoped principals, avoiding wildcards.
9. Choose delivery pattern (API, agent/file, env) and memory/log controls.
10. Test using the **exact runtime identity** and minimal backend permissions.
11. Run negative tests: other workloads/tenants and unauthorized operations must fail.

### Phase C — Routine Operations

12. Monitor secret reads, lease issuance, refreshes, expirations, and backend errors.
13. Audit rotation schedules, consumer version mappings, and secret inventory.
14. Reconcile vault privileges against **backend credential privileges**.
15. Maintain DR/restore tests and verify consistency across multi-region replication.
16. When personnel or apps decommission, revoke grants, leases, and dependent credentials.

### Phase D — Rotate

17. Plan old/new versions, backend capabilities, consumer impact, and rollback criteria.
18. Generate/issue the new credential; verify the real backend accepts it with proper permissions.
19. Promote/roll out the new version via controlled workflows; track refreshes/restarts.
20. **Revoke the old credential at the backend** and confirm rejection.
21. Retire old versions/caches per retention and update audits/inventory.

### Phase E — Emergency, Recovery, or Decommission

22. On leak: contain, replace credentials, and investigate impact scope.
23. On outage: use valid caches per policy, shed load, or invoke DR; never blindly open permissions.
24. On decommission: retire/revoke secrets, check dependents/backups, and handle historical data.
25. Report status: active state, unresolved exceptions, owners, evidence, and next action milestones.

### 23.1. Definition of Done for Rotation

Never mark rotation complete just because v2 exists. Confirm:

- **Vault `CURRENT` version** is updated.
- **Backend accepts v2** with proper permissions.
- **Consumers use v2** per rollout targets.
- **Backend rejects v1** (outside approved time-bounded grace windows).
- Caches/agents/files/CI jobs hold no stale v1 outside allowed windows.
- Audits, tests, and inventory updates are complete.

### 23.2. Definition of Done for Revocation

Effective revocation depends on **secret type**. Database credentials may require killing open sessions; tokens may stay valid until expiry if backends lack immediate revocation; leaked private keys can still be used externally; HMAC verifiers may accept old keys until updated.

Document **limitations against instant revocation** explicitly instead of claiming "secured" based solely on a vault HTTP 200.

## 24. Anti-Patterns: Using a Secret Manager Yet Still Exposing Secrets

| Anti-Pattern | Risk | Improvement |
|---|---|---|
| Hardcoding master vault token in source to fetch other secrets | Bootstrap secret remains hardcoded | Workload identity, federation, scoped identity tokens |
| Granting read-all because vault encrypts at rest | Compromised workload reads every secret | Least privilege by secret ID, principal, purpose, tenant |
| Putting API keys in Dockerfile/build args and deleting later | Secrets persist in layers/build caches/artifacts | Runtime retrieval or protected build secrets; keep out of images |
| Using env vars and claiming zero leak risk | Exposed via logs, dumps, child processes | Restrict runtime access; consider API/agent patterns |
| Calling Base64 in Kubernetes Secrets "encryption" | Confuses encoding with encryption | Verify encryption at rest, RBAC, node/etcd access |
| Leaving mounted secret files world-readable | Unrelated processes read credentials | File ownership/permissions, namespace and workload isolation |
| Logging secret objects to debug | Leaks plaintext into monitoring | Redact and log non-secret metadata only |
| Issuing DB root passwords to every microservice | Vault scoping fails to limit backend damage | Dynamic scoped credentials or separate DB users |
| Taking secret paths from clients and reading as admin | IDOR / cross-tenant exposure | Derive paths from server-side identity/authorization |
| Updating password in vault without updating backend | Attackers continue using old password | Coordinated rotation and verified rejection of old credentials |
| Setting `expiresAt` without backend revocation | Credential remains active | Revoke/expire at backend; verify open sessions |
| Caching secrets indefinitely for vault outages | Stale secrets persist and resist revocation | TTLs, versioning, cache invalidation, policy-based fail-closed |
| All pods refreshing simultaneously | Thundering herd / quota spikes | Jitter, backoff, rate limits, coordinated refreshes |
| Rolling back to a compromised token | Attacker holds a valid credential again | Mint a fresh credential and revoke the old token |
| Giving secret manager read rights to raw HSM KEKs | Breaks non-exportability / widens key boundary | Use KMS/HSM operations via key handles |
| Storing every per-object DEK plaintext in secret manager | Huge blast radius and management overhead | Wrapped DEKs in records with KEKs in KMS/HSM |
| Rotating KEK and claiming DEK/ciphertext changed | Does not fix exposed DEKs | Distinguish rewrap DEK vs. re-encrypt data |
| Revoking vault read without revoking backend credential | Copied credentials remain usable | Revoke at target backend and audit usage |
| Trusting JWKS/public keys from token/client URLs | Attackers hijack trust | Trusted issuer/key registry and algorithm allowlist |
| Sharing one HMAC secret across all partners | One leak compromises every partner | Separate keys by partner/purpose/version |
| Treating CI secret masking as complete protection | Transformed secrets still leak out | Scoped short-lived identities and artifact/log controls |
| Copying vault DB backups without protecting KEK/permissions | Backups become unauthorized secret dumps | DR encryption, IAM, restore policies, auditing |
| Restoring old backup and promoting old secret to `CURRENT` | Accidentally reactivates revoked credentials | Reconcile versions/leases/revocations with source of truth |
| Inspecting only vault read logs to rule out abuse | Cached/leaked secrets work outside the vault | Correlate backend auth/usage and host telemetry |
| Letting admins update secrets without audits/approvals | Untraceable unauthorized edits | SoD, versioning, immutable audit events |
| Granting wildcard permissions when `AccessDenied` occurs | Expands blast radius | Fix specific principal/path/action via change approval |
| Deleting secrets without checking dependencies | Apps/backups lose needed credentials | Inventory consumers/retention; follow decommission plans |

## 25. Secure Secret Manager Deployment Checklist

**A. Classification and Architecture**

- [ ] Classified static credentials, dynamic credentials, API tokens, HMAC keys, private keys, KEKs/DEKs, and public metadata.
- [ ] Identified **which secrets require plaintext reads** versus **KMS/HSM key handles** or workload identities.
- [ ] Documented owners, purposes, environments, tenants, backends, consumers, and rotation policies.
- [ ] Threat-modeled vault admins, compromised workloads, logs, backups, and KMS/KEKs.
- [ ] Avoided placing raw master keys requiring non-exportability inside a secret manager.

**B. Storage and Access Protection**

- [ ] Secrets encrypted at rest per design/provider, with KEKs/key references properly protected.
- [ ] TLS and endpoint authenticity enforced; certificate verification never disabled.
- [ ] Workload identity/short-lived tokens replace hardcoded vault passwords wherever feasible.
- [ ] Permissions scoped by principal, secret ID, action, tenant, purpose, and environment.
- [ ] Backend credentials tightly scoped—no DB superusers hiding behind narrow vault policies.
- [ ] Key admin, rotation operator, workload, and auditor duties separated.
- [ ] Secret-free auditing with independent access controls over audit reads/edits.

**C. Delivery and Runtime**

- [ ] Selected API/sidecar/file/env pattern with documented risks mitigated.
- [ ] Zero secrets in source, unremediated Git history, container images, CI logs, or support tickets.
- [ ] File mounts, environments, process credentials, and memory dumps protected per threat model.
- [ ] Apps handle refreshing/reloading connection pools or tokens on version changes.
- [ ] Caches enforce TTLs/expirations/invalidation and never reuse compromised secrets.
- [ ] Negative tests from unauthorized principals/tenants fail properly.

**D. Rotation and Dynamic Leases**

- [ ] Version creation controlled; real backends verified to accept new credentials with exact permissions.
- [ ] Accounted for backend dual-credential overlap support vs. maintenance windows.
- [ ] Lease issuance/renewal/revocation and TTLs align with target backend capabilities.
- [ ] Consumers/regions/pods cut over cleanly, confirmed by metrics showing active versions.
- [ ] Old credentials rejected by backends or bounded within controlled grace periods.
- [ ] Version/epoch/CAS or conflict detection handles concurrent rotations.
- [ ] Stale caches, files/env vars, and obsolete versions cleaned up properly.

**E. DR, Incident Response, and Lifecycle**

- [ ] Vault availability, backup, restore, and KMS key-hierarchy plans designed.
- [ ] Restore tests confirm revoked secrets and broadened privileges do not resurrect.
- [ ] Incident runbooks exist for raw secrets appearing in logs/repositories/hosts.
- [ ] Private-key/DEK/KEK leaks trigger proper crypto rotation/trust/migration, not mere vault label edits.
- [ ] Break-glass access enforces authority, narrow scope, TTL, auditing, and post-use revocation.
- [ ] Secret inventory tracks owners, versions, expirations, consumers, audits, and backend dependencies.
- [ ] Before destroying secrets, verify no active workloads, backups, or ciphertexts still depend on them.

## 26. Self-Check Questions

**1. Do secret managers provide the same functions as KMS/HSMs?**  
Not entirely. Secret managers primarily **store and deliver secret values**, whereas KMS/HSMs govern key objects and execute cryptographic operations per capability. They complement each other; KMS/HSMs are usually preferable for **non-exportable keys**.

**2. If a password is stored encrypted at rest inside a vault, is it guaranteed safe?**  
Not yet. Authorized principals still read plaintext; risks remain from IAM errors, compromised endpoints, log/memory leaks, overly broad backend privileges, and incomplete rotation.

**3. Why avoid putting a vault master password inside the app to fetch other passwords?**  
Because that creates a **bootstrap secret** vulnerable to the same leaks as the original passwords. Prefer workload identity/short-lived federation and scoped authorization.

**4. How does a dynamic credential differ from a static password carrying a TTL field?**  
Dynamic credentials are **minted and lease-enforced at the backend** with designed renewal/revocation. A TTL field in metadata does not make a backend stop accepting a static password.

**5. If a secret manager sets `expiresAt` in 15 minutes, do open database connections close automatically then?**  
Not necessarily. Behavior depends on backend/session/revocation semantics; verify how existing connections terminate.

**6. When rotating a database password, is updating v2 in the secret manager enough?**  
No. You must update/provision the credential in the database, roll consumers, verify new connections, revoke the old password, and confirm the backend rejects old credentials.

**7. Is a KMS key ID a secret that must be hidden like a raw KEK?**  
Usually key IDs/handles are **references**, not key material. Metadata may still warrant read restrictions; actual key material must be protected separately.

**8. Should apps fetch raw private keys from a vault to sign JWTs if an HSM `Sign` API is available?**  
Usually not by default. For private keys needing non-exportability, **signing via HSM/KMS** avoids copying raw keys; still validate request purpose/claims and `Sign` authorization.

**9. If a backend accepts both v1 and v2 simultaneously, when is rotation complete?**  
Once consumers switch to v2 and **v1 is revoked/rejected by the backend**, outside a planned bounded overlap window. Changing vault labels alone is insufficient.

**10. Why can reading secrets from client-supplied paths cause IDOR?**  
Because a backend holding broad vault rights can fetch another tenant's secret if it fails to **bind tenant/resource ownership** before selecting the path.

**11. How long should secrets be cached?**  
There is no universal number. Base TTLs on sensitivity, backend lease expiry, availability, refresh/revocation mechanics, and threat models. Never cache past valid lifetimes or reuse compromised secrets.

**12. Does Base64-encoding a Kubernetes Secret mean it is encrypted at rest?**  
No. Base64 is encoding. Verify etcd encryption at rest, RBAC, node permissions, and injection controls.

**13. Does a secret manager see every time an app uses an API token after fetching it?**  
Usually no. It logs **read events**, not backend API calls. Correlate backend logs/telemetry during investigations.

**14. If an app caches a leaked token, should a vault outage permit continuing to use that cache to avoid downtime?**  
No. Once a secret is confirmed compromised, prioritize containment/revocation per policy rather than reusing cached bytes.

**15. Can an HMAC key from a vault be used "verify-only" by a verifier like an Ed25519 public key?**  
Not if the verifier holds the **raw HMAC key**, since raw bytes allow generating MACs. HSM/KMS APIs can separate `GenerateMac`/`VerifyMac`, provided provider and distribution enforce it.

**16. Does rotating the KEK protecting a secret manager automatically change all database passwords?**  
No. KEK rotation updates storage-layer encryption per provider mechanics; backend passwords require separate rotation.

**17. How does rewrapping a DEK differ from re-encrypting a secret?**  
Rewrapping updates the wrapped DEK/KEK reference while secret ciphertext stays intact. Re-encrypting with a new DEK updates both key and data ciphertext plus cryptographic metadata.

**18. Why separate secrets between development and production?**  
So test-environment leaks never grant access to production data, while enabling independent IAM, auditing, and rotation.

**19. Should token values be logged to confirm the app picked up a new version?**  
No. Log **secret ID, version, request ID, and connection status**; logging secret values opens an exfiltration channel.

**20. Once a raw signing key leaks, is deleting the old version from the vault enough?**  
No. Attackers can still use copies outside the vault. Rotate keys/trust, evaluate issued signatures/tokens, and update backends/verifiers per incident response.

**21. Should a vault admin who can edit policies automatically have permission to read every secret?**  
No. Separate administrative and read privileges where supported, paired with SoD, JIT, approvals, and auditing. Where platforms lack that separation, acknowledge the limit and add compensating controls.

**22. Why test secret retrieval using the workload's real role instead of an admin account?**  
Admin test success neither proves the app identity works nor catches overly broad permissions unless negative paths are tested too.

**23. Why might static secrets still be necessary even though dynamic secrets are preferable?**  
Backends or partners may lack dynamic issuance or reliable revocation. In those cases, apply versioning, rotation policies, and tight permissions to curb risk.

**24. A secret manager backup restores cleanly yet promotes revoked v1 back to `CURRENT`. What is the risk?**  
Consumers may fetch **broken old credentials** or—worse—accidentally regain revoked access if backend/identity state also rolled back. Reconcile versions/leases/revocations and run negative tests.

**25. Can a secret manager replace application object authorization?**  
No. The vault checks who may read secrets; the backend/app must still decide whether callers have access to **specific records or transactions**.

## 27. Quick Glossary and Key Takeaways

| Term | Meaning |
|---|---|
| **Secret manager** | System governing storage, delivery, versioning, rotation, and auditing of secrets per policy |
| **Secret value** | Confidential value such as password, API token, HMAC key, or private key |
| **Secret ID/path** | Lookup identifier; not equivalent to the plaintext secret |
| **Workload identity** | Platform- or IdP-authenticated identity of an app/instance/pod |
| **Bootstrap problem** | How to obtain initial secret-read rights without hardcoding a root secret |
| **Static secret** | Longer-lived credential/secret requiring coordinated manual/automated rotation |
| **Dynamic credential** | On-demand issued credential carrying narrow privileges and TTL |
| **Lease** | Issued credential/grant carrying ID, expiry, and renew/revoke semantics |
| **Version/alias** | Immutable versioned value vs. label pointing to the current version |
| **Rotation** | Replacing secrets, updating backends/consumers, and retiring old credentials properly |
| **Revocation** | Invalidating credential/key usage at backends/verifiers |
| **Cache TTL** | Policy-defined runtime secret retention window; distinct from backend expiry |
| **KEK / DEK** | Key-wrapping key / data- or secret-encrypting key |
| **Envelope encryption** | Encrypting secrets/data with DEKs and wrapping DEKs under KEKs |
| **KMS/HSM** | Service/hardware managing keys, operations, and key-material protection boundaries |
| **Non-exportable** | Design attribute blocking/restricting raw key export; does not eliminate API misuse |
| **Audit event** | Metadata evidence of action, identity, version, timestamp, and outcome |
| **Secret exfiltration** | Unauthorized copying of secrets outside permitted scopes |
| **Break-glass** | Emergency access under approvals, narrow scope, TTL, and auditing |
| **Backend effective permission** | Actual privileges granted by a secret/credential at the target system |

**Secret managers remove secrets from source code and static configurations while centralizing access control, versioning, rotation, and auditing—yet they do not eliminate risk once a workload is permitted to read plaintext secrets.** End-to-end protection demands **workload identity, least privilege, backend authorization, encryption at rest/in transit, runtime hygiene, and effective revocation**.

Within the key management lifecycle of **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, draw a crisp boundary: **database passwords, API tokens, and HMAC secrets fit secret managers; root KEKs and private signing keys requiring non-exportability generally belong in KMS/HSM accessed via key handles**. For envelope encryption, keep **wrapped DEKs + key IDs** alongside ciphertexts rather than distributing raw DEKs across applications.

Finally, **successful rotation is not merely creating a new version in a vault**—it means the backend accepts the new credential, all consumers migrate cleanly, old credentials stop working per policy, and evidence is auditable. During incidents, prioritize **halting spread, revoking at backends, replacing secrets, updating trust/consumers, and investigating logs**, rather than merely deleting a vault entry. A strong secret management system maintains **minimal privilege scopes, sound recoverability, explicit lifecycle states, and honest audit trails from creation through revocation and destruction**.
