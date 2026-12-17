# Using Proven Primitives

A development team wants to build a fast login feature. They could assemble passwords, encryption, tokens, and signatures from ad-hoc helper functions; or they could adopt a standard authentication mechanism, maintained libraries, and proper configuration. The first option can look concise, yet one small detail—such as **using an insecure random number generator**, **skipping token audience verification**, or **reusing a nonce**—can break the entire protection.

Under **economy of mechanism** (mechanisms that are simple, compact, and verifiable), "simple" does not mean writing everything from scratch in the fewest lines. A design is usually **simpler to reason about securely** when it relies on well-studied building blocks with clear contracts, few special states, and few edge cases, rather than building a custom protocol full of hidden assumptions.

**Using proven primitives** means preferring algorithms, protocols, libraries, and protective mechanisms whose properties have been widely analyzed, implemented for their intended purpose, and backed by evidence matching system requirements. However, **no primitive by itself guarantees whole-system security**: poor selection, misconfiguration, improper composition, or skipping authorization at trust boundaries can all introduce vulnerabilities.

This lesson connects directly to secure design goals: **least privilege, secure defaults, defense in depth, fail securely, identifying trust boundaries, and reducing the attack surface before implementation**.

## 1. What Is a Primitive, and What Does "Proven" Mean?

In information security, a **primitive** is a foundational building block performing a well-defined task. Depending on context, the term can refer to:

- **Cryptographic primitives:** cryptographic hash functions, HMAC, authenticated encryption (AEAD), digital signatures, cryptographic random number generators, key derivation functions, or password hashing functions.
- **Security protocols:** TLS, authentication/authorization standards implemented via suitable libraries. A protocol is not a single cryptographic primitive, yet serves as a **standardized mechanism** combining multiple primitives.
- **Platform security mechanisms:** parameterized query interfaces, key management APIs, resource-level authorization checks, context-aware output encoding libraries, session mechanisms, and cookie policies.

Saying "proven" **does not mean mathematical proof against every conceivable attack**. Distinguish layers of evidence:

| Layer | Subject to Examine | Example Questions |
| --- | --- | --- |
| **Model / algorithm** | Properties, assumptions, and limits studied by experts. | Does AEAD protect confidentiality and authenticity when keys/nonces are used properly? |
| **Protocol** | How primitives are composed, parties verified, and states handled. | Does TLS verify server identity and disallow unsafe downgrades? |
| **Library / implementation** | Code quality, API design, maintenance, patches, and compatibility. | Does the library provide safe-use guidance, tests, and a vulnerability process? |
| **Product integration** | Configuration, inputs, permissions, operations, and failure cases. | Are token issuer/audience verified? Does the API check the right tenant? |

A solid algorithm paired with an unmaintained library, exposed keys, or auth-skipping config remains an insecure design. Likewise, "follows a standard" or "widely used" is a useful signal, yet **never replaces defining a threat model and using APIs properly**.

## 2. Why Do Standard Primitives Align with Economy of Mechanism?

### 2.1. Reduce Custom Security Logic

Every custom protocol raises many questions: how to distinguish old from new messages, prevent replay, handle timeouts, select algorithms, verify identity, and keep errors from leaking information? Inventing your own forces the team to answer and verify all of them from scratch.

Using well-studied protocols and APIs lets teams focus on **business permissions, data, and trust boundaries** instead of re-analyzing foundational cryptography problems.

### 2.2. Reduce Ways of Implementing the Same Control

If five services write five different ways to sign and verify tokens, it is easy for one to forget expiration checks, one to allow algorithm switching, and one to accept tokens meant for a different service. Standard libraries paired with a unified verification policy cut down hard-to-maintain variants.

**Still, avoid a shared single point of failure:** never tie all security decisions to a single `disableSecurity` flag or one universal admin account. You can standardize libraries while **separating execution privileges, configurations, and checks across layers**.

### 2.3. Make Evaluation and Testing Feasible

A design with a clear contract—such as "a token is valid only if signature, issuer, audience, and expiry all pass"—is far easier to test than a custom token scheme with hidden exceptions. APIs exposing bounded operations directly, like **authenticated encrypt/decrypt** or **parameterized queries**, also reduce developer misuse.

### 2.4. Do Not Equate Less Code with Less Risk

| Approach That Looks Simple | Hidden Problem | More Verifiable Mechanism |
| --- | --- | --- |
| Store raw SHA-256 of passwords. | Hashing is too fast against offline cracking and lacks cost tuning. | Argon2id or suitable salted, managed password hashing. |
| Encrypt via XOR or pair AES with a custom checksum. | No authenticated integrity guarantee; flawed key/nonce handling; unanalyzed composition. | Library-supported AEAD such as AES-GCM or ChaCha20-Poly1305. |
| Build tokens as Base64 of ID and role. | Base64 is representational encoding only; provides zero tamper/forgery resistance. | Server-managed sessions or signed tokens verified via standard libraries. |
| Write one shared escape function for SQL, HTML, and URLs. | Each context has distinct rules, easily missing dangerous characters. | Parameterized SQL, context-aware output encoding, and safe APIs. |
| Implement HTTPS logic and disable cert checks on error. | Loses server identity verification, opening man-in-the-middle risk. | Maintained TLS stack with proper certificate and hostname validation. |

Core mindset: **never expand the scope of cryptographic or security analysis you must own when suitable well-vetted mechanisms already exist**.

## 3. Catalog of Preferred Primitives and Mechanisms

| Need | Typically Suitable Primitive / Mechanism | Conditions for Correct Use | Anti-Pattern to Avoid |
| --- | --- | --- | --- |
| Generating secret tokens, nonces, or keys | OS/crypto-library **CSPRNG**. | Adequate random bit length, secure storage, clear token TTL/lifecycle. | Using simulation/stats RNGs, current time, or predictable counters for tokens. |
| Storing user passwords | Library-supported **Argon2id**; or suitable alternatives like scrypt/bcrypt where appropriate. | Unique salt per password, chosen cost parameters, and structured upgrades. | Fast raw SHA-256/MD5 hashes; custom multi-round hash loops. |
| Encrypting data needing secrecy and integrity | **AEAD**, e.g. AES-GCM or ChaCha20-Poly1305. | Follow nonce rules, never repeat under one key, handle tag, AAD, and key lifecycle properly. | Unauthenticated encryption with ad-hoc checksums; ignoring verification tags. |
| Authenticating messages with shared keys | **HMAC** with an appropriate hash function. | Strong secret key, unambiguous message and recipient binding, safe comparison. | Using unkeyed hashes as "signatures"; ad-hoc string concatenation with secrets before hashing. |
| Asymmetric signing and verification | Standardized signature schemes like **Ed25519** or schemes required for compatibility. | Private key governance, signing context domain, format, and content policy. | Inventing custom signing schemes or signing unverified business data. |
| Authenticated network connections | **TLS** via maintained OS/library stacks. | Validate chain, hostname, supported versions/ciphers, and trust store config. | Disabling cert verification or trusting all certs "just to make it work." |
| User login and delegation | **OIDC/OAuth** via appropriate SDKs, server-side sessions, or standard tokens. | Validate state/nonce/PKCE per flow, redirect URI, audience, issuer, scope, and object permissions. | Inventing custom login protocols; accepting access tokens for wrong audiences. |
| Querying DB with untrusted input | **Prepared/parameterized statements**. | Bind data as parameters; dynamic identifiers from allowlists only; minimal DB roles. | String-concatenating SQL from requests or escaping via regex. |
| Rendering user-supplied data | **Context-aware output encoding** and safe templating mechanisms. | Distinguish HTML text, attributes, URLs, JavaScript; avoid escaping bypasses. | One custom escape function shared across all contexts. |
| Protecting operational secrets/keys | **KMS/HSM/secret manager** with proper policies. | Workload identity, per-key/operation permissions, auditing, and rotation. | Copying secrets into source code, images, logs, or unnecessary services. |

This table does not mean **one algorithm is always best** for every system. Cryptographic choices must weigh platform support, interoperability, compliance, threat model, throughput, and library backing. The invariant is **never invent weak mechanisms when well-studied, maintained options exist**.

## 4. Process for Choosing Primitives: Start from Required Properties

Before picking a library, designers must identify **assets, security objectives, adversaries, and operational constraints**. "Needs data security" is too vague.

### Step 1 — State Output Properties

Examples:

- No unauthorized party can read stored content (**confidentiality**).
- Recipients detect tampered data and know which key bound it (**integrity/authenticity**).
- A password reset token cannot be guessed during its validity window (**unpredictability**).
- Stored passwords resist cracking even if the hash database leaks (**password hashing resistance**).
- An API returns only invoices belonging to an authorized tenant (**authorization**, not solvable by crypto alone).

### Step 2 — Identify Environment and Adversary Model

Is data at rest, in transit, or in use? Can attackers tamper with ciphertext, read the DB, send arbitrary requests, or compromise a workload? Does the system require near-instant permission revocation, high transaction throughput, or compliance controls?

### Step 3 — Choose the Highest Appropriate Abstraction Layer

For secure transport, use **TLS** rather than assembling socket-level encryption and signing. For password storage, use a **password hashing API** rather than tuning raw hash functions. For authorized report exports, expose a **narrow business API** rather than exposing an SQL engine.

Choosing a higher abstraction reduces the number of security engineering decisions the team must get right themselves.

### Step 4 — Verify Preconditions and Failure Modes

Every mechanism carries a contract: how must keys/nonces be managed; which token claims must be verified; how does the DB driver bind parameters; how do sessions expire and revoke; what error does the library return on verification failure?

If preconditions cannot be satisfied, **change the architecture or choose another mechanism**—never skip checks to keep running.

### Step 5 — Document Choices and Evidence

Record mechanism name, library, supported version, mandatory configuration, limits, owner, tests, upgrade plan, and residual risks. Decisions should be re-verifiable whenever the threat model or platform changes.

## 5. Password Example: Avoid Building Custom Password Hashing

Human-chosen passwords typically have far lower entropy than randomly generated secrets. Fast hashes like SHA-256 **are designed for high-speed computation**, making them unsuitable for storing passwords directly: an attacker holding hash dumps can test vast guesses per second.

Instead, use dedicated password hashing with computation/memory cost, such as Argon2id; scrypt or bcrypt may fit specific environments or constraints. You need:

1. **A unique random salt per password**; good libraries automatically generate and encode salts alongside parameters in the output hash string.
2. **Cost parameters tuned** to server capacity, brute-force resistance targets, and latency budgets; re-evaluate periodically.
3. **Hashing and verification via the same library's API**, never storing plaintext or writing custom comparison functions.
4. **Rehashing when needed** after successful user login, upgrading parameters as hardware evolves.
5. **Login throttling and reset flow protection**, since password hashing addresses only part of the threat model.

Python example using Argon2 (illustrative; full operational handling required):

```python
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError

hasher = PasswordHasher()  # Specific parameters must be tuned per environment.

def hash_new_password(password: str) -> str:
    return hasher.hash(password)  # Library generates salt and stores metadata.

def verify_password(stored_hash: str, candidate: str) -> bool:
    try:
        return bool(hasher.verify(stored_hash, candidate))
    except (VerifyMismatchError, VerificationError):
        return False

# After successful verify, the app can check
# hasher.check_needs_rehash(stored_hash) to upgrade parameters.
```

This snippet is **not a complete authentication solution**: you still need user management, session locking, rate limits, MFA where appropriate, anti-enumeration responses, reset policies, and database protections. When passwords change, new hashes must be persisted transactionally. Input length bounds must also be enforced to prevent resource abuse.

**Do not confuse salt with pepper:** a salt is not secret; a pepper is a system-managed additional secret requiring separate protection/rotation processes if used. A pepper does not replace Argon2id or salts and can increase operational complexity.

## 6. Encryption Example: Use AEAD, Never Hand-Assemble Steps

When storing sensitive objects, an application often needs **confidentiality and tamper detection**. AEAD (Authenticated Encryption with Associated Data) is designed to provide both properties for encrypted plaintext under concrete preconditions.

Common choices: **AES-GCM** or **ChaCha20-Poly1305** via a maintained library. Factors to consider together:

- **Key:** generated from a secure source, kept in a trusted domain with access, rotation, and retirement policies.
- **Nonce:** must obey algorithm rules. For AES-GCM, **never repeat a nonce under the same key**; a common choice is a 96-bit nonce with a generation strategy suited to load and message volume. Never assemble nonces from collision-prone timestamps.
- **Ciphertext and authentication tag:** never use plaintext until tag verification succeeds; never treat data as valid when the tag fails.
- **AAD (additional authenticated data):** binds tenant, record type, or format version to encrypted data to prevent context swapping, provided both sides serialize AAD identically.
- **Message limits and key lifecycle:** account for encryption counts, mode limits, and rotation schedules per library/standard guidance.

API-level pseudocode example:

```text
Input:
  verifiedTenantId, recordId, plaintext, activeKey

aad = canonicalEncode(verifiedTenantId, recordId, schemaVersion)
nonce = generateNonceAccordingToAEADContract(activeKey)
ciphertext, tag = AEAD.encrypt(activeKey, nonce, plaintext, aad)

Store: keyId, schemaVersion, nonce, ciphertext, tag

On read:
  - authenticate caller and check permissions on recordId/tenant;
  - retrieve exact keyId and AAD from trusted metadata;
  - AEAD.decrypt + verify tag;
  - return plaintext only when both verification and authorization succeed.
```

**Note:** this pseudocode is not instructions for implementing AES-GCM yourself; it describes parameters and constraints for calling a library. In practice, many libraries bundle the tag into the ciphertext or use specific formats; follow the exact API and validate input data.

**Critical mistakes:** reusing a nonce under one key; omitting tag checks during decryption; reusing one key across unvetted purposes; encrypting without authorizing callers to the decryption API. AEAD protects data against certain tampering, **and does not prevent a caller with Decrypt rights from reading out-of-scope business data**.

## 7. Tokens, Sessions, and Signatures: Use Libraries, Verify Context

A token with a valid signature **does not mean the sender is permitted to perform any action**. Distinguish:

- **Token validity verification:** valid signature/allowed algorithm, issuer, audience, expiration, structure, and related conditions.
- **Identity authentication:** establishing the token was issued for the proper subject in the current context.
- **Business authorization:** whether the subject is permitted to perform the action on the specific object/tenant.

### 7.1. Avoid "Custom-Rolled Tokens"

Insecure example: packing JSON with `userId`, `role`, and `expiry` and Base64-encoding it as a token. Base64 only changes representation. Clients can decode, alter roles, and re-encode. Appending a secret string to the payload without a standardized MAC or signature also fails to guarantee security.

If using JWTs, rely on a reputable library and **lock down algorithms and verification policy from trusted config**. Never pick algorithms dynamically from untrusted token headers.

TypeScript example using JOSE (illustrating a service selecting RS256 by policy; does not replace business authorization):

```typescript
import { createRemoteJWKSet, jwtVerify } from "jose";

const issuer = "https://identity.example.test/";
const audience = "reports-api";
// Trusted URL and keys come from approved config, never from the token.
const jwks = createRemoteJWKSet(
  new URL("https://identity.example.test/.well-known/jwks.json")
);

async function verifyAccessToken(token: string) {
  const result = await jwtVerify(token, jwks, {
    issuer,
    audience,
    algorithms: ["RS256"]
  });
  return result.payload;
}

// After verification, check permissions by resource + action + tenant.
// Never rely solely on payload.role to grant access to all reports.
```

Real applications must also verify token type, subject, mandatory claims, revocation rules, scopes, and clock-skew policies where appropriate. Remote JWK endpoints require protected trust configuration, timeouts/caching, and key rotation handling. Never let JWT header fields pick an arbitrary key-fetch URL from untrusted destinations.

### 7.2. When to Prefer Server-Side Sessions Over Issuing JWTs

For many traditional web apps, an **opaque session ID** generated via CSPRNG, backed by server-side state and properly flagged cookies, is easier to revoke than long-lived self-contained JWTs. Cookies should use **Secure, HttpOnly, and SameSite** matched to context; apps still need CSRF controls on state-changing requests where cookie-based sessions apply.

**There is no rule that JWTs are always safer than sessions.** Pick primitives and mechanisms that minimize the security decisions you must manage yourself, given architecture and revocation needs.

### 7.3. OAuth/OIDC Does Not Replace Object-Level Authorization

Use proper SDKs and flows (such as authorization code with PKCE for suitable clients); configure redirect URIs, state/nonce, issuer, audience, and scopes per identity system guidance. A report scope does not prove a user may read another tenant's report. APIs must check objects and permissions at enforcement points.

## 8. Primitives Beyond Crypto: SQL, Encoding, and Parsing

Economy of mechanism is not just "don't roll your own encryption." Proven library and platform mechanisms also reduce flaws where untrusted data crosses trust boundaries.

### 8.1. Parameterized SQL Instead of Manual Escaping

User-supplied data must enter queries **as data**, never as SQL syntax. With drivers supporting parameters, use prepared/parameterized queries:

```python
# Example with DB-API/driver using %s placeholders, such as psycopg.
def get_invoice(conn, tenant_id, invoice_id):
    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, amount, status
              FROM invoices
             WHERE tenant_id = %s AND id = %s
            """,
            (tenant_id, invoice_id)
        )
        return cursor.fetchone()
```

Tenant conditions must come from **authenticated, authorized context**, never client-asserted claims. **Parameterized queries prevent data from being parsed as SQL syntax in parameter positions**, yet do not protect if the app lets users view another tenant's invoice, or concatenates dynamic table/column/ORDER BY names from client input. Dynamic identifiers must come from trusted allowlists; DB roles still need least privilege.

### 8.2. Context-Aware Output Encoding Instead of a Single Escape Function

Rendering a username in HTML text, HTML attributes, URLs, or JavaScript strings involves distinct contexts. Template/framework auto-escaping helps prevent XSS, yet you must understand where it does not apply: HTML marked "trusted," direct DOM insertion, dangerous URLs, or dynamic script content.

Use output encoding, sanitization when genuinely accepting HTML input, content security policies, and safe DOM APIs. Never rely on a homegrown regex to "filter all XSS."

### 8.3. Parsing and Validating Data Structures

Use maintained JSON/XML/CSV parsers with appropriate size, depth, and schema limits. For XML, configure entity and external-resource restrictions if the parser supports XXE-prone modes. For archives or documents, use sandboxing, resource quotas, and real content-type inspection rather than trusting file extensions alone.

A standard parser still requires proper **configuration and wrapping**; "using a library" never excuses skipping schema validation or authorization on parsed data.

## 9. Use the Right Primitive at the Right Trust Boundary

An effective approach divides protection into enforcement points with distinct roles:

```mermaid
flowchart LR
    USER["User or external system"] -->|"TLS, authentication"| GW["Gateway"]
    GW -->|"Verified identity"| API["API: action/resource/tenant permissions"]
    API -->|"Valid job"| QUEUE["Queue with schema and quotas"]
    QUEUE -->|"Workload identity"| WORKER["Least-privilege Worker"]
    WORKER -->|"Parameterized query"| DB[("DB: role and tenant restriction")]
    WORKER -->|"AEAD / KMS per key"| STORE[("Private storage")]
    API --> AUDIT[("Independent audit")]
    WORKER --> AUDIT
```

At each tier, **primitives are chosen to solve that tier's exact property**:

| Boundary | Suitable Mechanism | What It Cannot Do Alone |
| --- | --- | --- |
| Client ↔ Gateway | TLS, valid session cookie or auth token, request validation. | Cannot prove a user may read a specific invoice. |
| Gateway ↔ API | Workload authentication and preserving trusted identity/context. | Cannot replace per-resource and per-tenant action policies. |
| API ↔ Queue/Worker | Schema validation, job creation permissions, service identity, replay/idempotency protection. | Cannot stop a misconfigured worker from using overly broad DB credentials. |
| Worker ↔ DB | Prepared statements, minimal DB privileges, suitable tenant/RLS constraints. | Cannot know full user business permissions unless valid context is passed/verified. |
| Worker ↔ KMS/Storage | AEAD/KMS, per-key/operation and object permissions, secret management. | Cannot prove an end user is allowed to decrypt or download sensitive data. |
| Components ↔ Audit | Structured logs, durable storage, separate access controls. | Cannot block every attack; primarily supports detection and investigation. |

**Defense in depth does not mean duplicating the same weak check.** Relative independence comes from distinct constraints capable of blocking or limiting failures in another layer. For instance, API permission checks and DB RLS complement each other when DB roles/contexts are properly bounded, yet fail together if both trust a spoofed tenant header.

## 10. End-to-End Example: Sensitive Report Export in Multi-Tenant SaaS

Suppose a finance staff member in tenant A needs to export a CSV report. The team proposes a custom endpoint accepting arbitrary queries, selectable encryption algorithms, and custom-packed tokens. That increases flexibility while multiplying **self-invented security decisions** that do not directly serve the business need.

An economy-of-mechanism approach:

1. **Login:** use sessions or OIDC/OAuth via an appropriate SDK rather than custom token formats.
2. **API authentication:** use proven middleware; verify identity and token issuer/audience/expiry.
3. **Business authorization:** verify export permission by user, report, tenant, and data fields. This is necessary business logic that cannot be offloaded solely to cryptographic primitives.
4. **Data query:** server picks an approved report template and binds filter parameters; never accept arbitrary SQL from clients.
5. **Worker and infrastructure permissions:** dedicated workload identity with read access to required data and write access to a staging bucket, without IAM admin or backup deletion rights.
6. **Data protection:** use appropriate storage encryption/AEAD and KMS-managed keys; never invent custom key algorithms.
7. **Download:** private objects, restricted recipients, expiration, and download authorization; if presigned URLs are used, treat them as bearer capabilities that do not automatically solve instant revocation.
8. **Audit/recovery:** log key actions without logging CSV contents, tokens, or secrets; on authorization error, never default to granting access.

Selection flow:

```mermaid
flowchart TD
    A["Need: authorized report export"] --> B["Identify assets, boundaries, and safety conditions"]
    B --> C{"Suitable standard protocol/API exists?"}
    C -- "Yes" --> D["Select primitive and library with clear contract"]
    C -- "No" --> E["Revisit design, integration, or abstraction layer"]
    E --> C
    D --> F["Integrate with least privilege and secure defaults"]
    F --> G["Verify components, config, keys, error flows"]
    G --> H{"Normal and attack/failure tests pass?"}
    H -- "No" --> I["Fix usage or switch approach"]
    I --> F
    H -- "Yes" --> J["Deploy, monitor, update, and re-evaluate"]
```

### 10.1. Architecture Options Comparison

| Criterion | Custom Tokens, Encryption, and SQL Engine | Standard Mechanisms + Narrow Business API |
| --- | --- | --- |
| Initial dev cost | Can look fast for small demos. | Requires understanding libraries, config, and proper integration. |
| Security analyzability | Must verify a new protocol plus many edge cases. | Leverages existing research and tests; focuses on business constraints. |
| Updatability | Must discover, fix, and maintain every crypto/protocol detail in-house. | Track patches, upgrade versions, and run regression tests. |
| Attack surface | Arbitrary endpoints, algorithm choices, broad privileges. | Narrow API contracts, task-scoped keys/roles/permissions. |
| Residual risk | Hard to know all assumptions and bypass paths. | Still possible to misuse primitives, misgrant permissions, or leak data via app logic. |
| Feature extensibility | Flexible, yet hard to maintain safety conditions. | Intentional extension via reviewed operations and policies. |

**Example conclusion:** using proven primitives eliminates "homegrown" components, while **object/tenant authorization, data scoping, and job state management** remain the product architecture's responsibility.

## 11. Common Mistakes When Combining Good Primitives

### 11.1. Picking the Right Algorithm While Violating Preconditions

- Using AES-GCM while repeating nonces under the same key.
- Using HMAC with the right hash yet weak keys, reusing one key across purposes, or non-constant-time MAC comparisons.
- Generating tokens with CSPRNG while omitting expiration or leaking them in logs.
- Using TLS while disabling hostname/certificate validation in production.
- Using dedicated password hashing with weak parameters or unthrottled login flows.

A primitive holds strong properties **under specified usage conditions**; violating those conditions breaks the guarantee.

### 11.2. Algorithm Confusion and Choosing Parameters from Untrusted Input

Token recipients must never blindly trust an algorithm declared inside the token to decide verification logic. Algorithm policy and trust material must be controlled by the **verifier**. Likewise, APIs must not let clients specify arbitrary `keyId`s or weak encryption modes processed using service master keys.

### 11.3. Canonicalization and Representation Consistency

Two components may sign, cache, or check permissions on differing representations of "the same" data. If a system approves a transaction based on content A yet signs representation B altered after approval, the signature remains valid for the wrong business content.

When binding data to approvals or signatures, define **canonical representation**, format versioning, signed fields, operation ordering, and tamper detection. Avoid inventing unreviewed "normalization" rules.

### 11.4. Chaining Steps Without Transactions or Recovery State

An API may verify tokens and sign requests properly yet still violate **integrity** if it crashes after debiting funds and before returning a response, causing client retries to duplicate transactions. Use idempotency keys, transactions/transactional outboxes, controlled states, and reconciliation where needed. Cryptographic primitives do not replace business consistency logic.

### 11.5. Letting Primitive Access Become Abuse Capability

KMS keeps private keys non-exportable, yet a service permitted to call Sign can sign arbitrary payloads if unchecked. KMS Decrypt never exports keys yet still returns plaintext; data permissions must still be enforced. An API proxy holding partner tokens can still be abused to call unauthorized services if given arbitrary URLs.

**Separating usage rights from secret-read rights** helps only when usage operations are bounded by business rules.

## 12. Pick Libraries and Mechanisms Based on Evidence, Not Familiarity

Even a standard primitive needs a **well-maintained implementation**. Before choosing, evaluate:

| Criterion | Questions to Answer |
| --- | --- |
| **Guarantee scope** | Which properties does it protect and what does it not? Are key, nonce, identity, load, and environment assumptions explicit? |
| **Origin / standard** | Does the algorithm/protocol have clear specs, community analysis, or suitable evaluation? |
| **Maintenance** | Does the library ship releases, patches, upgrade guides, vulnerability reporting, and support your runtime version? |
| **Misuse-resistant API** | Does it use secure defaults, manage salts/nonces per contract, fail clearly, disallow obsolete algorithms, and avoid risky configs? |
| **Testing & compatibility** | Are test vectors, interoperability tests, negative tests, error tests, and format/versioning supported? |
| **Dependencies & supply chain** | Are versions pinned, package provenance verified, dependencies audited, and security fixes tracked? |
| **Compliance / operations** | Does it meet applicable regulatory/standard requirements and support key storage, auditing, and recovery? |
| **Replaceability** | If the library stops being maintained or algorithms must change, are data versions and migration paths available? |

A library with a past independent audit can still gain flaws in newer versions; a very popular package can still be misused. **Evidence matching your actual version and integration** matters more than reputation.

### 12.1. When May Logic Be Built In-House?

You may have to write custom **business rules**, such as checking whether a user can approve documents, identifying an invoice's tenant, or computing transaction limits. Those are not cryptographic primitives; they must be tested as policies.

If genuinely no suitable option exists and a new security mechanism must be developed, treat it as a high-risk decision: document the threat model, write formal specs where warranted, obtain independent security review, run interoperability and fuzz testing, and prepare operational and replacement plans. **Never invent cryptography for ordinary features** just to drop a dependency.

## 13. Testing: Prove Both the Primitive and Its Integration

Testing operates at two levels:

1. **Primitive / protocol:** use test vectors and library tests; verify versions, parameters, and compatibility.
2. **System:** prove permissions, data boundaries, trust boundaries, and failure behavior match the real design.

| Scenario | What to Test? | Passing Criteria |
| --- | --- | --- |
| Wrong password | Valid hash, mismatched candidate. | Login denied; no hashes/secrets leaked and no enumeration beyond policy. |
| Legacy low-cost hash | Valid login to account needing upgrade. | Safe rehash after successful verify without losing correctness. |
| Tampered or invalidly signed token | Modify payload/claim or signature. | Rejected; no "skip verify on error." |
| Wrong issuer/audience/expired token | Present token meant for another API or expired. | Rejected by target API. |
| Bad AEAD tag | Modify ciphertext, tag, or AAD. | Decryption fails; no plaintext returned and no bad data written. |
| Nonce / key failure | Simulate nonce collision strategy failure or unavailable key. | Controlled handling and alerting; no fallback to weak encryption. |
| SQL injection | Pass quotes, control chars, or SQL syntax. | Input bound as data; no unintended SQL execution. |
| Cross-tenant access | User A requests B's report with a valid token. | API/DB returns no B data; no unauthorized job or object created. |
| KMS timeout | Key service does not respond. | Key-dependent operation pauses/fails per policy; no fallback plaintext keys emitted. |
| Leaked service token | Use worker credential to call out-of-scope resources. | IAM/API rejects actions outside assigned task. |
| Log/audit failure | Simulate disconnect on critical event sink. | Durable buffering or halts sensitive operation per policy; no secrets exposed. |
| Library upgrade | Bump version and run regression/security suite. | Data/tokens remain compatible within design bounds; configs and error behaviors do not relax. |

**Look beyond HTTP status.** An API returning 403 while the worker still generated a sensitive file, or returning a decrypt error while logging plaintext, is a system-level failure. Inspect DB state, queues, storage, credentials, audits, and recovery behavior.

### 13.1. Fault Injection and Fail Secure

Questions to test:

- If the signature-verification library throws an exception, does the API deny the sensitive operation or let it proceed?
- If JWKS/KMS/IdP is unavailable, does the system fall back to weaker algorithms/keys or unbounded caches?
- If the policy service returns **INDETERMINATE**, is it misinterpreted as ALLOW?
- If a transaction commits yet the response drops, do retries cause duplicates?
- If key rotation happens mid-flight, do readers resolve the right key version and verify fully?

**Goal:** failures never manufacture new capabilities or privileges. The system may degrade functionality in a controlled manner while preserving confidentiality and data integrity.

## 14. Sample ADR for Selecting Proven Primitives

An architecture decision should capture enough detail for other teams to evaluate and safely replace components when necessary:

```text
Decision: Protect sensitive export files in multi-tenant SaaS.

Assets & Goals:
  Customer data; preserve confidentiality, integrity, and tenant permissions.

Choices:
  - TLS via maintained stack to protect connections.
  - Session/OIDC via appropriate authentication library.
  - Prepared statements for dynamic queries.
  - Suitable AEAD/KMS to protect stored data.
  - Workload identity and minimal IAM for workers.

Will Not Build Custom:
  - Custom token structure and signing.
  - Custom encryption algorithms or SQL escaping helpers.
  - API accepting arbitrary SQL strings from users.

Preconditions:
  Tokens fully verified; tenant verified server-side.
  Keys and nonces per algorithm contract.
  Worker lacks DB admin and cannot read out-of-scope data.
  File download permissions verified where download rights are granted.

Residual Risks:
  Business authorization bugs, service compromise,
  misused KMS permissions, leaked download URLs.

Evidence:
  Tests for wrong-issuer/audience/signature tokens; cross-tenant tests;
  SQL injection tests; tampered-ciphertext tests;
  Worker IAM tests and fault injection on IdP/KMS failure.

Lifecycle:
  Owners, library versions, patches, key rotation,
  migration policy, monitoring, and re-evaluation date.
```

An ADR does not replace threat modeling, code review, or testing. It links **protected property → selected mechanism → preconditions → deployment privileges → evidence**, preventing maintenance changes from unintentionally weakening the design.

## 15. Misconceptions to Avoid

**"Writing a few lines myself is simpler than using a library."** Line count ignores cryptographic analysis, error handling, key management, versioning, test vectors, and unseen flaws.

**"Using AES or SHA-256 is enough to call it secure."** Algorithms serve specific purposes. SHA-256 does not replace dedicated password hashing, and AES does not automatically authenticate data under unsuitable modes or designs.

**"A valid signature means every action is valid."** A signature authenticates data/keys within a defined scope; APIs must still verify issuer, audience, user, permissions, tenant, limits, and business state.

**"Popular libraries don't need review."** Libraries can contain bugs or risky configs. Evidence must cover versions, parameters, privileges, and actual usage.

**"No authorization needed since data is encrypted."** A decrypting API can still return plaintext to an unauthorized user; AEAD does not replace data policies.

**"With a WAF, concatenating SQL is safe."** A WAF can block some attacks, yet prepared statements and minimal DB privileges are the controls at the query point itself.

**"Using a shared security library equals defense in depth."** Multiple layers calling the same buggy function or trusting the same forged input fail together. Complementary controls and per-boundary verification are required.

**"When the library errors, skip verification temporarily so users don't wait."** That is fail-open at a sensitive point. Design redundancy, bounded retries, and evaluated degraded modes instead of defaulting open.

## 16. Self-Assessment Questions

1. Why does hashing passwords directly with SHA-256 fail offline cracking resistance compared to properly configured Argon2id?
2. An API uses AES-GCM yet repeats a nonce with the same key. What happens to the mechanism's guarantees despite using a standard algorithm?
3. A JWT has a valid signature from issuer A, yet its audience is another service. Should the current API accept it? Why?
4. A developer writes a custom function replacing dangerous SQL characters. Which standard mechanism is better, and which authorization problem does it still leave unsolved?
5. KMS keeps private keys non-exportable, yet a service may sign arbitrary payloads. Why does action-forgery risk remain?
6. Why prefer narrow business APIs over a generic endpoint accepting SQL statements from clients?
7. A library was reviewed yet has had no patches for years. Which evidence must be checked before continuing to use it?
8. If an authorization check returns INDETERMINATE due to timeout, how does fail-secure require the system to react?
9. A SaaS uses TLS, JWT, AEAD, and prepared SQL yet still exposes tenant B's invoices to user A. Which check can primitives never replace?
10. When forced to develop a custom security mechanism lacking standard alternatives, what documentation, reviews, tests, and risk limits are needed before deployment?

**Conclusion:** **Using proven primitives** keeps security mechanisms simple enough to understand, review, and maintain. Favor researched algorithms, protocols, libraries, and APIs with clear contracts suited to your assets and threat model; avoid inventing crypto, tokens, parsers, or escaping when safer options exist. At the same time, properly manage keys, nonces, configs, privileges, trust boundaries, errors, and update lifecycles. **The right primitives are only part of the right architecture**: protecting systems also requires least privilege, secure defaults, defense in depth, reduced exposed capabilities, and real testing when components fail.
