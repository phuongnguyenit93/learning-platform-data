# Client Registration for HMAC Request Authentication

## 1. What Operational Step Is Client Registration?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` service, a **client** is an external application or system that needs to send HTTP requests signed with **HMAC using a shared secret**. The server verifies the signature over a canonical request, typically covering the method, URI/query, a set of headers, and/or the body digest per the contract. The server also checks the timestamp and nonce against replay, handles key rotation, ensures proxies/gateways do not alter signed data, and separates **authentication** from **authorization**.

**Client registration (onboarding)** is the process of creating a managed integration identity, establishing ownership and requested permissions, attaching a signing policy, issuing credentials, securely delivering the secret, confirming interoperability, and only then permitting the client to access the target environment. This is an ongoing activity across the entire lifecycle of an integration: after activation, it still requires monitoring, key rotation, scope restriction, suspension, or revocation.

For example, a logistics partner wants to call `POST /v1/shipments` to create shipping orders. Sending a valid HMAC proves the request originated from a party holding the secret and that the signed bytes were not altered. That **does not prove** the partner is authorized to create shipments for every tenant or read another partner's data. Operational permissions must be managed separately by principal, tenant, operation, and resource.

The goal of this lesson is to design an executable, testable, and traceable **Operations** workflow—from registration request to confirming the client operates securely.

## 2. Concepts That Must Be Separated From the Start

| Component | Function | Common Mistake |
|---|---|---|
| **Client ID** | Integration identifier, e.g., `logistics-partner-a`; may appear in audit/management APIs. | Treating a self-asserted client ID as proof of authentication. |
| **Key ID** (`kid`) | Public identifier of a specific secret for server lookup; a client may have multiple keys during rotation. | Using key ID as a password or letting a key ID from another tenant map to the wrong principal. |
| **Shared secret** | Secret bytes used as the HMAC key; must remain confidential on both the signer and verifier/key store. | Storing plaintext in Git, tickets, logs, URLs, chat, or sharing one secret across clients. |
| **Signature contract/profile** | Versioned specification of the HMAC algorithm, canonicalization, signed fields, digest, encoding, and signature format. | Allowing arbitrary client-chosen algorithms or changing the contract without bumping the version. |
| **Principal** | Identity established by the server **after valid HMAC** and credential checks. | Using a tenant name from an unsigned header to determine the authenticated identity. |
| **Authorization policy** | List of allowed operations, tenants, resources, quotas, or network restrictions. | Granting full access simply because a client holds a valid credential. |
| **Replay state** | Record of nonces already used within the time window. | Treating a valid timestamp as sufficient; omitting nonces or storing nonces per replica only. |
| **Registration record** | Metadata managing ownership, status, credential references, and approval history. | Embedding the full shared secret into broadly readable metadata records. |

Each environment (`dev`, `staging`, `production`) should have **separate identities and credentials**, explicit policies, and independent secrets. A client operating in staging does not imply the same key can be used in production.

## 3. Client Registration Workflow From Request to Activation

```mermaid
flowchart TD
    A[Receive integration request] --> B[Verify owner, environment, purpose, and scope]
    B --> C{Approved?}
    C -- No --> X[Close request, log reason]
    C -- Yes --> D[Create client ID and least-privilege permission policy]
    D --> E[Select HMAC profile / TTL / quota]
    E --> F[Provision key ID and unique secret via CSPRNG]
    F --> G[Deliver secret over secure channel]
    G --> H[Client signs golden vector and test requests]
    H --> I{Contract/security tests pass?}
    I -- No --> J[Fix configuration or revoke test key]
    J --> H
    I -- Yes --> K[Activate key / client per approved change]
    K --> L[Monitor, rotate, suspend, revoke]
```

### Step 1 — Gather Requirements and Verify Ownership

A minimum onboarding record should include: integration name, **responsible unit/owner**, environment, source system, data processing purpose, target endpoints/HTTP methods, served tenants, expected traffic, incident contact point, and emergency revocation procedure. Verify that the requester is authorized to represent the integrating party and has an approved credential-delivery channel.

Assign **one client ID per clear trust boundary**: one workload/application or one integrating organization depending on the chosen architecture. Do not reuse a client ID across two legal entities/tenants without shared governance just to reduce record count. When a partner has multiple workloads or distinct liability boundaries, separating clients/credentials makes revocation and investigation much more accurate.

### Step 2 — Approve Scope and Least-Privilege Principles

The API-owning team and security/credential team approve **only the operations actually needed**. For example, a shipping client only needs `shipment:create` for `tenant-alpha`—not `shipment:read-all`, policy modification permissions, or access to `tenant-beta` by default.

Any IP, network, time, or quota restrictions should be treated as **supplementary controls**. They do not replace MAC verification and authorization checks. In particular, never use self-declared `X-Client-Id` or `X-Tenant-Id` headers on an unauthenticated request as a trusted identity for granting access.

### Step 3 — Select and Lock the Signing Contract

Both sides must agree on a **versioned signature profile**, such as `hmac-v1` using `HmacSHA256`, before issuing client credentials. The contract must specify:

1. **Request-target:** method, original path vs post-gateway path, percent-encoding rules, query sorting, and duplicate parameter handling.
2. **Signed headers:** required header names, ordering, case/whitespace normalization, and duplicate header handling. Headers affecting routing, tenant, body type, or authorization must be protected by design.
3. **Body:** exact body bytes hashed, whether decompression applies, digest representation (hex/Base64), empty body signing, and streaming request handling.
4. **Time and nonce:** timestamp unit (e.g., Unix seconds), allowed clock skew, nonce format and entropy, uniqueness scope, and replay store TTL calculation.
5. **MAC:** exact algorithm, secret/signature encoding, tag length, canonical byte encoding, line endings, and domain separator/version.
6. **Errors and limits:** missing/invalid headers, signature mismatch, replay, revoked key, unsupported version, oversized body, and response semantics.

Attach independent **golden vectors**: HTTP inputs/body bytes, canonical bytes, body digest, and expected signature. Do not treat "both sides returning 401" as proof they canonicalize identically; the client must verify byte-for-byte parity before opening production.

### Step 4 — Provision Keys and Store Secrets Properly

The server or authorized credential provisioning system must generate **a unique secret per client/key** using a cryptographic pseudorandom number generator (CSPRNG); for HMAC-SHA-256, a 32-byte (256-bit) random secret is an appropriate choice. Never use company names, predictable UUIDs, timestamps, human-chosen passwords, or `java.util.Random` as an HMAC secret.

Java example for generating a secret in a **trusted credential-provisioning component**:

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class HmacSecretGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    public static byte[] generateKeyBytes() {
        byte[] key = new byte[32]; // 256 bits
        RANDOM.nextBytes(key);
        return key;
    }

    public static String encodeForSecureDelivery(byte[] key) {
        // Encode solely for transport/storage in secret manager; Base64 is not encryption.
        return Base64.getUrlEncoder().withoutPadding().encodeToString(key);
    }
}
```

In a real provisioning workflow, create a dedicated key ID and store the secret in a **secret manager/KMS or access-controlled key vault**, referenced via `secretRef`; never print the secret to the console or write it to audit events. Ensure only the verifier service has permission to read the corresponding secret. If the wire format of the secret is Base64url, both sides must **decode it back to the same 32 bytes** before passing it to `Mac.init(...)`; do not accidentally use the UTF-8 bytes of the Base64 string as the key.

Deliver the key to the client **through an authenticated, encrypted, recipient-restricted channel**. A common design lets the client retrieve the secret **once** at provisioning time or via controlled secret export, avoiding general admin APIs that allow re-viewing plaintext. If the recipient loses the secret, issue a new key and revoke the old one per policy rather than building widespread "view again" functionality.

### Step 5 — Technical Verification Before Production Activation

In staging, the client must generate signatures using its test secret, send requests over the **actual access path** including load balancer/gateway if production uses one, and verify the results. At minimum, test: valid MAC; invalid MAC; altered body; expired/future timestamp; nonce replay; duplicate headers; percent-encoded query/path; key ID belonging to another client; disallowed profile; and incorrect tenant permissions. Verify rate limits and body/header size bounds before allowing live traffic.

Only after confirming the client meets the canonical contract and permission policy should the corresponding environment's credential be **activated**. Separate allowing a client to authenticate from allowing a specific API operation.

## 4. Sample Registration Record and Lifecycle States

A registry may represent **metadata without plaintext secrets** as follows. This is an **illustrative schema**, not a mandatory format or built-in Spring Security configuration:

```yaml
clientId: logistics-partner-a
environment: production
ownerTeam: integration-operations
ownerContactRef: internal-directory:partner-a-owner
tenantBinding: tenant-alpha
status: ACTIVE
registeredAt: 2026-11-28T00:00:00Z
approvedScopes:
  - shipment:create
allowedResources:
  - /v1/shipments
signaturePolicy:
  allowedProfiles:
    - hmac-v1
  allowedAlgorithms:
    - HmacSHA256
  timestampSkewSeconds: 300
  nonceMinEntropyBits: 128
  replayScope: authenticated-principal
  bodyMaxBytes: 1048576
  clientQuotaRef: quota/partner-a
keys:
  - keyId: partner-a-2026-01
    secretRef: secrets/prod/hmac/partner-a-2026-01
    state: ACTIVE
    notBefore: 2026-11-28T00:00:00Z
    expiresAt: 2027-02-28T00:00:00Z
approvalRef: change/EXAMPLE-1234
```

The dates, endpoints, scopes, quotas, and key names above are solely to clarify the model. **Actual key lifetimes and timestamp thresholds must be defined in the service's security policy**; do not treat the example numbers as default standards.

### 4.1. Client State and Key State Must Be Managed Separately

| Entity | State | Meaning |
|---|---|---|
| Client | `PENDING_APPROVAL` | Not yet permitted to receive production credentials or execute operations. |
| Client | `REGISTERED` | Metadata created, awaiting provisioning or conformance tests. |
| Client | `ACTIVE` | Can be authenticated if an active key exists and policy permits. |
| Client | `SUSPENDED` | Temporarily locked due to incident, quota breach, or business request. |
| Client | `REVOKED` | Permanently barred from access; restoration requires a separate approval/re-issuance process. |
| Key | `STAGED` | Key issued in preparation for rotation, not yet permitted for production verification or before `notBefore`. |
| Key | `ACTIVE` | Key within its validity window and permitted for verification per profile. |
| Key | `RETIRING` | Old key accepted during a bounded overlap window while the client migrates to the new key. |
| Key | `EXPIRED` / `REVOKED` | Must not be used for authentication; `REVOKED` can occur before the expiration date. |

Note: `REGISTERED` or `ACTIVE` is the state of the **client**; it does not automatically make all of the client's keys valid. Request acceptance requires the client to be active, the key to be active/permitted within its time window, the version and algorithm to be allowed, the signature to match, timestamp/nonce checks to pass, and no additional constraints violated.

### 4.2. Key ID → Principal Binding Must Be Server-Controlled

The verification system must look up the record using a length- and format-bounded key ID, retrieve the **true client/principal** from the registry or key store, and cross-check any request-declared fields against the authoritative record. If a client sends `X-Client-Id: partner-b` while signing with partner A's secret, the request must never become principal B. Do not use a "system-wide shared secret" or allow one key to map to multiple principals; doing so makes auditing and revocation ambiguous.

## 5. Illustrating the Handshake of a Newly Registered Client

Suppose `hmac-v1` specifies headers `X-HMAC-Key-Id`, `X-HMAC-Version`, `X-HMAC-Timestamp`, `X-HMAC-Nonce`, `X-Content-SHA256`, and `X-HMAC-Signature`. A request looks like:

```http
POST /v1/shipments HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-HMAC-Key-Id: partner-a-2026-01
X-HMAC-Version: hmac-v1
X-HMAC-Timestamp: <current-unix-seconds>
X-HMAC-Nonce: <fresh-random-nonce>
X-Content-SHA256: <sha256-of-exact-body-bytes>
X-HMAC-Signature: <base64url-hmac-of-canonical-request>

{"orderId":"example-123","addressId":"addr-test-1"}
```

Values inside `<...>` are **placeholders**, not a validly signed request. To compute the signature, the client must take the exact body bytes as sent, hash them per profile, build the canonical request from the contract-specified fields, and compute the HMAC with the decoded secret. Signatures must not be computed over a JSON object that serializes differently between client and server, nor omit semantically significant headers required by the contract.

Upon receiving the request, the verifier can execute the following sequence:

```text
1. Enforce size limits on method/path/query/header/body, parse format and version.
2. Look up bounded key ID; retrieve principal, key state, and policy from registry.
3. Verify key/profile/client are still permitted and timestamp is within window.
4. Recompute body digest, construct canonical bytes for the exact profile.
5. Compute HMAC and compare MAC bytes using a constant-time function.
6. Only after MAC is valid, record nonce atomically in the shared replay store.
7. Construct authenticated principal and pass to the authorization layer.
8. Check operation, resource, tenant, and quota; only then execute business logic.
```

This is a **conceptual flow**; the exact optimal order depends on the gateway, Servlet, or WebFlux implementation. Do not allow `HmacSHA1` or arbitrary algorithm names from headers unless present in the allowlist. On an invalid MAC, do not try every client's secret, try multiple profiles to "rescue" the request, or record the nonce as used. Atomic nonce recording must span all replicas; TTL must cover the entire window during which a timestamp could still be accepted. If an essential key store or nonce store fails, authentication must follow the published fail-closed policy.

### Clearly Define Client Responses

| Condition | Suggested Result | Notes |
|---|---|---|
| Missing/invalid signature, revoked credential, disallowed key/profile | `401 Unauthorized` or API-defined authentication code | Return consistent errors; avoid leaking whether a key ID exists. |
| Authenticated principal lacking tenant/operation permission | `403 Forbidden` | Do not conflate authentication with authorization. |
| Malformed HTTP/header syntax or out-of-format parameters | `400 Bad Request` | May be rejected early at the gateway. |
| Body exceeds published limit | `413 Content Too Large` | Must enforce limit on decompressed bytes if compression is supported. |
| Exceeds quota/rate limit | `429 Too Many Requests` | Distinguish pre-auth source-based quotas from post-auth principal quotas. |
| Essential secret provider/nonce store unavailable | Controlled error response per design, typically `503 Service Unavailable` | Do **not** treat request as authenticated; return specific code per API contract. |

Never echo back the shared secret, canonical request containing sensitive data, full MAC, or internal key store details in error response bodies.

## 6. Contract Tests and Security Tests Before Handover

The tests below serve as **registration acceptance criteria** and can run in CI with a fixed clock and test secrets, followed by end-to-end verification through the gateway before switching to production:

| ID | Scenario | Expectation |
|---|---|---|
| C01 | Registered client, active key, valid MAC, fresh nonce, valid timestamp | Authenticated as the **exact principal** bound to the key. |
| C02 | Alter 1 byte of body while keeping old `X-Content-SHA256`/signature | Reject authentication due to invalid body digest/signature. |
| C03 | Alter method, path, query, or a signed header | Reject old signature; no canonicalization bypass. |
| C04 | Reorder query parameters, percent-encoding, duplicate query/headers | Outcome follows published **profile rules**, not framework defaults. |
| C05 | Non-existent key ID or key not belonging to declared client | Reject; do not leak identity/key existence via overly distinct messages. |
| C06 | `SUSPENDED` client, `EXPIRED` or `REVOKED` key with valid MAC | Reject per state/policy even when MAC computation succeeds. |
| C07 | Expired/future timestamp or exact clock skew boundary | Reject/accept per contract using a controllable clock. |
| C08 | Replay the **same validly signed request** twice | Authenticated at most once within the replay window. |
| C09 | 32 concurrent requests with the same nonce across multiple replicas | Replay store writes atomically; multiple requests cannot all authenticate. |
| C10 | Send valid MAC under a profile not allowlisted for the key | Reject; no automatic algorithm downgrade or fallback. |
| C11 | Client A with valid MAC accessing tenant B's resources | Authenticates A; authorization denies resource B. |
| C12 | Tenant separation via request-supplied header | Cannot switch tenants via a header unprotected by MAC or unchecked against policy. |
| C13 | Send request through proxy/gateway that alters path/query/header/body | Both sides sign/verify identical canonical bytes or reject per contract. |
| C14 | Rotation with old and new keys active during overlap | Both verify per temporary policy; old key rejected after retirement. |
| C15 | Nonce store or key provider unavailable during request handling | No invalid request treated as authenticated; controlled error/metric emitted. |
| C16 | Oversized header/query/body, random key IDs under bounded load | Size/rate bounds enforced; no unbounded cache or resource growth. |

Tests C08/C09 must use a **valid MAC**; if a dummy signature is used, the verifier rejects at the MAC step before reaching the nonce check and fails to prove replay protection. Test C11 asserts both authentication and authorization so that `403` is not mistaken for an HMAC error. During load testing, maintain a valid traffic control group and run only in authorized environments.

### Sample Activation Sign-Off Record

```text
Client ID: logistics-partner-a
Environment: staging / production (select one)
Owner/approver: <directory-ref-and-approval-id>
Tenant & scopes: tenant-alpha / shipment:create
Signature profile: hmac-v1 / HmacSHA256
Key ID: partner-a-2026-01
Secret location: <secret-manager-reference-only>
Credential delivery: <secure-channel-and-recipient-confirmation>
Golden vector: PASS / FAIL
Gateway contract test: PASS / FAIL
Nonce/replay & timestamp test: PASS / FAIL
Authorization isolation: PASS / FAIL
Activation timestamp: <utc-time>
Rotation/revocation contact: <on-call-or-owner-ref>
Change/audit ID: <ticket-or-change-id>
```

The sign-off record must never store the **plaintext shared secret**—only safe references and approval/test evidence.

## 7. Post-Registration Operations: Rotation, Suspension, Revocation

### 7.1. Key Rotation With a Bounded Overlap Window

A key rotation should not require stopping the entire client if the system supports multiple key IDs for the same principal. Typical workflow:

1. Generate a new secret with a new `keyId` and store it in the secret manager; do not automatically alter approved permissions.
2. Approve the overlap window and old-key retirement time; verify profile/version for the new key.
3. Deliver the new key via a secure channel; client deploys the new signer and tests in staging.
4. Activate the new key; during the overlap window, the verifier accepts only the **two specific keys** permitted by policy.
5. Monitor traffic classified by key ID; confirm requests signed with the new key traverse the gateway and enforce tenant permissions.
6. Transition the old key to `RETIRING`, and at the end of overlap to `REVOKED`/`EXPIRED`; probe with a **valid old MAC** to prove it is blocked.
7. Update audit records and purge secret references per retention policy; do not delete investigative data before retention expiry.

**Do not** let the verifier iterate through all secrets to find a matching MAC: this amplifies compute cost, causes principal-binding bugs, and makes blocking revoked keys harder. The key ID is used to look up the exact record, then state, profile, principal, and MAC are checked consistently.

### 7.2. Suspension and Revocation

If credential exposure, client compromise, or partner contract termination is detected, operations must have the capability to **suspend/revoke immediately**. When suspended, the client cannot authenticate even with a valid signature. When a key is revoked, requests using that key must be rejected across **all replicas**; caches need appropriate TTLs or invalidation mechanisms so revocation takes effect within the published window.

In a secret-exposure incident, also assess whether an attacker may have forged **valid requests with fresh nonces** prior to locking, trace by principal/key ID and correlation ID, investigate business side effects, rotate credentials, and require the partner to fix the leak's root cause. **Do not** simply flip status back to `ACTIVE` if a key was marked compromised; issue a new key after review.

### 7.3. Replay Store and Operational Quotas

Nonces must be unpredictable and unique per contract, e.g., at least 128 bits of entropy. Store used state in a shared store with **atomic** writes (`SET ... NX EX ...` or equivalent), using a consistent namespace per principal and key/profile transition policy. TTL must not be shorter than the period during which a timestamp can still be accepted, including clock skew on both sides.

Record the nonce only after the MAC is verified; otherwise forged requests can occupy valid nonces. Rate limiting must combine **pre-authentication source-based limits** and **post-authentication principal-based quotas**; pre-auth key IDs can be spoofed to exhaust another client's quota. Monitor replay store memory/eviction, key lookups, timeouts, and fail-closed behavior.

## 8. Observability, Integration Support, and Error Investigation

A client dashboard should track requests by version/key state, accepted/rejected rates, bounded error categories (`bad_mac`, `expired`, `replay`, `key_revoked`, `profile_denied`, `authorization_denied`), p95/p99 latency, rate limits, and key store/nonce store latency. Bound metric cardinality: do not use raw nonces, signatures, full queries, or unverified client-provided key IDs as unbounded labels. Never write secrets or sensitive bodies to logs.

If a client reports excessive `401` responses, investigate in a specific order to avoid accidentally weakening security:

1. Check client/key status, allowed versions, `notBefore/expiresAt` validity, and clock skew.
2. Confirm the client properly decoded the provisioned secret, uses the right key ID, and uses the profile's algorithm.
3. Compare body digest and **canonical bytes** on a non-sensitive fixture, checking method, URI/query, signed headers, line endings, and percent-encoding.
4. Check whether the gateway rewrites path/host/headers or alters the body before the verifier receives the data.
5. Distinguish `bad_mac`, `expired`, and `replay` from `403 authorization_denied`: never widen tenant allowlists just to reduce `401` errors.
6. Check key lookup caches, the nonce store, quotas, and metrics; infrastructure failures must never create a path allowing authentication without full verification.

Maintain a dedicated support runbook for "client signs fine locally but fails behind gateway," because proxies may normalize identical path/header strings differently. Adjust the contract or verification boundary in a controlled manner; never silently accept unspecified canonical variants.

## 9. Design Anti-Patterns During Client Registration

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| Issuing one shared secret to all partners | One leak compromises every client; cannot revoke per entity. | Separate credentials per client and unique key IDs. |
| Sending secrets via tickets/group emails/logs | Secret spreads beyond authorized recipients. | Authenticated, encrypted, access-restricted, audited delivery channel. |
| Treating registration success as full access | New client can read/modify out-of-scope data. | Authorization policy per tenant/resource/scope. |
| Letting clients choose any algorithm/profile | Downgrade/algorithm confusion risk. | Allowlist profiles per key/principal; MAC binds version. |
| Checking MAC only, omitting timestamp/nonce | Valid requests can be replayed. | Timestamp window + atomic replay prevention. |
| Determining tenant from unsigned header | Attacker swaps tenant while signature remains valid. | Bind tenant to principal and protect decision-impacting fields. |
| Activating production before gateway tests pass | Live requests rejected for canonical mismatch, or bypassed. | Golden vectors and end-to-end tests. |
| "Re-reading" plaintext from registry on lost key | Increases secret exposure surface and hurts auditability. | Re-issue/rotate per procedure; access-controlled secret manager. |
| Caching revoked keys indefinitely | Revoked client still authenticates on stale nodes. | Cache expiry/invalidation and cluster-wide revocation tests. |
| Using `401` for authorization errors too | Misleads investigation and risks misconfigured permissions. | Separate authentication results from authorization results. |

## 10. Practical Scenario: Onboarding a Logistics Partner

A new partner needs to call the shipment creation API exclusively for `tenant-alpha`. The API sits behind a gateway with three replicas. Operations must:

1. Record the owner, staging/production environments, method/path list, and `shipment:create` scope. Approve tenant and quota.
2. Create a dedicated client ID and key ID, generate a 32-byte secret via CSPRNG, and store it in a protected vault. Deliver it to the partner over an authenticated channel.
3. Publish the HMAC profile specifying method/path/query, signed headers, body digest, timestamp, nonce, and golden vectors. Require the partner to prove their signer matches the vectors.
4. Run integration tests through the gateway with JSON bodies: send valid requests, alter body bytes, modify query strings, and repeat nonces. Confirm `bad_mac`/`replay` creates no principal.
5. Send a validly signed request targeting another tenant: authentication may succeed, but authorization must block it with no side effects.
6. Once criteria are met, activate the production client/key. Monitor errors by profile/key state without collecting raw signatures/secrets.
7. Schedule key rotation, rehearse revocation using a valid old MAC across multiple replicas, and verify cache invalidation policy.

**Self-assessment questions:** If `X-HMAC-Key-Id` points to A's secret but the request declares `X-Client-Id: B`, which principal should the server create? Why is checking HMAC without a nonce insufficient? How does key rotation differ from granting additional API permissions? When a proxy transforms `%2F` in the path, what data must you compare before modifying the verifier?

## 11. Checklist Before Closing a Registration Record

- [ ] Client identity and owner verified, with incident contact and audit/approval ID recorded.
- [ ] Environment, tenant, endpoints, and permission scopes adhere to least privilege.
- [ ] Each key ID binds to the right client/principal; secret generated via CSPRNG and stored/delivered securely.
- [ ] Signature profile is version-locked with a canonical contract and golden vectors.
- [ ] Client has verified method, URI/query, signed headers, and body digest through the actual gateway path.
- [ ] Server rejects invalid MAC, unknown/revoked key, invalid timestamp, replay, and disallowed version.
- [ ] Shared nonce store uses atomic operations and proper TTL; infrastructure failures do not fail open.
- [ ] Authorization is tested independently of authentication, including cross-tenant/resource cases.
- [ ] Size/rate limits and pre/post-auth quotas are enforced; no secrets leaked in logs/metrics.
- [ ] Production credentials are activated only after tests pass, with a rotation/revocation plan in place.
- [ ] Record includes delivery proof, configuration, approver, effective timestamp, and acceptance results.

Good client registration produces a **manageable and revocable identity**, a **testable HMAC contract**, and an **explainable permission policy**. A valid signature is only part of the equation: operational security equally depends on secret lifecycle, replay protection, gateway handling, resource protection, and incident response readiness.
