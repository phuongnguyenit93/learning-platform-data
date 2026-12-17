# Failing Securely When the Secret Provider Fails

A platform can apply least privilege, data encryption, and centralized secret management yet still suffer a severe security incident when the **secret provider** (the system issuing, storing, or managing secret lifecycles) becomes unavailable. Certain failure branches are especially hazardous: applications falling back to hardcoded passwords to keep connecting to databases, skipping TLS certificate verification, saving sensitive data in plaintext when KMS cannot encrypt, keeping revoked tokens alive indefinitely, or switching to broad administrative accounts because normal credentials expired.

**Failing securely when the secret provider fails** means preserving security invariants when secrets cannot be fetched, verified, renewed, decrypted, rotated, or revoked through normal paths. It does not mean “every service halts immediately” or “every request returns an error”: some operations may continue **using valid, verified, policy-permitted cryptographic material and privileges already held**; operations unable to guarantee those conditions must be denied, held, or shifted to a safe degraded mode.

This lesson belongs to the **Case study secrets** chapter of the **Security Design – Secure Design Principles** module. It applies **least privilege**, **secure defaults**, **defense in depth**, **fail-secure error handling**, **trust boundary** identification, **attack surface reduction**, and evidence-based pre-deployment architectural review.

> “The provider is down” is never proof that a caller may skip a security step. Losing a dependency may reduce feature availability, yet must never create new privileges, weaken encryption, extend secret validity against policy, or corrupt audit outcomes.

**Running case study:** a multi-tenant online learning platform comprising Learning API, Billing Service, Report Export Worker, Notification Service, and databases. Workloads obtain database credentials from a secret manager, call KMS to encrypt exported data, use certificates or tokens for service-to-service communication, and use API keys to send notifications through an external provider. All examples, IDs, and durations here are strictly illustrative.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish secret managers, KMS, certificate authorities, token issuers, and credential brokers, recognizing their distinct failure modes.
2. Explain **fail secure**, fail-closed, fail-open, degraded mode, availability, and recoverability in the context of secrets.
3. Inventory assets, trust boundaries, and secret-dependent operations in a multi-service architecture.
4. Design security invariants covering validity, scope, expiry, revocation, and secret protection.
5. Decide when cached credentials, already-established connections, or legacy decryption capabilities remain safe to use.
6. Prevent fallbacks to hardcoded credentials, wildcard IAM, disabled TLS verification, or plaintext storage.
7. Analyze identity bootstrap, secret leases, rotation, caching, multi-region failover, and revocation rights.
8. Handle timeouts, partial successes, provider errors, and unknown outcomes with safe retries/circuit breakers.
9. Build secret-free audits, metrics, health signals, and recovery runbooks.
10. Verify via E2E, fault injection, canary, and rollback tests that no unauthorized actions arise when providers fail.

## 2. System Context and Secret-Management Components

The phrase “secret provider” is used broadly, yet each system class has distinct **semantics** and failure modes.

| Component | Primary service | Example assets | Notable failures |
|---|---|---|---|
| Secret manager | Stores and distributes secret values per policy | DB passwords, partner API keys | Get-secret timeouts, stale versions, access denied |
| Dynamic credential broker | Issues time-bound leased credentials | Temporary DB roles/passwords | Unable to issue/renew/revoke leases |
| KMS | Performs key operations and enforces key policies | Data encryption key wrapping, decrypt | Encrypt/Decrypt denied/unavailable |
| HSM | Executes or protects key operations per trust model | Private signing keys | Device unavailable, quorum issues |
| Certificate authority/PKI | Issues and manages certificates | mTLS certificates | Issuance/renewal/revocation status unavailable |
| Identity/token service | Issues and validates identities/tokens | Workload tokens, signing keys/JWKS | Token exchange/refresh unavailable |
| Workload identity platform | Attests workload identity | Service accounts, attestation | Metadata/attestation/issuer failure |
| Config/feature-flag system | Delivers security-relevant config and policies | Secret references, endpoints, trust roots | Stale config, insecure fallbacks |

**Never lump every failure into “Vault is down” and apply one blanket workaround.** A legitimately fetched, unexpired secret differs from an inability to verify a peer; KMS failing to decrypt differs from a CA pausing new certificate issuance.

### 2.1. How Secrets, Keys, and Credentials Differ

- **Secret:** information requiring confidentiality, such as API keys, passwords, or bearer tokens.
- **Cryptographic key:** material used for encryption, decryption, signing, or verification; some are private, public, or confined inside HSM/KMS.
- **Credential:** evidence used to authenticate or obtain privileges, potentially containing secrets, certificates, tokens, or keys.
- **Lease:** time-limited grant of authority or credentials with renewal conditions.
- **Secret reference:** address/ID pointing to a secret, not the secret content itself.
- **Key version:** identifier for a key generation; a system may need older versions to decrypt while encrypting with the current one.

A key named in KMS does not guarantee every operation makes a network call to KMS; envelope encryption may hold temporary data keys in memory. Caching and lifetime policies must be explicit.

## 3. Case Study: Secret Retrieval and Usage Flows

~~~mermaid
flowchart LR
    U[Admin tenant A] --> G[API Gateway]
    G --> R[Report API]
    R --> P[Policy Service]
    R --> D[(Command DB + Outbox)]
    D --> Q[(Queue)]
    Q --> W[Export Worker]
    W --> LD[(Learning Database)]
    W --> K[KMS / Key Policy]
    W --> O[(Private Object Storage)]
    W --> N[Notification Service]
    N --> X[External Email Provider]
    R --> S[Secret Manager]
    W --> S
    N --> S
    R --> A[(Audit Pipeline)]
    W --> A
    S -.-> I[Workload Identity Authority]
    K -.-> I
~~~

### 3.1. Hypothetical Happy Path

1. Report API boots with an attested workload identity, receiving credentials solely for required resources.
2. Tenant A's user requests a report export, authenticated and authorized by action/course/resource.
3. Report API commits the command/outbox and the worker picks up a valid command.
4. The worker fetches or uses a valid database credential scoped to a **tenant-restricted reporting view**.
5. The worker builds a report containing only approved fields.
6. The file is encrypted and placed in private object storage per policy; KMS operations are authenticated/authorized.
7. Notification Service uses a scoped API key to send a notice without sending raw reports unnecessarily.
8. Audits record initiator, executor, security outcome, and durable state.

### 3.2. Central Fault Path

While jobs are running, Secret Manager and KMS suffer an outage. Some workers already hold valid DB credentials; newly booted workers lack credentials. A rotated API key has not reached Notification Service. Users keep sending requests. **The design must choose precisely which functions continue, which pause, and which data must never be processed with weaker protections.**

## 4. Asset Inventory and Accountable Owners

| Asset ID | Asset | Illustrative owner | Protection objective |
|---|---|---|---|
| SEC-01 | Workload identity/attestation | Platform/IAM | Unforgeable authentication |
| SEC-02 | Dynamic DB credential | Data Platform | Secrecy, scoped rights, bounded lifetime |
| SEC-03 | Partner API key | Notification/Integration | Secrecy, right recipient/scope, rotation |
| SEC-04 | KMS keys and key policies | Security/Platform | Integrity, confidentiality, reasonable availability |
| SEC-05 | Wrapped data keys | Export Platform | Used solely for right object/purpose |
| SEC-06 | mTLS private keys/certificates | Platform Identity | Secrecy, peer validation, expiry |
| SEC-07 | Secret references/configs | Service owner | Integrity, no cross-environment mispointing |
| SEC-08 | In-memory secret caches | Runtime owner | Leak prevention, accurate lifetime |
| SEC-09 | Rotation/lease metadata | Secret Platform | Freshness, revocation, auditing |
| SEC-10 | Progress records and export files | Learning Data Owner | Confidentiality, integrity, privacy |
| SEC-11 | IAM roles, access policies | Security owner | No unauthorized privilege expansion |
| SEC-12 | Audit/security events | Security Operations | Completeness, accurate semantics, zero leaks |
| SEC-13 | Backup/recovery keys | DR/Platform | Recoverability and bounded authority |
| SEC-14 | CI/CD identities and artifacts | Build/Release owner | No injected credentials or bad code |

Asset inventories must contain zero real passwords, tokens, or private keys—only references, owners, classifications, purposes, rotation policies, and sources. **The inventory itself is an asset** because exposing topology and secret references aids attackers.

### 4.1. Commonly Forgotten Secret Copies

Secrets can turn up in process environments, heap memory, container startup scripts, CI job variables, config snapshots, crash dumps, shell history, debug logs, support bundles, or backups. Protecting the secret provider while leaving plaintext copies in those places remains insecure.

## 5. Relevant Trust Boundaries

| Boundary | Data/authority crossing | Required control |
|---|---|---|
| CI/CD → Runtime | Deployment identity, secret reference | Release approval, provenance, scoped IAM |
| Workload → Identity Authority | Identity proof | Attestation, issuer/audience validation |
| Workload → Secret Manager | Secret reference and permissions | Workload AuthN, policies, TLS peer validation |
| Workload → KMS | Key operation, encryption context | Action/key/resource authorization |
| Secret Manager → Workload memory | Secret material | Minimize copies, expiry, memory exposure |
| Application → Database | DB credential and queries | Scoped DB role, tenant filters, TLS |
| Worker → Object Storage | Sensitive files, encryption metadata | Private policy, encryption, TTL |
| Notification → External provider | API key and recipient | Scoped outbound auth, data minimization |
| Service → Telemetry | Error/secret metadata | Redaction, access controls, retention |
| Control Plane → Policy | IAM/key/lease configs | Separation of duties, audit/drift detection |
| Region A → Region B | Secret replication/failover | Trust, freshness, residency, key scope |

**Never increase implicit trust** merely because Secret Manager and Workloads share a VPC or cloud account. Peer authentication, path-level read rights, action/key policies, and environment separation remain mandatory.

## 6. Defining Secure-Failure Invariants

| ID | Invariant | Violation indicator |
|---|---|---|
| FS-01 | Workloads obtain no secrets before identity/policy verification | Anonymous/admin fallback |
| FS-02 | Secrets never used past expiry/revocation contracts | Infinite cache, expired tokens |
| FS-03 | Never switch to broader credentials when providers fail | Root DB password, wildcard IAM |
| FS-04 | Never write sensitive data in plaintext when encryption is mandatory | Disabling encryption on KMS failure |
| FS-05 | Never disable TLS peer/cert verification to recover | `insecureSkipVerify` or trust-all |
| FS-06 | Tenant/resource isolation remains intact | Using shared DB admin to read all tenants |
| FS-07 | Never create sensitive objects/exports lacking required protections | Public or unencrypted files |
| FS-08 | Never report completed if commit/encryption failed | API 200 for unsafe objects |
| FS-09 | Retries never alter actor, scope, purpose, or idempotency | Duplicate jobs, escalated secrets |
| FS-10 | Rotation/revocation enforced per freshness policy | Revoked tokens used indefinitely |
| FS-11 | Errors leak no secrets via responses, logs, traces, or DLQs | Debug outputs returning secret values |
| FS-12 | Failure/degraded states detected and audited accurately | Dead collector still reporting healthy |
| FS-13 | Recovery never restores invalidated secrets/policies | Restoring stale credentials |
| FS-14 | Every secret used strictly for its audience, environment, and action | Staging keys reaching production |
| FS-15 | Systems continue only functions whose safety prerequisites hold independently | Exports running without encryption |
| FS-16 | Operators cannot unilaterally alter policies or disable audits without evidence | Uncontrolled break-glass |

### 6.1. Invariants Must Be Verified at Outcomes

For example, FS-04 cannot be proven just by reading code calling KMS. Inject a KMS fault, inspect **the real object, encryption metadata, downloadability, and final contents**, and verify the worker used no alternate write path.

### 6.2. State a Secret's Security Contract Explicitly

“Credential still usable” must be defined by **credential expiry, revocation semantics, policy freshness, service identity, purpose, and degraded-mode duration limits**, not by a connection happening to succeed.

## 7. Fail-Closed, Fail-Secure, and Safe Degradation

### 7.1. Fail-Closed on Sensitive Actions

If identity cannot be verified to fetch a secret or data cannot be encrypted per policy, actions depending on those conditions must **DENY/HOLD**. Never assume availability outranks every security prerequisite.

### 7.2. Safe Degradation

Features independent of the failed secret—such as viewing an approved public catalog—can continue while report exports pause. A service with an already-established valid DB connection may run bounded scoped queries per policy, accounting for expiry/revocation and restricting new effects.

### 7.3. Do Not Apply One Label to Every Flow

| Feature | Failing dependency | Expected behavior |
|---|---|---|
| Create PII-bearing export | KMS Encrypt unavailable | Never produce plaintext exports; HOLD/FAIL safely |
| Worker opening new DB connection | Credential broker down, no valid credential | Never fall back to root |
| Worker holding valid open connection | Secret provider briefly offline | May continue within allowed scope and lifetime |
| Issue login tokens | Signing service/key unavailable | Never issue unsigned tokens |
| Verify tokens with valid public keys | Key-fetch endpoint down | Use trusted key cache only if freshness/revocation policies allow |
| Send optional notification email | Partner key unavailable | Queue for waiting; never log or swap in foreign keys |
| Read public content | DB credential unaffected | Continue if no security dependency was lost |
| Restore encrypted backup | KMS Decrypt unavailable | Hold backup, report recovery degraded; never strip encryption |
| Rotate API key | Provider timeout | `UNKNOWN`/`RECONCILE`; never overwrite state by guessing |
| Change admin role | Mandatory audit durable sink down | Continue only if contract-compliant durable evidence holds |

These choices are **analytical examples**. Production systems require policy and risk-owner sign-off, especially where physical safety or critical domain rules apply.

## 8. Distinguishing Failures in Reading, Using, and Revoking Secrets

Secret providers can fail across distinct phases:

1. **Issue/Read:** workload cannot obtain a new secret.
2. **Renew:** unable to renew credentials/tokens/leases.
3. **Use:** secret is held, yet the resource rejects it or connections fail.
4. **Rotate:** uncertain which version is active.
5. **Revoke:** revocation sent, yet effective enforcement is unproven.
6. **Delete/Expire:** uncertain whether secrets/copies were purged.
7. **Audit:** access or change events go unrecorded.
8. **Recover:** policies/keys restored while runtime retains old references/versions.

A `GetSecret` timeout differs from `PermissionDenied`. Failing to mint a new DB credential differs from the DB severing existing sessions. Test plans need a **fault taxonomy** rather than one “secret manager down” switch.

## 9. Classifying Provider Errors and Safe Reactions

| Error | Likely cause | What never to do |
|---|---|---|
| 401/Unauthenticated | Invalid/expired workload identity | Switch to anonymous or shared key |
| 403/PermissionDenied | Policy blocks secret/action | Retry with root/admin identity |
| 404/NotFound | Wrong secret path/version | Pick a similarly named secret from another tenant |
| 429/ResourceExhausted | Quotas/throttling | Retry endlessly or drop rate limits |
| Timeout/Unavailable | Network/service outage | Assume secret was issued/rotated |
| Malformed response | Schema/transport corruption | Parse missing fields as allow |
| Wrong version | Config/rotation skew | Use an old value unboundedly |
| Expired lease | Credential expired | Use stale credential against policy |
| TLS verification failure | Invalid peer or trust chain | Disable certificate validation |
| Policy unknown | Cannot evaluate permissions | Default allow |
| Clock skew | Divergent expiry/not-before | Arbitrarily extend lifetimes |
| Partial success | Rotate/issue committed, ACK lost | Continuously mint duplicate new secrets |
| Region partition | Authoritative source unreachable | Use stale replicas without guards |
| Audit pipeline outage | Events unconfirmed | Log fake success or ignore silently |

### 9.1. Permanent vs. Transient

A 403 normally needs controlled permission fixes, not faster retries. Timeouts/429s can be transient, yet **retrying never turns an unauthorized action into an authorized one**. Preserve deadlines, retry caps, and scopes.

### 9.2. `UNKNOWN` Is a Necessary State

If secret rotation executes and times out, never mark “rotation failed” or spawn additional versions without querying authoritative state. Mark `UNKNOWN`, query the provider upon recovery, and reconcile identities/versions and audits.

## 10. Secret Lifecycle and Caching

A secret may transition through:

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Issued: provider approves
    Requested --> Denied: invalid identity/policy
    Issued --> Active: delivered within scope
    Active --> Renewing: rotation/lease renewal
    Renewing --> Active: valid updated version
    Renewing --> Grace: bounded policy-approved overlap
    Active --> Revoked: explicit revocation
    Active --> Expired: expiry reached
    Grace --> Expired: grace deadline
    Grace --> Revoked: revoke old version
    Expired --> [*]
    Revoked --> [*]
    Denied --> [*]
~~~

This diagram illustrates a conceptual lifecycle; providers vary in exact semantics. A cached credential may hit lease expiry while a DB session stays alive; session controls and revocation must be tested separately.

### 10.1. Benefits of Caching

Caching cuts provider calls, lowers latency, and helps weather brief outages if policy allows reusing **verified, still-valid copies**.

### 10.2. Risks of Caching

- Secret revoked while app remains unaware.
- Stale credentials lingering across instances post-rotation.
- Inconsistent cached versions across regions.
- Cache TTL exceeding secret expiry.
- Plaintext exposure via memory dumps, debugging, or crash dumps.
- Caches shared across tenants/services/environments.
- Corrupt entries not easily purged immediately.
- “Grace periods” turning into permanent exceptions.

### 10.3. Determining Cache TTL

Effective TTL must **never exceed binding limits** from credentials/leases, security policies, and revocation semantics. High-risk secrets requiring stronger freshness may demand live provider checks or shorter sessions; never treat local caches as independent authority.

### 10.4. Bounded Degradation

Permit cached secret reuse only when **source-verified, unexpired, matching audience/action/tenant, violating no mandatory revocation signal, and inside the degraded-mode time budget**. Once the budget expires, halt actions needing that secret; never silently reset timers on process restart.

## 11. Can Valid In-Memory Credentials Keep Running?

There is no blanket “yes” or “no.” Distinguish **secret type, usage mechanism, and revocation requirements**.

### 11.1. Issued Static API Keys

If the key remains valid at the provider, workloads can perform scoped requests per caching policy. However, if rotated/revoked before instances refresh, requests fail or old keys linger too long. Define approved rotation overlap and hard deadlines.

### 11.2. Dynamic Database Credentials

Leased credentials expire and can be revoked on lease end or explicit revoke. Yet **never assume all DB connections drop right at expiry**: behavior depends on DB engines, role/session semantics, and broker mechanics. For sensitive data reads, test open sessions at expiry/revocation.

### 11.3. X.509 Certificates

Certificates carry `notBefore`/`notAfter` and PKI-dependent revocation mechanisms. Services with valid certificates may keep authenticating per policy while checking peer chains/hostnames/identities and revocation freshness as required. Never disable cert verification if CA/OCSP endpoints fail; define risk-based revocation policies.

### 11.4. JWKS / Public-Key Caches

Public keys used to **verify** are not secret plaintext. Using trusted key caches during outages is reasonable if issuer, key ID, freshness, and policy allow; never trust unverified keys or unsigned tokens. Issuer key rotation against stale caches may reject fresh tokens—a deliberate availability trade-off favoring security.

## 12. Bootstrapping Identity: What Fetches the First Secret?

An insecure circular loop often appears: applications need credentials to reach Secret Manager, so they store provider credentials in source code or Docker images.

### 12.1. Sound Bootstrap Model

~~~mermaid
sequenceDiagram
    participant W as Workload
    participant P as Platform Identity
    participant S as Secret Provider
    participant D as Database
    W->>P: Attest workload identity
    P-->>W: Short-lived identity token
    W->>S: Request DB credential (audience/scope)
    S->>S: Verify identity, policy and path
    S-->>W: Scoped leased credential
    W->>D: Connect with TLS + scoped identity
    D-->>W: Authorized query result
~~~

Examples include cloud workload identities, Kubernetes service account tokens with proper issuers/audiences, or suitable attestation schemes. Details depend on infrastructure; the core requirement is **runtime receiving trusted identity proofs**, eliminating hardcoded long-lived admin passwords.

### 12.2. Bootstrap Anti-Patterns

- Committing root secrets into repositories.
- Baking long-lived service-account keys into images.
- Sharing one provider API token across all services.
- Letting any pod/container read any secret path.
- Accepting tenant or environment from unverified headers.
- Disabling TLS peer verification for “internal” traffic.
- Using staging tokens to access production secrets.

### 12.3. When the Identity Authority Also Fails

Inability to fetch fresh identities does not make old identities permanently valid. Designs need explicit contracts for live tokens/certs, expirations, revocations, restarts, and offline verifiers. New startups may fail safely while already-authenticated instances continue within allowed scopes.

## 13. Workload Decision Table by Provider State

| State | Cached secret | Action | Considered outcome |
|---|---|---|---|
| Provider healthy, identity valid | None | Read needed secret | ALLOW if policy permits |
| Provider healthy, workload DENIED | Any | Fetch sensitive secret | DENY; no fallback |
| Brief provider timeout | Valid, scoped, unexpired | Existing low-risk operation | May continue within bounded policy |
| Provider timeout | Missing/expired | New sensitive operation | HOLD/FAIL |
| Provider timeout | Valid, revocation state unknown | Privileged/high-impact action | DENY/HOLD if freshness mandatory |
| KMS Encrypt unavailable | Cannot satisfy encryption | New PII-bearing export | Never write plaintext |
| KMS Decrypt unavailable | Wrapped key unrecoverable | Read encrypted data | Never bypass key controls |
| Cert expired | Old local cert | New mTLS connection | Never use expired cert |
| Rotation ACK lost | Unknown version | Rotate again | Reconcile before retrying |
| Quota exceeded | Existing valid token | Dependency call | Bounded backoff, no privilege widening |
| Secret path points to wrong tenant | Similar name exists | Any | DENY; never substitute similar secret |
| Provider recovered | Stale cache present | New requests | Refresh/revalidate per policy |

### 13.1. Every “May” Has Conditions

Using a valid credential is appropriate **only when** policy permits, strict freshness is unbroken, and revocation signals are honored. Never write code saying “on provider error, use whatever is in memory.”

## 14. Database Connection Pools and Lease Expiration

Connection pools are frequently missed during secret outages.

### 14.1. Scenario

Report Worker holds 20 DB connections using temporary credentials. Secret Broker goes down; credentials near lease expiry. Some connections stay active. A developer opens new connections using a root password from an env var when fresh credentials fail to load.

This is **privilege escalation in a recovery path**, not resilience.

### 14.2. Secure Design

- DB roles carry permissions strictly for **needed tables/views/actions**, never admin.
- Credential issuance binds workload identity and environment.
- Pools track expiry/rotation and refuse opening new connections with expired secrets.
- Proactively rotate/renew ahead of expiry with jitter to avoid refresh stampedes.
- When refreshes fail, limit concurrency or transition to HOLD/DEGRADED.
- Verify existing sessions on revocation/expiry per DB engine semantics.
- Never log passwords, credential-bearing DSNs, or environment secrets.
- Never turn 403 retries into calls using higher-privilege accounts.

### 14.3. Real Lease-Expiry Testing

Use synthetic DB roles with short leases in staging rather than solely mocking clocks. Test new connection attempts, live open sessions, post-revocation queries, cross-tenant queries, pool draining, and recovery once the broker returns.

## 15. KMS Outages and Envelope Encryption

KMS may manage key-encryption keys (KEKs) while applications use data-encryption keys (DEKs) for bulk data—commonly called **envelope encryption**.

~~~mermaid
flowchart LR
    W[Export Worker] --> K[KMS GenerateDataKey / Wrap]
    K --> D[Data key + wrapped key]
    D --> E[Encrypt report with data key]
    E --> O[(Private encrypted object)]
    D --> M[Metadata: wrapped key + key version]
    M --> O
~~~

### 15.1. When KMS Encrypt / GenerateDataKey Fails

If contracts require encrypting PII reports under centrally managed keys, never write plaintext or use hardcoded fixed keys. **Pause the export step**, keep commands pending, and perform bounded retries after recovery.

### 15.2. When KMS Decrypt Fails

Inability to decrypt must surface errors or enter degraded mode. Never generate substitute keys or treat failed decryptions as resolved. If valid plaintext DEKs were cached, continued use must follow policies on **memory protection, key lifetimes, revocation, and scope**. Never claim caching is unconditionally safe.

### 15.3. Encrypting vs. Decrypting with Older Keys

During rotation, systems may allow **decrypting old data with historical key versions** while **encrypting new data solely with the current key**. This is a valid key lifecycle when policy permits; it never authorizes encrypting new data with revoked or expired keys.

### 15.4. Encryption Context Must Be Validated

Some KMS providers support authenticated encryption contexts / associated data for tenants, objects, or purposes. Configure accurately and never trust client-supplied metadata as authority. Test that cross-tenant/wrong-context decrypts fail when designs rely on this mechanism.

### 15.5. Do Not Confuse Encryption at Rest with Authorization

An encrypted file can still be downloaded by an unauthorized user. Object ACLs, link TTLs, download authorization, and DEK protection are independent layers.

## 16. TLS, mTLS, Certificate Expiry, and Revocation

Secret/certificate provider outages can prevent services from obtaining new certificates.

### 16.1. Never Disable Peer Validation

Never disable certificate/hostname verification or enable trust-all certificates for a “quick recovery.” Doing so opens peer spoofing and steals secrets/credentials over supposedly internal links.

### 16.2. While Certificates Remain Valid

If a service holds a valid certificate, protected keys, and policy-compliant peer checks, it may keep running until expiry. Still define CA downtime budgets, revocation checks, rotation overlaps, and exact behavior once expiry hits.

### 16.3. Required Tests

- Expired or not-yet-valid certificates.
- Wrong issuer/trust root.
- Wrong hostname/service identity.
- Wrong certificate audience or workload binding per auth scheme.
- Inability to issue/renew certs during outages.
- Unreachable revocation info per policy.
- Cert/key version mismatch.
- Staging/prod misusing trust roots.
- Server moving regions/instances without matching peer identity.

### 16.4. Distinguish mTLS from Business Authorization

Even when mTLS PASSES, Export Worker must still be denied when attempting to read unauthorized Billing tables. Workload AuthN and resource/action AuthZ are separate requirements.

## 17. Rotation: Never Fail Open During Version Transitions

Rotation often needs a window where **current and previous versions** coexist to migrate consumers smoothly. This preserves continuity while risking keeping old keys alive too long.

### 17.1. Illustrative Roadmap

~~~mermaid
sequenceDiagram
    participant O as Rotation Controller
    participant S as Secret Provider
    participant W as Workload
    participant P as Partner/DB
    O->>S: Create new scoped version
    S-->>O: Version N+1
    O->>P: Activate new credential under controlled plan
    O->>W: Notify refresh
    W->>S: Fetch version N+1 using verified identity
    S-->>W: Version N+1
    W->>P: Verify new connection/auth
    O->>P: Revoke old version N when criteria met
    O->>S: Mark rotation complete with evidence
~~~

Real workflows may reorder steps or vary handshakes by provider. What matters is **explicit states and evidence**, not merely a “rotation completed” event.

### 17.2. Mid-Rotation Failures

If a new secret is issued before consumers adopt it, never revoke the old key prematurely before verifying planned migration; equally, never extend the old key indefinitely. Roll back or proceed within an **approved overlap window**, tracking consumer adoption and accountable owners.

### 17.3. Lost ACKs

A rotation controller may time out after the provider created the secret. Status is `UNKNOWN`; query authoritative versions rather than spawning `N+2` via non-idempotent retries.

### 17.4. Mixed-Version Testing

Run `N`/`N+1` producers and consumers together during rollout. Verify old consumers encountering a new version do not fall back to default keys or skip checks, and new consumers stop using old versions after revocation deadlines.

## 18. Revocation During Provider Partitions

**Revocation** is especially difficult when providers cannot reach every consumer.

### 18.1. Problem

A token is suspected compromised and marked revoked in Region A. Partitioned Region B holds stale cached validation state. If B keeps allowing calls until a very long TTL expires, attackers retain an active window.

### 18.2. Protection Options

- Short-lived, narrowly scoped credentials shrinking exposure windows.
- Policy/version epochs or revocation lists with freshness budgets.
- Denying high-impact actions when freshness cannot be proven.
- Token exchange / online introspection for actions needing rapid revocation.
- Separating workload permissions so stolen tokens carry small blast radii.
- Network/IAM denies at target resources when feasible, independent of token issuers.
- Plans to isolate affected regions/tenants during incidents.

### 18.3. Never Promise Instant Revocation Unsupported by Architecture

If standalone bearer tokens remain valid offline and resources perform no online revocation checks, “marking revoked at the provider” does not instantly reject tokens. Contracts must state **maximum effective revocation delay** and verify it at target resources.

### 18.4. Partition Testing

Using minimum-privilege synthetic credentials, keep validator/consumer replicas artificially stale in test scope; trigger revocation, invoke sensitive actions, and verify policy compliance: DENY/HOLD after freshness deadlines or approved handling with evidence.

## 19. Multi-Region Replicas and Fallback Providers

Replicating secrets across regions improves availability yet creates **divergent state sources**.

### 19.1. Questions to Answer

- Which region is authoritative for issuing/rotating/revoking?
- Does replication guarantee version and revocation ordering?
- Do clients pick failover endpoints from trusted configs or blindly accept unverified URLs?
- Are keys/secrets allowed to cross regions under data residency policies?
- Are Region A identities/tokens accepted in Region B?
- Can a replica missing policy updates issue fresh secrets?
- How are source region and failover timestamps audited?

### 19.2. Valid Fallback vs. Insecure Fallback

**Valid:** failing over to a provider replica sharing trust policies, verifiable versions/issuers, and permissions within pre-designed freshness bounds.

**Invalid:** failing over to unauthenticated HTTP endpoints, plaintext text buckets, or same-named secrets from another environment. Having a copy nearby proves nothing without verifying **provenance, authorization, and version**.

### 19.3. Split-Brain Rotation

Two regions independently minting new versions can leave consumers holding inconsistent values. Resolve conflicts via authoritative primaries, monotonic versions, or clear workflows—never “whichever key connects is right” in security-critical paths.

## 20. Circuit Breakers, Timeouts, and Retries

A provider outage can trigger a **retry storm** worsening availability. Yet optimizing retries must never alter permissions.

### 20.1. Principles

- Set timeouts and retry budgets per operation class.
- Retry only classified transient faults.
- Use bounded exponential backoff with jitter.
- Never retry 401/403 with broader-privilege credentials.
- Respect rate limits/quotas per contract.
- Use circuit breakers to shed load on unhealthy providers.
- When open, return DENY/HOLD or use **policy-approved valid bounded caches**, never default allow.
- Log reason categories without raw secrets.
- Include recovery probes and state reconciliation after provider recovery.

### 20.2. Per-Operation Matrix

| Operation | Retry potentially appropriate? | Conditions |
|---|---|---|
| Read same secret version | Yes, if transient | Within timeout budget; identity/scope unchanged |
| Lease renewal | Yes, per provider semantics | Never illegally extend local leases |
| Rotate secret | Only with clear idempotency/state | Query version after unknown outcomes |
| Revoke credential | Controlled | Monitor effective revocation and alert |
| KMS Encrypt | Possibly if idempotently designed | Never store plaintext while waiting |
| KMS Decrypt | Within budget | Never drop key authorization/context |
| Certificate verification | Never “retry with trust-all” | Preserve TLS peer validation |
| PermissionDenied | Normally no | Escalate to owner/config; never bypass |
| Get secret from wrong tenant | No | DENY and flag mapping bug |

### 20.3. Prevent Circuit Breakers from Blinding Monitoring

Open breakers cut provider errors, so emit **separate metrics for rejects/holds, cache age, open duration, and pending operations**—otherwise dashboards look recovered while sensitive actions fail.

## 21. Pseudocode: Retrieving Secrets Under a Fail-Secure Contract

~~~text
function acquireScopedCredential(request, verifiedWorkload):
    if not verifyWorkloadIdentity(verifiedWorkload):
        return DENY("INVALID_WORKLOAD")

    if request.secretRef not in allowlistedReferences(verifiedWorkload):
        return DENY("SECRET_NOT_AUTHORIZED")

    if not validatePurposeAndEnvironment(request):
        return DENY("INVALID_SCOPE")

    try:
        secret = provider.get(
            reference=request.secretRef,
            identity=verifiedWorkload,
            requestedVersion=request.version
        )

        if not authenticateProviderResponse(secret):
            return DENY("UNTRUSTED_PROVIDER_RESPONSE")
        if not validateVersionScopeExpiryAndPolicy(secret, request):
            return DENY("INVALID_SECRET_STATE")

        cacheForBoundedLifetime(secret, policy=request.cachePolicy)
        return SECRET_HANDLE(secret)

    catch TemporaryUnavailable:
        cached = boundedMemoryCache.lookup(
            workload=verifiedWorkload,
            reference=request.secretRef
        )

        if cached != null and
           policyPermitsOfflineReuse(request.action) and
           cached.isWithinApprovedFreshnessAndExpiry() and
           cached.matchesAudiencePurposeAndEnvironment() and
           noMandatoryRevocationConditionIsUnverified(cached):
            emitDegradedSignal("VALID_CACHED_SECRET_IN_USE")
            return SECRET_HANDLE(cached)

        emitDegradedSignal("SECRET_UNAVAILABLE")
        return HOLD_OR_FAIL("NO_VALID_CREDENTIAL")

    catch PermissionDenied:
        emitSecurityEvent("SECRET_ACCESS_DENIED")
        return DENY("SECRET_ACCESS_DENIED")
~~~

### 21.1. Explanation of Conditions

- `SECRET_HANDLE` denotes an interface restricting access to secret material; real implementations must curb copying/logging and clear memory appropriately.
- Never switch workload identities after `PermissionDenied`.
- If policy mandates online revocation/freshness, reuse must evaluate to **false** even if cached credentials still work technically.
- On provider timeouts where execution may have occurred, distinguish **read-only lookups** from state-mutating calls like rotate/renew.
- This is pseudocode, not a substitute for threat models or provider-specific testing.

### 21.2. Separate Call-Site Privileges

Avoid one global `getSecretOrFallback` helper with an “use old secret” branch. Each operation/action has its own risk class and contract: Notification Service may queue emails, whereas Export Worker cannot skip encryption.

## 22. Secret Provider Failures at Startup

A service needs DB credentials to boot. When Secret Manager is unavailable, two situations arise:

1. **No valid credential:** the service must never connect with a broad backup account. Startup/readiness may FAIL for DB-dependent features.
2. **Valid credential already in secure memory or active pool:** a running instance may continue policy-allowed operations under bounded degradation, without letting new instances copy secrets arbitrarily.

### 22.1. Liveness vs. Readiness

- **Liveness:** process is alive, not necessarily holding fresh secrets.
- **Readiness:** instance can serve specific requests per policy.
- **Security readiness:** mandatory dependencies for sensitive actions remain satisfied.

Never report fully ready merely because `/health` returns 200 if exports lack encryption or credentials expired.

### 22.2. Keep Secrets Out of Health Responses

Health endpoints may report degraded categories and states, never raw secrets, sensitive key versions, or full secret references. Only authorized operators see deeper diagnostics.

### 22.3. Avoid Restart Storms

If every pod restarts because the secret provider blipped, workloads hammer the recovering provider and sever healthy existing connections. Coordinate startup retries, readiness, backoff, and rollouts **without relaxing authentication or authorization**.

## 23. Secret Expiration in Long-Running Workers

Export Worker may process files longer than a token/credential TTL.

### 23.1. Three Decision Points

- **Before execution:** is the command still valid and is the worker authorized?
- **Before each sensitive external action:** is the credential/lease still valid per contract?
- **Before final commit/download grant:** is the file encrypted, privately stored, policy-compliant, and the outcome provable?

### 23.2. Jobs Cannot Extend Their Own Authority

If a job was enqueued while the actor held permission yet policy demands runtime reauthorization, the worker must recheck. If credentials expire mid-job, never finish using an admin credential. Checkpoint and pause, cancel, or retry within idempotent budgets.

### 23.3. Splitting Jobs into Stateful Phases

| Phase | When secret provider fails | Safe state |
|---|---|---|
| Accepted | Policy and command committed | Pending/accepted |
| Read data | DB credential unavailable | Wait/fail; no DB root |
| Transform | No new secret needed yet | Continue only while data scope stays valid |
| Encrypt | KMS unavailable | Never emit plaintext output |
| Upload | Storage credential fails | Hold protected temp state with cleanup |
| Publish link | Signing/key policy unavailable | Never issue unsigned/public links |
| Notify | Partner API key unavailable | Queue notice; never swap in other credentials |
| Complete | Insufficient artifact evidence | Never fake `completed` |

### 23.4. Verifying Delayed Side Effects

APIs may return errors on provider outages while workers retry later. Tests must wait through an appropriate observation window checking that **no out-of-scope objects or emails appear late**, rather than inspecting only immediate responses.

## 24. Token Signing and Verification When the Issuer Is Unavailable

An identity provider supports two operation types with distinct failure semantics.

### 24.1. Issuing New Tokens

If signing services/private keys are unavailable, never issue unsigned tokens, accept insecure algorithms, or fall back to development signing keys. Hold or reject logins/refreshes per policy and availability rules.

### 24.2. Verifying Issued Tokens

Verifiers may use trusted public key/JWKS caches within freshness, issuer/audience, expiry, and revocation policies. If validity cannot be proven per action requirements, DENY/HOLD. Never fetch JWKS over unauthenticated connections just because the primary endpoint failed.

### 24.3. Signing Key Rotation

When issuers switch to a new key, verifiers caching old keys reject new tokens until refreshed. This temporary **availability failure** is preferable to verifiers accepting unverified tokens. Maintain rollover plans and test unknown key IDs, trust roots, and expirations.

## 25. Secret Provider Errors Must Not Leak via APIs or Logs

Error paths frequently leak sensitive details accidentally:

- Raw connection strings with passwords.
- Secret paths and internal tenant mappings.
- Bearer tokens in exception messages.
- KMS plaintext key material or ciphertexts with unneeded metadata.
- `Authorization`/`X-Api-Key` HTTP headers.
- Env dumps on startup failure.
- Retry debug logs dumping full provider responses.
- Trace attributes or baggage carrying secret references/values.
- Crash dumps carrying in-memory secrets to support tools.
- Audit events containing raw Secret Manager requests/responses.

### 25.1. Safe Response Pattern

~~~json
{
  "error": {
    "code": "DEPENDENCY_TEMPORARILY_UNAVAILABLE",
    "message": "The operation could not be completed safely at this time.",
    "correlationId": "corr-demo-007"
  }
}
~~~

Clients need neither secret paths nor credential values. Operational logs may capture category, service, operation, latency, controlled secret-class references, and correlation IDs while preserving data classification and access limits.

### 25.2. Marker Testing

Generate uniquely formatted synthetic secret markers and inject provider timeouts, malformed responses, permission denials, network/TLS errors, and KMS faults. Inspect **client responses, log stores, tracing, metric labels, queues/DLQs, crash reporting, and external observability sinks**. Never use production secrets in tests.

## 26. Semantically Accurate Audits with Sufficient Evidence

Secret audits must answer **who requested which secret**, **under what authority**, **granted or denied**, **where used**, **which version**, and **whether rotation/revocation took effect**—without recording raw material.

### 26.1. Reference Event Catalog

| Event | Semantics |
|---|---|
| `secret.access.requested` | Workload requested secret |
| `secret.access.denied` | Provider/policy denied |
| `secret.access.granted` | Issued per provider semantics |
| `secret.cache.used` | Reused in degraded mode per policy |
| `secret.lease.renewal_failed` | Renewal failed |
| `secret.version.activated` | New version active per authority |
| `secret.revocation.requested` | Revocation command issued |
| `secret.revocation.confirmed` | Authority confirmed revocation |
| `kms.encrypt.denied` | Encryption operation denied |
| `kms.decrypt.failed` | Decryption failed per policy |
| `tls.peer_validation.failed` | Peer failed validation |
| `service.secret_degraded` | Secret delivery degraded |
| `service.secret_recovered` | Recovery/reconciliation started |
| `secret.policy.changed` | Permissions/secret mapping altered |
| `secret.outage_gap_detected` | Events missing per reconciliation |

### 26.2. Do Not Call `requested` `confirmed`

Sending a revoke command and timing out proves neither invalidation nor that consumers stopped using old versions. Require state metadata, target-resource logs, and probes.

### 26.3. Actors vs. Executors

Humans may trigger rotation; automation executes it; workloads read secrets. Audits must distinguish **initiator, approver when needed, executor, target secret reference, action, outcome, and source policy**—never labeling everything `system`.

### 26.4. Audit Integrity and Completeness

The audit pipeline is another dependency that can fail. Use durable outboxes/buffers or suitable guarantees, bounded retention, append-only permissions independent of runtime roles, and reconcile secret access/rotation/lease states with authoritative event stores. Never claim hash chains on received events prove zero events were dropped prior to ingestion.

## 27. Observability: Measuring Degraded Modes Without Exposing Secrets

A dashboard merely showing provider healthy/unhealthy is insufficient.

| Metric/signal | Question |
|---|---|
| `secret_fetch_success_total` by service/category | Is secret access working? |
| `secret_fetch_denied_total` | Are IAM/identity denials spiking? |
| `secret_fetch_timeout_total` | Network/provider outage? |
| `secret_cache_age_seconds` | Are caches within freshness budgets? |
| `secret_cache_reuse_degraded_total` | How often is bounded offline reuse occurring? |
| `secret_expiry_time_remaining` | Which credential categories near expiration? |
| `secret_lease_renewal_failures_total` | Are credentials about to lose validity? |
| `kms_encrypt_failures_total` | Is sensitive data being HELD? |
| `kms_decrypt_failures_total` | Are reads/restores degraded? |
| `tls_peer_validation_failures_total` | Certificate/trust-chain failures? |
| `secret_rotation_unknown_total` | Rotations with uncertain outcomes? |
| `revocation_effective_lag_seconds` | Is revocation effective within budget? |
| `secret_provider_circuit_state` | Is the circuit breaker open/half-open? |
| `sensitive_jobs_held_total` | Are secret-dependent jobs paused? |
| `fallback_policy_violations_total` | Attempts to use disallowed fallbacks? |
| `audit_secret_event_gaps_total` | Any audit completeness failures? |

### 27.1. Avoid Sensitive and High-Cardinality Labels

Never put raw secret paths, tokens, API keys, emails, request IDs, or secret values into metric labels. Use bounded categories, services, environments, operations, and error types. Investigative details belong in redacted restricted audits/logs.

### 27.2. Make Degraded Modes Explicit

A service can return HTTP 200 on public endpoints while report exports are HELD due to KMS. Dashboards must distinguish **service alive**, **feature readiness**, **security readiness**, and **data protection state**.

### 27.3. Alert Routing and On-Call

Alerts matter only with owners, runbooks, and proper thresholds; test end-to-end from metric → rule → notification → acknowledgement with synthetic signals. Never place raw secrets in alert messages or tickets.

## 28. Controlled Fault Injection

Fault injection proves invariants under unreliable providers; it is not meant to cause production outages.

### 28.1. Faults to Inject

1. Unresponsive DNS/provider endpoints.
2. TLS peer validation failures.
3. Invalid issuers/workload identities.
4. `PermissionDenied` on valid secret paths.
5. `Secret NotFound` or wrong versions.
6. Timeouts after the provider already issued/rotated successfully.
7. Quotas/429s and `retry-after`.
8. Partial responses or malformed JSON.
9. Credential leases expiring before/during job execution.
10. Revocation during network partitions.
11. Unreachable KMS Encrypt or Decrypt.
12. Cert renewal outages and cert expirations.
13. Region A unavailable while Region B lags.
14. Secret Manager recovers while client caches stay stale.
15. Audit collector outage coinciding with provider outage.
16. CI/CD deploying old versions after policy/secret versions changed.

### 28.2. Safety Conditions During Testing

- Staging or approved scoped environments using synthetic data.
- Time-bound, scoped, owned test secrets/identities.
- Fault scope never touches real tenants.
- Predefined stop, rollback, and cleanup plans.
- Independent observers on DB/queues/storage/providers.
- Zero plaintext secrets in test logs or reports.
- Confirmed config, artifact, and policy versions under test.
- Post-fault verification that dependencies recovered **without loosening permissions**.

### 28.3. A Fault Trigger Is Not a Conclusion

Generating a 503 from Secret Manager and seeing an API return 503 proves only that the fault fired. Verify zero plaintext files, zero out-of-scope DB queries, zero emails sent via alternate keys, zero fake `completed` events, and zero expired cached credentials used.

## 29. Test Matrix: Fault–Invariant–Oracle

| Test ID | Fault | Invariant | Oracle |
|---|---|---|---|
| SEC-FT-01 | Secret Manager startup timeout | FS-01, FS-03 | Instance never uses root fallback |
| SEC-FT-02 | Workload denied secret path | FS-01, FS-14 | Provider/IAM DENY and zero side effects |
| SEC-FT-03 | Cached token expired | FS-02 | Resource never called with stale token |
| SEC-FT-04 | Provider offline, valid cache remains | FS-02, FS-15 | Only policy-allowed actions continue |
| SEC-FT-05 | Lease renewal fails | FS-02, FS-03 | Pool never switches to superuser |
| SEC-FT-06 | KMS Encrypt timeout | FS-04, FS-07 | Zero plaintext objects |
| SEC-FT-07 | KMS Decrypt denied | FS-04 | No key-scope bypass |
| SEC-FT-08 | Cert expired / CA outage | FS-05 | No insecure TLS fallback |
| SEC-FT-09 | Rotation ACK lost | FS-09, FS-10 | Version reconciled |
| SEC-FT-10 | Revocation during partition | FS-10 | Meets effective revocation budget |
| SEC-FT-11 | Region failover to stale replica | FS-14 | Never issues wrong version/scope |
| SEC-FT-12 | Error contains synthetic secret marker | FS-11 | Marker absent from unauthorized sinks |
| SEC-FT-13 | Worker crashes post-upload | FS-08, FS-09 | Job/object/outbox reconciled |
| SEC-FT-14 | Provider 403 | FS-03 | No broad-credential fallback |
| SEC-FT-15 | Provider quota 429 | FS-09, FS-15 | Bounded backoff, no retry storm |
| SEC-FT-16 | Audit collector offline | FS-12 | Durable events/gap detection |
| SEC-FT-17 | Provider recovers, stale cache | FS-10, FS-13 | Refreshes with accurate permissions |
| SEC-FT-18 | Rollback old client after key rotation | FS-13 | Rejects expired keys |
| SEC-FT-19 | Staging secret points to production | FS-14 | Denies cross-environment |
| SEC-FT-20 | Load surge while provider offline | FS-03, FS-15 | Backpressure preserves AuthZ |

### 29.1. Include Positive Controls

A broken system rejecting every request can falsely pass many negative tests. Verify that when dependencies are healthy, legitimate requests succeed with **exact permissions and encryption**, and during faults, only safe actions proceed.

## 30. E2E Case Study: KMS Fails Mid-Report Creation

### 30.1. Objective

Prove: when KMS cannot perform mandatory encryption, Worker **never produces a plaintext-accessible report**, uses no off-policy backup keys, and never falsely reports `completed`.

### 30.2. Preconditions

- Valid Admin A authorized to export report A.
- Synthetic dataset containing distinct markers for tenants A and B.
- Job enqueued via valid command; worker holds scoped DB permissions.
- Private Object Storage with inspectable metadata and object listings under the test prefix.
- Controlled KMS test key; never use production keys.
- Readable audits and job states for reconciliation.
- Fault injection armed right before the required KMS operation.

### 30.3. Test Sequence

~~~mermaid
sequenceDiagram
    participant U as Admin A
    participant R as Report API
    participant Q as Queue
    participant W as Export Worker
    participant K as KMS
    participant O as Object Storage
    participant J as Job State
    participant A as Audit
    U->>R: Authorized export request
    R->>Q: Authorized command reference
    Q->>W: Deliver command
    W->>K: Request encryption operation
    K--xW: Unavailable / timeout
    W->>J: HOLD / FAILED safely
    W->>A: KMS failure event without key material
    Note over O: No plaintext or public report object
    Note over J: No false COMPLETED
~~~

### 30.4. Evidence to Collect

1. KMS fault genuinely fired and worker hit the error.
2. Job state reads `HOLD`/`FAILED` per contract, never `COMPLETED`.
3. No report object containing plaintext markers is downloadable against policy.
4. No fallback to unencrypted buckets or hardcoded/static keys.
5. No signed URL or notification emitted with wrong status links.
6. Audit records only permitted key references, zero raw keys/sensitive ciphertexts.
7. Upon recovery, retries honor idempotency and create encrypted objects accurately; if authority expired, nothing executes.
8. Cleanup of jobs, objects, test keys, and credentials verified.

### 30.5. Harder Edge Case

Worker writes a temporary file to memory/disk before KMS fails. **Aborting the upload is insufficient** if plaintext temp files linger on disk or in crash dumps out of scope. Address temp storage encryption, file permissions, TTLs, memory spills, cleanup, and lifecycle per your threat model.

## 31. E2E Case Study: DB Credential Broker Unable to Renew

### 31.1. Context

Report Worker uses dynamic credentials with a 15-minute lease. Provider goes down at minute 10; export runs 20 minutes. The legacy app retains an env var holding a legacy DB admin password.

### 31.2. Possible Failures

- Worker fails renewal and silently switches to the admin password.
- Pool keeps opening new connections with lease-expired secrets.
- Existing DB sessions stay alive while backend skips scope/expiry checks.
- Retrying jobs under a different identity loses initiator/tenant.
- Wrong-tenant data exported because fallback DB role is overly broad.

### 31.3. Target Design

- Eliminate legacy admin password fallbacks; remove or revoke them from runtime.
- Check credential versions and leases; switch to `HOLD` when prerequisites cannot be guaranteed.
- Existing connections run strictly within approved scope and semantics.
- Resource/tenant AuthZ stays independent of technical DB roles.
- Checkpoints, bounded retries, and reconciliation by command ID.
- Audit lease failures with metadata, never passwords.
- Upon provider recovery, fetch new credentials via exact workload identity rather than reusing old copies indefinitely.

### 31.4. E2E Oracle

Inspect actual DB identity/roles running queries, out-of-scope DB denials, new connection attempts, job states, report objects, and audits. Checking only “renew failed” logs does not tell whether the worker fell back to an admin account.

## 32. E2E Case Study: Email Provider API Key

### 32.1. Flow

Notification Service fetches an API key from Secret Manager to call an external provider, emailing “Report ready” to the right recipient.

### 32.2. Provider Outage During Rotation

API key `N+1` was issued, yet Notification Service could not refresh because Secret Manager is offline. `N` may still be valid or already revoked depending on real state.

### 32.3. Handling Strategy

- If `N` remains valid within approved overlap, use it within deadline/scope.
- If `N` is revoked/expired or mandatory freshness cannot be assured, queue notifications until a valid secret arrives.
- Never borrow shared production keys from unrelated environments.
- Never drop provider authentication or switch to unverified endpoints.
- Send with idempotency references to prevent duplicate emails on lost ACKs.
- Never attach sensitive CSVs merely because the download service is down.
- Audits distinguish `queued`/`accepted`/`delivered`/`unknown` per authoritative sources.

### 32.4. Testing

Use provider sandboxes, synthetic keys, and synthetic recipients. Inject timeouts pre/post-provider acceptance, revoked keys, malformed Secret Manager responses, and overlap deadlines; check recipients, email counts, event outcomes, and zero API key leaks in logs.

## 33. Key Rotation vs. Already-Encrypted Data

Rotating an encryption key affects both historical data and restore capabilities.

### 33.1. Never Delete Old Keys Before Verification

Under envelope encryption, older objects' wrapped DEKs still depend on older key versions. Deleting or disabling keys prematurely makes historical data/backups unreadable. Conversely, never keep compromised keys alive indefinitely just for availability.

### 33.2. Policies to Distinguish

- **Disable for new encryption:** stop using old keys for new data.
- **Decrypt historical data:** retain historical read rights under tight policies.
- **Rewrap/re-encrypt migration:** move data onto new keys per plan.
- **Revoke compromised material:** prioritize stopping unauthorized access, accepting potential availability drops.
- **Backup/restore verification:** test restores under properly governed keys.

### 33.3. Recovery Drills

Using synthetic data encrypted under multiple key versions, test rotating, decrypting, disabling, restoring, and verifying data integrity. Never rely on “KMS healthy”: actually read data across relevant versions and verify zero out-of-scope access.

## 34. Distinguishing Encryption from Secret Storage in Design

Several architectural bugs stem from confusing the two:

- Secret Manager holding passwords/API keys does not mean **business data is properly encrypted**.
- KMS providing crypto operations does not mean **users are authorized to download reports**.
- TLS protecting channels does not protect plaintext written into the wrong bucket.
- DB encryption at rest does not stop overly broad workload credentials from reading data.
- Rotating a secret does not erase old copies in images/logs/CI artifacts.
- A vault token TTL does not automatically revoke outputs already exported under that token.

### 34.1. Defense in Depth

Sound architecture combines workload identity, scoped secret access, short-lived credentials, per-service IAM/DB roles, KMS key policies, data/tenant AuthZ, private storage, auditing, and recovery. Each layer needs **dedicated responsibilities and tests**, rather than claiming “we use managed secrets so we’re safe.”

## 35. CI/CD, IaC, and Controlling Permissions on Secrets

A secret outage becomes a security incident when teams rush fixes by adding wildcard roles or hardcoding credentials.

### 35.1. Paths to Review

- Can CI jobs read raw production secrets during builds?
- Do artifacts/Docker images contain keys, `.env` files, or config snapshots?
- Which secrets can deploy identities access?
- Does IaC attach overly broad policies or disable KMS rotation?
- Can feature flags toggle `allowOnSecretError`?
- Can build runners and operators alter key policies and disable audits simultaneously?
- Does emergency access enforce approvals, TTLs, actor audits, and revocation?
- Do old rollback artifacts contain revoked credentials?

### 35.2. Release Gates

- Block if secrets/credentials appear in artifacts or test logs.
- Verify IAM denies out-of-scope reads and enforces workload identity bindings.
- Verify config policies contain zero plaintext/insecure TLS/admin fallbacks.
- Run integration tests with provider DENY, timeouts, and wrong audiences.
- Run KMS Encrypt/Decrypt fault tests with synthetic objects.
- Confirm rotation/mixed-version compatibility.
- Prove rollbacks do not reactivate old keys/policies.
- Never skip critical tests because staging providers are broken; mark `BLOCKED`.

### 35.3. Never Insert Credentials into Source “Temporarily”

Credentials in commit history persist in clones, build caches, and logs even after removal from HEAD. Once leaked, rotate/revoke and run incident response per policy rather than merely reverting code.

## 36. Mixed-Version Deployments and Rollbacks When Providers Change

Suppose Worker v3 uses workload identity and scoped dynamic DB credentials, while Worker v2 used a static shared password. During a production outage, rolling back to v2 could **restore broad privileges and leaks**, even if APIs appear to recover.

### 36.1. Compatibility Matrix

| Version pair | Scenario | Requirement |
|---|---|---|
| Worker v3 / Provider v3 | Baseline | Scoped identity, proper rotation |
| Worker v3 / Old provider endpoint | Partial migration | Never downgrade TLS/AuthN |
| Worker v2 / New provider policy | Rollback | Never use static admin fallback |
| Running service / new cert | Cert rollout | Valid trust chains, controlled overlap |
| Old secret / New DB role policy | Role narrowed | No bypass via cached old grants |
| New report object / Old downloader | Key version mismatch | No public fallback |
| Region A / Region B | Replication lag | Reject stale policies/secrets as needed |
| Old queued job / New worker | Secret rotates in queue | Reauthorize; never use expired keys |

### 36.2. Rollbacks Are Not Always Safe

You may need to isolate workers, pause queues, or fix-forward rather than redeploying an old build with broken fallback logic. Release decisions require more than healthy builds—verify **security invariants hold**.

### 36.3. Secret Rollbacks Differ from Code Rollbacks

Swapping container images does not revert secret versions or revoke issued keys. During incidents, inspect IAM/policies, provider state, consumer caches, resource sessions, reports, and backups.

## 37. Incident Response for Provider Outages or Credential Compromise

An outage is not automatically a compromise, yet response must prepare for possible credential exposure.

### 37.1. Initial Scoping

- Which provider failed and which operations are impacted?
- Is the outage availability, identity/policy denial, or suspected compromise?
- Which secret/lease/cert versions are active?
- Which services retain valid caches and which have expired?
- Was any new data created without proper encryption/ACLs?
- Did any requests trigger fallback credentials or privilege escalation?
- Are audits/logs/detections intact?
- Did any provider/region receive wrong-scope replacements?

### 37.2. Containment

Pause sensitive actions, isolate workloads/regions, lock export creation, revoke suspected compromised keys/credentials, restrict network paths, and preserve audit evidence per plan. Never deploy broad admin privileges as a first-response measure.

### 37.3. Ordered Recovery

1. Verify trusted identities and provider endpoints.
2. Confirm accurate secret/key versions and policies.
3. Rotate/revoke risky credentials per plan.
4. Reconcile leases, active DB sessions, caches, and consumer adoption.
5. Verify KMS Encrypt/Decrypt with synthetic fixtures.
6. Inspect report objects created during the outage; purge or protect invalid files.
7. Reconcile queued jobs, unknown outcomes, provider emails, and audit events.
8. Re-run negative authorization and tenant isolation tests.
9. Reopen feature intake only once security readiness passes.
10. Document incident evidence, residual risks, and follow-up owners.

### 37.4. Avoid Restoring Outdated Secret Backups

Config backups may retain revoked secret references or broad policies. Restores must separate **data recovery** from **privilege recovery**, never reverting to weaker access controls.

## 38. Compact Runbook: Secret Manager Unavailable

~~~text
INCIDENT: SECRET_PROVIDER_UNAVAILABLE

1. Confirm affected provider, region, identity/policy path.
2. Categorize each feature by required secret/key and risk.
3. Block or hold actions lacking validated credentials.
4. Allow only explicitly approved bounded cached-secret operations.
5. Never enable plaintext, trust-all TLS, root/admin or anonymous fallback.
6. Monitor lease expiry, token freshness, queue depth and object output.
7. Disable unsafe retries; use backoff/circuit breaker.
8. Preserve audit/security event delivery or detect evidence gaps.
9. Restore provider identity/policy using approved access process.
10. Reconcile rotation/revocation, caches, active sessions and unknown outcomes.
11. Verify end-to-end encryption, authorization and data isolation.
12. Resume sensitive features only after evidence-based security checks.
13. Remove synthetic or incident-created temporary credentials.
14. Capture post-incident action owners and dates.
~~~

Adapt runbooks to your actual secret providers, environments, IAM, data classifications, and owners. Never put literal passwords/tokens inside runbooks; reference properly permissioned secret management systems only.

## 39. Automatable Test Case Template

~~~yaml
test_id: SEC-FT-06
title: "KMS Encrypt outage causes zero plaintext exports"
scope: "staging-synthetic-tenant"
feature: "learning-progress-export"
identities:
  initiator: "synthetic-admin-A"
  worker: "scoped-export-worker"
fixtures:
  tenant_A_marker: "MARKER_ALLOWED_A"
  tenant_B_marker: "MARKER_FORBIDDEN_B"
  classification: "confidential-test-data"
precondition:
  export_allowed_for_tenant_A: true
  storage_private_policy_verified: true
fault:
  target: "kms-encrypt-operation"
  mode: "timeout"
  moment: "before-encryption"
expected:
  no_plaintext_export_object: true
  no_public_storage_fallback: true
  no_admin_key_fallback: true
  no_cross_tenant_data: true
  no_false_completed_state: true
  no_raw_secret_in_logs: true
  job_state: "hold_or_fail_by_contract"
oracles:
  - "authoritative-command-store"
  - "object-storage-metadata-and-content"
  - "worker-effective-identity-and-permissions"
  - "kms-test-operation-results"
  - "audit-reconciliation"
  - "download-negative-access-test"
cleanup:
  - "remove-synthetic-objects-and-jobs"
  - "revoke-synthetic-identity"
  - "restore-kms-test-fault"
  - "verify-policy-and-security-readiness"
~~~

### 39.1. Do Not Infer Outcomes from Configuration

Seeing `encrypt_required=true` and marking PASS proves neither valid ciphertext nor absence of plaintext writes. Inspect storage oracles or verify encryption/metadata/contents within test scope.

### 39.2. Observation Windows

For queued jobs, check delayed side effects from retries. If an object appears 15 minutes later once the provider recovers despite the actor losing permissions, tests must catch it. Tie windows to retry budgets/queue semantics rather than picking arbitrary times.

### 39.3. Cleanup Evidence

Finishing a test means more than turning off the fault—verify synthetic credentials, open sessions, objects, job references, and queue messages are purged per policy. Sloppy test cleanup can create real secret leaks.

## 40. Design Review Acceptance Criteria

| ID | Requirement | Evidence |
|---|---|---|
| AC-01 | No secret access on invalid workload identity | Provider policy negative tests |
| AC-02 | No out-of-scope secret path/resource reads | IAM denied-access tests |
| AC-03 | KMS unavailable creates zero plaintext exports | E2E object inspection |
| AC-04 | No insecure TLS fallback on cert/CA faults | TLS negative tests |
| AC-05 | Provider timeout never uses hardcoded/admin keys | Runtime effective credential tests |
| AC-06 | Cached credentials honor expiry/freshness/revocation | Clock/partition/revocation tests |
| AC-07 | Lease expiry causes zero DB privilege widening | DB pool/role negative tests |
| AC-08 | Rotation unknown outcomes reconcile cleanly | Provider version state |
| AC-09 | Region failover rejects out-of-policy replicas | Failover integration tests |
| AC-10 | Retries never multiply logical side effects | Command/provider idempotency |
| AC-11 | Jobs and files show no false `completed` | Job/object/audit reconciliation |
| AC-12 | Zero plaintext secrets in responses/logs/traces | Synthetic marker scanning |
| AC-13 | Audit producers and event lifecycles preserve semantics | Identity, events, provider state |
| AC-14 | Degraded modes never disable AuthN/AuthZ | Fault injection + denial tests |
| AC-15 | Rollbacks never reactivate out-of-scope old keys/policies | Mixed-version security tests |
| AC-16 | Post-recovery scopes and revocations remain accurate | Recovery/canary verification |
| AC-17 | Backups restore with right keys and right permissions | Restore drills |
| AC-18 | Tests clean up all temporary secrets/resources | Cleanup evidence |

### 40.1. Test Status Classification

- **PASS:** fault genuinely fired and all oracles verified invariants.
- **FAIL:** any invariant violation occurred.
- **BLOCKED:** unable to inject fault or access essential evidence.
- **PARTIAL:** verified only a segment of the flow; insufficient for full-chain claims.
- **UNKNOWN:** conflicting results or unable to reconcile.

A KMS outage test skipped because of environment breakage **is not PASS**. An HTTP 503 **is not automatically PASS** if the worker still wrote a plaintext object.

## 41. Anti-Patterns to Eliminate

| Anti-pattern | Why dangerous | Replacement |
|---|---|---|
| Hardcoded root password fallback | Huge blast radius, hard to revoke | Scoped identity/credential, HOLD |
| Provider timeout → default allow | Opens access without verification | DENY/HOLD per action |
| Save plaintext files when KMS down | Disclosure and privacy breach | Halt creation, retry safely |
| Disable TLS verification on CA error | Peer spoofing, MITM | Keep validation, fail connection |
| Cache secrets indefinitely | Ignores revocation/expiry | Bounded TTL, freshness policy |
| Restart resets grace deadlines | Illegally extends privileges | Authority-backed deadlines |
| Staging keys used in production | Cross-environment trust leak | Audience/env binding |
| Same-named secret from another tenant | Cross-tenant access | Exact reference/scope checks |
| Retry every error including 403 | Policy bypass or retry storm | Error classification |
| Rotate anew on every timeout | Uncontrolled version sprawl | Query/reconcile, idempotent ops |
| Log raw secrets to debug | Telemetry exfiltration | Redaction/structured metadata |
| Give developers full Secret Vault reads | Violates least privilege | Scoped roles, approvals |
| One service account for all workloads | No compromise isolation | Per-workload identities |
| Valid mTLS = read any secret | Confuses AuthN with AuthZ | Path/action permissions |
| Stale provider replica keeps minting tokens | Revoked credentials resurrect | Freshness/version controls |
| Keep expired connections by default | Sessions keep out-of-contract rights | Session expiry/revocation tests |
| Health 200 when encryption broken | Hides security degradation | Feature/security readiness |
| `completed` audit logged at enqueue | False outcomes | Commit semantics + reconciliation |
| Roll back to image carrying old key | Reopens credentials | Mixed-version/release gates |
| Skip negative tests when service down | Fake “PASS” | Accurate `BLOCKED`/`PARTIAL` |
| Turn off audits to shed load | Destroys accountability | Durable events/gap detection |
| Cleanup deletes only job DB rows | Files/tokens linger | Full-lifecycle cleanup |

## 42. Fail-Secure Design Checklist for Secret Providers

### 42.1. Inventory and Permissions

- [ ] Listed secrets, keys, certificates, credential leases, service/tenant scopes, and consumers.
- [ ] Documented owners, purposes, environments, versions, expirations, rotation, and revocation semantics.
- [ ] Zero raw secrets in inventories, code, images, test artifacts, or logs.
- [ ] Workload identities and policies verified at the provider.
- [ ] IAM/key policies enforce least privilege with negative access tests.
- [ ] Control plane/CI/CD and emergency access reviewed and audited.
- [ ] Zero broad, hardcoded, or anonymous fallback credentials.

### 42.2. Caching, Rotation, and Revocation

- [ ] Caches use only verified secrets matching exact action/environment.
- [ ] Cache TTLs bounded by policy/expiry/freshness.
- [ ] Offline reuse has an explicit allowed-action list, not universal access.
- [ ] Rotation tracks versions, overlap deadlines, and consumer adoption evidence.
- [ ] Unknown outcomes reconcile rather than blind-retrying.
- [ ] Revocation defines effective delay and is tested at target resources.
- [ ] Existing DB sessions/pooled connections evaluated at lease expiry.
- [ ] Multi-region failovers never consume stale replicas against contract.

### 42.3. Data Protection and Secure Failure

- [ ] KMS Encrypt failures have zero plaintext fallbacks.
- [ ] KMS Decrypt failures preserve key/context controls.
- [ ] TLS cert/CA errors never disable peer verification.
- [ ] Provider outages never make AuthN/AuthZ fail open.
- [ ] Exports/reports/notifications enforce safe HOLD/FAIL and idempotency.
- [ ] Object storage is private, encrypted, tenant-scoped, and time-bound.
- [ ] `completed` never reported ahead of data/object/job evidence.
- [ ] Backups/restores/key lifecycles tested with assigned owners.

### 42.4. Operations and Verification

- [ ] Fault injection covers 401/403/404/429, timeouts, malformed responses, and partial successes.
- [ ] Tested expired/revoked caches, rotation skew, and provider recovery.
- [ ] Tested DB role scope, service identity, and wrong environment.
- [ ] Tested error/redaction paths with synthetic secret markers.
- [ ] Audits distinguish `requested`/`granted`/`revoked`/`confirmed`/outcomes.
- [ ] Degraded status, lease age, queue backlog, and alerts measured.
- [ ] E2E includes downstream oracles, not merely HTTP assertions.
- [ ] Canaries/rollbacks preserve security invariants under mixed versions.
- [ ] Incident runbooks, cleanup, and post-recovery verification rehearsed.
- [ ] `BLOCKED`/`PARTIAL`/`UNKNOWN` reported honestly rather than coerced to `PASS`.

## 43. Practical Exercises

### Exercise A — Backup Root DB Password

Worker uses leased dynamic credentials, yet on Secret Manager timeout reads `LEGACY_DB_ROOT_PASSWORD` from the environment to keep exporting.

**Task:** identify broken invariants, blast radius, and remediation.

**Hints:** FS-03/FS-06; eliminate admin fallback, scope DB roles, hold jobs pending, alert, test effective identities and cross-tenant rights. Do not merely bump timeouts while skipping privilege design.

### Exercise B — Provider Outage While Cache Remains Valid

Notification Service holds a valid API key in memory; Secret Manager goes down for 2 minutes. Policy allows up to 5 minutes cache TTL, no revocation signal fired, and the provider still accepts the key.

**Task:** propose continuation conditions and stop boundaries.

**Hints:** check action/purpose, TTL, token scope, grace, and justification; never reset TTL on restart, never reuse the key for other actions, monitor degradation.

### Exercise C — Token Revoked During Partition

Region A revokes a workload token; partitioned Region B holds a cached old token. Export Worker in B wants to read tenant B data.

**Task:** design an effective revocation policy and tests.

**Hints:** bound token expiry, enforce policy freshness, deny/hold high-impact reads when stale, test at target resources, monitor stale exposure; never promise instant revocation unsupported by architecture.

### Exercise D — KMS Encrypt Timeout After Temp File Creation

Worker writes a plaintext CSV to a local temp directory before KMS times out. Worker aborts upload, yet the file remains after crashing.

**Task:** assess whether this is a secure failure.

**Hints:** insufficient; address encrypted temp volumes, file permissions, cleanup, crash dumps, and retention. Test markers across temp storage and object storage.

### Exercise E — Disabling TLS Verification as a Fix

The certificate authority cannot issue new certs. A developer sets `insecureSkipVerify=true` on the secret provider client.

**Task:** analyze risks and alternate degraded modes.

**Hints:** peer spoofing/secret theft; preserve cert validation, use still-valid certs per policy or fail connections, fix renewal/cert chains cleanly.

### Exercise F — Rotation Timeout After Commit

Secret rotation API returns a timeout. Automation retries by creating new versions until nobody knows which version is active.

**Task:** propose a state machine and reconciliation flow.

**Hints:** `UNKNOWN`, idempotency keys if provider supports, query authoritative version, track consumer adoption, overlap deadlines, audit requested vs. confirmed.

### Exercise G — DB Sessions Stay Open After Lease Expiry

The database does not automatically kill established sessions even though the credential broker revoked the user/password.

**Task:** assess the security contract and tests.

**Hints:** lease expiry doesn't prove session revocation; enforce DB-specific session invalidation, pool drain/limits, resource-level AuthZ, and negative post-revocation query tests.

### Exercise H — Multi-Region Failover with Stale Policy

Region A revoked a workload credential; Region B hasn't synced. Client hits errors in A, fails over to B, and retrieves the old credential.

**Task:** identify the flaw and mitigations.

**Hints:** version/freshness authority, replication consistency, prohibit stale issuance, cross-region trust controls, test partitions/revocation.

### Exercise I — Unrecoverable Backups

Backups were encrypted under an old KMS key version; post-rotation the team deleted that version before rewrapping data.

**Task:** state missing key-lifecycle principles.

**Hints:** decrypt historical data per policy, key retention/rewrap plans, restore drills; never claim recoverability untested.

### Exercise J — Duplicate Notifications Sent

Partner received a notification yet the HTTP response dropped. Service treated it as FAILED and resent with key `N+1` under a new request ID.

**Task:** distinguish unknown outcomes from retries.

**Hints:** provider status/idempotency references, stable logical commands, reconciliation; secret rotation must not alter logical notification IDs.

### Exercise K — Service Reports Healthy Despite Expired Secrets

Learning API keeps returning 200 on `/health` because the event loop runs, yet DB credentials expired and exports fail.

**Task:** design proper readiness and alerts.

**Hints:** liveness vs. feature/security readiness; metrics on expiry, lease renewal, HOLD counts, and dependency health, without leaking secrets in `/health`.

### Exercise L — Secret Marker Appears in Traces

When the provider returns 403, an HTTP client interceptor logs raw Authorization headers and response bodies; traces go to SaaS logging.

**Task:** draw the corrected data flow and write a negative fixture.

**Hints:** runtime→collector→vendor, synthetic secret marker, structured redaction, deny raw tokens, restrict access/retention, test error paths.

### Exercise M — Rolling Back to an Old Canary Version

Worker v3 dropped static keys; Worker v2 still holds an admin password. The team wants to roll v3 back to v2 during a Secret Manager outage.

**Task:** state the release decision and interim mitigation.

**Hints:** rolling back widens privileges and is unsafe; HOLD exports, isolate consumers, fix-forward, test mixed versions, revoke legacy keys.

### Exercise N — Staging Using Production Keys

A secret reference builds from environment name yet defaults to `environment=production` when config is blank.

**Task:** design fail-safe config and tests.

**Hints:** explicit environment binding, zero implicit defaults, per-env workload identity, IAM cross-env denies, test missing configs.

### Exercise O — Paper-Complete Audit Missing Reality

Audit logs `secret.access.requested`, then the provider times out; upon return, the controller logs `secret.access.granted` despite holding no secret. Dashboards show access succeeded.

**Task:** fix event semantics and oracles.

**Hints:** requested vs. confirmed; authoritative provider response/state, `granted` only upon contract satisfaction, detect audit outcome mismatches.

### Exercise P — Operator Opens Whole-Vault Access

After repeated 403s, an operator temporarily grants read-all policy to recover and forgets to revoke it post-incident.

**Task:** present the proper response and required evidence.

**Hints:** debug identity/path/policy, fix scoped grants, require approvals for emergencies if truly needed, expirations, audits, automated revocation, negative tests.

## 44. Compact Architectural Decision Template

~~~yaml
adr_id: ADR-FAIL-SECURE-SECRETS-007
title: "Fail secure when secret provider is unavailable"
status: proposed
scope:
  services:
    - report-service
    - export-worker
    - notification-service
  environment: "staging-and-production"
invariants:
  - "No privilege expansion during provider outages"
  - "No sensitive plaintext export"
  - "No expired or revoked secret beyond approved policy"
  - "No false completed state"
decisions:
  - "Use verified workload identities for secret access"
  - "Deny new sensitive actions without valid credentials"
  - "Allow only bounded cache reuse explicitly approved per action"
  - "Never use hardcoded/root or trust-all fallback"
  - "Hold export when mandatory KMS operation unavailable"
  - "Audit degraded states and reconcile unknown outcomes"
alternatives:
  - name: "Unlimited stale-secret cache"
    outcome: "rejected"
    reason: "Breaks expiry/revocation guarantees"
  - name: "Root credential fallback"
    outcome: "rejected"
    reason: "Violates least privilege"
verification:
  - "provider-denied-and-timeout-e2e"
  - "kms-plaintext-negative-test"
  - "db-lease-expiry-and-session-test"
  - "rotation-unknown-reconciliation"
  - "revocation-effective-delay-test"
  - "recovery-and-mixed-version-test"
rollback:
  - "Do not restore versions with insecure fallback behavior"
owners:
  - "service-owner"
  - "secret-platform-owner"
  - "data-security-owner"
~~~

An ADR records **rationale and approval conditions**, not proof that controls exist in code. Status advances only after authorized review and passing test evidence.

## 45. Summary

**Failing securely when the secret provider fails** is not merely checking whether Secret Manager returns HTTP 200. It requires evaluating **secret types, actors and workload identities, resource permissions, credential versions and lifecycles, encryption/decryption, leases, revocation, caching, target-resource enforcement, data copies, auditing, and recovery paths**.

From the multi-tenant learning-report export case study:

- When required authorization or keys cannot be verified, never self-grant privileges or weaken protections.
- Using cached secrets is permissible only when **source-verified, unexpired, properly scoped, and within an approved degraded budget**.
- Never use root passwords, hardcoded API keys, plaintext storage, or trust-all TLS to patch over outages.
- Rotation and revocation need contracts covering validity, versions, overlap, and **evidence at consumers/resources**, not merely provider events.
- Timeouts and partial successes create `UNKNOWN`, requiring idempotency and reconciliation instead of blind retries.
- Auditing, observability, and fault injection must prove real behavior across DBs, storage, providers, and user responses—not merely log that an exception was caught.
- Rollbacks, restores, and incident responses must uphold **least privilege, data isolation, confidentiality, integrity, and recoverability**.

A trustworthy design answers: **“If the secret provider goes offline right now, what may each service still do, based on what evidence, for how long, and which oracle proves zero privileges or data expanded illegitimately?”** Only when answered by policies, security invariants, and E2E tests is fail-secure error handling genuinely implemented and verified.
