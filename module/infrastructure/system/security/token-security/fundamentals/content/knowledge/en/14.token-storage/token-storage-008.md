# Tokens in a Secret Manager

A backend needs to call the Invoice API using an OAuth 2.0 access token. To obtain that token, the backend must authenticate to the Authorization Server (AS), for example using a **client secret** or a private key. Should access tokens, refresh tokens, client secrets, and JWT signing keys all be stored together in a secret manager and read on every API request?

**By default, no.** A secret manager is useful for **storing, authorizing, distributing, and auditing secrets**, yet each token type has **different lifetimes, sensitivity levels, and access patterns**. An access token living only minutes belongs cached briefly in service memory; a rarely changing client secret fits well in a secret manager; per-user session refresh tokens often belong in an encrypted transactional datastore with atomic rotation; and JWT private signing keys often belong **inside a KMS/HSM** so applications invoke signing operations without exporting the key.

In the **Token storage** chapter of the **Security Token Security Fundamentals** module, this lesson examines: **which secrets belong in a secret manager, who may read them, when they are read, how their lifecycles are protected, and what the limits of this solution are.** This connects directly to JWTs, opaque tokens, access tokens, refresh tokens, OAuth 2.0/OIDC, issuer/audience/scope, revocation, and defending against token theft or replay.

## 1. What Does a Secret Manager Do and Not Do?

A **secret manager** is an application secret-management service/workflow that typically provides capabilities such as:

- **Protected storage:** encryption at rest, encryption in transit, identity-based access control.
- **Authorization:** only permitted workloads/personnel may read or update a given secret.
- **Versioning:** storing secret versions to assist transitions during rotation.
- **Auditing:** recording which user/workload accessed a secret, from where, when, and under what permissions.
- **Lifecycle:** creating, updating, disabling, deleting, or coordinating rotation depending on secret type and product.
- **Workload identity integration:** allowing services to authenticate to the secret manager using machine/workload identity instead of a long-lived password.

These are **potential capabilities**, not a guarantee that every secret manager automatically handles all of them. Verify the specific capabilities and operational constraints of your chosen solution.

### What a Secret Manager Is Not

| Component | Primary Responsibility | How It Differs from a Secret Manager |
|---|---|---|
| **Authorization Server (AS)** | Issues, validates grants, and can revoke OAuth tokens | A secret manager **does not decide** which `scope`/`aud` a client receives |
| **Resource Server (RS)** | Validates tokens and permissions on each API | Storing a token in a vault does not cause APIs to authorize access |
| **KMS/HSM** | Manages cryptographic keys and operations like signing/decryption | Can keep keys **non-exportable**; secret managers mostly return secret values if allowed |
| **Token cache** | Holds short-lived access tokens to avoid requesting them repeatedly | Typically process/cache memory with TTL; needs no durable secret manager storage |
| **Session/refresh-grant database** | Stores sessions, grants, rotation state, token families | Needs transactions/compare-and-set/reuse detection; secret versioning does not inherently replace it |
| **Introspection endpoint** | Lets AS tell RS whether a token is active and its context | A secret vault **does not replace** token status verification |
| **Configuration store** | Manages non-sensitive configuration | Audience identifiers or public endpoints are not necessarily secrets |

**Rule:** A secret manager protects **secret data at rest and during delivery to authorized workloads**; it does not enforce that the application uses the secret properly under the protocol once received.

## 2. Data Classification: What Goes Where?

A common mistake is calling every OAuth-related string a "token" and applying one identical storage policy.

| Data | Lifetime & Consumer | Typically Appropriate Storage | Warning |
|---|---|---|---|
| **OAuth client secret** of a confidential client | Usually longer-lived than access tokens; backend uses to authenticate to AS | **Secret manager**, readable by authorized workloads | Needs rotation; never put in SPA/mobile public clients as a trusted secret |
| **Private key for `private_key_jwt` or mTLS client** | Service credential for authenticating to AS | **KMS/HSM or managed keystore**, per design | Prefer non-exportable keys if signing APIs exist; manage certificates/private keys |
| **AS JWT private signing key** | Cryptographic key affecting every token issued by the issuer | **KMS/HSM or tightly protected key store** | Never place in client/RS configs; public JWKS keys are a separate matter |
| **Short-lived service JWT/opaque access token** | Typically minutes; used to call RS | **In-memory cache with TTL**, fetched fresh from AS when needed | Never log; never hit the secret manager on every API call |
| **Longer-lived refresh token for one fixed backend** | Secret authorizing new access token requests | **Secret manager** may fit if lifecycle and concurrency are simple | Must handle rotation, stolen tokens, and consistent version updates |
| **Per-user refresh tokens for thousands of users/BFF** | Bound to individual grants/sessions, changed frequently | **Encrypted session/grant store** with KMS, authorization, and transactions | Per-user secret manager entries are usually not optimal for throughput/atomic rotation |
| **AS-side refresh token digest** | Used by AS to look up and detect reuse | **Grant/family state database**, storing appropriate hash/HMAC | AS generally does not need to store plaintext opaque refresh tokens |
| **DPoP private key** | Sender proof-of-possession key | Client-appropriate keystore/secure element | Prevent other workloads from reading or abusing the key |
| **OIDC ID token** | Authentication assertion returned to client | Session/auth context per architecture | Do not store as a general credential to call business APIs |
| **JWKS public keys / `kid` / `aud` config** | Public or non-secret metadata | Managed and trust-verified cache/config | Public keys do not become secrets merely by appearing in JWT flows |

These are **architectural recommendations driven by data characteristics**, not an OAuth mandate pinning each secret to one fixed product. For instance, a system with only a few services and infrequently rotated refresh tokens might store them in a vault with consistent updates, whereas a system with millions of user sessions can use an encrypted DB with KMS-managed keys.

## 3. Threat Model: Which Risks Does a Secret Manager Mitigate?

Follow the lifecycle of a client secret:

~~~mermaid
flowchart LR
    I["Workload identity"] --> M["Secret manager / KMS"]
    M -->|"Read via IAM and TLS"| A["Backend at runtime"]
    A -->|"Client authentication"| AS["Authorization Server"]
    AS -->|"Access token"| A
    A -->|"Bearer access token"| RS["Resource Server"]
~~~

A secret manager reduces the risk of **secrets scattered across source code, config files, CI/CD variables, and copies on multiple hosts**. Yet once returned to the backend, the secret can appear in **RAM, requests to the AS, error dumps, logs, APM, proxies, or HTTP libraries**. If a process is compromised with that workload identity, an attacker can read the secret or **call the secret manager directly using the process's permissions**.

### Layered Risk Model

| Attack / Incident | Does a Secret Manager Help? | Additional Controls Needed |
|---|---|---|
| Secret accidentally committed to Git | Helps keep secrets out of repositories | Secret scanning, revoking exposed credentials, securing CI |
| Developers able to read all production secrets | IAM/RBAC can prevent this | Separate deploy, ops, debug, and break-glass privileges |
| Secret store disk/backups accessed without authorization | Encryption at rest can mitigate | Key management, decrypt permissions, backups/retention |
| Attacker gains code execution inside authorized workload | **Insufficient** | Bound workload IAM, runtime isolation, egress controls, monitoring |
| JWT bearer access token stolen from RAM | **Does not block** post-issuance | Short TTLs, narrow scope/audience, DPoP/mTLS where suitable, RS authorization |
| Refresh token leaked and exchanged at AS | Vault reduces leak likelihood, does not block replay itself | Rotation/reuse detection, client binding, grant revocation |
| Service accidentally logs Authorization header | **Does not sanitize logs** | Redaction in SDKs, gateways, tracers, APM, exceptions |
| Token expired or wrong `aud` | **Unrelated** to secret storage | AS/RS verification per OAuth profile |
| Secret manager admin account compromised | Blast radius can be huge | MFA, JIT access, approvals, auditing, environment isolation |

**Good protection at rest does not mean safety in use.** With bearer tokens, anyone holding a valid token string can present it at an authorized resource server without ever contacting the secret manager.

## 4. Secret Zero: How Does the App Authenticate to the Secret Manager?

If an application needs a **long-lived password to unlock the secret manager**, you are back to storing that password—the **secret zero** problem.

### Prefer Workload Identity

Rather than copying a `VAULT_ROOT_TOKEN` or static cloud access key into environment variables, let the workload prove its identity through runtime-supported mechanisms, such as:

- **Managed workload identities** bound to cloud-hosted apps or virtual machines.
- **OIDC workload identity federation** in pipelines/deployments, constrained by issuer, audience, subject, and trust conditions.
- **Service identities** authenticated via mTLS/certificates, SPIFFE/SPIRE, or equivalent properly designed systems.
- **Audience-bound Kubernetes service account tokens** with short lifetimes trusted by the secret manager, rather than overly broad default tokens.

Ideal access flow:

~~~mermaid
sequenceDiagram
    participant App as Billing Worker
    participant ID as Workload Identity Provider
    participant Vault as Secret Manager
    participant AS as OAuth Authorization Server
    participant API as Invoice API
    App->>ID: Fetch short-lived workload identity proof
    ID-->>App: Audience-matching identity assertion
    App->>Vault: Authenticate / read permitted secret
    Vault->>Vault: Verify identity, IAM policy, audit
    Vault-->>App: Permitted client credential
    App->>AS: Client authentication + grant/scope/resource
    AS-->>App: Short-lived access token
    App->>API: Call API with token
    API->>API: Validate issuer, aud, exp, scope, and data permissions
~~~

**Bound permissions at both hops:** workload identity authorizes reading **one specific secret**, while the AS decides which **scopes/audiences** the client receives. Reading a client secret does not let the AS skip grant checks; a validly signed access token does not let the RS skip tenant/object permission checks.

### Bootstrap Practices to Forbid

1. Never bake **root/admin vault tokens** into container images, init scripts, Helm values, or committed files.
2. Never let a production service read secrets for every environment or tenant.
3. Never trust a `client_id` or service-account name supplied by an HTTP caller as workload identity.
4. Never log identity assertions, vault access tokens, or AS credentials.
5. Never grant blanket `list/read/update/delete` when a workload only needs **read**; separate writer/rotation actors.

Credentials used to access the secret manager also have their own **TTLs, refreshes, revocation, and auditing**. Using workload identity does not allow a service to escalate its own privileges.

## 5. Designing Namespaces, IAM, and Environments

Suppose a system has `dev`, `staging`, and `prod` environments, each running a Billing Worker and a Payment Worker. A multi-tenant organization also holds per-customer data.

~~~text
prod/
  billing-worker/
    oauth-client-credential
    trusted-issuer-config  (not necessarily a secret)
  payment-worker/
    oauth-client-credential

staging/
  billing-worker/
    oauth-client-credential
~~~

Names merely illustrate separation. A least-privilege policy:

| Principal | Resource | Permissions to Grant |
|---|---|---|
| `prod/billing-worker` | `prod/billing-worker/oauth-client-credential` | **Read** |
| `prod/payment-worker` | `prod/payment-worker/oauth-client-credential` | **Read** |
| `prod/billing-worker` | Payment Worker's secrets | **Deny** |
| `staging/billing-worker` | Production secrets | **Deny** |
| Authorized rotation controller | Specific secret requiring rotation | **Write/version** per workflow, not default vault-wide access |
| Security auditor | Authorized access/event metadata | **Read audit**, without reading plaintext secrets |

Separate **runtime identities**, **deployment identities**, **log viewers**, and **secret administrators**. A CI pipeline with deployment rights does not automatically need to download all production plaintext secrets. Break-glass, dual control, and off-hours access alerts may be appropriate, yet never grant those privileges to normal application workloads.

### Multi-Tenancy Is More Than Naming Conventions

With thousands of tenants, do not let an application concatenate a URL-supplied `tenantId` to read arbitrary secrets:

~~~text
UNSAFE:
  secretName = "prod/" + request.query.tenantId + "/token"
~~~

HTTP input does not prove tenant authorization. Verify caller identity, tenant membership, and a controlled tenant-to-secret mapping **before** selecting a secret; workload IAM must also restrict readable scopes. If a service legitimately accesses multiple tenants' secrets, build a broker/policy enforcing resource-level authorization rather than granting wildcard permissions and trusting the frontend to pass the right tenant.

## 6. Encryption at Rest, in Transit, and in Memory

### Encryption at Rest Is Not the Whole Story

Secret managers typically encrypt secrets at rest, often using KMS and envelope encryption. Concept:

~~~text
plaintext secret
    -> encrypt with data encryption key (DEK)
    -> store ciphertext in secret manager
    -> DEK protected by key-encryption key (KEK)/KMS
~~~

Technical details depend on the product. Security must also account for who is allowed to call **decrypt/read**; if a compromised principal holds that permission, on-disk encryption does not stop it from retrieving plaintext via legitimate API calls.

### Encryption in Transit

Application -> secret manager and application -> AS channels must use **properly verified TLS**; avoid disabling certificate checks to work around environment issues. Internal hops/proxies belong in the threat model too. Secrets must never appear in URLs/query strings where access logs, history, or tracing can capture them.

### Plaintext at Runtime

After fetching a secret, the app must use it to authenticate or sign, bringing plaintext/key material into RAM:

- Never print secrets to `stdout`/`stderr`, exception messages, shared heap dumps, or APM systems.
- Minimize RAM lifetime and cross-module visibility.
- Prefer APIs accepting byte/char arrays or **signing handles** over passing secrets through multiple immutable strings.
- When using `byte[]` or `char[]`, zero arrays after use; still, **do not promise** all copies in HTTP libraries/the JVM are gone.
- Never dump secrets into environment variables merely because "they aren't in Git": process inspection, child processes, diagnostic dumps, or container configs can expose them depending on the environment.

**Never claim "a secret manager guarantees tokens can never leak."** It limits exposure during storage and access control, whereas protection during use remains the application's and runtime's responsibility.

## 7. Short-Lived Access Tokens: Cache at Runtime Instead of Reading Vault per Request

For a confidential client calling APIs via `client_credentials`:

~~~text
Billing Worker --(workload identity)--> Secret Manager
      fetches OAuth client credential when needed
Billing Worker --(token request)------> Authorization Server
      receives access token expires_in=900
Billing Worker --(bearer)------------> Invoice API
      reuses access token until near expiration
~~~

**Why not store access tokens in the secret manager per request?**

1. Access tokens have short TTLs and usually serve only **one runtime or workload set**.
2. Every secret manager read adds latency, quota usage, cost, and a dependency on a central service.
3. A leaked bearer token remains usable at the RS; the vault does not make the token sender-constrained.
4. Distributing one access token across too many workloads **increases the number of places it can be copied**.
5. Caching in RAM with short TTLs is simpler and reduces load on both the AS and vault.

**Avoid the opposite extreme:** if many replicas constantly request fresh tokens, the AS can suffer a `token issuance storm`. Use **per-process** caches/single-flight, refresh jitter, per-client rate limits, and controlled sharing only when genuinely required. Sharing an access token across all replicas should be done only after assessing leakage surface, workload privileges, and sender-binding architecture.

### Caching Principles

| Condition | Recommended Policy |
|---|---|
| **Expiration** | Never cache beyond actual `expires_in` or `exp`; refresh early with a buffer and jitter |
| **Cache key** | Key by issuer, client, resource/audience, scope, and token type; never share one token across all APIs |
| **AS failure** | If cached token is still valid and policy permits, continue using it; never use expired tokens |
| **Secret manager failure** | Never fall back to hardcoded secrets; use valid cached credentials within bounds or fail safely |
| **Concurrency** | Single-flight/acquisition lock so concurrent requests do not stampede token requests |
| **Secret change** | Refresh cached credentials by version/TTL and handle older versions during rotation |
| **Logging** | Log correlation IDs, expiry/rates, and error codes; never log access tokens |

### At the Resource Server

Invoice API does not care whether the client kept credentials in a vault or memory. It must verify **the received access token itself**:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "billing-worker",
  "aud": "invoice-api",
  "scope": "invoice:read",
  "iat": 1800000000,
  "exp": 1800000900
}
~~~

This JWT is an illustrative payload only, **not a signed token**. The API must verify signature/keys, issuer, audience, timestamps, proper access-token profile, scope, and business permissions. For **opaque access tokens**, the API can use AS introspection. A token fetched via a secret manager **must never be trusted more** than a token obtained via any other valid issuance path.

## 8. Java: A TokenProvider Using a Secret Manager Safely

The following example uses **Java 17 and hypothetical interfaces** to illustrate integration structure. It is **architectural demonstration code**, not a cloud/vendor SDK. The provider acquires access tokens via `client_credentials`, caches them briefly, and reads the secret only when minting a new token.

~~~java
interface SecretReader {
    // Implementation uses workload identity inside SDK/sidecar.
    // Never accept arbitrary credentials from HTTP requests to choose read permissions.
    SecretValue read(String allowedSecretName);
}

interface SecretValue extends AutoCloseable {
    char[] copyAsChars();
    String version();
    @Override void close();
}

interface OAuthClient {
    IssuedToken clientCredentials(
        String clientId, char[] clientSecret, String resource,
        String scope);
}

record IssuedToken(String accessToken, long expiresInSeconds,
                   String tokenType) {}

record CacheEntry(String accessToken, Instant expiresAt) {}

final class ServiceAccessTokenProvider {
    private static final Duration EXPIRY_SKEW = Duration.ofSeconds(45);
    private final SecretReader secretReader;
    private final OAuthClient oauth;
    private final Clock clock;
    private CacheEntry cache;

    ServiceAccessTokenProvider(SecretReader secrets, OAuthClient oauth,
                               Clock clock) {
        this.secretReader = secrets;
        this.oauth = oauth;
        this.clock = clock;
    }

    // synchronized = single-flight within ONE process, not across pods.
    synchronized String tokenForInvoiceApi() {
        Instant now = clock.instant();
        if (cache != null &&
            now.plus(EXPIRY_SKEW).isBefore(cache.expiresAt())) {
            return cache.accessToken();
        }

        try (SecretValue value =
                 secretReader.read("prod/billing/oauth-client-secret")) {
            char[] secret = value.copyAsChars();
            try {
                IssuedToken issued = oauth.clientCredentials(
                    "billing-worker", secret,
                    "https://api.example.test/invoices",
                    "invoice:read");
                if (!"Bearer".equalsIgnoreCase(issued.tokenType()) ||
                    issued.expiresInSeconds() <= 60 ||
                    issued.accessToken() == null ||
                    issued.accessToken().isBlank()) {
                    throw new IllegalStateException(
                        "Invalid token endpoint response");
                }
                cache = new CacheEntry(
                    issued.accessToken(),
                    now.plusSeconds(issued.expiresInSeconds()));
                return cache.accessToken();
            } finally {
                Arrays.fill(secret, '\0');
            }
        }
    }
}
~~~

**Important limitations of this example:**

- `OAuthClient` must perform standards-compliant client authentication and HTTPS token endpoint requests, verify the trusted AS, handle OAuth errors, retry/backoff, and pass `resource` **only when supported by the AS**. `resource` refers to Resource Indicators (RFC 8707), not a self-invented claim name.
- `expiresInSeconds` is in seconds; anchoring cache lifetime to response receipt time is only an **approximation**. Production code must account for latency, clock skew, and actual AS-committed expiration.
- `synchronized` synchronizes within **one JVM**. Multiple replicas have separate caches; rate limits and jitter are needed to avoid flooding the AS.
- Zeroing `char[]` shortens the lifetime of one credential copy, yet SDKs/HTTP clients may still allocate other copies. `String accessToken` in the JVM is not easily wiped before GC; minimize dumps/leaks and keep TTLs short.
- A token response does not prove object-level permissions; **Invoice API** must still check `aud`, `scope`, and data permissions. The client provider cannot infer server acceptance from `expires_in`.
- The fixed secret name in code is only an **identifier**, not a credential. In real deployments, configure an allowlist of secret names with reviews/IAM policies.
- If the AS requires `private_key_jwt` or mTLS, use proper signing APIs/keystores instead of pulling private keys into a `char[]` like this.

## 9. Refresh Tokens: Why a Secret Manager May Still Fall Short

Suppose a BFF holds a refresh token to call APIs on a user's behalf. After each successful refresh, the AS enforces **refresh token rotation**:

~~~text
R0 --refresh--> access token A1 + refresh token R1
R0 = USED
R1 = ACTIVE
~~~

If the BFF stores R0 in a secret manager yet **updates to R1 non-atomically**, multiple instances can read R0 simultaneously and call the token endpoint concurrently:

~~~mermaid
sequenceDiagram
    participant B1 as BFF replica 1
    participant B2 as BFF replica 2
    participant V as Secret Manager
    participant AS as Authorization Server
    B1->>V: Read refresh token R0
    B2->>V: Read refresh token R0
    B1->>AS: Refresh R0
    AS-->>B1: A1 + R1, R0 now USED
    B2->>AS: Refresh R0
    AS-->>B2: invalid_grant / reuse detected
    Note over V,AS: AS may revoke entire family due to reuse
~~~

**Secret versioning is not inherently true compare-and-set.** Some products manage versions/labels without offering an application-level **read version N -> write N+1 only if N is still current** transaction. Even when a vault updates atomically, **the AS consumed R0 in a separate system**, so the two steps do not share one distributed transaction.

### Minimum Requirements When Storing Refresh Tokens Client-Side

1. **Clear owner per session/grant:** Client ID, user/session, token family/grant, scope, and associated privileges must link from trusted sources.
2. **Encrypt secrets at rest:** Separate permissions across users/tenants and workloads; never dump plaintext in logs or arbitrary backups.
3. **Single-flight refresh:** Only one worker/instance calls the AS with the current refresh token per session, using reliable locks/leases/CAS.
4. **Update new tokens carefully:** Once the AS returns R1, persist R1 consistently, handling lost responses/write errors.
5. **Never replay R0 indefinitely:** `invalid_grant` must transition to session invalidation or reauthentication per policy.
6. **Revocation and incident handling:** Logout, reuse, permission changes, or suspected theft must halt refreshes and revoke the family at the AS when applicable.
7. **Retention:** Purge old values/backups per policy without breaking AS-side reuse detection.

For large user session counts, a common data-appropriate design is a **transactional session/refresh-grant DB**, encrypting refresh token values with KMS-managed keys plus per-session caching/locking. The secret manager/KMS handles **encryption keys**, while the DB holds ciphertext alongside lookup keys and version numbers. Evaluate team capability, scale, and compliance/operational needs; an encrypted DB is not automatically safer than a vault without proper design.

### Client Side vs. Authorization Server Side

| Component | What Must It Do with Refresh Tokens? | Suitable Storage Pattern |
|---|---|---|
| **Client/BFF** | Must retrieve the **actual token value** to send to `/token` next time | Encrypted secret decryptable when needed, with concurrency control |
| **Authorization Server** | Must look up issued tokens and track ACTIVE/USED/REVOKED state and lineage | High-entropy opaque tokens can be stored as **hash/HMAC digests** and family metadata in a DB; plaintext not required |

The AS must **detect reuse and revoke descendant tokens**, not merely store secrets. Dumping all refresh tokens into a secret manager does not replace the AS's grant/family state machine.

## 10. Managing Secret Rotation and Versioning Properly

**Secret rotation** (rotating client secrets/keys) and **refresh token rotation** (replacing tokens on every refresh) operate differently.

### Client Secret Rotation

A practical sequence when the AS supports **two overlapping credentials**:

1. Create a **new client secret** or credential at the AS under authorized permissions.
2. Save the new secret as a new version in the secret manager; keep read access restricted to the exact workload.
3. Deploy/refresh the client to pick up the new version; verify token endpoint requests succeed.
4. Monitor `invalid_client` errors and confirm all replicas have switched to the new secret.
5. Disable/delete the old secret at the AS once clients have migrated; bound the overlap window.
6. Clean up old version access/retention and audit logs.

**If the AS does not support overlapping credentials**, plan a coordinated cutover/downtime window or alternative strategy. Never assume every OAuth AS allows multiple simultaneous client secrets, and never rotate the vault secret first expecting the AS to discover it automatically.

### Signing Key Rotation

For an AS signing JWTs with asymmetric keys, consider:

- **Private keys** managed in an HSM/KMS or proper key storage; prefer signing via API without exporting keys.
- **Public keys/JWKS** published to RSs and cached per policy; these are **not secrets**.
- Timing of `kid`/signing-key rotation must account for **unexpired access tokens** and JWKS caching at resource servers.
- Never retire old verification keys too early and break valid tokens unexpectedly, unless an **emergency key compromise** demands immediate cutoff.
- Rotating signing keys **does not revoke refresh tokens** or replace grant management.

### Rotating a Secret Does Not Revoke Issued Tokens

If a client secret leaks and is rotated:

- Invalidate the old secret at the AS per policy.
- **Previously issued access tokens** may remain valid until `exp` or until the RS checks revocation.
- **Refresh tokens** may need revocation, rebinding, or policy enforcement so compromised sessions cannot keep minting access tokens.

Similarly, deleting a version containing a bearer access token from a secret manager **does not cause resource servers validating that token to reject it**. Token state must be handled at the AS/RS.

## 11. When the Secret Manager Is Unavailable: Caching, Fallbacks, and Circuit Breakers

A backend may depend on both a secret manager and an AS. If credentials live only in the vault and the vault suffers an outage, minting new tokens can fail even while cached access tokens remain valid.

| Scenario | Recommended Behavior | What Not to Do |
|---|---|---|
| Vault outage, valid access token still cached | Continue using **within valid lifetime** per policy | Extend `exp` artificially or skip RS token checks |
| Vault outage, access token expired | Fail safely or retry with backoff/circuit breaker | Use expired tokens or hardcode emergency secrets in code |
| AS outage while token unexpired | Keep sending requests with current token if RS accepts | Flood AS with refresh requests on every API call |
| AS outage during refresh token rotation | Preserve session state, handle timeout/retry per policy | Assume AS never processed the request and replay R0 endlessly |
| Secret version revoked | Stop using disabled credential, invalidate caches as needed | Keep old secret in memory indefinitely |
| KMS/keystore unable to sign | Block affected token/credential issuance per policy, alert | Disable signature verification or fall back to an insecure default key |

**Failing open** at "secret access" or "accepting unverified tokens" turns an availability outage into a security vulnerability. Unlike secondary quotas, **core authentication and authorization must never be bypassed** to preserve availability.

### Balancing Caching Against Rotation and Revocation

In-process credential caching lowers latency but delays noticing fresh or revoked secrets. Include:

- **Finite** cache TTLs and event-driven invalidation where feasible.
- Monitoring of `secret_version` and cache refresh timestamps **without logging secrets**.
- Handling sudden old-version revocation: clear cache and attempt reading the new version under valid identity without looping infinitely.
- Quotas and jitter when many replicas fetch secrets or access tokens together after recovery.
- Distinguishing **permission denied (403)** from **network/transient errors (timeout/5xx)** so IAM denials are not retried forever.

## 12. Observability, Auditing, and Operational Authorization

A system using a secret manager should log **secret access**, not **secret values**:

| Event | Safe to Log | Never Log |
|---|---|---|
| Workload reads secret | Workload ID, secret name/ID, version, timestamp, outcome, correlation ID | Plaintext client secret, refresh token, private key |
| Credential rotation | Authorized actor, old/new versions, cutover status, rollback plan | New secret string in tickets/chats/logs |
| Access token issuance | Verified Client ID, grant type, resource, controlled scope metadata, expiry, request ID | Full access token/refresh token |
| Secret access denied | Principal, internal policy reason, resource, frequency | Plaintext secret, other tenants' data |
| Refresh reuse | Internal grant/family ID, event type, correlation ID | Replayed refresh token |
| Incident revocation | Secret/token/grant scope, actor, reason, timestamp, affected systems | Private keys or tokens in incident reports |

Note that **metadata can also be sensitive**: secret names might reveal products/tenants; subject IDs can be personal data. Restrict access to audit logs, set sensible retention, and avoid ultra-high-cardinality per-session/per-token metric labels.

### Checking Whether Least Privilege Is Truly Enforced

1. Is a service needing only **read** access to its credential denied when trying **update/delete**?
2. Is a staging service denied when requesting production secrets?
3. Can a tenant/workload read another tenant's tokens or secrets by changing an ID/path?
4. Can staff with log-read permissions extract plaintext secrets or backups?
5. When a workload identity expires, is revoked, or switches audience, does the secret manager deny access?
6. When an old secret version is disabled, does the system stop using it after a reasonable TTL/invalidation?

**Secret access logs** help detect workloads suddenly reading unrelated secrets. Yet audit stores themselves must be locked down so logs do not become an exposure vector.

## 13. Token/Secret Leak Incidents: Revoke at the Right Layer

Suppose someone accidentally posts Billing Worker's **client secret** in a public ticket. Remediation is not merely "delete the ticket and remove the secret from the vault."

### Layered Response Procedure

1. **Stop further exposure:** scrub from public tickets, stop logging, check images/configs/CI; assume the secret was copied.
2. **Identify the secret type:** OAuth client secret, refresh token, access token, or private key? Who could use it and how wide is the blast radius?
3. **Invalidate at the issuing/verifying authority:** rotate/revoke the client secret at the AS, revoke refresh grants/token families if needed, disable compromised keys via key-management procedures.
4. **Update the secret manager:** create a new version, verify workload IAM bindings, disable/delete the old version in sequence to avoid unplanned outages.
5. **Address issued tokens:** evaluate TTLs, audience/scope, introspection/denylist, or RS revocation policies. Deleting the secret from the vault alone **is insufficient**.
6. **Audit review:** who read the secret, were there anomalous token issuances, were access tokens misused, what resource data was accessed?
7. **Recover and prevent recurrence:** secret scanning, least privilege, log redaction, issuance rate limits, tenant checks, rotation drills.

A **compromised JWT signing key** allows attackers to mint forged tokens trusted by RSs while the key remains accepted; its severity differs from a single client's access token leaking. Scope revocation and response according to the **secret type and trust boundary**.

### Who Gets to "View the Secret" During Incident Response?

Never routinely ask support teams to screenshot or paste plaintext secrets into chat/tickets. During investigation, rely on **secret IDs, versions, audit events, fingerprints, or timestamps**; grant time-bounded, approved break-glass read access only if genuinely required, then revoke afterward.

## 14. Testing: Do Not Verify Only "Can Read Secret"

| Scenario | Setup | Expected Result |
|---|---|---|
| **Valid workload** | Billing Worker uses right identity, reads its own credential | Succeeds over TLS, accesses only permitted secret |
| **Unauthorized workload** | Payment Worker requests Billing secret | **Deny**, audited, returns no value |
| **Wrong environment** | Staging identity requests prod secret | **Deny** |
| **Manipulated tenant input** | Client alters `tenant_id` in request to pick secret | Cannot read another tenant's secret |
| **Forged/expired identity** | Workload proof has wrong issuer/audience/expiry | Secret manager rejects authentication |
| **Short-lived access token** | Multiple API calls while token unexpired | Served from cache per policy; no continuous vault/AS calls |
| **Access token wrong audience** | Token with `aud=report-api` calls Invoice API | RS rejects regardless of secret origin in vault |
| **Expired access token** | Vault/AS unavailable while cached token passed `exp` | Never calls API with expired token |
| **Vault outage** | Timeout/5xx reading secret | Backoff/circuit breaker; no hardcoded fallback secret |
| **Client secret rotation** | AS and vault carry old/new versions during cutover | Client transitions cleanly with no unplanned outage; old credential revoked |
| **Rotated vault, forgot AS** | New vault version unregistered at AS | Does not assume vault update forces AS acceptance |
| **Deleted old secret** | Already-issued access tokens remain active | RS follows independent expiry/revocation; vault deletion is not revocation |
| **Concurrent refresh rotation** | Two BFF replicas both read R0 | No parallel policy-breaking branches; single-flight/CAS/AS reuse detection |
| **Lost R1 response** | AS consumed R0 yet BFF failed to save R1 | No infinite R0 replay; clean recovery/reauth |
| **Secret dump/log leak** | Inspect allowed access logs, tracers, crash reports | Zero plaintext tokens/secrets |
| **Non-exportable KMS JWT signing** | AS signs via handle | App needs no private-key export permission |
| **IAM revocation** | Read permission revoked | Workload stops reading with revoked identity |
| **Compromised secret-manager read identity** | Check blast radius of workload's permissions | Readable secret set is minimal; alerts/anomaly detection fire |
| **DPoP/mTLS binding** | Attacker steals token string without key | API/AS rejects per sender-constrained profile |
| **Cross-region outage** | One secret manager region fails | Fallback/availability per policy without dropping auth |

### Scenario Exercise

A system has three components:

~~~text
Billing Worker:
  OAuth client_id = billing-worker
  Client secret   = prod/billing/oauth-client-secret
  Access token    = aud=invoice-api, scope=invoice:read, TTL=15 minutes

Invoice API:
  Accepts tokens with aud=invoice-api

Auth Server:
  Issues access tokens via client_credentials
~~~

**Question 1. Should the 15-minute access token be stored as a new secret manager version on every issuance?**

**Usually no.** Billing Worker should cache the access token in runtime memory per TTL/expiry and request a new one when nearing expiration. Creating versions for every short-lived access token adds secret sprawl, latency, and exposure risk without improving security.

**Question 2. If Billing Worker needs the client secret to request tokens, how should it fetch it?**

Use a **verified workload identity**, secret-specific IAM read access, verified TLS, and bounded credential caching. Never embed a root vault token in containers for "convenience."

**Question 3. If an attacker steals the active access token from RAM, does keeping the client secret in the vault save you?**

**Not directly.** With a bearer access token, the attacker can still call Invoice API within its validity window and granted scope. You need tight scope/audience/TTL, sender-binding where appropriate, rate limits, and data authorization at the RS.

**Question 4. If the client secret leaks, is deleting the old secret manager version sufficient?**

**No.** You must disable the old credential at the **AS**, deploy the new credential in proper sequence, evaluate revoking related tokens/grants, and review audit logs.

**Question 5. If Billing Worker's grant were switched to a rotated refresh token R0, could multiple replicas read R0 from the vault and refresh simultaneously?**

**No.** You need coordination/single-flight and stateful token updates. Vault versioning does not guarantee single-use AS refresh rotation cluster-wide; races can trigger reuse detection and family revocation.

**Question 6. In a system with one million user sessions, must every refresh token live inside the secret manager?**

**No.** You need a storage design with access control, encryption, transactions, and rotation support; a ciphertext DB using KMS-managed keys is one option, evaluated against scale, retention, and threat model. The AS must track grant/family state appropriately to stop replay.

## 15. Design Checklist for Tokens in Secret Managers

1. **Classify secrets accurately:** access token, refresh token, client secret, private key, ID token, or public metadata? Distinguished JWT/opaque and bearer/sender-constrained?
2. **Match storage to lifecycle:** short-lived access tokens cached in RAM; dynamic refresh grants in transactional DB; private keys in KMS/HSM?
3. **Solve secret zero:** do workloads use managed identity/federation instead of hardcoded root vault tokens?
4. **Least privilege:** separate IAM read/write; isolate services, environments, and tenants; avoid unnecessary wildcards?
5. **Protect at rest and in transit:** encryption at rest, KMS key policies, TLS, backups, and log redaction along trust boundaries?
6. **Protect at runtime:** minimize plaintext lifetime, prevent heap/log/crash exposure, isolate processes and egress?
7. **Cache sensibly:** key token caches by issuer/client/audience/scope and expiry, avoiding vault/AS reads on every API call?
8. **Safe rotation:** coordinate client secret/key rotation with AS, use versioning/cutover, avoid confusing it with refresh token rotation?
9. **Dynamic refresh tokens:** enforce single-flight, transactions/CAS, reuse detection, and lost-response/reauth plans?
10. **Revoke in the right place:** pair vault secret deletion with AS/RS invalidation where needed; never assume the vault revokes OAuth tokens?
11. **Keep token validation:** does the RS still check `iss`, signature/introspection, `aud`, `exp`, scope, token profile, and object permissions?
12. **Do not trade security for availability:** vault/KMS outages handled with backoff, valid caches, circuit breakers, and fail-safe behavior?
13. **Secret-free auditing:** log only necessary metadata; restrict audit viewers and retention?
14. **Test attack paths:** cross-environment/tenant IAM misuse, compromised workload, stolen access token, concurrent refresh, revoked versions, and logging leaks?

**Remember:** A secret manager is **one protective layer for storing and distributing secrets**, not a default bucket for **every token**. Choose based on **token type, consumer, lifetime, churn rate, and transactional needs**. Long-lived backend credentials fit well in a secret manager; critical signing keys often belong in KMS/HSM; short-lived access tokens usually belong in a TTL cache; per-session refresh tokens require rotation protection and grant state. Ultimately, **the OAuth AS must issue properly**, **the Resource Server must verify tokens and authorize**, and **deleting a secret in a vault never replaces revoking tokens at the authoritative server**.

### Standards and References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access tokens, refresh tokens, client authentication, and the token endpoint.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer token rights upon possession and storage/transport risks.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth protections, public clients, refresh token rotation, and mitigating token leakage.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `aud`, `exp` claims and JWT verification.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token profile and OAuth claims.
- **RFC 7662 — OAuth 2.0 Token Introspection:** checking token status and context at Resource Servers.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token/grant invalidation mechanism, distinct from deleting copies in a secret manager.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** specifying target resources when requesting tokens.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** client auth and certificate-bound access tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** binding tokens to sender keys.
- **OWASP Secrets Management Cheat Sheet:** principles for secret protection, authorization, rotation, logging, and lifecycle handling.
