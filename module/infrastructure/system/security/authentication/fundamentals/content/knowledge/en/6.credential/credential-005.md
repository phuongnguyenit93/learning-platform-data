# API Key Credential

## 1. What Is an API Key and What Does It Authenticate?

An **API key** is a value issued by a system for an API caller to present as a **credential**. Upon receiving a request, the service verifies the API key and maps it to a managed principal, typically an application, service, automated job, or *integration account*.

For example, a report-aggregation service needs to read metrics from an internal API every night. Instead of using an employee's password, an administrator issues a dedicated API key for the job. The API checks the key to determine that the request is using the reporting job's credential.

It is important to distinguish:

| Concept | Meaning | Example |
| --- | --- | --- |
| **API key** | Secret value or identifier used in an API authentication mechanism. | A key issued by the integration management system. |
| **Principal** | Identity bound by the system to the credential. | Service `nightly-report` belonging to tenant A. |
| **Authentication** | Checking whether the caller presented a valid credential. | The API key value matches an active record. |
| **Authorization** | Deciding what the principal is allowed to do on which resources. | Only permitted `reports:read` on tenant A. |
| **Session/token** | Mechanism representing an authentication event or granted access for a period of time. | Time-limited access token issued after another authentication flow. |

**A valid API key does not prove a specific human individual is directly calling the API.** If a key is copied, whoever holds the copy can use it as the principal bound to that key, unless the system enforces additional binding controls. Consequently, API keys are best suited where the consumer can safeguard secrets and the system enforces clear issuance, authorization, monitoring, and revocation policies.

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, API keys serve as a classic example for studying trust boundaries across credentials, authentication, permissions, sessions, replay resistance, abuse prevention, and recovery upon key exposure.

## 2. API Key Types and Key Structure

The term "API key" is used across platforms for different designs. Read the provider's **specific security contract** rather than assuming every key works the same way.

### 2.1. Opaque Bearer Keys

The most common style is a sufficiently random string sent on every request. The server maps that string to a principal and metadata. This is a **bearer credential**: anyone holding the valid key can present it.

~~~http
GET /v1/reports HTTP/1.1
Host: api.example.test
Authorization: ApiKey <API_KEY>
~~~

This example illustrates a **custom header convention defined by the API**. Some systems use `X-API-Key` or `Authorization: Bearer ...`; the client must follow the exact protocol documented by the API. Header naming alone does not determine credential security.

### 2.2. Separated Key ID and Secret

To facilitate lookup and revocation, a key can be structured as:

~~~text
ak_live_<key-id>.<random-secret>
         └─ public for lookup
                  └─ secret used as evidence
~~~

This structure is illustrative only. The `key-id` is a **lookup identifier** and grants no permissions by itself. The `random-secret` portion must have high randomness and stay secret. A prefix like `ak_live_` helps administrators and secret-scanning tools identify the key type, environment, or purpose; it does not replace checking scope and issuer.

Systems may display the last few characters of a key for identification on an admin dashboard. **That displayed snippet must not be treated as a credential** and should not be used as a verification code in customer support.

### 2.3. Publishable Keys and Non-Secret Identifiers

Some platforms label project identifiers or client-side configuration values allowed in browsers as "public/publishable API keys." Those values **are not authentication secrets capable of granting server privileges**. Sensitive actions must still verify permissions using another credential or mechanism.

Never take a key designed to be public and use it as the sole evidence for reading private data or executing payments.

### 2.4. API Keys Used for Request Signing

In another design, the client does not transmit the raw secret. Instead, the client uses the secret key to generate an **HMAC / request signature**; the server verifies the signature, timestamp, nonce, and signed content. This is **shared-key request authentication** and has a different replay model from bearer keys. Do not treat these two variants as equivalent simply because both are called "API keys."

## 3. Trust Boundary Model of an API Call

~~~mermaid
sequenceDiagram
    participant C as Calling client/service
    participant G as API gateway
    participant K as Key metadata store
    participant A as Application service
    participant P as Authorization checker
    C->>G: HTTPS + API key
    G->>G: Validate format, credential, and rate limits
    G->>K: Look up key, check status and expiry
    K-->>G: Principal, tenant, scope, key ID
    G->>A: Authenticated identity over trusted channel
    A->>P: Principal + action + resource
    P-->>A: Allow or deny
    A-->>C: API response
~~~

The diagram depicts an approach where a gateway verifies the API key. If the application verifies the key directly, the same responsibilities must still be upheld.

Key points to note:

1. **Client → gateway/API:** HTTPS/TLS protects secrets in transit; verify the intended server and avoid sending keys to unintended domains.
2. **Gateway → key store:** the key-checking service requires least-privilege lookup rights, protects server-side encryption/HMAC keys, and never logs raw secrets.
3. **Gateway → application:** if the gateway passes principal info via internal headers, the application must trust headers only from a **trusted gateway**. The gateway must strip or overwrite spoofed headers from the Internet; internal connections must be controlled/authenticated.
4. **Application → resource:** successful authentication only provides the principal and context, while authorization must verify tenant, scope, status, and each individual resource.
5. **Logs/monitoring:** log `key-id` or a safe identifier; strictly avoid recording the full secret or headers containing it.

Specifically, an API key with `reports:read` scope in tenant A **must not** read tenant B's data even if a record ID is guessed accurately.

## 4. Issuing API Keys Safely

A key issuance flow typically comprises **authenticating the requester**, **checking permission to create keys**, **binding the key to a principal**, **defining scopes**, **generating a random secret**, **storing verification evidence**, and **displaying the secret over a secure channel**.

### 4.1. Randomness and Key Space

Secret API keys must be generated using a **cryptographically secure pseudorandom number generator (CSPRNG)**, never from timestamps, auto-incrementing numbers, email addresses, poorly configured UUIDs, or `Math.random()`.

For example, 32 random bytes contain **256 bits of entropy** before encoding. When encoded in Base64URL, the secret portion is typically around 43 characters long, though **string length is no substitute for entropy**. For lower-risk services, at least 128 bits of random entropy remains a common practical design baseline for bearer secrets; the exact bit length should match policy and risk model.

Node.js/TypeScript example illustrating key ID and secret generation:

~~~ts
import { randomBytes } from "node:crypto";

function generateApiKey() {
  // Key ID is for lookup; secret is evidence that must stay confidential.
  const keyId = randomBytes(12).toString("base64url");
  const secret = randomBytes(32).toString("base64url");
  return {
    keyId,
    secret,
    presentedKey: "ak_live_" + keyId + "." + secret,
  };
}
~~~

This snippet only generates values; **it is not the complete provisioning flow**. Production implementations must also verify that the principal is authorized to create keys, attach scope/tenant, save metadata, handle ID collisions, and manage server secrets.

### 4.2. Who Is Permitted to Issue Keys?

Ordinary accounts must not be allowed to mint keys with higher privileges than they possess. A secure issuance mechanism typically includes:

- Checking `key:create` or integration management permissions by role/tenant.
- Choosing a **dedicated principal for the integration** instead of sharing an administrator's or personal user's key.
- Selecting minimal scopes, resource constraints, environment, and expiration.
- Requiring reauthentication or approval for issuing privileged keys, based on risk.
- Recording who issued the key, for which system, for what purpose, and who is responsible for revoking it.

When operators change roles in an organization, integration privileges must be maintained or revoked according to the **actual owner**, avoiding "orphaned" keys with no accountable owner.

## 5. Server-Side Secret Storage and Verification

For **high-entropy random bearer keys**, the server generally **does not need to store the secret in readable form**. It can store a one-way derived value to verify presented keys. Options include a cryptographic hash of the random key or an HMAC with a server-side secret key (*pepper*). HMAC adds protection in scenarios where the key database leaks while the pepper remains secure.

A stored record may include:

| Field | Purpose |
| --- | --- |
| `keyId` | Look up the exact record without scanning the entire dataset. |
| `secretMac` | HMAC value of the secret for matching, avoiding storing the raw secret. |
| `pepperVersion` | Supports versioning server-side HMAC keys. |
| `principalId` and `tenantId` | Integration identity and organizational scope. |
| `scopes` and resource constraints | Enforce least privilege. |
| `createdAt`, `expiresAt`, `revokedAt` | Lifecycle and revocation management. |
| `lastUsedAt`, audit metadata | Detect unused keys and investigate incidents. |

**The pepper must live in a secret manager/KMS or equivalent protected store, separate from the key database.** Never hard-code the pepper in source code; losing the pepper can break verification for all keys tied to that version. If using a plain cryptographic hash, recognize it is merely a verifier for a high-entropy random secret; reversible encryption should only be used when retrieving the original key is strictly required by another protocol.

The following snippet illustrates the **verification core** assuming issuance stored the corresponding HMAC; database lookups, error handling, and rate limiting must also be implemented properly:

~~~ts
import { createHmac, timingSafeEqual } from "node:crypto";

interface StoredKey {
  keyId: string;
  secretMacHex: string; // 64 hex chars for HMAC-SHA256
  principalId: string;
  tenantId: string;
  scopes: string[];
  expiresAt: Date;
  revokedAt: Date | null;
}

function macForSecret(secret: string, pepper: Buffer): Buffer {
  return createHmac("sha256", pepper)
    .update("api-key-v1:", "utf8")
    .update(secret, "utf8")
    .digest();
}

function verifyPresentedKey(
  presented: string,
  record: StoredKey | null,
  pepper: Buffer,
  now: Date
): { principalId: string; tenantId: string; scopes: string[] } | null {
  const match = /^ak_live_([A-Za-z0-9_-]{16})\.([A-Za-z0-9_-]{43})$/.exec(presented);
  if (!match || !record || record.keyId !== match[1]) return null;

  const candidate = macForSecret(match[2], pepper);
  const stored = Buffer.from(record.secretMacHex, "hex");
  if (stored.length !== candidate.length) return null; // Malformed record
  if (!timingSafeEqual(candidate, stored)) return null;
  if (record.revokedAt || now >= record.expiresAt) return null;

  return {
    principalId: record.principalId,
    tenantId: record.tenantId,
    scopes: record.scopes,
  };
}
~~~

For consistency, **at issuance** store `secretMacHex = macForSecret(secret, pepper).toString("hex")`, and at verification look up the record by the `keyId` parsed from the presented key. The regex matches a 12-byte key ID and 32-byte secret from the earlier example. This is **illustrative code**, omitting async lookup, infrastructure errors, pepper key/versioning, rate limiting, timing-enumeration resistance, and authorization policies.

Practical guidelines:

- Use constant-time comparison such as `timingSafeEqual` for equal-length MACs; comparing raw secrets with ordinary string operators can introduce timing differences.
- Do not reveal "key ID not found," "key expired," or "wrong secret" in public responses; return a generic `401 Unauthorized` while logging detailed reasons internally without secrets.
- Bound header size before processing and normalize **strictly per the defined protocol**; do not arbitrarily strip characters, change case, or trim internal whitespace from the secret.
- Handle key-store lookup errors or pepper load failures by failing **closed**; never allow access when verification cannot run.
- Check permission scopes **after** obtaining a valid principal and still enforce checks per resource/action.

Randomly generated API keys differ from human-chosen passwords: passwords typically have low entropy and require slow, salted password-hashing functions like Argon2id. For **truly random, high-entropy API key secrets**, HMAC-SHA-256 or a suitable cryptographic hash may be used under the designed storage model; do not extrapolate API key storage patterns to user passwords.

## 6. Proper API Key Usage and Transmission

**Transmit API keys only over HTTPS/TLS** to the intended trusted API. For bearer keys, place them in the HTTP request header defined by the server's protocol; never place them in URL query strings, paths, or fragments.

What not to do:

~~~http
GET /v1/reports?api_key=<SECRET> HTTP/1.1
Host: api.example.test
~~~

URLs can appear in access logs, browser history, proxies, analytics tools, or be shared via screenshots and bug reports. Placing keys in headers avoids several exposure paths, yet **headers can still be logged or observed at TLS termination points**. Logging systems must therefore be configured to mask/strip credentials.

Operational principles:

1. **Server-side only for privileged secrets:** never embed them in JavaScript shipped to browsers, mobile app bundles, or public source code. Users can extract values distributed to their devices.
2. **Store in a secret vault:** deploy via a secret manager or runtime secret mechanism; restrict read permissions and isolate development, staging, and production environments.
3. **Keep out of repos, public config files, and logs:** enable secret scanning, scrub values in error reports and observability tools, and avoid dumping request headers while debugging.
4. **Do not auto-forward across hosts:** HTTP clients must control redirects; libraries differ in whether they preserve auth headers across origin changes.
5. **For proxies/gateways:** trust pre-validated auth headers only from trusted components; handle duplicate headers and length limits to prevent parser discrepancies across tiers.
6. **Protect runtime infrastructure:** if a host, container, or CI job is compromised, environment variables and mounted secrets can be read. Secret managers reduce spread and aid lifecycle management, but do not replace runtime security.

An API key shipped inside end-user client software **cannot** be treated as a permanent secret. If the architecture requires untrusted clients to call an API, design public-client access flows such as user delegation, short-lived tokens, and server-side authorization rather than distributing a shared privileged key to clients.

## 7. API Key Authentication Does Not Replace Authorization

After verifying an API key, the backend typically obtains `principalId`, `tenantId`, `keyId`, `scopes`, and credential status. From there, the backend **must enforce permissions per action and resource**.

For example, key A has scope `orders:read` for tenant `store-a`. It may read `store-a` orders, yet must not modify orders or access `store-b` orders. Changing an ID in the path or body must never alter the trust boundary.

~~~ts
// Pseudocode: upstream middleware has already authenticated the API key.
async function getOrder(request, response) {
  const auth = request.apiPrincipal;
  const order = await orders.findById(request.params.orderId);
  if (!order) return response.sendStatus(404);

  const sameTenant = order.tenantId === auth.tenantId;
  const canRead = auth.scopes.includes("orders:read");
  if (!sameTenant || !canRead) return response.sendStatus(403);

  return response.json(order);
}
~~~

This is an abbreviated example; real systems must also verify that the principal is active, ownership policies, resource states, and business conditions. Some APIs return `404` instead of `403` to avoid disclosing resource existence.

Key scopes should obey **least privilege**:

| Action | Example Scope | Additional Checks Needed |
| --- | --- | --- |
| View reports | `reports:read` | Correct tenant and permitted report. |
| Submit telemetry | `metrics:write` | Write only to assigned data source/namespace. |
| Read order status | `orders:read` | Order ownership relationship, account status. |
| Create payment instruction | `payments:create` | Permission on funding source, limits, business rules, approval flow. |
| Manage keys | `keys:manage` | Privilege assignment controls, reauthentication, separation of duties when needed. |

Restrictions by IP, private network, environment, or quota help reduce risk as an **additional control layer**. An IP address is not reliable identity proof in all circumstances, especially behind NAT, proxies, or dynamic infrastructure.

## 8. Threats, Replay, and Limitations of API Keys

Bearer-style API keys have a core characteristic: **if the secret leaks, an attacker can replay it** while it remains valid. TLS blocks many eavesdropping attacks in transit, yet does not protect keys leaked from secret vaults, source code, CI, logs, proxies, or compromised hosts.

| Threat | Example | Primary Controls |
| --- | --- | --- |
| Key leak in repo or logs | Key committed to Git or written to access logs. | Secret scanning, redaction, immediate revocation, reissuance, secret management. |
| Guessing or probing keys | Attacker tries many key strings. | CSPRNG, high entropy, rate limiting, behavioral monitoring. |
| Replay after theft | Attacker re-presents the same bearer key from another host. | Lifetime/scope limits, revocation, anomaly detection; request signing with nonce/timestamp if per-request replay resistance is needed. |
| Phishing / social engineering | Operator sends secret to a fake support page. | Issuance procedures, training, secrets never need to be sent back to support; revoke upon suspicion. |
| Abuse of a valid key | Integration calls API too fast or outside intended purpose. | Per-principal/key/tenant quotas & rate limits; monitoring and permission policies. |
| Client host compromise | Attacker reads environment variables or memory holding the key. | Runtime isolation, least privilege, secret manager, rotate/revoke, host hardening. |
| Overly broad permissions | Key reads all tenants' data or acts as default admin. | Separate key per integration, scopes, resource constraints, privileged approvals. |
| Unrevoked stale keys | Integration retired yet key stays active for years. | Expiry, periodic reviews, last-used tracking, and revocation mechanisms. |

### 8.1. Why Adding Only a Timestamp to Requests Is Insufficient

If the bearer key is still sent verbatim and the server checks only a timestamp without integrity protection, an attacker holding the key can generate new timestamps. Even an HMAC signature with a timestamp can be replayed **within the allowed time window** unless duplicate-use protection is enforced.

### 8.2. When Request Signing Is Required

For systems needing to bind requests to method, path, body, and time, choose a carefully designed and tested request-signing protocol:

~~~text
Client sends:
  key_id, timestamp, nonce, body, signature

signature = HMAC(secret,
  canonical(method, path, query, body_hash, timestamp, nonce))

Server:
  1. Look up key_id and principal policy.
  2. Verify timestamp within allowed window.
  3. Reconstruct canonical request and verify HMAC.
  4. Reject already-used nonce; store nonce for appropriate window.
  5. Check permissions and execute business logic.
~~~

In this model, you must standardize canonicalization of method, path, query, headers, and body; verify signatures securely; prevent nonce reuse with a consistent state store; manage clock skew; protect the client-side key; and provide **idempotency** for operations retried due to network errors. Flaws in canonicalization, nonce storage, or concurrency handling can introduce vulnerabilities. Prefer protocols/libraries with clear security designs over ad-hoc variants.

**Request signing does not make a stolen secret safe.** Anyone who compromises the secret can sign new requests unless bound by another protected factor or key. Where resistance against credential copying is required, consider asymmetric keys, mTLS, or sender-constrained tokens fitting the architecture.

## 9. Lifecycle: Creation, Distribution, Usage, Rotation, Revocation

~~~mermaid
stateDiagram-v2
    [*] --> Issued: Issued per policy
    Issued --> Active: Client configured successfully
    Active --> Rotating: Key replacement needed
    Rotating --> Active: New key operational
    Active --> Revoked: Manual or incident revocation
    Rotating --> Revoked: Old key revoked
    Active --> Expired: Reached expiration
    Issued --> Revoked: Canceled before use
    Expired --> [*]
    Revoked --> [*]
~~~

**Issuance:** an authorized user creates a new key with an explicit principal, tenant, scopes, and expiration. The system generates the secret via CSPRNG, stores the derived verifier, and **displays the secret only at issuance** over a protected channel. If the secret is lost, the safe procedure is generally to **issue a replacement key**, not "view" plaintext again from the database.

**Distribution:** deliver the key into the consuming system's secret manager via a controlled channel; avoid sending it in chat, email, or shared docs. Never issue the same key to dozens of services, which obscures accountability and prevents selective revocation.

**Usage:** log `keyId`, principal, outcome, access source, timestamp, and anomalies appropriately; never log the secret. Enforce per-key/principal/tenant quotas and alert on unusual locations, workloads, or usage patterns.

**Proactive rotation:**

1. Create a new key with matching scope and principal; set a controlled overlap window if needed.
2. Deploy the new key to the caller via the secret manager / secure deployment pipeline.
3. Confirm system requests are using the new key; monitor auth errors and the old key's `lastUsedAt`.
4. Revoke the old key as soon as cutover completes; avoid leaving two keys valid indefinitely.

**When key exposure is suspected:** prioritize disabling or restricting the key immediately per incident response policy, issue a replacement key, locate the leak source (repo, logs, CI, runtime), audit suspicious activity, and fix the leak path. Merely deleting a commit from the current branch **does not** make an exposed key safe again: others may have already copied it.

**Expiration and revocation:** `expiresAt` must be checked where authentication occurs. `revokedAt` must take effect consistently across the entire API cluster. If gateways cache key state, define a TTL or invalidation mechanism aligned with revocation targets; never claim "immediate revocation" if cached keys remain accepted in practice.

## 10. Choosing an API Key or Another Mechanism?

API keys work well for **service-to-service** or third-party integrations capable of protecting secrets, needing simple access control, scoped permissions, and clear lifecycle management. However, they do not fit every authentication or delegation problem.

| Mechanism | Strengths | Limitations / Notes |
| --- | --- | --- |
| **Static bearer API key** | Simple backend integrations, fixed principal, narrow scope. | Secret can be copied; often longer-lived than access tokens; needs rotation and revocation. |
| **OAuth 2.0 client credentials** | Machine-to-machine requiring timed access tokens, explicit scope/audience, centralized authorization ecosystem. | Client secret / private key still needs protection; APIs must verify tokens and permissions properly. |
| **OAuth 2.0 authorization code + PKCE** | Apps accessing resources on a user's behalf after authorization consent. | Must implement redirect URI, state, PKCE, token lifecycle properly; never substitute a shared API key for user consent. |
| **mTLS / client certificates** | Authenticates devices/services via private key possession in TLS. | Requires CA, certificate, key, renewal, and revocation management; still needs authorization. |
| **HMAC signed requests** | Binds request to content, time, and nonce under a shared-key model. | Canonicalization and replay protection are tricky; a stolen secret still signs new requests. |
| **Passkey/WebAuthn** | Origin/RP ID-bound phishing-resistant user authentication. | Primarily for interactive auth; does not directly replace machine-to-machine credentials. |

For example, a browser calling user-specific APIs must not embed a "master API key" able to read all data. Such systems belong on user authentication/authorization mechanisms, scoped tokens, and per-resource permission checks. For fixed backend integrations, a dedicated narrow-scope API key can suffice once risks are controlled.

## 11. Design Example: Order Sync Service

An enterprise runs a `sync-orders` application every 5 minutes that needs **read-only access to orders** from an API. The system has three tenants: A, B, and C.

**Recommended design:**

- Create a dedicated principal `svc-sync-orders-a` belonging to tenant A; do not use an administrator account's key.
- Issue a random API key with scope `orders:read`, restricted to tenant A, with policy-defined expiration and recorded owner/team accountability.
- Store the secret in the job's secret manager. The job sends the key over HTTPS to the exact API in the agreed header.
- Gateway/API looks up `keyId`, checks the MAC, status, expiration, and resolves the principal; the application verifies scope and tenant on **every order**.
- Apply quotas/rate limits per principal or key, log `keyId`, timestamp, outcome, and usage stats; strip secrets from logs.
- Implement a rotation process with a short overlap window, monitor last usage, and revoke the old key.

Suppose someone guesses an order ID belonging to tenant B and calls `GET /orders/<id-B>` using tenant A's key. The API must **deny** it despite the valid credential, because the principal is authorized only for tenant A. This is an object-level permission check, independent of key randomness.

If the key is printed into CI logs, operations must treat it as a credential exposure incident: revoke/rotate the key, inspect resulting calls, and fix the logging step. Renaming the key or changing dashboard labels does not mitigate the leaked copy.

## 12. Common Design Mistakes

| Misconception or Mistake | Consequence | Fix |
| --- | --- | --- |
| "The key has an obscure name so strong randomness isn't needed." | Predictable keys can be guessed or enumerated. | Generate with CSPRNG and sufficient entropy. |
| "API keys are just like user passwords." | Confuses subjects, lifecycles, and storage policies. | Model dedicated integration principals, random secrets, and separate scope/expiry/revocation. |
| "Having a key allows calling any endpoint." | Privilege escalation and cross-tenant access. | Separate authentication; authorize per action and resource. |
| "HTTPS alone makes key leaks impossible." | Repos, logs, CI, and clients can still expose keys. | Secret manager, logging hygiene, scanning, and rotation. |
| "Put the key in the query string for easier debugging." | URLs get logged and widely shared. | Send via appropriate header/protocol; block credential logging. |
| "Use one key across all environments and services." | Compromise in one place grants wide access; selective revocation is hard. | Isolate by service, tenant, environment, and purpose. |
| "Adding a timestamp prevents replay." | Leaked key can still be replayed or used to generate fresh timestamps. | Use a proper signing protocol, nonces, freshness checks, and restricted privileges. |
| "Rotating the key in the dashboard is enough." | Old key may stay valid in caches/other instances. | Verify revocation propagation across the entire auth path. |
| "A mobile app secret is confidential." | App binaries shipped to users can be reverse-engineered. | Never embed privileged keys in untrusted clients. |
| "Locking a user revokes every key." | API keys bound to service principals may keep working. | Define clear lifecycles and revocation links per principal/key. |

## 13. API Key Credential Design Checklist

Before promoting an API key flow to production, verify:

1. **Identity:** which principal and tenant is the key bound to, and who may create and revoke it?
2. **Secret:** is the secret generated by a CSPRNG with high entropy rather than predictable data?
3. **Storage:** does the server avoid retaining unnecessary plaintext and properly protect HMAC/hashes and pepper secrets?
4. **Distribution:** is the key delivered over a secure channel into a secret manager and kept out of repos, URLs, client bundles, and logs?
5. **Verification:** does every request verify the exact key, revocation status, expiration, issuer/environment context, and principal status?
6. **Permissions:** are narrow scopes and authorization checks enforced per action/resource/tenant?
7. **Abuse:** are rate limits, quotas, anomaly detection, and non-leaking error responses in place?
8. **Replay:** is it understood that leaked bearer keys can be replayed, and are request signing or key binding applied where the risk model requires?
9. **Lifecycle:** are expiration, usage tracking, rotation, revocation meeting SLA targets, and leak incident playbooks implemented?
10. **Architecture:** is the holder of the secret a sufficiently trusted environment, and is an API key a better fit than OAuth, mTLS, or user authentication?

**Conclusion:** An API key is a useful credential for API integrations, yet the evidence it provides is usually only **possession or knowledge of a secret bound to a principal**. Secure systems must protect the secret's entire lifecycle, constrain permissions by context, defend against abuse, monitor usage, and revoke promptly when needed. Above all, **a valid API key does not make every request authorized**, and an exposed bearer API key can be replayed until restricted or invalidated.
