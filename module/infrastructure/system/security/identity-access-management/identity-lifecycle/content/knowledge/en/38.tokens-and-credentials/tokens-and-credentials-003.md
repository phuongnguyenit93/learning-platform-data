# API Keys in IAM: Issuance, Protection, Usage, and Credential Revocation

An **API key** is a credential value sent by an application or service alongside an API request so that the service provider can **identify and/or authenticate the client** according to its mechanism. Most common is a **bearer secret API key**: **anyone holding the valid key value can exercise the privileges bound to that key**, unless additional controls apply such as caller source restrictions, mTLS, request signing, or resource-level policies.

For example, the workload `report-sync-prod` needs to write aggregated data to the Reporting API. The system issues an API key scoped only to `reports.write` on tenant `org-17`. If the key leaks, anyone possessing it can attempt to send requests under that workload's identity. Therefore, proper key issuance is not simply generating a secret string—it requires governing **purpose, owning principal, storage location, access privileges, expiration, usage levels, rotation capability, and verified revocation**.

This lesson belongs to the **Tokens and Credentials** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module. The module explores identity lifecycle management under **Joiner–Mover–Leaver (JML)**: verification, account creation, entitlement provisioning, reviews, and revocation when roles or relationships change; connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**. In this context, an API key is a **credential**, not identical to a human identity or role, and needs its own lifecycle bound to a workload or accountable owner.

After this lesson, you will be able to explain API key mechanisms and risks; distinguish them from access tokens, client secrets, and HMAC signing keys; design high-entropy random key issuance; store keys as hashes or in appropriate secret managers; control key transmission, privilege scope, and quotas; establish rotation/revocation workflows; respond to key exposure incidents; and reconcile effective privileges and audits under JML.

> **Key principle:** An API key is **access proof according to the API's mechanism**, not proof that an end-user was approved to perform every business operation. API key authentication must be paired with **authorization** across action, resource, tenant, identity status, and current policy.

## 1. What Need Does an API Key Solve?

An API often needs to know **which client is calling** in order to:
- Distinguish application A from application B.
- Apply quotas, rate limits, and usage statistics.
- Decide which endpoints, operations, or resources the client may invoke.
- Revoke access when a client is no longer valid.
- Investigate anomalous requests tied to a credential or principal.
- Bill/meter usage under contracts or product tiers where applicable.

In a simple system, an API gateway reads the key from a header, looks up the key record, and maps it to a client. In a mature system, this step combines **IAM, roles/scopes, ABAC, policy engines, auditing, and credential lifecycles**.

### 1.1. “Knowing Which Client” Differs from “What the Client May Do”

| Question | Processing Layer | Example |
| --- | --- | --- |
| Who sent the credential? | Credential authentication | Key matches `key-7f92` |
| Which principal owns the key? | Identity mapping | `report-sync-prod` |
| Is the principal still valid? | Identity/workload lifecycle | Workload ACTIVE, owner still verifiable |
| Is the key still usable? | Credential state | ACTIVE, unexpired, not revoked |
| What is this request authorized to do? | Authorization | `reports.write` on `org-17` |
| Are there context restrictions? | ABAC/PBAC, network policy | Production only and matching tenant |
| Are rate/quota limits exceeded? | Rate limiting/usage policy | 100 requests/minute per illustrative policy |
| Is the action business-valid? | Resource/service PEP | Only write approved reports |

**A valid key does not mean every endpoint is permitted.** The same key might only be allowed to read data in one project, without deleting resources or granting new permissions.

## 2. Is an API Key an Identity, Account, Token, or Credential?

Important distinctions:

| Concept | Function | Example |
| --- | --- | --- |
| **Human identity** | Identity of a person | Employee `iam-user-1042` |
| **Service/workload identity** | Identity of an app/job | `report-sync-prod` |
| **Account/principal** | Entity managed by a target | `service-principal-883` |
| **API key** | Credential proving API calling rights by design | Secret bound to `keyId=k-008` |
| **Access token** | System-issued access credential/delegation | OAuth bearer access token |
| **Entitlement/scope** | Permission a principal/key is allowed to use | `reports.write` |
| **Grant/assignment** | Source granting permission | Approved request or role |
| **Session/request context** | Time and environment of use | IP, TLS, tenant, request ID |

One principal may hold **multiple API keys** to separate environments, consumers, or support rotation. Legacy systems also sometimes issue **a single shared key across multiple applications**—a condition to flag as a risk to remediate.

**An API key itself is not a “user.”** If user Binh asks a backend to execute a payment using a service's API key, you must verify **Binh's permissions and the transaction**, rather than treating the service account as an independent approver.

### 2.1. API Keys Have No Single Universal Format

APIs may accept them via:
- Custom headers like `X-API-Key`.
- The `Authorization` header with a provider-defined scheme.
- Product-specific parameters or specialized authentication mechanisms.
- Request signatures generated from a secret/key instead of sending the secret directly.

**Do not assume every `Authorization: Bearer ...` header contains an OAuth token**, nor assume every API key is transmitted as a bearer token. Usage and security properties are defined by the protocol/provider.

## 3. Distinguishing API Keys, OAuth Access Tokens, and Other Credentials

| Type | Used For | Lifecycle Characteristics | What to Watch Out For |
| --- | --- | --- | --- |
| **Secret API key** | Authenticating/identifying a client per API | May be long-lived or have expiry per platform | Leaked key can be reused directly |
| **OAuth access token** | Calling resource servers per granted rights | Usually short-lived, issuer/audience/scope | Self-contained tokens may remain valid after role changes |
| **OAuth refresh token** | Obtaining new access tokens under a grant | Dedicated rotation/revocation policies | Leaked token can prolong access |
| **OAuth client secret** | Authenticating confidential OAuth client to AS | Rotatable/expirable | Should not be treated as an access token for resource APIs |
| **ID token (OIDC)** | Conveying authentication event info to RP | Depends on OIDC flow | Never use instead of access token for APIs |
| **mTLS certificate/key** | Channel or workload authentication | Cert expiry, private key lifecycle | Authentication alone does not grant all business privileges |
| **HMAC signing secret** | Creating/verifying request MACs | Key rotation and signature verification | Needs canonicalization/timestamp/nonce anti-replay |
| **SSH key** | Authenticating to SSH servers | Authorized keys/certificate policy | Does not govern HTTP API permissions |

### 3.1. When to Use API Keys vs. OAuth

API keys can fit when an API needs a **simple client credential** and privileges can be tightly scoped, such as provider-supported server-to-server integrations. OAuth is often useful when **standardized delegation**, short-lived tokens, multiple resources, consent/delegation, or policies between an authorization server and resource servers are needed.

However, **there is no absolute rule that API keys are always less secure than OAuth**. A narrowly scoped API key stored in a vault, well-rotated, and paired with a strict PEP can be governed better than an overly broad access token. Conversely, a long-lived API key shared across all services is high risk.

### 3.2. Public/Publishable Keys Differ from Secret API Keys

Some platforms provide a **publishable key** to identify a project client-side/in-browser and a **secret key** strictly for server-side use. A publishable key **must not be treated as a secret credential**; all sensitive actions must be protected by genuine server-side authorization.

Do not use domain/referrer *allowlists* as proof that **a secret key can be embedded into browser JavaScript or mobile apps**. Secrets bundled into client code can be extracted.

## 4. What Purposes Do API Keys Typically Serve?

| Purpose | Example | Design Conditions |
| --- | --- | --- |
| Service-to-service | `order-api` calls `inventory-api` | Dedicated principal, action/resource scope |
| SaaS integration | Syncing CRM and helpdesk | Owner, tenant, precise CRUD permissions |
| Batch/ETL | Writing report outputs | Dataset, schedule, credential lifecycle |
| CI/CD | Publishing artifacts or deploying | Environment isolation, privilege limits |
| Monitoring | Pushing metrics/logs | Key scoped solely to telemetry writes |
| Backup/restore | Writing copies or restoring | Separate backup-creation from delete/restore permissions |
| Partner API | Partner calling endpoints | Contractual scope, rate/quota, expiry |
| Automation/robot | Maintenance script per job | Do not use personal keys to substitute machine privileges |
| Emergency integration | Incident mitigation automation | TTL, compensating controls, post-review |

**“Used for integration” is insufficient as a purpose statement.** Specify workload, API, actions, resources, environment, owner, and duration of use.

## 5. Designing the Key String: Random, Unpredictable, and Identifiable

For **bearer secret API keys**, security relies on attackers being **unable to guess the secret value** and the server protecting it throughout its lifecycle.

One feasible design:

```text
ak_live_<keyId>.<randomSecret>

ak_live_      : type/environment prefix, NOT secret
<keyId>       : public ID used to look up credential record
<randomSecret>: string generated from CSPRNG, must be kept confidential
```

This example only **illustrates structure**, not a mandatory API key standard. No real values are provided in this document.

### 5.1. Randomness/Entropy

A secret generated from **32 random bytes using a CSPRNG** has up to **256 bits of entropy**, sufficiently large for most modern secret API key designs. Other sizes may be chosen based on threat model and system standards.

Do not use:
- Usernames, emails, employee IDs.
- Timestamps combined with counters.
- UUIDs generated without cryptographic entropy guarantees.
- `Math.random` or non-cryptographic PRNGs.
- Hashes of application names, default passwords, or a shared secret.

**Display length does not equal entropy.** A long base64 string derived from a predictable timestamp remains insecure.

### 5.2. Key ID Is Not a Secret

`keyId` can be stored and shown in inventories/audits for administration. However, it **must never be sufficient for authentication**. The server must verify the secret portion or corresponding cryptographic proof.

If using a prefix for fast lookup, avoid leaking excessive unnecessary details in logs and avoid treating the prefix as a complete security check.

### 5.3. Java Secret Generation Example

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class ApiKeySecretGenerator {
    private static final SecureRandom RNG = new SecureRandom();

    private ApiKeySecretGenerator() {}

    public static String generateSecret() {
        byte[] bytes = new byte[32]; // 256-bit random secret
        RNG.nextBytes(bytes);

        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }
}
```

This snippet only illustrates **secret generation**. A real system must also generate a unique key ID, bind principal and scope, store a hash, apply expiration, audit, return the secret only over a protected channel, and **never log the returned value**.

## 6. Generating, Issuing, and Displaying the Key Once

A trustworthy key issuance process should follow this sequence:

1. Verify subject/workload and **owner**.
2. Define **purpose**, target, tenant, and least privilege.
3. Check approvals, SoD, risk tier, and policy.
4. Generate secret using CSPRNG in a trusted environment.
5. Store **metadata and verifier** so the server can authenticate without storing raw keys unless required.
6. Return the secret to the authorized person/vault **over a TLS session and protected interface**.
7. Record issuance audit (without secret).
8. Set expiry, rotation/review schedule, and revocation mechanism.
9. Verify the key can only invoke permitted actions/resources.
10. Confirm principal/owner has a plan for key replacement when needed.

### 6.1. Show Only Once

Many services display the **secret only at creation time**. Afterward, the UI shows only the key ID, permitted prefix/last few characters, and metadata. If lost, typically create a new key and revoke the old one.

**Display-once does not guarantee the secret was never copied.** The client must still put the key into a secret manager, restrict viewers, and avoid sharing via email/chat/logs.

### 6.2. What If the Server Needs a Key to Call External Systems?

There are two distinct models:
- **Server receives keys from clients to authenticate:** usually can store a **hash/verifier** instead of the raw key.
- **Application acts as a client sending a key to a third-party API:** the app must retrieve the actual secret at runtime; use an **encrypted vault/secret manager with ACLs and auditing**—a hash alone cannot call an external API.

Do not mechanically apply “hash API keys only” to components that need to **use the secret for outbound authentication**.

## 7. Storing API Keys Safely on the Server Side

For high-entropy random keys **issued by the server for inbound authentication**, store a record such as:

| Field | Content |
| --- | --- |
| `keyId` | Non-secret ID |
| `principalId` | Owning workload/client |
| `verifierHash` | Hash/HMAC of secret/full key |
| `status` | `ACTIVE`, `REVOKED`, `EXPIRED` |
| `createdAt` | Creation timestamp |
| `expiresAt` | Expiration timestamp if applicable |
| `scopes` | Permitted actions |
| `resourceScopes` | Tenant, project, API resource |
| `lastUsedAt` | Last-used signal, with confidence/source |
| `ownerTeamId` | Owner team |
| `credentialVersion` | Version on rotate/revoke |
| `approvalRef` | Approval source |
| `rotationGroupId` | Links key generations if applicable |

**Do not store plaintext API keys in the database if only verification is required**, and never put them in logs, telemetry, metrics labels, or error responses.

### 7.1. Hashing High-Entropy Secrets

For sufficiently random keys (e.g., 256 bits), **SHA-256 over the full key** can be a reasonable verifier because off-network brute forcing is impractical at that entropy. Some systems use **HMAC with a server-side secret** for an extra layer of protection and separate governance. Consider key ID lookup, database compromise, key-hashing migration, and rotating verifier secrets.

**Do not apply this conclusion to user-chosen passwords**: passwords usually have low entropy and need proper password hashing algorithms (Argon2id/bcrypt/scrypt per policy). CSPRNG-generated secret API keys are a different case.

### 7.2. Timing-Leak-Resistant Hash Comparison

Use a **constant-time** digest byte comparison API/library rather than standard string equality if the threat model requires protection against timing leaks.

Simple Java example:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public final class ApiKeyVerifier {
    private ApiKeyVerifier() {}

    public static byte[] sha256(String presentedKey) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            return digest.digest(
                    presentedKey.getBytes(StandardCharsets.UTF_8)
            );
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }

    public static boolean matches(
            String presentedKey,
            byte[] storedDigest
    ) {
        byte[] calculated = sha256(presentedKey);
        return MessageDigest.isEqual(calculated, storedDigest);
    }
}
```

**Example limitations:** this is only a digest check function. A production system must also **look up the exact `keyId`**, check status/expiry/scope, prevent brute-force, bound input sizes, avoid disclosing whether a key ID exists, secure the transport channel, and enforce API authorization.

### 7.3. Protecting the Database/Verifier

- Restrict read/write permissions on the keys table.
- Only the authentication service may update credential state.
- Separate permissions to issue keys, edit scopes, and revoke when required by policy.
- Encrypt at rest and protect backups per policy.
- Audit changes to `status`, principal binding, and expiry.
- Prevent uncontrolled bulk exports of metadata and verifiers.
- Protect server-side HMAC/pepper keys in a secret manager if used.

## 8. Transmitting API Keys to the Server Safely

For bearer secret keys, use **HTTPS/TLS** to trusted endpoints.

Example of a custom API header:

```http
POST /v1/reports HTTP/1.1
Host: api.example.invalid
X-API-Key: <SECRET_FROM_VAULT>
Content-Type: application/json

{"tenantId":"org-17","reportId":"rep-104"}
```

This example **is not a real key**, and the `X-API-Key` header is an implementation choice, not a mandatory standard.

### 8.1. Avoid Query Strings and URLs

Never pass secret keys like:

```text
https://api.example.invalid/reports?api_key=<SECRET>
```

because URLs can appear in:
- Access logs and reverse-proxy logs.
- Browser history/referrer.
- Observability/tracing.
- Caches, CDNs, monitoring, and error reports.
- Chats/tickets when users paste URLs.

Headers are also **not safe by default if the system logs headers**. You must redact/allowlist loggable fields and never print raw requests in production errors.

### 8.2. Do Not Embed Secret Keys in Browsers/Mobile Clients

Static secrets placed in:
- JavaScript bundles.
- Mobile app binaries.
- HTML source.
- Public repositories.
- Downloaded client-side configs.

can all be extracted. If a public client must call a sensitive API, use a **backend proxy with proper authorization**, or API-supported public-client/user delegation flows. Never treat CORS/referrer/domain restrictions as the sole boundary protecting a secret.

### 8.3. Preventing Keys from Being Sent to the Wrong Destination

Clients must:
- Verify base URL/hostname and TLS.
- Not automatically forward `Authorization`/key headers on redirects to untrusted hosts.
- Not send keys to logging endpoints, third-party analytics, or unrelated webhooks.
- Scope keys by environment and resource.
- Use allowlisted destinations if workflows can call URLs driven by input data.

## 9. Request Processing Sequence with an API Key

```mermaid
sequenceDiagram
    participant W as Workload client
    participant GW as API Gateway / Authenticator
    participant K as Key registry / verifier
    participant P as PDP / Authorization
    participant API as Resource service
    participant A as Audit
    W->>GW: HTTPS request + API key
    GW->>GW: Parse header + basic validation
    GW->>K: Lookup keyId + verify secret
    K-->>GW: Principal, key status, scope, expiry
    GW->>P: Evaluate principal, action, resource, context
    P-->>GW: Permit or Deny + obligations
    alt Deny / invalid / revoked
        GW-->>W: 401 or 403 according to failure
        GW->>A: Audit failure without secret
    else Allowed
        GW->>API: Trusted principal context + request
        API->>API: Validate business and resource constraints
        API-->>W: Business response
        API->>A: Audit action, outcome, correlation
    end
```

Distinguish the **authenticator** verifying credentials from the **authorizer** deciding actions. When the gateway forwards principal context to the backend, defend against **header spoofing**: the backend must only trust identity context sent by an authenticated gateway over a trusted connection, never client-supplied headers.

### 9.1. Verification Failure States

A request may be rejected because:
- Key is missing.
- Key format is invalid or oversized.
- Key ID does not exist.
- Verifier mismatch.
- Key is revoked/disabled.
- Key is expired or not yet valid.
- Principal/workload is retired/suspended.
- Scope does not allow the action.
- Resource/tenant mismatch.
- ABAC/SoD policy Deny.
- Quota/rate limit exceeded.

Do not put raw keys in errors. Returning detailed messages to the client that reveal whether a key ID exists can enable **credential enumeration**. Return concise responses externally while auditing details internally with a safe event ID.

## 10. HTTP 401, 403, and 429: Do Not Conflate Errors

| Scenario | Typically Suitable Code | Notes |
| --- | --- | --- |
| Missing/invalid/expired credential | `401 Unauthorized` | Handle consistently with API authentication scheme |
| Authenticated yet insufficient privileges | `403 Forbidden` | Never auto-convert to 200 or auto-grant |
| Rate limit exceeded | `429 Too Many Requests` | May include `Retry-After` per policy |
| Resource absent/should not be disclosed | `404 Not Found` in some designs | Do not use to mask authorization bugs carelessly |
| Backend credential registry failure | 5xx or fail closed per architecture | Never default to Permit if key cannot be verified |

No single HTTP status code expresses every security state. Designs must be consistent, avoid sensitive disclosures, and support reasonable client retries.

### 10.1. Retries Must Avoid Duplicate Effects

On network errors or 429/5xx, clients may retry. For state-changing requests, **idempotency keys** or equivalent controls are needed when supported by the API; API key authentication **does not make requests idempotent by itself**.

## 11. Scope, Permissions, and Tenant Isolation

If an API key is issued to `report-sync-prod`, bind it to **exact subjects and actions**, not just an app name.

Example:

```yaml
keyId: key-7f92
principalId: report-sync-prod
ownerTeamId: analytics-platform
purpose: Upload approved reports
status: ACTIVE
resourceScopes:
  - reporting-api/org-17
allowedActions:
  - reports.write
expiresAt: "2027-02-01T00:00:00Z"
credentialPolicyRef: api-key-policy-prod-v3
```

**The data above is an illustrative schema**, not a configuration automatically enforced by a specific product.

### 11.1. Scope Is Checked on Every Request

If the header carries a key belonging to `org-17` while the body specifies `tenantId=org-99`, the API must rely on **server-side policy** to reject or ignore the invalid `tenantId`. Never trust caller-supplied tenant values.

Layers may include:
- `principalId` and account status.
- `action=reports.write`.
- `resource.tenantId=org-17`.
- Production/staging environment.
- ABAC/PBAC, role, and deny outcomes.
- Data classification.
- Business approval/SoD for sensitive actions.

### 11.2. An API Key Is Not a Full Data Policy

A key allowed to call `POST /payments/execute` **does not mean it may approve every payment**. The backend must still verify creator, approver, limits, tenant, and transaction state when required by business rules.

## 12. Building Key Inventory and Ownership

An API key should be a distinct governance entity capable of binding multiple credentials to **one principal/workload**.

| Inventory Field | Why Needed |
| --- | --- |
| `keyId` | Lookup/audit without disclosing the secret |
| `principalId` | Owning identity of credential |
| `workloadId` | Application/job actually using it |
| `ownerTeamId` | Governance accountability |
| `backupOwnerId` | Continuity when owner changes |
| `purposeId` | Approved purpose |
| `targetApi` | Target API/resource server |
| `allowedActions/resourceScopes` | Privilege boundaries |
| `environment` | Dev/staging/prod |
| `createdAt/expiresAt` | Validity window |
| `lastUsedAt` | Usage signal, with source and confidence |
| `status` | `ACTIVE`, `ROTATING`, `REVOKED`, `EXPIRED` |
| `rotationGroupId` | Keys in the same lineage for rotation |
| `credentialStoreRef` | Vault path or metadata reference for client |
| `approvalRef` | Approval evidence |
| `revocationVerifiedAt` | Proof key is no longer accepted at target |

**Never store raw keys in inventory.** If the API receives keys, store hash verifiers in a dedicated auth store; if the client sends keys to a provider, store the real secret in a vault with restricted access.

### 12.1. Do Not Permanently Bind Keys to an Individual Creator

`createdBy=iam-user-1042` is useful for auditing, not as permanent ownership. When that person undergoes Mover/Leaver, the workload may keep running. Transfer ownership, evaluate whether they viewed the key, rotate when needed, and revoke their permissions on vault/CI/CD.

### 12.2. One Credential per Environment

Never share one key across dev and prod. If a dev key is logged during debugging or runs on a laptop, it could become a production entry point.

Separate keys by:
- Environment.
- Workload/service.
- Tenant or resource scope.
- Trust domain.
- Purpose and risk level.
- Operational unit or partner if independent quotas/revocation are needed.

## 13. API Key Lifecycle

An API key has more than two states (“valid/invalid”). You can model:

| State | Meaning |
| --- | --- |
| `REQUESTED` | Key issuance requested, unapproved |
| `APPROVED` | Scope/purpose and owner approved |
| `ISSUED` | Secret generated and delivered to client |
| `ACTIVE` | Permitted to authenticate per policy |
| `ROTATION_PENDING` | Replacement key scheduled |
| `OVERLAP_ACTIVE` | New and old keys temporarily valid under control |
| `REVOKE_SCHEDULED` | Old key has scheduled revocation time |
| `REVOKED` | Registry no longer permits authentication |
| `EXPIRED` | Reached expiry deadline |
| `SUSPENDED` | Temporarily blocked per policy/incident |
| `VERIFYING_REVOKE` | Reconciling caches/gateways/targets |
| `VERIFIED_REVOKED` | Verified all mandatory paths reject it |
| `COMPROMISED` | Leak detected or suspected; incident opened |
| `RETIRED` | Key retired; historical metadata kept per policy |

```mermaid
flowchart TD
    A[REQUESTED] --> B[APPROVED]
    B --> C[ISSUED]
    C --> D[ACTIVE]
    D --> E[ROTATION_PENDING]
    E --> F[OVERLAP_ACTIVE]
    F --> G[REVOKE_SCHEDULED]
    G --> H[REVOKED]
    D --> H
    D --> I[EXPIRED / SUSPENDED]
    D --> J[COMPROMISED]
    J --> K[Contain incident + revoke]
    K --> H
    H --> L[VERIFYING_REVOKE]
    L --> M{All mandatory paths blocked?}
    M -- Yes --> N[VERIFIED_REVOKED]
    M -- No --> O[PARTIAL / UNKNOWN]
    O --> L
    N --> P[RETIRED + audit]
```

This is an **illustrative state machine**. In some systems, `EXPIRED`/`REVOKED` are immediately enforced by a strongly consistent registry; in others, gateway caches or upstream services lag and require separate tracking.

## 14. Provisioning New API Keys with Principle of Least Privilege

Practical workflow:

1. Client/workload is registered in the service catalog.
2. Owner confirms purpose and environment.
3. API/resource owner confirms resource scope and actions.
4. IAM evaluates SoD, abuse risk, and credential policy.
5. Generate random key, bind to principal, expiry, and version.
6. Deliver secret only to authorized storage/consumer.
7. Test:
   - Valid request within scope gets Permit.
   - Out-of-scope request gets Deny.
   - Invalid/expired key is rejected.
8. Enable auditing, rate limits, and alerts.
9. Record review/rotation due date, owner, and revocation path.

**Do not issue a temporary global admin key to “make sure tests work” and forget to reduce permissions.** You can issue a staging key or a JIT-scoped key with a policy TTL for approved testing.

### 14.1. One Key for Multiple Tasks?

If one key is shared by both a batch job and a deploy pipeline, the two tasks may require different privileges. Combining keys causes:
- Large blast radius if leaked.
- Difficulty restricting actions.
- Hard rotation without breaking multiple consumers.
- Inability to distinguish which workload issued a request.
- Hard independent revocation when one job retires.

Consider **one separate key/principal per workload or purpose**, depending on API capability and operational cost.

## 15. Rotation: Replacing Keys Without Infinite Key Persistence

**API key rotation** is the process of issuing a new credential, migrating consumers, revoking the old credential, and verifying completion.

### 15.1. Safe Workflow

1. **Build inventory:** which services/jobs currently use the old key?
2. Confirm owner, scope, and approval remain valid.
3. Generate the new key **with independent randomness**; never derive it from the old key.
4. Create the new key with minimal permissions, equal to or narrower than the approved scope.
5. Store the new key in vault/secret manager and roll out to consumers safely.
6. Test consumers calling the API for the right actions/resources.
7. Monitor where the old key is still used.
8. Revoke the old key once consumers migrate or at the mandatory security deadline.
9. Read back status/gateway and verify the old key **can no longer call the API**.
10. Record audit and update rotation timestamp/next due date.

### 15.2. Overlap Window

An overlap where two keys are active simultaneously allows non-disruptive transition. Yet **overlap must be short, justified, owned, and have a deadline**. Never leave `OVERLAP_ACTIVE` open for months because nobody knows which consumer hasn't migrated.

If a **key was exposed**, do not prolong overlap merely to avoid downtime as in normal rotation. Apply containment and revoke based on risk level while coordinating recovery for valid consumers.

### 15.3. Do Not Swap Secrets Under the Same Key ID If Unsupported

Rotation design depends on the registry. Use a **distinct key ID/version** for the new generation so audits show which credential a request used. If the provider supports only one key, plan a proper cutover/maintenance window instead of assuming parallel execution works.

### 15.4. Example Timeline

```text
Day 01 09:00  Create key-202 (replacement); key-101 remains active.
Day 01 09:10  Deploy consumer A using key-202.
Day 01 09:20  Deploy consumer B using key-202.
Day 01 09:30  Observe key-101 has no remaining usage (if telemetry sufficient).
Day 01 09:35  Revoke key-101.
Day 01 09:36  Readback registry/GW: key-101 REVOKED.
Day 01 09:37  Test authentication with key-101 is rejected.
Day 01 09:40  Mark VERIFIED_ROTATED.
```

“Zero observed usage” is a **supporting signal**, not proof all consumers migrated if logs are incomplete or a month-end job exists.

## 16. Expiry and Automatic Blocking of Overdue Keys

Not all APIs support expiration identically; custom key registries should define clear policies.

- Keys may be issued with a **fixed expiry** for integrations.
- One-time or short-lived keys for brief tasks.
- Partner keys tied to contract end dates.
- CI/CD keys replaced by short-lived federation.
- Emergency keys governed by activation rules and post-review.

**There is no single standard TTL across all environments.** Set TTLs based on risk tier, rotation capability, job frequency, and resilience.

### 16.1. Enforce Expiry Against Trusted Time

The server must verify `notBefore`, `expiresAt`, and key status using a trusted clock/time source; never trust client-supplied timestamps to extend validity.

### 16.2. Expired Differs from Revoked

- **EXPIRED:** key passed its validity deadline.
- **REVOKED:** key was proactively revoked.
- **SUSPENDED:** key temporarily locked.
- **DELETED metadata:** record removed from registry; audit/tombstone still needed.

The first three states may all require rejecting authentication, yet **their causes and audit evidence differ**.

## 17. Revocation: Key Revocation Must Take Effect Where Requests Arrive

Revocation workflow:

1. Identify key ID and associated principal/workload.
2. Verify authorized requester or authoritative event.
3. Invalidate key at registry/authorization server/gateway.
4. Remove/disable secret in client vault or update references as needed.
5. Invalidate caches/replicas or align cache TTL with SLA.
6. Check all gateways, regions, and endpoints accepting keys.
7. If the key can be exchanged for other sessions/tokens, **handle derived sessions/tokens** per platform.
8. Verify requests using the old key are rejected along critical paths.
9. Record `revocationRequestedAt`, `appliedAt`, `verifiedAt`.
10. Track findings if residual access paths remain.

### 17.1. Do Not Confuse “Revoke Key” with “Revoke All Issued Tokens”

If a client uses an API key to **obtain a secondary access token**, revoking the key does not automatically invalidate secondary tokens. Understand the architecture:
- Is the API key used directly on every request?
- Is the key used only to bootstrap a session?
- Is the key exchanged for a JWT/STS token?
- How long does the backend cache decisions?

For sensitive permissions, revocation must examine **continued access via prior tokens/sessions**.

### 17.2. Connector Status Is Not Final Evidence

When an API returns `202 Accepted`, revocation may be executing asynchronously. On timeout, the target might already have applied the command. Therefore:
- Verify idempotency.
- Read back target state.
- Avoid blind retries or creating extra grants.
- Mark `PENDING_VERIFICATION/UNKNOWN` until evidence arrives.

### 17.3. Do Not Delete History Immediately After Revocation

Retain metadata needed for audit: key ID, principal, owner, purpose, scope, timestamps, reason, and blocking evidence. Never retain raw secrets. Retention follows policy/legal rules.

## 18. API Key Exposure: Detection, Containment, Rotation, and Investigation

Common leak sources:
- Public/private Git repositories or commit history.
- CI/CD logs, test reports, exception stack traces.
- Tickets/chats/emails or shared screenshots.
- Browser/mobile bundles.
- Container images/layers or deployment configs.
- Environment dumps or crash reports.
- Proxy/WAF/API gateway logs recording headers.
- Uncontrolled backups or analytics.
- Compromised developer machines, laptops, or build runners.

### 18.1. Response Workflow

1. **Identify key ID** without spreading the secret into new tools.
2. Triage environment, scope, and risk (prod/admin/PII/finance).
3. Revoke/block the key by priority; for high-risk keys, do not delay for routine cutover.
4. Issue replacement key with permissions equal to or narrower than needed.
5. Update secret manager and consumers securely.
6. Inspect request history, source IPs, user agents, resources, actions, outcomes, and anomalies.
7. Verify old key rejection; check derived tokens/sessions if any.
8. Fix root cause: logging, repo scanning, build config, vault permissions, pipeline.
9. Record incident, owner, impact, timeline, and remediation evidence.
10. Review grant scope, rotation cadence, and secret protection processes.

**Do not merely delete the secret line from the latest commit**: the key could already be copied across logs, caches, forks, or backups. You must **invalidate the credential at the receiving system**, then clean copies under proper data-handling procedures.

### 18.2. Key Leak Does Not Guarantee Misuse Occurred

Finding a key in a repo is evidence of **exposure**. Seeing no unusual usage logs does not prove the key was never used, as telemetry may be incomplete. Record **confidence level and log coverage**, rather than assuming safety or jumping to attribution.

### 18.3. Redaction

Logs should record `keyId`, `principalId`, and correlation IDs—**never log full keys**. If an identifier is needed, use a controlled non-secret fingerprint/ID, avoiding long secret substrings in error messages.

## 19. Rate Limiting, Quotas, and Abuse Detection

API keys often serve as a dimension for:
- Per-principal/key/tenant rate limits.
- Daily/monthly quotas.
- Concurrency caps.
- Cost/usage tracking.
- Detecting anomalous requests by action/resource.
- Temporary locks on signs of abuse.
- Detecting keys used simultaneously from locations outside the deployment model.

### 19.1. Do Not Treat Rate Limits as Access Authorization

A key exceeding its quota may get `429`, yet when below quota it must still **authorize actions** by scope. Quotas do not replace RBAC/ABAC/SoD.

### 19.2. Multi-Dimensional Limits

If multiple keys belong to one principal, limiting **only per key** can be bypassed by creating extra keys. Consider layering simultaneously:
- Per key.
- Per principal/workload.
- Per tenant/customer.
- Per risky API/action.
- Per IP or network where appropriate.
- Global safety limits.

Thresholds must match business needs and infrastructure capacity rather than picking one standard request count for every service.

### 19.3. Key Enumeration and Brute Force

Even when random keys are infeasible to guess, authentication endpoints still need:
- Input size limits and request rate limits.
- Generic errors for nonexistent/wrong keys.
- No leaking of owner metadata in error responses.
- Detection of repeated brute-force attempts against key IDs.
- Log controls so attacker-submitted secrets are not logged.
- Protection of lookup/verifier services against DoS.

## 20. IP Allowlists, Referrers, and Compensating Controls

Some APIs allow configuring:
- IP allowlists.
- Source network restrictions.
- Domain/referrer restrictions.
- Time windows.
- mTLS.
- HMAC request signing.
- Device/workload attestation or extra policies.

**IP restrictions do not turn a bearer key into absolute strong identity proof**: multiple workloads share NATs, IPs change, and an attacker inside the permitted network can still use the key.

**Referrer/CORS must not be the sole control for secret keys.** Referrer is not secret; CORS is primarily a browser mechanism and does not stop other HTTP clients.

Compensating controls improve safety when properly designed, yet never replace **entropy, secret storage, least privilege, expiry, and revocation**.

## 21. Bearer API Keys vs. HMAC-Signed Requests

**Bearer API key:** secret is sent for the server to verify; anyone holding the secret can reuse it, absent other controls.

**HMAC-signed request:** the client uses a secret to compute a message authentication code (MAC) over canonicalized request data. The server recomputes the MAC and compares. The secret may **not need to be transmitted directly on every request**, yet the server still manages a shared secret.

### 21.1. What Problems Does HMAC Solve?

- Confirms the message was generated by a holder of the shared secret.
- Detects tampering with fields included in the signed data.
- Can combine timestamps/nonces to mitigate replay.

### 21.2. Common Failure Points

| Omission | Risk |
| --- | --- |
| Not signing body or protected method/path | Altering content outside MAC coverage |
| Client/server canonicalization mismatch | Verification errors or bypasses |
| Not checking timestamp | Old requests can be replayed |
| Missing nonce/idempotency controls | Replay within the time window |
| Custom homegrown crypto/modes | Cryptographic vulnerabilities |
| Logging signing secret | Defeats HMAC protection |
| Not scoping action/resource | Properly signed request can still exceed privileges |
| Not versioning keys | Difficult rotation and revocation |

**HMAC does not provide non-repudiation** in the way asymmetric signatures can in certain contexts, because both parties know the secret. Do not call every MAC a digital signature.

### 21.3. HMAC Verification Pseudocode

```text
verifySignedRequest(request):
    keyRecord = lookupByKeyId(request.keyId)
    require(keyRecord is ACTIVE and not expired)

    require(request.timestamp within allowedWindow)
    require(nonceNotPreviouslyAccepted(
        keyRecord.keyId, request.nonce, request.timestamp
    ))

    canonical = canonicalizeExactProtectedFields(
        method, path, query, selectedHeaders, bodyHash,
        timestamp, nonce
    )

    expectedMac = HMAC(keyRecord.secret, canonical)
    require(constantTimeEqual(expectedMac, request.mac))
    atomicallyRecordNonceAsUsed()

    principal = keyRecord.principal
    require(authorize(principal, request.action, request.resource))
    executeRequest()
```

This is **illustrative pseudocode**. Nonce/replay-window storage must be consistent and concurrency-safe; canonicalization must be precisely defined based on security-reviewed design. Never invent signing protocols when provider-supported standards exist.

## 22. Webhook Signing Secrets Should Not Be Confused with API Keys

A webhook provider can sign payloads with a shared secret so **the receiver can verify the message**. This is the **reverse** authentication direction compared to an API key sent by a client calling an API.

| API Key | Webhook Signing Secret |
| --- | --- |
| Consumer uses credential to call API | Provider signs event; consumer verifies |
| Governs what client may invoke on resource | Verifies event origin and integrity |
| Scopes/roles/quotas matter | Canonical payload/timestamp/signature/replay matter |
| Revocation stops client calling API | Secret rotation affects webhook verification step |
| Does not prove business data was approved | Valid signature does not mean event may mutate arbitrary resources |

**A valid webhook signature does not automatically authorize arbitrary user/permission updates.** Event handlers must validate event type, resource ownership, version, and policy before making impactful changes.

## 23. API Keys in Java/Spring: Layers of Responsibility

A Java application can layer its architecture:

1. **Ingress filter/gateway:** extracts credential from header, validates format/length, never logs it.
2. **Key authenticator:** looks up key ID and checks verifier, expiry, status.
3. **Identity resolver:** maps key to principal/workload and state.
4. **Authorization service/PDP:** decides action, resource, tenant, and SoD.
5. **Controller/service:** validates inputs and business rules.
6. **Audit interceptor:** logs key ID/principal/action/outcome without logging the secret.
7. **Credential registry:** issues, rotates, revokes, and governs metadata.
8. **Reconciliation worker:** verifies caches/gateways and revocation states.

### 23.1. Request Filter Pseudocode

```java
// Java-like pseudocode: not a complete Spring Security filter.
AuthenticationResult authenticateApiKey(String headerValue) {
    String rawKey = parseAndValidateLength(headerValue);

    KeyParts parts = parseKeyIdAndSecret(rawKey);
    KeyRecord record = registry.findById(parts.keyId());

    if (record == null) {
        throw new InvalidCredentialException();
    }

    if (!secureVerifier.matches(rawKey, record.verifier())) {
        throw new InvalidCredentialException();
    }

    if (!record.isActiveNow(clock.instant())) {
        throw new InvalidCredentialException();
    }

    ServicePrincipal principal =
            identityRegistry.findActivePrincipal(record.principalId());

    if (principal == null) {
        throw new InvalidCredentialException();
    }

    return new AuthenticationResult(
            principal.id(),
            record.keyId(),
            record.allowedScopes()
    );
}
```

**Production additions needed:**
- Proper Spring Security filter chain and 401/403 response mapping.
- Ensure header appears exactly once in expected format.
- Enforce input length limits before hashing/lookup.
- Keep keys out of logs, exceptions, MDC, or tracing baggage.
- Never accept client-sent `principalId` headers in place of authentication.
- Never skip resource/tenant checks in the service layer.
- Avoid caching decisions indefinitely after key revocation.
- Protect timing behavior and mitigate traffic abuse.

### 23.2. Key Authentication Does Not Replace Method Authorization

Example endpoint:

```text
POST /v1/tenants/org-17/reports
```

After authenticating `report-sync-prod`, authorization must still verify:

```text
principal == report-sync-prod
AND key.status == ACTIVE
AND action == reports.write
AND resource.tenantId == org-17
AND workload.environment == production
AND no applicable deny
```

Never trust a `tenantId` claimed in the body or query if it conflicts with server-side policy.

## 24. Governing API Keys in CI/CD, Kubernetes, and Secret Managers

### 24.1. CI/CD

Never put real keys directly into:
- Repositories, sample configs, or test fixtures.
- Build logs and shell tracing.
- Artifacts, image layers, or public caches.
- Pull requests from untrusted sources.
- Chats/tickets for pipeline debugging.

Instead:
- Use CI secret storage or a secret manager.
- Restrict secrets to protected jobs/environments.
- Separate dev/staging/prod keys.
- Rotate when runners or logs are compromised.
- Prefer workload federation when supported by providers.
- Record job run ID and principal for traceability.

### 24.2. Kubernetes

API keys can be injected via secret managers/Secrets or CSI drivers by design. Keep in mind:
- A Kubernetes Secret is not automatically safe if RBAC allows overly broad reads.
- Keys can leak in pod specs, debug output, process env, or memory dumps.
- Restrict ServiceAccount/namespace and secret read permissions.
- Never copy production keys into development.
- Rotation requires updating workload consumers and then revoking old keys.
- Deleting a Kubernetes Secret alone does nothing if the upstream API still accepts the key.

### 24.3. Workload Identity Over Static API Keys Where Possible

If the API supports OAuth client credentials, managed identity, federation, or short-lived credentials, you can reduce static key risk. Transitions still require:
- New authentication method.
- Permission mapping and trust policy.
- Audience/resource scope.
- Client cutover.
- Old key revocation.
- Effective access reconciliation and auditing.

**Do not replace a key with a broader short-lived token**; the goal remains least privilege and governability.

## 25. JML of the API Key Owner

A workload has no HR record like an employee, yet its administrators/owners have a **Joiner–Mover–Leaver lifecycle**.

### 25.1. Joiner

New team members may be granted permission to:
- View key metadata, without reading raw secrets unless needed.
- Request key creation or rotation per workflow.
- Deploy workloads referencing vault items.
- Audit usage within their scope of responsibility.

**Joining a team does not mean receiving every live secret.** Credential administration differs from runtime credential usage.

### 25.2. Mover

When An moves from Platform to Audit:
- Remove An's permissions on vault and API key administration.
- Transfer owner/reviewer if An held accountability.
- Assess keys or secret copies An might have accessed.
- Rotate based on risk where required.
- Check accounts/CI runners still using keys for valid duties.
- Do not blindly delete production workload keys simply because an admin changed teams.

### 25.3. Leaver

When An leaves the organization:
- Disable An's accounts per offboarding.
- Revoke personal API keys/PATs tied to An's identity per policy.
- Identify service keys An created/managed/knew.
- Transfer workload ownership to the team/backup.
- Rotate/revoke exposed-risk secrets per assessment.
- Remove An's permissions on vault, CI/CD, SaaS, and targets.
- Reconcile residual credentials and access.

**A service key does not automatically have to be deleted when its creator leaves**, if the workload still needs it. Yet ownerless keys or secrets known by departing personnel must be properly remediated rather than left indefinitely.

### 25.4. Rehire

A returning employee must not regain old API keys or secrets from prior employment. Verify current role and grant admin rights under current policy.

## 26. Personal API Tokens/Keys vs. Service API Keys

Some platforms issue **personal access tokens (PATs)** to users, behaving similarly to API keys. They typically tie to **the user's permissions and lifecycle**.

| Personal Key/Token | Service Key |
| --- | --- |
| Bound to a human account | Bound to a workload/service principal |
| Leaver usually requires revocation during offboarding | Owner Leaver does not automatically mean workload retired |
| Privileges often mirror issuer's user privileges | Privileges scoped to service/purpose |
| Easily misused as an unauthorized “bot credential” | Suitable for automation if supported by provider |
| Audit must distinguish person from script | Audit requires job/consumer/owner |
| Hard to maintain when employee changes roles | Governed by a separate service lifecycle |

If a legacy system only supports PATs, inventory must flag it as a **credential dependent on human identity**, plan migration to a proper service principal/credential, and never keep a Leaver's personal account alive just to keep a job running.

## 27. API Keys in Access Reviews and Recertification

Reviews must not merely ask “is the key still active?” but confirm:
- Does the workload still exist and remain approved?
- Does the key have an owner and backup?
- Is the purpose still valid?
- Are actions/resources still minimal?
- Is the key expired or overdue for rotation?
- Are there multiple keys with unclear consumers?
- Is there anomalous usage or long dormancy?
- Where has the key been distributed?
- Have there been recent incidents or JML events?
- Are revocation and readback plans in place?

| Decision | When Appropriate | Action |
| --- | --- | --- |
| `KEEP` | Key and scope remain valid, owner verified | Record evidence; do not auto-extend expiry |
| `MODIFY` | Scope is overly broad | Reduce privileges, verify |
| `ROTATE` | Secret old/leaked/due for replacement | Generate new key and revoke old |
| `REVOKE` | Purpose ended or compromised | Block and verify |
| `ESCALATE` | Unclear owner/consumer | Open finding and investigate |
| `EXCEPTION` | Approved policy deviation with justification | Scope, owner, expiry, compensating controls |

**KEEP is not GRANT.** If an old snapshot showed a key ACTIVE yet IAM already revoked it due to Leaver/incident, a reviewer choosing KEEP **must not reinstate** that key.

## 28. Service Identity, IdP, SSO, SCIM, and API Keys

| Component | How It May Relate to API Keys | Limitations |
| --- | --- | --- |
| **IdP** | Manages app registrations, service principals, or owner accounts | Does not necessarily manage all SaaS keys |
| **SSO** | Authenticates users into key management portals | SSO logout does not automatically revoke secret keys |
| **SCIM** | Provisions/disables users/groups at supported targets | Does not guarantee application API keys become invalid |
| **OAuth/OIDC** | Token/client authentication, federation/SSO flows | API keys do not automatically become OAuth access tokens |
| **RBAC** | Binds principals/keys to roles and permissions | Roles alone do not cover all resource constraints |
| **ABAC/PBAC** | Checks tenant, environment, action | Only effective when enforced at a PEP |
| **PAM/JIT** | Protects privileged keys or grants temporary access | Does not guarantee keys/sessions outside PAM are revoked |
| **Vault/PKI** | Stores/rotates secrets or key metadata | Does not replace provider-side API privileges |
| **Audit/IGA** | Inventory, owners, reviews, anomalies, drift | Alerts do not automatically block unauthorized requests |

### 28.1. Disabling a User Does Not Always Disable Service Keys

If An undergoes Leaver, the IdP may lock An's human account; **workload service principals/keys may keep running**. This can be expected if the workload is still needed, yet ownership must be transferred and known secrets handled.

If the key is a PAT tied directly to user An, disabling the user might or might not invalidate the PAT immediately depending on the provider. **Inspect the target's mechanism and verify**, rather than assuming uniform behavior across services.

## 29. Residual Access After Key Revocation

A key might be used to:
- Call APIs directly.
- Exchange for a session cookie.
- Request an access token/JWT.
- Generate another temporary credential.
- Trigger jobs/batches that keep running after the request.

Thus, revoking a key may **block new authentications** without terminating derived privileges already issued.

Example:

```text
09:00 API key-101 exchanged for short-lived access token.
09:10 IAM revokes key-101.
09:11 Registry rejects requests using key-101.
09:12 Access token issued at 09:00 remains valid at API B.
09:15 API B must check policy/token/session if immediate blocking is required.
```

A complete outcome must distinguish:
- `KEY_REVOKED`: key can no longer authenticate new requests.
- `TOKEN_REVOKED_OR_EXPIRED`: derived credentials invalidated per mechanism.
- `EFFECTIVE_ACCESS_DENIED`: sensitive action blocked at resource server.
- `RECONCILIATION_COMPLETE`: necessary targets have been verified.

**Do not claim “all access revoked” merely because a key's state changed in one registry.**

## 30. Caching, Distribution, and Race Conditions

API gateways may cache key verification results to lower latency. However, faulty caching can let revoked keys **remain accepted**.

### 30.1. Caches Must Respect State and TTL

Specify:
- Cache keys based on safe ID/verifiers, never logging secrets.
- Expiration of credentials and cached decisions.
- Invalidation mechanisms on revoke/rotate.
- Stale replicas or multi-region propagation.
- Policy version and principal lifecycle state.
- Authorization cache vs. authentication cache.
- Revocation SLAs for high-risk privileges.

**Never cache “key is valid” indefinitely.** Especially if a principal is Leaver or suspended, old cached decisions must not override fresh state.

### 30.2. Race Conditions During Rotation

Suppose consumer A is migrating to the new key, consumer B has not yet migrated, and a worker auto-revokes the old key. Ensure:
- Clear phases and rotation windows.
- Verified consumer ownership.
- No accidental revocation of the new key.
- Idempotent operations.
- Target readback.
- Report `PARTIAL/UNKNOWN` when evidence is incomplete.

### 30.3. Late-Arriving Stale Events

An old `ISSUED` callback might arrive after `REVOKED`. Never let **last-write-wins** re-activate a blocked key. Use versions/CAS, generations, and verify current lifecycle state before any privilege-granting update.

## 31. API Key Permissions and Separation of Duties (SoD)

An API key may grant machine privileges strong enough to execute multiple steps in one workflow.

For example, an automation principal has rights:
- `invoice.create`.
- `invoice.approve`.
- `payment.execute`.

If one principal can create and approve transactions itself, attaching all three scopes to a single key may violate **SoD** depending on business rules.

Consider:
- **Static SoD:** do not hold conflicting permission combinations.
- **Dynamic SoD:** do not activate two conflicting roles simultaneously within one session/context.
- **Transaction SoD:** the creator actor cannot approve the same object.
- **Cross-system SoD:** creating a vendor in SaaS A, transferring funds in system B.

**Splitting into two API keys does not create independence** if the same automation, subject, or person can use both to self-approve. Enforce independent approvals/PEPs and audit human initiators where appropriate.

## 32. Synthesis Scenario 1 — API Key Leaked in CI/CD

Workload `inventory-sync-prod` uses a key with `inventory.update` on one tenant. During a build, a developer enables verbose HTTP logging and the key appears in CI logs.

### Signals

| Data | Observation |
| --- | --- |
| Key ID | `key-inv-11` |
| Workload | `inventory-sync-prod` |
| Scope | `inventory.update` / tenant A |
| Exposure | CI log contains credential |
| Rotation | Old key still ACTIVE |
| Usage | Requests from unfamiliar IPs requiring investigation |
| Owner | Integration Platform |
| Risk | Could alter inventory data |

### Workflow

1. Open incident and restrict spread of logs/secrets.
2. Revoke old key per risk level.
3. Generate new independent key, no broader in scope.
4. Move consumers to vault/protected CI secret.
5. Verify old key gets Denied.
6. Reconcile API logs, request actions, and resource outcomes.
7. Fix logging config and filter sensitive headers.
8. Archive evidence and rotation schedule.

**Do not merely delete the build log**; the old key must be revoked at the provider. If derived access tokens remain valid, address them via the appropriate mechanism.

## 33. Synthesis Scenario 2 — One Key Shared Across Three Environments

A team uses `company-analytics-key` across dev, staging, and production. The key can export data across all tenants.

Risks:
- A developer can read production data from a test environment.
- Key may leak in debug logs.
- Unknown which workloads use it.
- Rotation risks breaking all three environments.
- Cannot revoke selectively if dev is compromised.

**Alternative design:**
- Separate principals/keys by environment.
- Dev accesses only dev data and resources.
- Production uses stronger trust/credentials.
- Export scope restricted to exact tenant and objects.
- Each key has its own owner, rotation, telemetry, and revocation.
- Audit migration and revoke old shared key.

**Splitting into new keys is only the first step**; check broad API privileges, data resource policies, and old tokens.

## 34. Synthesis Scenario 3 — Key Creator Leaves the Company

An created an API key for a nightly job. An leaves (Leaver), yet the job still runs in production; the key sits in a VM config rather than a vault. A manager plans to delete the key immediately.

### Analysis

- Workload still has a valid business purpose.
- Old credential may be known by An.
- Current owner is unclear.
- Key storage location is poorly governed.
- Immediate deletion could halt reporting.

### Controlled Plan

1. Verify job, resource scope, and consumers.
2. Transfer owner to the operating team.
3. Create replacement key and store in vault.
4. Migrate job to new key and test.
5. Revoke old key and verify API rejection.
6. Remove An's permissions on systems and secret store.
7. Audit grants/secrets An previously owned.
8. Schedule workload privilege review.

**Leaver triggers review and revocation of human rights**, not automatic deletion of every machine credential serving an approved business workload.

## 35. Synthesis Scenario 4 — API Key Used Instead of User Authorization

Backend `payment-worker` holds a key with `payments.execute`. Employee Binh may create payments but not self-approve them. A frontend endpoint lets Binh call the worker directly to execute payment without independent approval.

| Layer | Status |
| --- | --- |
| Key authentication | Valid |
| Service permission | `payments.execute` |
| Business approval | Missing checker |
| Human initiator | Binh |
| Transaction SoD | Violated if Binh creates and triggers payment |
| Conclusion | Valid key **does not legitimize the transaction** |

Required controls:
- Bind trusted initiator and transaction ID.
- Verify independent approval before execution.
- Enforce action block at backend/PEP.
- Scope keys by service and resource.
- Audit maker/checker/executor.
- Never treat a service principal as an independent approver.

## 36. Synthesis Scenario 5 — Rotation Successful on Paper, Old Key Still Works

An API provider stores key state across multiple gateway regions. The old key is marked REVOKED in the control plane, yet region B still caches it.

```text
10:00  key-101 revoked in control plane.
10:01  Region A rejects key-101.
10:02  Region B still accepts key-101.
10:03  Verification marks PARTIAL.
10:04  Region B cache invalidated.
10:05  Tests across critical regions all reject key-101.
10:06  Status VERIFIED_REVOKED.
```

**“Revoke API returned success” and “key no longer works” are two different conclusions** when distributed infrastructure uses caches/propagation.

## 37. Pseudocode: Governing API Keys from Issuance to Revocation

### 37.1. Issuing an API Key

```text
issueApiKey(workloadId, requestedScope, actor):
    workload = readApprovedWorkload(workloadId)
    require(workload.active and workload.ownerVerified)
    require(actorMayRequestKey(actor, workload))
    require(requestedScope within approvedPurpose(workload))
    require(noProhibitedSoDOrDeny(workload, requestedScope))

    approvals = getResourceOwnerApprovals(workload, requestedScope)
    require(approvals.validForExactScope)

    rawSecret = CSPRNG(32 bytes)
    keyId = generateUniqueNonSecretIdentifier()
    rawKey = formatWithKeyId(keyId, rawSecret)

    atomicallyStoreRecord(
        keyId = keyId,
        principalId = workload.principalId,
        verifier = secureHashOrHmac(rawKey),
        status = ACTIVE,
        scopes = requestedScope,
        expiry = policyExpiry(),
        version = 1
    )

    auditKeyCreationWithoutSecret(keyId, workload, actor)
    deliverRawKeyOnceThroughApprovedSecureChannel(rawKey)
    neverLog(rawKey)
```

### 37.2. Authenticating and Authorizing

```text
authorizeRequest(presentedKey, action, resource, context):
    requireTLSAndApprovedIngress()
    requireValidKeyFormatAndInputLength(presentedKey)

    parts = parseCredential(presentedKey)
    record = findKeyById(parts.keyId)
    require(record exists and verifierMatches(presentedKey))
    require(record.status == ACTIVE)
    require(now >= record.notBefore and now < record.expiresAt)

    principal = readCurrentTrustedPrincipal(record.principalId)
    require(principal.active and principal.purposeStillValid)

    decision = PDP.evaluate(
        principal, action, resource,
        record.scopes, context, currentPolicyVersion
    )
    require(decision == PERMIT)

    enforceRateLimitAndBusinessConstraints()
    auditWithoutSecret(record.keyId, principal, action, outcome)
    executeAuthorizedOperation()
```

### 37.3. Revoking and Verifying

```text
revokeAndVerifyKey(keyId, reason, actor):
    record = readKey(keyId)
    require(actorAuthorizedOrTrustedLifecycleEvent(actor, record))

    disableKeyAtomicallyWithVersion(keyId)
    publishCacheInvalidation(keyId)
    auditRevocationRequest(keyId, reason)

    targets = relevantGatewaysAndResourceServers(keyId)
    results = verifyKeyRejectedOnMandatoryPaths(targets, keyId)

    if results.allVerified:
        markVerifiedRevoked(keyId, results.evidenceRefs)
    else:
        markPartialOrUnknown(keyId, results)
        assignOwnerAndEscalation()
```

**Pseudocode illustrates concepts only.** Production code must handle optional key expiry, already-revoked keys, race conditions, idempotency, API contracts, shared caches, derived tokens, safe logging, and non-destructive negative authorization tests.

## 38. API Key Security Test Matrix

| Scenario | Expected Result |
| --- | --- |
| API key generated by CSPRNG with sufficient entropy | Practically unguessable, independent keys |
| Two keys under one principal | Separate IDs, independent status/expiry/revocation |
| Secret appears in logs | Redact/alert and handle exposure incident |
| Key sent over unencrypted HTTP | Rejected/not deployed |
| Key placed in query string | Not accepted as default for secrets |
| Key embedded in JavaScript | Redesign flow; never treat as secure secret |
| Valid Key ID, wrong secret | 401/invalid credential |
| Nonexistent Key ID | Generic error, no owner disclosure |
| Duplicate headers or oversized format | Rejected before deep processing |
| Expired key | Authentication rejected |
| Revoked key with stale gateway cache | Blocked within SLA; test propagation |
| Principal retired while key still ACTIVE | No Permit per principal lifecycle |
| Tenant-A-only key calls tenant B | Denied per resource scope |
| Read-only key calls delete | 403/authorization Deny |
| Valid key yet user requests self-approval | Business SoD Deny |
| Key used from unusual workload/source | Alert/triage per risk; do not jump to conclusions |
| Key exceeds rate limit | 429 or throttling per API policy |
| Creating many keys to bypass quota | Per-principal/tenant limits applied |
| New and old keys both active during rotation | Controlled overlap with deadline |
| Old key still used by rare job | Inventory/owner follow-up; do not blindly assume clean |
| Provider supports only one key | Cutover plan; do not assume overlap |
| Timeout during revocation | Readback/idempotency before retry |
| Key revoked yet derived tokens remain active | Do not report fully effective revoked |
| Owner Leaver | Transfer owner and evaluate secret; revoke personal keys |
| Service key shared across dev/prod | Separate environments/credentials |
| Client sends `principalId` header | Backend ignores client-supplied value |
| Token has valid issuer yet wrong audience | API rejects |
| Valid mTLS certificate yet insufficient scope | Authorization Deny |
| HMAC request omits body signing | Detect missing protection/design flaw |
| HMAC timestamp/nonce replayed | Replay rejected |
| Validly signed webhook yet payload violates policy | Event handler does not blindly execute unauthorized action |
| Verifier database dumped | No raw secrets exposed; assess incident scope |
| Credential rotated yet old record stays active | Not `VERIFIED_ROTATED` |
| Scanner fails to read all regions | `UNKNOWN`; do not conclude revocation complete |
| Stale ISSUED callback arrives after REVOKED | Key not re-activated |
| Negative test could cause write/delete | Use safe test without destructive side effects |

## 39. API Key Implementation Checklist for IAM Systems

1. Is the API key a **secret bearer** or a request-signing mechanism? Are provider semantics understood?
2. Which **principal/workload** owns the key, beyond merely who created it?
3. Are purpose, owner, backup owner, environment, and approval explicit?
4. Can the client use OAuth/managed identity/federation instead of static keys?
5. If a secret key is needed, is it generated via **CSPRNG with adequate entropy**?
6. Is there a public key ID separate from the secret, without using key ID as a credential?
7. For inbound-verifying servers, are verifier hashes stored instead of plaintext where appropriate?
8. For outbound-sending clients, are secret managers/vaults and ACLs used?
9. Are keys kept out of source, images, client bundles, logs, tickets, and emails?
10. Are keys transmitted over TLS and never placed in URLs/query strings?
11. Do gateways/APIs limit header lengths and defend against enumeration and abuse?
12. Is key authentication separated from **action/resource/tenant authorization**?
13. Are RBAC/ABAC/PBAC/SoD enforced at appropriate enforcement points?
14. Are credentials separated across dev, staging, and prod?
15. Is scope least-privilege for business needs, avoiding global admin defaults?
16. Are expiry/rotation schedules based on risk tier and dependency inventory?
17. Does rotation have controlled overlap, an owner, and a deadline?
18. Does revocation include cache invalidation/propagation and target readback?
19. Are derived sessions/tokens checked after revocation if the architecture issues them?
20. Are key ID/principal/action/outcome audited without logging secrets?
21. Are rate/quota limits set per key, principal/tenant, with misuse detection?
22. Is there a response plan for secrets leaked in CI/logs/repos?
23. Does owner JML trigger admin-right transfer, rotation, or key revocation appropriately?
24. Are personal employee tokens distinguished from independent service keys?
25. Does recertification evaluate purpose, privileges, expiry, usage, and owner?
26. Are KEEP/regrants from stale snapshots blocked after incidents, Mover, or Leaver?
27. Are both in-scope Permits and out-of-scope Denies tested?
28. Is a revoked key verified unusable across critical regions/APIs?
29. Are `PARTIAL`/`UNKNOWN` states recorded on missing data instead of false success?
30. Can you explain **why this key still exists and who is accountable for it today**?

## 40. Self-Check Questions

**Question 1.** Is an API key always an OAuth access token?

**Answer:** No. An API key is a credential defined by an API/provider; OAuth access tokens have distinct issuance/delegation semantics. Some APIs use bearer-style tokens, yet not every bearer credential is an OAuth token.

**Question 2.** Is a long random API key without scope restrictions secure?

**Answer:** An unguessable secret is necessary, not sufficient. If exposed, overly broad privileges widen the blast radius. Least privilege, environment boundaries, auditing, and revocation are required.

**Question 3.** Should plaintext API keys be stored in a server database if only inbound verification is needed?

**Answer:** Usually no. High-entropy secrets can be stored as verifier hashes/HMACs, returning raw keys only upon issuance over a protected channel. If an app must send keys outbound, store real secrets in an appropriate vault.

**Question 4.** Why are password hashing and API key hashing not entirely the same?

**Answer:** User-chosen passwords usually have low entropy and need slow, brute-force-resistant password hashing. CSPRNG-generated API keys with sufficient entropy can be verified via suitable hash/HMAC; storage and access must still be protected.

**Question 5.** Does “show key once” mean it can no longer be leaked?

**Answer:** No. The key can be copied into logs, repos, memory, images, tickets, or client devices. Protection is required across the entire lifecycle.

**Question 6.** Why shouldn't secret API keys be placed in browsers or mobile apps?

**Answer:** Client-side code/assets can be extracted. Secrets belong server-side or should be replaced by appropriate public-client/delegated flows; CORS/referrer do not replace credential security.

**Question 7.** How does rotating a key differ from revoking a key?

**Answer:** Rotation creates a replacement credential, migrates consumers, and **revokes the old key**. Revocation invalidates a key. You can revoke without replacement when a workload retires or a key is compromised.

**Question 8.** Why might revoking a key in the control plane not make every request Deny immediately?

**Answer:** Gateway caches, geographic regions, derived sessions/tokens, or target policies may continue accepting requests for a time. Understand propagation and verify critical paths.

**Question 9.** An employee resigns, yet a service key they created is still used by a batch job. Should the service key be deleted immediately?

**Answer:** Not by default. Verify the workload, transfer ownership, evaluate/rotate secrets they may have known, and revoke the departed user's privileges. Decommission the key safely only if its purpose has ended.

**Question 10.** A backend has an app-only API key with payment execution permission. Can approver checks be skipped?

**Answer:** No. The key authenticates the client, not business SoD/authorization of transaction initiators and approvers.

**Question 11.** Does HMAC request signing eliminate the need for authorization?

**Answer:** No. A MAC can prove the request came from a secret holder and protect signed fields. The server must still verify principal, action, resource, tenant, and policy.

**Question 12.** Is a Key ID secret like a raw API key?

**Answer:** A Key ID is usually an identifier for lookup/auditing, insufficient for authentication. Even so, metadata must be protected per policy and avoid leaking unnecessary details.

**Question 13.** A key shows zero usage for 90 days. Can it be auto-revoked?

**Answer:** Do not rely solely on logs. It could be a disaster recovery key or a rare scheduled job. Check telemetry coverage, owner, dependencies, privileges, and decommission workflow.

**Question 14.** When is a key considered completely revoked?

**Answer:** When registries/targets reject the key per verification criteria; if the key can mint other tokens/sessions, derived access paths must also be handled per risk. At minimum, distinguish revoke requested, applied, and effective denial.

## Conclusion

**An API key is an essential credential for applications and workloads calling APIs, yet security does not rest solely on string secrecy.** Systems must generate secrets with sufficient entropy, protect issuance and storage, transmit over TLS, constrain rights by **action–resource–tenant**, enforce quotas and abuse detection, and maintain **owner, purpose, expiry, rotation, and verified revocation**. API keys do not replace OAuth/OIDC, SSO, or end-user authorization checks. When integrated with **IdPs, SCIM where capable, RBAC/ABAC/PBAC, service identities, and auditing**, API keys become a governable part of IAM rather than indefinite hardcoded config secrets. Tying them to **Joiner–Mover–Leaver** enables ownership transfer, revocation of personal credentials, rotation of known keys, and reduced residual access when people or workloads change. **The final outcome is not “revoke command sent,” but verified proof that the key and related access paths are no longer permitted outside policy.**
