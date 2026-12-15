# Mapping Keys to Clients in HTTP Request Authentication with HMAC

## 1. From `keyId` to the Right Client: Bridging Untrusted Data to a Trusted Identity

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, an HTTP client computes an HMAC signature using a **shared secret** over a **canonical request**. The canonical request may contain the method, raw URI/query, signed headers, timestamp, nonce, and digest of the raw body. The server reconstructs those exact bytes, computes the HMAC, compares the signature, guards against replay, and finally evaluates **authorization**.

A seemingly simple yet critical step is **mapping keys to clients**: when a request carries a `keyId`, the server must determine **which credential** to verify with and **which client** owns that credential. Here, a client is a **registered application/service/partner** in the authentication system—**not by default an end user**, an IP address, a tenant in the URL, or Java's HTTP client object itself.

Example:

```http
POST /v1/tenants/t-42/payments?mode=instant HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-HMAC-Key-Id: kid_P7q2Kc9v6R4
X-HMAC-Timestamp: 1767268800
X-HMAC-Nonce: 7d46b2dd65d618a32ba74de99da88d80
X-HMAC-Signature: <base64-of-full-32-byte-hmac-sha256>

{"amountMinor":125000,"currency":"VND"}
```

`X-HMAC-Key-Id` is **sender-asserted** data. An attacker can copy a public key ID from documentation, logs, or other requests. **Simply inspecting the key ID does not prove who the client is.** The server needs to look up a **server-managed** record and use the exact corresponding secret to check the MAC. Only after the MAC is valid, freshness/nonce pass, and both the key and client are still eligible to authenticate may the server construct an authenticated identity.

Trust diagram:

```text
Untrusted HTTP:
    X-HMAC-Key-Id: kid_P7q2Kc9v6R4
                  |
                  v
Trusted server key registry:
    keyId = kid_P7q2Kc9v6R4
    clientId = cli_checkout_42
    secretRef = vault://payments/prod/hmac/kid_P7q2Kc9v6R4
    algorithm = HmacSHA256
    canonicalVersion = CLIENT-MAP-V1
    audience = payments-api/prod
    status = ACTIVE
                  |
                  v
Trusted client directory:
    clientId = cli_checkout_42
    securityPrincipal = service:merchant-42-checkout
    administrativeOwner = t-42
    status = ENABLED
                  |
                  v
Load secret via trusted secretRef, recompute canonical HMAC
                  |
                  v
MAC valid + timestamp + nonce + key/client current? 
                  |
          YES ----+---- NO: reject
           |
           v
Authenticated client = cli_checkout_42
Authorization = can this principal perform this action
                on the ACTUAL requested resource?
```

**The goal of the "Mapping key to client" lesson**, in the **"Key identifier"** chapter, is to design that mapping so that you **never confuse identities, never share credentials across clients, never grant permissions from a key ID, and never mishandle key rotation**.

> **Core rule:** A **key ID is used to locate exactly one key record with a fixed owner**. It is not proof of authentication, not a secret, not a tenant grant, and not a vault path the client is allowed to choose.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish `keyId`, `clientId`, `principalId`, `ownerTenantId`, `secretRef`, secret bytes, and key version.
2. Design a **one client – many key versions; one key – exactly one client** relationship along with the key ID non-reuse invariant.
3. Build a registry and client directory with unique constraints, foreign keys, auditing, and provisioning/rotation/revocation.
4. Explain why you must never use a key ID or an unverified `X-Client-Id` as an authenticated principal.
5. Write Java 17+ to resolve key→client, check policy, verify MAC, and create a principal **only after HMAC/freshness/replay**.
6. Choose an appropriate replay nonce scope when a client holds two simultaneous keys or when multiple clients belong to the same tenant.
7. Analyze risks of cross-client, cross-tenant, cross-audience, stale cache, gateway, and parser differentials.
8. Test races during rotation, principal mapping changes, revocation, resource permissions, and secret manager lookups.

## 2. Identifiers and Attributes Often Confused

Suppose a business manages a payment partner named Merchant 42. They have a checkout application and a reconciliation application, both belonging to administrative tenant `t-42`.

```text
Administrative tenant       t-42

Client (app) A              cli_checkout_42
  Authenticated principal   service:merchant-42-checkout
  Key old                    kid_checkout_v6  (VERIFY_ONLY)
  Key new                    kid_checkout_v7  (ACTIVE)

Client (app) B              cli_reconcile_42
  Authenticated principal   service:merchant-42-reconcile
  Key                        kid_reconcile_v3 (ACTIVE)

API audience                payments-api/prod
Requested resource tenant   /v1/tenants/t-42/payments
Secret reference            vault://.../kid_checkout_v7
Secret material             [random bytes, never in URL/log]
```

| Concept | Example | Who decides? | What can be inferred? |
| --- | --- | --- | --- |
| **Key identifier** (`keyId`) | `kid_checkout_v7` | Provisioned by registry; request only **declares a selector** | Selects a record to **attempt verification**; does not identify the caller yet. |
| **Client identifier** (`clientId`) | `cli_checkout_42` | Server-side client directory | Identifies the registered logical application, not a secret. |
| **Security principal** | `service:merchant-42-checkout` | Trusted IAM / client directory | Identity used for authz/audit **after authentication**. |
| **Owner tenant** | `t-42` | Registration/business system | Administrative owner of the client; **not automatically permission** on all resources. |
| **Secret reference** | `vault://.../kid_checkout_v7` | Internal key registry | Address to read the right secret; never taken from HTTP headers. |
| **Shared secret bytes** | 32 random bytes | Provisioning/secret manager flow | Capability to compute HMAC; must be kept secret. |
| **Audience** | `payments-api/prod` | Key metadata and service policy | Restricts the service/environment where the key is accepted. |
| **Key version / status** | `v7 / ACTIVE` | Registry | Distinguishes rotations and whether the key can still verify. |

A **client** can have multiple credentials because keys must be rotated. A **tenant** can have multiple clients. Multiple clients might receive the same permission set from IAM, yet they should still have **separate keys** for independent revocation, auditing, and rate-limiting.

**Do not use the tenant in the URL directly to identify the client.** A request `/v1/tenants/t-99/payments` may be intentionally sent by a client of `t-42`; the key ID still maps to `cli_checkout_42`. Only authorization decides whether that principal has permissions on tenant `t-99`.

### 2.1 "One Key – One Client" Is an Ownership Policy

In this lesson's model:

```text
Client 1 --- N KeyRecord

KeyRecord.clientId is immutable.
KeyRecord.keyId is unique and NEVER reused.
KeyRecord.secretRef points to that exact record's key material.
```

This does not mean a client has only one key; on the contrary, at least two keys can coexist during rotation.

**Never reassign an old key ID to a new client**, even after the old client is deleted. If key ID `K` belonged to client A yesterday and moves to client B today, nodes caching the old mapping could authenticate inconsistent identities, and historical audits become corrupted. To change ownership, **issue a new key ID + new secret**, then revoke the old key.

### 2.2 Why Not Use One Shared Secret Across Multiple Clients?

If client A and client B both know a secret `S`, and the server treats `keyId_A`/`keyId_B` as two different users sharing the same HMAC key material:

- A can compute a MAC under `keyId_B` even if the canonical contract signs the key ID, because **both know S**.
- The server may verify the signature validly under B's record and attribute the request to B even though A created it.
- Cryptographic attribution per client is lost; per-client rotation/revocation becomes ineffective.

**Security requires binding MAC-creation capability to the exact owning client.** Issue **an independent secret per key**, avoiding sharing raw material across clients. When an application intentionally shares a key across multiple apps, the security principal should reflect **the shared owning group**, rather than pretending to cryptographically distinguish individual callers using that key.

## 3. Mapping Key to Client Is a Data Relationship, Not String Splitting

A simple yet broken implementation:

```java
// Do NOT treat this as finding an authenticated client.
String claimedKeyId = request.header("X-HMAC-Key-Id");
String clientId = claimedKeyId.split(":")[0];
AuthenticatedPrincipal principal =
        new AuthenticatedPrincipal(clientId); // WRONG: MAC not verified!
```

This is wrong because `keyId` is client-asserted, and `split(":")` is merely a string convention with no integrity proof. Even if a keyId is named `merchant-42:k7`, the prefix `merchant-42` **is only a naming hint**, not a source of authority.

**Better:**

```text
Request carries keyId
   |
   v
Exact lookup key record by keyId (trusted database)
   |
   +--> keyRecord.clientId  ---> exact lookup client directory
   +--> keyRecord.secretRef ---> secret store by trusted reference
   +--> metadata algorithm/version/audience/status
   |
   v
Recompute HMAC using exactly this key
   |
   v
If MAC/time/replay/metadata status all pass:
   construct authenticated client from trusted client record
```

### 3.1 How Should Key ID Names Be Designed?

Practical options:

| Property | Recommendation | Reason |
| --- | --- | --- |
| **Unique** | Globally unique within registry namespace, DB-enforced unique | Prevents two records from sharing a selector. |
| **Opaque** | E.g., `kid_f92Qp7dGx6sA`, no need to encode tenant/client | Avoids tying identity to string structure; easier to change mapping/schema. |
| **Bounded length** | E.g., 1–96 ASCII allowlist characters | Limits memory/lookup/metric abuse. |
| **Clear case semantics** | Exact case-sensitive comparison if contract chooses | Never call `toLowerCase()` on lookup while signing the original string. |
| **No reuse** | Tombstone/unique historical record | Prevents stale cache/identity confusion and audit corruption. |
| **Non-secret** | Can appear on the wire; protect sensitive metadata separately | Never conflate key ID with shared secret. |
| **Never a path** | Key ID used for indexed SQL lookup; secretRef from record | Avoids traversal/confused deputy. |
| **Never a permission** | Do not infer scope, role, or tenant from ID prefix | Authorization follows current IAM/policy. |

A key ID may carry an operational version hint like `merchant-42:k7`, but **a version hint has no authority to override** key metadata. If multiple registries/regions exist, unify namespaces/issuers and uniqueness—never let two issuers generate the same ID served via a shared gateway.

### 3.2 What If the Client Also Sends `X-Client-Id`?

There are three strategies:

1. **Omit `X-Client-Id` on the wire:** the simplest approach in this lesson. The server obtains the client ID purely from the trusted key record.
2. **Include client ID for routing or telemetry:** treat it as an **untrusted hint**; if it affects request semantics, sign or bind it in the canonical string, then **check exact equality against `keyRecord.clientId`**. Never let the hint pick a different record.
3. **Include client ID in the `Authorization` scheme:** still treat it as a claim requiring verification, never promoting it to a principal before the MAC matches and the server mapping agrees.

Even when a client ID is HMAC-signed, a client knowing a secret could still sign a false claim. HMAC proves the sender **knows the key's secret**, not that every claim they sign is authoritative. **The trusted registry must govern the key→client relationship.**

## 4. Data Model: Key Registry, Client Directory, and Permission Store

Separating the **credential registry** from the **client directory** and **authorization grants** prevents key rotation from accidentally altering permissions.

```mermaid
flowchart LR
    K[HMAC credential record: keyId, clientId, secretRef, status, version]
    K -->|FK clientId| C[Registered client: clientId, principalId, ownerTenant, enabled]
    C -->|principalId| P[IAM principal]
    P --> A[Authorization grants: action, resource, tenant]
    K -->|secretRef| S[Vault / HSM / secret provider]
    R[HTTP request keyId] -->|exact lookup| K
```

### 4.1 Illustrative SQL Schema

PostgreSQL-ish SQL example illustrating relationships and constraints; not a production migration for every RDBMS:

```sql
CREATE TABLE api_clients (
    client_id          VARCHAR(96) PRIMARY KEY,
    principal_id       VARCHAR(128) NOT NULL,
    owner_tenant_id    VARCHAR(96) NOT NULL,
    client_status      VARCHAR(16) NOT NULL
                       CHECK (client_status IN ('ENABLED','DISABLED')),
    client_revision    BIGINT NOT NULL,
    created_at         TIMESTAMPTZ NOT NULL
);

CREATE TABLE api_hmac_keys (
    key_id             VARCHAR(96) PRIMARY KEY,
    client_id          VARCHAR(96) NOT NULL
                       REFERENCES api_clients(client_id),
    key_version        INTEGER NOT NULL,
    secret_ref         VARCHAR(256) NOT NULL,
    algorithm          VARCHAR(32) NOT NULL
                       CHECK (algorithm IN ('HmacSHA256')),
    canonical_version  VARCHAR(32) NOT NULL,
    audience           VARCHAR(128) NOT NULL,
    key_status         VARCHAR(24) NOT NULL
                       CHECK (key_status IN
                             ('ACTIVE','VERIFY_ONLY','REVOKED')),
    verify_not_before  TIMESTAMPTZ NOT NULL,
    verify_until       TIMESTAMPTZ NOT NULL,
    key_revision       BIGINT NOT NULL,
    issued_at          TIMESTAMPTZ NOT NULL,
    revoked_at         TIMESTAMPTZ,
    UNIQUE (client_id, key_version),
    UNIQUE (secret_ref),
    CHECK (verify_not_before < verify_until)
);

CREATE INDEX idx_api_hmac_keys_client
    ON api_hmac_keys (client_id);
```

**Invariants to enforce at the service/database layer:**

- Never `UPDATE api_hmac_keys SET client_id=...` to transfer ownership of an existing key. If needed, use immutability triggers, restricted write permissions, or append-only logic.
- Never reuse a previously issued `key_id`/`secret_ref`; a hard `DELETE` could accidentally allow reuse. Retain tombstones/audits per retention policy.
- When a client is `DISABLED`, **all keys** of that client must be disallowed for new authentication, regardless of whether the key row is still `ACTIVE`.
- `UNIQUE(secret_ref)` prevents reusing **the same reference**, but is **insufficient** to detect two different vault records containing **the same secret bytes**. Provisioning must generate independent material and guard against duplication.
- `client_revision`/`key_revision` help track stale caches and mid-request revocations/disables.
- Permissions such as "create payment on tenant t-42" are **not** stored as unconditional privileges of the key ID. You can attach **max scopes** to a credential to narrow privileges, but final execution rights must still be checked against current principal/resource policies.

### 4.2 Why a 1:N Mapping Instead of 1:1?

Forcing a client to have only one key means rotation could require taking every client offline simultaneously. A 1:N model enables:

```text
cli_checkout_42
   |
   +-- kid_checkout_v6  VERIFY_ONLY until 2026-12-15T00:00:00Z
   +-- kid_checkout_v7  ACTIVE
   +-- kid_checkout_v8  prepared, not verifiable yet
```

The verifier looks up the exact **key ID sent in the request** and applies that key's policy. Do not sequentially try all secrets belonging to the client to find one that produces a matching MAC; doing so easily bypasses revoked statuses, creates timing variations, and binds the wrong principal when data drifts.

### 4.3 How Should a Client Be Bound to a Tenant?

A client may belong to administrative tenant `t-42` yet be allowed to access certain other tenants under a delegation model, or be restricted to read-only access within `t-42`. Therefore:

```text
keyId → registered client → principal
principal + action + actualResource → permission decision
```

Do not equate:

```text
ownerTenantId == requestedTenantId  => always authorized
```

because systems also have scopes, roles, resource ownership, merchant status, spending limits, delegation expiry, or tenant suspension. A simple system may use equality as **one policy condition**, but it must be a decision of the authorization service **after authentication**, not a side effect of key lookup.

## 5. Key Provisioning and Registration: Security Starts Before the First Request

When a partner requests a key, the management service must have a workflow to **verify client ownership**. Never accept an arbitrary `clientId` from an unauthenticated HTTP request and issue a secret for that ID.

### 5.1 Safe Key Provisioning Workflow

1. **Register client:** create a unique `clientId`, principal, and owner tenant through an approved onboarding/IAM workflow; set status ENABLED when eligible.
2. **Authorize administration:** only authenticated admins/client owners with `create-credential` permission may request key issuance.
3. **Generate key ID and secret:** use a unique ID; generate the shared secret with a CSPRNG, e.g., **at least 32 random bytes** for HMAC-SHA256 per product policy.
4. **Store secret in secret provider:** vault/secret manager, encrypted secret, or suitable HSM/MAC service; the record holds only a trusted `secretRef`.
5. **Write credential record atomically:** clientId, audience, algorithm, canonical version, status, verify bounds, revision, and secretRef must all be consistent.
6. **Deliver secret securely:** the client receives it over an authenticated channel and protects it with a client-side secret manager; never write it to queries, public tickets, plaintext emails, or request logs.
7. **Handshake test:** the client signs a test request, and the server exact-looks up the right key and verifies canonical bytes; do not automatically treat a `200` as proof the client has business permissions.
8. **Audit:** record who created the key, which client received it, audience/expiry, revision, and when it was revoked; **never log secret bytes**.

### 5.2 Do Not Mix Key Generation with Client-Selected Ownership

Wrong:

```text
POST /admin/keys
{ "clientId": "merchant-victim", "algorithm": "HmacSHA1" }

Service does not authenticate caller
  -> generates secret and returns it
  -> attacker obtains victim's credential
```

Right:

```text
Authenticated admin/owner
  -> authorize createKey(clientId)
  -> server determines allowed audience, canonical version, algorithm
  -> server generates random secret + new immutable keyId
  -> trusted registry owns mapping
  -> secure delivery + audit
```

**Key ID is a public selector, but creation and ownership assignment are privileged actions.** If provisioning controls fail, even a verifier with standard HMAC and constant-time tag comparison cannot prevent an attacker from holding a key wrongly bound to a victim.

### 5.3 Separate "Rotate Key" from "Transfer Client"

- **Rotate:** the same client/principal owns a **new key version with a new secret**. The old key transitions to VERIFY_ONLY and then EXPIRED/REVOKED.
- **Transfer ownership:** moving client/application ownership across tenants or organizations. This requires a separate administrative workflow; **never migrate a key already known by the old owner to a new client**. Depending on the threat model, revoke and issue new material.
- **Rename:** changing a client's display name should not change `clientId` or historical mappings; if the principal changes, re-evaluate all IAM/cache/audit systems.
- **Disable client:** all associated keys are rejected even while their key status remains ACTIVE.

## 6. CLIENT-MAP-V1 Signing Contract: Binding Key ID to the Exact Request

This lesson uses the teaching contract `HMAC-REQUEST/CLIENT-MAP-V1`. It is **not** a universal HMAC request standard; the client SDK and verifier must agree on the exact same byte-level rules.

### 6.1 Example Request

```http
POST /v1/tenants/t-42/payments?mode=instant HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-HMAC-Key-Id: kid_checkout_v7
X-HMAC-Timestamp: 1767268800
X-HMAC-Nonce: 7d46b2dd65d618a32ba74de99da88d80
X-HMAC-Signature: <base64-of-32-byte-hmac-sha256>

{"amountMinor":125000,"currency":"VND"}
```

Timestamp `1767268800` is a fixture for `2026-01-01T12:00:00Z`; do not reuse it verbatim for production requests at other times. `signature` is a placeholder, and the body is understood as the **exact UTF-8 bytes of the JSON with no trailing LF**.

### 6.2 Specific Contract

| Component | CLIENT-MAP-V1 Rule |
| --- | --- |
| Wire key ID | Exactly one `X-HMAC-Key-Id`, ASCII `[A-Za-z0-9._:-]{1,96}`; **selector**, not yet client identity. |
| Secret | Server fetches **exactly one secretRef** via the trusted key registry, never from header/path. |
| Algorithm | `HmacSHA256`, full raw 32-byte tag; server pins per metadata. |
| Canonical version | `CLIENT-MAP-V1`, server must cross-check the key record. |
| Method | Actually received HTTP `POST`, no method override. |
| Raw target | Origin-form raw path + raw query as sent; reject ambiguous routing; do not auto-sort query/percent-decode. |
| Audience | `payments-api/prod` from service config + key metadata, never blindly trusting `Host`/`X-Forwarded-Host`. |
| Content-Type | Single header, exact value `application/json` in the example. |
| Timestamp | Unix epoch **seconds**, canonical ASCII decimal string, signed. |
| Nonce | 16 CSPRNG bytes, encoded as 32 lowercase hex chars, signed. |
| Body | SHA-256 of raw application bytes after HTTP framing; example disallows `Content-Encoding`. |
| Size | Decimal size of actual body `byte[]`, never trusting unverified `Content-Length`. |
| Canonical serialization | **11 UTF-8 lines** joined by LF `0x0A`, no trailing LF. |
| Signature | Standard padded Base64 of 32-byte HMAC, 44 ASCII chars; reject duplicates/bad format/truncation. |
| Replay | Timestamp window and atomic nonce store scoped to server-defined replay domain. |
| Authorization | Principal/client from registry **after verification**; route/action/resource checked separately. |

### 6.3 Exact 11 Canonical Lines

```text
HMAC-REQUEST/CLIENT-MAP-V1
HMAC-SHA256
POST
/v1/tenants/t-42/payments?mode=instant
audience:payments-api/prod
content-type:application/json
x-hmac-key-id:kid_checkout_v7
x-hmac-timestamp:1767268800
x-hmac-nonce:7d46b2dd65d618a32ba74de99da88d80
body-size:<actual-raw-body-byte-count>
body-sha256:<lowercase-hex-SHA256-of-raw-body>
```

The two `<...>` values are placeholders; before signing, replace them with the actual length and SHA-256 of **the exact body `byte[]` sent**. The client computes:

```text
rawBody  = stable byte snapshot
bodyHash = lowercase_hex(SHA256(rawBody))
canonical = UTF8(joinLF(exact_11_lines_without_final_LF))
tagBytes  = HMAC_SHA256(secretOf(kid_checkout_v7), canonical)
signature = BASE64_STANDARD_PADDED(tagBytes)
```

The server builds the canonical string from **the request actually received at the trust boundary**. Signing `x-hmac-key-id` with HMAC prevents swapping the selector while keeping the tag. Yet that alone is **not enough** to stop a signer holding key A from claiming to be client B: the trusted key→client mapping is what establishes identity.

### 6.4 Should `X-Client-Id` Be Signed?

The example **does not require** `X-Client-Id`. The server discovers the client via `keyId`. If another protocol mandates a client ID header for routing, you must:

1. Lock down format/occurrence and sign the `X-Client-Id` value in the canonical string or bind it equivalently.
2. After exact key lookup, compare the **asserted client ID** against `keyRecord.clientId` from the trusted registry using exact equality.
3. If they differ, **reject** even when the HMAC is valid.
4. **Never** allow the header to grant roles, tenants, or scopes on its own.

At no step does a header-supplied client ID replace the trusted mapping.

## 7. Looking Up Exactly One Record—Never "Guessing the Client" or Trying Multiple Keys

### 7.1 Flow from Selector to Candidate

```mermaid
flowchart TD
    A[HTTP request arrives at verifier] --> B[Validate HTTP framing/headers/limits]
    B --> C{KeyId single value + allowlist?}
    C -- No --> X[Reject authentication]
    C -- Yes --> D[Exact lookup in key registry by keyId]
    D --> E{Key record exists?}
    E -- No --> X
    E -- Yes --> F[Lookup clientId from KEY RECORD]
    F --> G{Client enabled, key version/status/audience valid?}
    G -- No --> X
    G -- Yes --> H[Load exact secretRef from KEY RECORD]
    H --> I[Server builds canonical request from actual HTTP]
    I --> J[HMAC and timing-safe full tag comparison]
    J --> K{MAC valid?}
    K -- No --> X
    K -- Yes --> L[Clock health + timestamp + recheck key/client]
    L --> M{Valid?}
    M -- No --> X
    M -- Yes --> N[Atomic nonce reservation]
    N --> O{Nonce fresh and store healthy?}
    O -- No --> X
    O -- Yes --> P[Create AuthenticatedClient from trusted records]
    P --> Q[Authorization by action/tenant/resource]
    Q --> R{Authorized?}
    R -- No --> Y[Deny permission]
    R -- Yes --> Z[Business/idempotency workflow]
```

**Distinguishing `Candidate` and `AuthenticatedClient`:**

- `Candidate`: a key ID record **found** in the store, sufficient to attempt verification; an attacker may intentionally send that key ID.
- `AuthenticatedClient`: created **only after** MAC passes, timestamp is valid, nonce is fresh, and key/client remain current per policy.

A common mistake is calling `SecurityContext.setPrincipal(keyRecord.clientId)` right after lookup so a downstream controller sees it **before the MAC passes**. Defer binding the principal or use internal types/lifecycles that guarantee business code never sees an unverified identity.

### 7.2 Why Not Try All Keys of a Client?

Wrong:

```java
// DO NOT use.
for (KeyRecord key : registry.findAllByClaimedClientId(clientId)) {
    if (verifyMac(key.secret(), request)) {
        return authenticated(clientId);
    }
}
```

This lets the client choose an identity to pull a group of keys, increases timing/DoS exposure, may accidentally try `VERIFY_ONLY`/`REVOKED` keys out of policy, and hinders attribution. **The right way** is using key ID purely as an exact selector for one unique record, checking status/audience/version, and verifying with that single secret.

### 7.3 Difference Between "Not Found" and "Backend Unavailable"

| Condition | Security decision | Logging/response |
| --- | --- | --- |
| `keyId` absent from a healthy registry | Reject authentication | Generic response; do not disclose tenant/client. |
| Key ID exists but key is REVOKED/EXPIRED | Reject | Generic response; internal logs know key status. |
| Client is DISABLED | Reject **every key** of the client | Audit the disable event; never print secrets. |
| Key belongs to a different audience | Reject | Prevent cross-environment/service replay. |
| Registry timeout / replica unable to read revision | **Fail-closed** | May return 503 per policy; do not say "key not found." |
| Secret provider timeout / decrypt denied | **Fail-closed** | Never fall back to a default secret or another key. |
| Mapping conflict: referenced clientId no longer exists | Reject + integrity alert | Never implicitly create a client. |
| Key record mapped to wrong principal | Integrity incident | Never use HTTP input to "fix" the mapping. |

Do not convert a network outage into `Optional.empty()` and allow fallback. Distinguish causes in internal telemetry, while keeping responses free of details or obvious timing signals revealing key ID existence. Rate-limit lookups of random key IDs and keep negative caches bounded.

## 8. Java 17+: Client Model, Key Record, and Resolver

This is a **pure Java 17 example** illustrating mapping. `KeyRegistry` and `ClientDirectory` are interfaces for real database/cache adapters; no real vault credentials or database connections are included in this lesson.

### 8.1 Records and Statuses

```java
import java.time.Instant;
import java.util.Objects;
import java.util.Optional;
import java.util.regex.Pattern;

public final class KeyToClientResolverV1 {
    private static final Pattern KEY_ID =
            Pattern.compile("[A-Za-z0-9._:-]{1,96}");

    public enum KeyStatus {
        ACTIVE, VERIFY_ONLY, REVOKED
    }

    public enum ClientStatus {
        ENABLED, DISABLED
    }

    public record KeyRecord(
            String keyId,
            String clientId,
            String secretRef,  // trusted internal value
            String audience,
            String algorithm,
            String canonicalVersion,
            String revision,
            KeyStatus status,
            Instant verifyNotBefore,
            Instant verifyUntil) {

        public boolean mayVerifyAt(Instant now) {
            return (status == KeyStatus.ACTIVE
                    || status == KeyStatus.VERIFY_ONLY)
                    && !now.isBefore(verifyNotBefore)
                    && now.isBefore(verifyUntil);
        }
    }

    public record RegisteredClient(
            String clientId,
            String principalId,
            String ownerTenantId,
            String revision,
            ClientStatus status) {}

    // CANDIDATE is NOT an authenticated identity.
    public record Candidate(
            KeyRecord key,
            RegisteredClient client) {}

    public interface KeyRegistry {
        // Exact lookup, do not auto-normalize/trim keyId.
        Optional<KeyRecord> findExact(String keyId);

        // Revalidate status/revision/ownership at auth commit time.
        // Backend error: throw, DO NOT return true or Optional.empty().
        boolean isCurrentAndVerifiable(KeyRecord record, Instant now);
    }

    public interface ClientDirectory {
        Optional<RegisteredClient> findExact(String clientId);

        // Recheck status/owner/principal mapping if record/cache changed.
        boolean isCurrentAndEnabled(RegisteredClient record);
    }

    private final KeyRegistry keys;
    private final ClientDirectory clients;

    public KeyToClientResolverV1(
            KeyRegistry keys, ClientDirectory clients) {
        this.keys = Objects.requireNonNull(keys);
        this.clients = Objects.requireNonNull(clients);
    }

    /**
     * Resolves candidate only. MUST NOT grant permissions/Principal here.
     */
    public Optional<Candidate> resolveCandidate(
            String untrustedKeyId,
            String requiredAudience,
            Instant now) {

        if (untrustedKeyId == null
                || !KEY_ID.matcher(untrustedKeyId).matches()) {
            return Optional.empty();
        }

        Optional<KeyRecord> lookup = keys.findExact(untrustedKeyId);
        if (lookup.isEmpty()) return Optional.empty();
        KeyRecord key = lookup.get();

        if (!untrustedKeyId.equals(key.keyId())
                || !"HmacSHA256".equals(key.algorithm())
                || !"CLIENT-MAP-V1".equals(key.canonicalVersion())
                || !Objects.equals(requiredAudience, key.audience())
                || !"payments-api/prod".equals(requiredAudience)
                || key.status() == null
                || key.verifyNotBefore() == null
                || key.verifyUntil() == null
                || !key.mayVerifyAt(now)
                || key.secretRef() == null
                || key.secretRef().isBlank()
                || key.revision() == null
                || key.revision().isBlank()
                || key.clientId() == null
                || key.clientId().isBlank()) {
            return Optional.empty();
        }

        Optional<RegisteredClient> clientFound =
                clients.findExact(key.clientId());
        if (clientFound.isEmpty()) return Optional.empty();

        RegisteredClient client = clientFound.get();
        if (!key.clientId().equals(client.clientId())
                || client.status() != ClientStatus.ENABLED
                || client.principalId() == null
                || client.principalId().isBlank()
                || client.ownerTenantId() == null
                || client.ownerTenantId().isBlank()
                || client.revision() == null
                || client.revision().isBlank()) {
            return Optional.empty();
        }

        return Optional.of(new Candidate(key, client));
    }

    public boolean stillAllowed(Candidate candidate, Instant now) {
        return keys.isCurrentAndVerifiable(candidate.key(), now)
                && clients.isCurrentAndEnabled(candidate.client());
    }
}
```

**Invariants to note:**

1. `untrustedKeyId` is only format-validated and used for **exact lookup**; never extract part of the string as the client.
2. `KeyRecord.clientId` comes from the server-side registry and is used to find `RegisteredClient`; never read `X-Client-Id`.
3. `candidate` remains an **unproven identity** for the current request. Only passing the HMAC step proves the sender knows the corresponding secret.
4. `secretRef` is **server-controlled** metadata, not `"vault/" + keyId` concatenated from the request.
5. `ACTIVE`/`VERIFY_ONLY` may verify within the policy time window; `REVOKED` cannot, even if the client still holds the secret.
6. Client `DISABLED` → the key cannot be used either. An ACTIVE key never overrides client status.
7. Both client and key carry a `revision` because they can change independently. Before accepting, recheck in case caches are stale.
8. Interfaces return `Optional.empty()` for absence/policy rejection, while outages **must throw exceptions handled fail-closed**. Real systems can use dedicated internal result types for clearer classification.
9. `requiredAudience` is passed **from endpoint/service config**, never taken from a client header to select environments.

### 8.2 Why Shouldn't `clientId` Be Put Directly into `Authentication` Right After Lookup?

Right after `resolveCandidate`, an attacker might send a real key ID with a forged signature. If the authentication filter attaches a principal from `candidate.client()` too early, a downstream filter or async handler could treat the request as authenticated.

**An API boundary is required:**

```text
Untrusted Request
    |
    +--> Candidate (private to verifier)
               |
               +--> HMAC PASS?
               +--> Freshness PASS?
               +--> Nonce reserved?
               +--> Key/client current?
                         |
                         v
                 AuthenticatedClient principal
                         |
                         v
                 Authorization
```

One technique is allowing only the verifier to construct `AuthenticatedClient` via a factory/package-private constructor after all checks pass, and ensuring the security context is populated only on the success branch. Type safety aids review, though **it does not replace trust-boundary enforcement** between unauthenticated code and business logic.

## 9. Java 17+: Canonical Request and HMAC Verifier for Mapping

### 9.1 Building Canonical Bytes from the Actually Received Request

`CLIENT-MAP-V1` has 11 lines. The sample class supports one endpoint to keep raw HTTP target logic explicit; production needs strict parser/route policies and HTTP/2/proxy tests.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Objects;

public final class ClientMappingCanonicalV1 {
    private ClientMappingCanonicalV1() {}

    public static byte[] build(
            String method,
            String rawTarget,
            String contentType,
            String keyId,
            String timestampSeconds,
            String nonce,
            byte[] bodyBytes) {

        Objects.requireNonNull(bodyBytes);
        if (!"POST".equals(method)
                || !"/v1/tenants/t-42/payments?mode=instant"
                        .equals(rawTarget)
                || !"application/json".equals(contentType)
                || keyId == null
                || !keyId.matches("[A-Za-z0-9._:-]{1,96}")
                || timestampSeconds == null
                || !timestampSeconds.matches("(0|[1-9][0-9]{0,11})")
                || nonce == null
                || !nonce.matches("[0-9a-f]{32}")) {
            throw new IllegalArgumentException(
                    "Invalid CLIENT-MAP-V1 canonical inputs");
        }

        String digest;
        try {
            digest = HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256")
                            .digest(bodyBytes));
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }

        String text = String.join("\n",
                "HMAC-REQUEST/CLIENT-MAP-V1",
                "HMAC-SHA256",
                method,
                rawTarget,
                "audience:payments-api/prod",
                "content-type:" + contentType,
                "x-hmac-key-id:" + keyId,
                "x-hmac-timestamp:" + timestampSeconds,
                "x-hmac-nonce:" + nonce,
                "body-size:" + bodyBytes.length,
                "body-sha256:" + digest);

        return text.getBytes(StandardCharsets.UTF_8);
    }
}
```

In the example above, the route raw target is **pinned to a single value** so the code does not pretend to solve all percent-encoding, duplicate query, dot segment, and routing edge cases. A multi-route system must:

- Capture the raw origin-form target **at the trust boundary**; for HTTP/2, control `:path` and gateway translation;
- Reject encoded slashes, dot segments, or malformed percent-encoding, or canonicalize under **a distinct versioned contract**;
- Ensure the authorized resource is **the exact resource processed by the backend**, not decoded differently by a router than by the verifier;
- Never use `URI.getPath()` (decoded) to produce the signed raw target when the client signed the raw representation;
- Never parse and re-serialize JSON before SHA-256 if the contract signs raw bytes.

### 9.2 Timing-Safe Full-Tag MAC Comparison

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class ClientMappingMacV1 {
    private ClientMappingMacV1() {}

    public static boolean matches(
            SecretKey trustedKey,
            byte[] serverCanonical,
            String signatureText) {

        if (trustedKey == null || serverCanonical == null
                || signatureText == null
                || !signatureText.matches("[A-Za-z0-9+/]{43}=")) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(signatureText);
        } catch (IllegalArgumentException badEncoding) {
            return false;
        }

        if (supplied.length != 32
                || !Base64.getEncoder().encodeToString(supplied)
                        .equals(signatureText)) {
            Arrays.fill(supplied, (byte) 0);
            return false;
        }

        byte[] expected;
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(trustedKey);
            expected = mac.doFinal(serverCanonical);
        } catch (GeneralSecurityException providerError) {
            Arrays.fill(supplied, (byte) 0);
            throw new IllegalStateException(
                    "HMAC provider or key unavailable", providerError);
        }

        try {
            return expected.length == 32
                    && MessageDigest.isEqual(expected, supplied);
        } finally {
            Arrays.fill(expected, (byte) 0);
            Arrays.fill(supplied, (byte) 0);
        }
    }
}
```

`String.equals` in the re-encode check only compares **a public input representation with the input itself**, not a secret expected MAC string. `MessageDigest.isEqual(expected, supplied)` checks **the full raw 32-byte HMAC tag**. Never write a custom loop returning false on the first mismatching byte; never accept a 16-byte truncated signature when the version requires 32 bytes.

The JCA `SecretKey` here comes from `SecretProvider`, using the key record's **trusted `secretRef`**. If the real secret manager returns Base64 text, the adapter must decode it into **secret bytes** once; never use UTF-8 bytes of the Base64 string as the key. If an HSM/KMS uses a **non-exportable MAC key**, the adapter may need a dedicated `VerifyMac` API instead of a JCA key object; never assume every KMS supports the exact same primitive.

## 10. Integration: Create the Authenticated Client Only After HMAC

This is **server-side pseudocode** placing the mapper in the proper pipeline position. `http`, `ingress`, `secretProvider`, `nonceStore`, and `authorization` are system components, not JDK APIs.

```java
// 1. Validate HTTP trust boundary and signed fields.
ValidatedRequest req = ingress.parseStrict(http);
// Must reject duplicate X-HMAC-Key-Id, Signature, Timestamp,
// Nonce, Content-Type; reject method override/content transforms.

String untrustedKeyId = req.uniqueHeader("X-HMAC-Key-Id");
Instant startedAt = clock.instant(); // server-controlled clock

// 2. Find CANDIDATE only by keyId; do not create principal yet.
Optional<KeyToClientResolverV1.Candidate> found =
        keyResolver.resolveCandidate(
                untrustedKeyId, "payments-api/prod", startedAt);
if (found.isEmpty()) {
    rejectGenericAuthentication();
    return;
}
KeyToClientResolverV1.Candidate candidate = found.get();

// 3. Load secret via the key record's trusted secretRef,
// never taking secretRef/clientId from HTTP.
SecretKey secret = secretProvider.loadTrusted(
        candidate.key().secretRef());

// 4. Server builds canonical from actual HTTP data.
byte[] canonical = ClientMappingCanonicalV1.build(
        req.method(),
        req.rawTarget(),
        req.uniqueHeader("Content-Type"),
        untrustedKeyId,
        req.uniqueHeader("X-HMAC-Timestamp"),
        req.uniqueHeader("X-HMAC-Nonce"),
        req.rawBodyBytes());

// 5. MAC must pass; keyId is signed inside canonical.
if (!ClientMappingMacV1.matches(
        secret, canonical, req.uniqueHeader("X-HMAC-Signature"))) {
    rejectGenericAuthentication();
    return;
}

// 6. Before accepting: clock health, timestamp freshness,
// recheck key/client currency (status, revision, principal mapping).
Instant verifiedAt = clock.instant();
if (!clockHealth.isHealthy()
        || !timestampPolicy.accepts(
                req.uniqueHeader("X-HMAC-Timestamp"), verifiedAt)
        || !keyResolver.stillAllowed(candidate, verifiedAt)) {
    rejectAuthenticationOrUnavailable();
    return;
}

// 7. Anti-replay uses identity from trusted registry, NOT raw keyId.
// CLIENT-MAP-V1 policy scope: clientId + audience + nonce.
NonceResult nonceResult = nonceStore.reserveAtomically(
        candidate.client().clientId(),
        candidate.key().audience(),
        req.uniqueHeader("X-HMAC-Nonce"),
        nonceTtlSeconds);

if (nonceResult != NonceResult.INSERTED) {
    rejectReplayOrStoreUnavailable(nonceResult);
    return;
}

// 8. ONLY NOW create principal and attach security context.
AuthenticatedClient authenticated = identityFactory.fromVerified(
        candidate.client().clientId(),
        candidate.client().principalId(),
        candidate.client().ownerTenantId(),
        candidate.key().keyId());

// 9. Authorization: action/tenant/resource must be the ACTUAL route.
if (!authorization.canCreatePayment(
        authenticated.principalId(),
        req.actualTenantId(),
        req.actualResource())) {
    rejectForbidden();
    return;
}

paymentsService.processAuthorizedRequest(authenticated, req);
```

### 10.1 Why Recheck Both Key and Client?

Suppose key `kid_checkout_v7` is ACTIVE when the request begins, but client `cli_checkout_42` gets DISABLED due to suspected secret compromise while the backend is still reading a 500 MB body. If status is checked only at the start of the request, the verifier might **admit a locked identity** minutes later.

Policies needed:

- Key and client records carry revisions, or receive a **consistent authorization snapshot** fresh enough per SLO;
- Recheck `REVOKED`/`DISABLED` before accepting, especially for long uploads;
- Never use the **client-signed timestamp** to look up historical client/key state ("was active when signed") if it is now revoked;
- Caches must have TTL/invalidation and a revocation propagation SLO; if policy freshness cannot be met, fail-closed;
- If `principalId`/`ownerTenantId` changed, reject a stale candidate that has become inconsistent.

**TOCTOU caution:** No single "recheck" completely eliminates every race if a key/client is revoked immediately after the recheck. You must define the **security decision point** and consistency/SLO guarantees: admission cut-off, handling of in-flight operations, auditing, and transaction boundaries.

### 10.2 Client DISABLED vs. Lacking Resource Permission

**Client disabled** is an **authentication/credential eligibility** failure; no active principal may be created. **Client enabled but lacking permission** is an authorization failure. For example:

```text
cli_checkout_42 is ENABLED, key ACTIVE, MAC PASS
  request tenant=t-99
  IAM grant: only t-42
  => AUTHENTICATION PASS; AUTHORIZATION DENIED.
```

Do not turn `ownerTenantId=t-42` into "client has permission on t-42 and all sub-resources" just because HMAC passed. For payments, also enforce spending limits, beneficiary policies, and resource ownership.

## 11. Mapping and Anti-Replay Across Multiple Clients and Keys

### 11.1 Choosing a Replay Domain Deliberately

In CLIENT-MAP-V1, every key maps to **one logical client**. We choose:

```text
replay domain = (authenticatedClientId, audience, nonce)
```

Benefits:

- **Same client, two keys during rotation:** reusing nonce N with the new key is still blocked within the client's domain.
- **Two different clients in the same tenant:** each client has its own nonce namespace, so they do not block each other on an accidental nonce collision.
- **Cross-audience:** separates production/staging or distinct services; audience must still be pinned via key metadata.

Some systems define `(principalId, audience, nonce)` to block the same nonce across multiple clients sharing one security principal. That can also make sense if policy demands it. **There is no single default scope right for every protocol**; choose consistently and test across key rotation and client aliases. Do not use `(keyId, nonce)` merely because it is easy to grab from headers if the goal is blocking nonce reuse across key versions of the same client.

### 11.2 Nonce TTL Depends on the Freshness Window, Not Key Cache TTL

If the server-accepted timestamp window is:

```text
serverNow - 300 <= signedTimestamp <= serverNow + 30
```

then a timestamp T can remain valid for **330 seconds** from the earliest acceptance edge when clocks are accurate. With each replica having up to ±5 seconds error and a 20-second safety margin, the illustrative conservative bound is:

```text
nonceTTL >= maxPastAge + maxFutureSkew
            + 2 * maxServerClockError + safetyMargin

         >= 300 + 30 + 2*5 + 20 = 360 seconds
```

This is not an absolute formula if storage loses data early, clocks jump significantly, or failover/eventual consistency occurs; in those cases, **fail-closed** and fix the infrastructure. A reserved nonce must not be automatically deleted after a 500/timeout if the request may have caused side effects.

### 11.3 Redis Atomic Reservation Example

```redis
SET hmac:nonce:client-map-v1:<hash-of-client-audience-nonce> 1 NX EX 360
```

This is **descriptive syntax**; `<hash-of-...>` must be replaced by a key deterministically built from the tuple of **client ID, audience, and nonce after authentication**. Use length-prefixed encoding or SHA-256 over the defined tuple to prevent delimiter collisions and bound key length.

- Reply `OK`: nonce unseen, just reserved.
- Reply key already exists: duplicate, reject replay.
- Timeout/unknown outcome: **fail-closed**, never treat nonce as fresh.
- Two independent Redis instances in two regions could both succeed in reserving; use a replay store with appropriate consistency/durability, or safe consistent routing.
- If a service reboot or Redis eviction drops nonces before the window expires, replays can slip through even when HMAC and key mapping are right.

### 11.4 Nonce Is Not Business Idempotency

Two attempts with distinct nonces N1 and N2, same key/client, and the same transfer payload:

```text
N1: HMAC pass, nonce fresh -> business process
N2: HMAC pass, nonce fresh -> business process again?
```

Anti-replay does not stop N2 because it is a new signed attempt. For endpoints with side effects, use a **signed or safely bound idempotency key**, durable idempotency state, request fingerprinting, and proper transactions/reconciliation. Never use an unsigned raw `X-Idempotency-Key` to decide to return a cached result to another client.

## 12. Mapping Caching, Consistency, and Handling Key Rotation

Mappings are commonly cached to reduce database/vault latency. However, **a stale key→client cache can cause identity errors**, potentially more dangerous than a simple HMAC mismatch.

### 12.1 Three Caches to Distinguish

| Cache | Key → value | Risk |
| --- | --- | --- |
| **Key metadata cache** | `keyId → clientId, secretRef, status, audience, version, revision` | Stale ACTIVE/old client binding after revoke/disable/transfer. |
| **Client metadata cache** | `clientId → principalId, ownerTenant, status, revision` | Still attaches old principal or enabled status after client is disabled. |
| **Secret cache** | `secretRef/revision → secret bytes/handle` | Secret exposure from memory/dumps; using old material after rotation/revocation. |

**Do not** use a cache keyed by `clientId` in place of exact `keyId` lookup, because one client owns multiple key versions. Caches should preserve immutable record identity and revision; never overwrite an old keyId's secret with a new secret upon rotation.

### 12.2 Protocol During Revoke/Disable

```text
12:00:00  key K ACTIVE, client C ENABLED
12:00:01  Security admin REVOKE K / DISABLE C
12:00:02  Replica A receives invalidation event
12:00:04  Replica B still caches ACTIVE
12:00:05  Attacker holding K signs new request to B
```

If B accepts because its cache still says ACTIVE, the system violates its revocation propagation contract. Required controls:

- Key/client revisions, invalidation, short-lived TTLs, or authoritative rechecks;
- A clear **revocation SLO**; when near-instant revocation is required, do not rely solely on long TTLs;
- Backend freshness errors must **fail-closed**, never falling back to a default client/secret;
- Multi-replica and failover tests immediately following revoke/disable;
- Avoid "temporarily reopening an old key" to accommodate slow-rotating clients.

### 12.3 Illustrative Key Rotation Lifecycle

| Stage | Key v6 | Key v7 | Client mapping |
| --- | --- | --- | --- |
| Before rotation | ACTIVE | Not yet issued | Entire system resolves `cli_checkout_42`. |
| Preparation | ACTIVE | Not-before future / staged | **Do not** change owner/client. |
| Cutover | VERIFY_ONLY (clear deadline) | ACTIVE | Both keys point to the same client/principal. |
| Grace expired | EXPIRED/REVOKED | ACTIVE | Never try v6 when request declares v7. |
| Suspected compromise | REVOKED immediately | May issue new v8 key | Revoke/invalidate across all replicas; audit. |

**A key version must not be a dynamic alias for "current secret for client."** If record `kid_checkout_v6` automatically points to secret v7 after rotation, a request using the old key ID could be interpreted under a different policy, breaking golden vectors and attribution. Each key ID must bind to immutable key material and owner; status/expiry updates follow the lifecycle.

### 12.4 Do Not Transfer Key Ownership via Direct Update

A client is transferred from tenant `t-42` to `t-52`. Keeping the secret already known to the old owner while updating `clientId` or principal mapping does not make the old owner forget the secret. Therefore, ownership transfer must be treated as a **security event**:

1. Determine old/new owner permissions through IAM and formal approval.
2. Revoke shared secrets that the old owner could potentially know.
3. Issue a new key ID and new secret for the new owner.
4. Update client/principal/tenant mapping with auditing and cache invalidation.
5. Verify actual resource permissions after the change; do not validate old requests under the new current mapping.
6. Never reuse revoked old key IDs.

## 13. Cross-Client, Cross-Tenant, and Confused Deputy Forms

### 13.1 Cross-Client Key Reuse

If two clients have different key IDs but **the exact same secret bytes**, client A can sign using B's key ID if it knows that ID, causing the server to attribute the request to B. Tests must verify:

- Provisioning generates independent secrets per key.
- Key ID and metadata are exact and immutable.
- HMAC signs `x-hmac-key-id`.
- Management endpoints never expose another client's raw secret.
- If duplicate/leaked secrets are detected, revoke and reissue rather than merely renaming the key ID.

### 13.2 Cross-Tenant Resource Request

```http
POST /v1/tenants/t-99/payments?mode=instant
X-HMAC-Key-Id: kid_checkout_v7
X-HMAC-Signature: <valid-HMAC-self-signed-by-t42-client>
```

A client belonging to `t-42` can **sign** a request targeting `t-99` because it holds its own secret. **A valid MAC is not permission on t-99.** Policy must be enforced, e.g.:

```text
authorize(
  principalId = service:merchant-42-checkout,
  action = createPayment,
  resourceTenant = t-99,
  resource = actualPaymentCollection
)
  -> DENY
```

Do not simply check raw `X-Tenant-Id` headers or URL prefixes and trust them blindly; controls must apply to the tenant/resource **actually used by the router and database**.

### 13.3 Gateway Self-Asserted Authenticated Client

It is dangerous if the backend trusts:

```http
X-Verified-Client-Id: cli_admin
X-Verified-Principal: admin
```

when an Internet client can send those headers directly. The gateway must **strip/overwrite** untrusted headers and pass the verified identity over a **trusted channel** (mTLS/identity-bearing signed context, authenticated/authorized service mesh, or equivalent) to the backend. The backend must still authorize the actual resource, never treating an arbitrary header as proof.

### 13.4 Cross-Audience / Cross-Environment

A key intended for `payments-api/staging` must not be usable to sign production requests by modifying `Host` or `X-Audience`. The server must enforce:

- `keyRecord.audience == serviceExpectedAudience`;
- Canonical bytes include the service-determined audience domain;
- Secret provisioning namespaces/permissions separate prod and staging;
- Gateway routing never forwards a request verified under audience A to backend B without a protective contract.

Even if two environments accidentally share a secret, **audience pinning** blocks cross-environment acceptance at the protocol level. Best practice remains **distinct secrets** across environments.

### 13.5 Header/Query Parser Differentials

Manifestations:

- Two `X-Key-Id` headers with different casing: ingress picks the first, downstream picks the last.
- `X-Client-Id` header and key ID declare two different clients.
- Key ID contains trailing whitespace, Unicode confusables, null bytes, `%2F`, or control characters.
- Proxy merges signed headers, decodes query strings, alters HTTP method, or canonicalizes paths differently.
- Backend routes to `/tenants/t-42` while the HMAC verifier sees a different raw target.

Reject out-of-format inputs, reject duplicates **before any framework picks one value**, sign raw targets/headers per contract, and keep router/security semantics aligned.

## 14. Governance Policy, Auditing, and Sensitive Data

### 14.1 What Should Be Logged

| Safe to record after applying data policy | Avoid logging or protect strictly |
| --- | --- |
| Correlation ID, endpoint, outcome class | Full `Authorization`/`X-HMAC-Signature` (replayable). |
| HMAC-verified client ID/key ID permitted for logging | Raw shared secret bytes, Base64/hex secrets, decrypted payloads. |
| Key/client revision, status category, audience | Full `secretRef` if it exposes vault structure/permissions. |
| Clock health, timestamp window error class | Raw body/query containing PII/tokens; expected MAC. |
| Aggregated nonce duplicate metrics | Raw full nonces in unconstrained logs; unbounded metric cardinality. |
| Key issuance/revocation actor and audit event | Admin provisioning tokens/one-time secret delivery links. |

**Do not use attacker-supplied raw key IDs as metric labels** (cardinality DoS). When correlating by key, separate **untrusted key lookup attempts** from **authenticated key usage** so you never falsely report "client A sent 10,000 requests" merely because an attacker knew A's key ID.

### 14.2 Mapping and Accountability Audits

A valid request should produce internal evidence:

```text
requestId
verifiedAt
keyId + keyRevision
clientId + clientRevision
principalId
audience
canonicalVersion
authentication outcome
nonce reservation outcome
authorization decision + actual resource
business operationId / idempotency reference (if any)
```

**Do not** log secrets or full MACs. Because key/client metadata evolves over time, audits should record revision/snapshot provenance for future investigation rather than joining against current state and assuming "the key belonged to today's client back then."

### 14.3 Incident Response for Mis-Mapping

1. Suspend/revoke affected credentials; disable affected clients if administrative compromise is suspected.
2. Ensure cache invalidation/recheck across all replicas, regions, and gateways.
3. Trace issuance, mapping revisions, `secretRef` access/audits, and requests whose MAC passed.
4. Determine whether **secret sharing** between clients or a parser/lookup bug occurred.
5. Verify authorization/resource checks and any side effects; for payments, reconcile per workflow.
6. Issue new secrets/keys with proper ownership; never "rename" old keys or wipe the nonce store.
7. Add constraints, regression tests, and monitoring to detect cross-client reuse.

## 15. Test Matrix for "Mapping Key to Client"

Tests should cover **registry + client directory + secret provider + verifier + replay + authorization**, not merely SQL lookup. For unit tests, use fake registries and `Clock.fixed`; integration tests need realistic transaction/cache/gateway backends and **test-only secrets**.

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| M01 | Key ID exists, key ACTIVE, client ENABLED, valid MAC, valid timestamp/nonce. | Binds exact authenticated client from registry, then checks permissions. |
| M02 | Request asserts real key ID with forged MAC. | No principal created even though lookup found client. |
| M03 | Key ID does not exist. | Generic authentication rejection, no secret fallback. |
| M04 | Key ID contains whitespace, CRLF, slash, or confusable Unicode. | Format rejected before DB/secret lookup. |
| M05 | `K1` and `k1` are two case-sensitive values. | Exact matching; never mistakenly lowercased. |
| M06 | Two `X-HMAC-Key-Id` headers with different casing. | Duplicate rejected at ingress. |
| M07 | Key ID unique constraint violated during provisioning. | DB rejects collision, never creates two owners. |
| M08 | Two keys v6/v7 for the same client during rotation. | Each ID selects its exact secret/version; same client principal. |
| M09 | Key v6 is VERIFY_ONLY and not yet expired. | Verifiable if policy allows; never automatically becomes "active for new signing." |
| M10 | Key v6 is REVOKED while signature is valid under old secret. | Authentication rejected. |
| M11 | Key is past `verifyUntil`. | Rejected at exact expiry boundary per contract. |
| M12 | Key has not reached `verifyNotBefore`. | Rejected. |
| M13 | Key row is ACTIVE while client is DISABLED. | Rejects all keys belonging to the client. |
| M14 | Client directory lacks `clientId` referenced by key record. | Fail-closed + integrity alert; never implicitly creates client. |
| M15 | Client `principalId` changes between lookup and accept. | Revision recheck rejects stale candidate/enforces right policy. |
| M16 | Key record updated to another client in stale cache. | Detects immutability/revision violation; refuses new mapping silently. |
| M17 | Old key ID deleted and reissued to a different client. | Constraints/tombstones block reuse. |
| M18 | Two distinct key refs share identical secret bytes across two clients. | Provisioning/tests detect and block; never assume IDs separate signers. |
| M19 | Client A uses B's key ID without knowing B's secret. | HMAC fails; never bound to B's principal. |
| M20 | A and B mistakenly issued identical secret, A knows B's key ID. | Security test detects impersonation risk, revokes/reissues. |
| M21 | Client sends `X-Client-Id=other-client` outside signed contract. | Claim not used to pick principal; rejected if header forbidden. |
| M22 | Client ID signed in another protocol disagrees with key record. | Rejected after mapping; never blindly trust signed claim. |
| M23 | Client in t-42 signs request targeting t-99 with valid MAC. | Authentication passes; authorization denies without grant. |
| M24 | Enabled client loses `createPayment` permission. | Authorization denies despite valid HMAC and key status. |
| M25 | Staging audience key metadata used on production endpoint. | Cross-audience rejected. |
| M26 | Client adds `X-HMAC-Algorithm=HmacSHA1`. | Never overrides server algorithm/version; policy rejects. |
| M27 | Key metadata `canonicalVersion` differs from CLIENT-MAP-V1. | Rejected; no fallback format attempts. |
| M28 | Key lookup timeout/outage. | Fail-closed; never treated as "not found, use default client." |
| M29 | Client directory timeout. | Fail-closed; never assume client enabled by default. |
| M30 | Secret provider timeout/decrypt permission denied. | Fail-closed; never use another key/client's secret. |
| M31 | KeyId used to construct arbitrary vault path. | Security review/test blocks path traversal/confused deputy. |
| M32 | Signer uses Base64 text of secret as raw HMAC key. | Golden vector catches mismatch against true bytes. |
| M33 | `x-hmac-key-id` altered after signing while keeping old signature. | MAC mismatch because keyId is in canonical string. |
| M34 | Raw URI/query/body altered after signing. | Digest/canonical MAC mismatch. |
| M35 | Gateway decodes `%2F` and routes differently from signed raw target. | Reject mismatch or verify at proper trust boundary; never authz wrong resource. |
| M36 | HTTP/2 `:path` translated to HTTP/1.1 raw path without preservation. | Interop test catches canonical mismatch. |
| M37 | Proxy allows client to send self-asserted `X-Verified-Principal`. | Strip/overwrite; backend trusts verified context only. |
| M38 | Timestamps -300s and +30s at policy boundaries. | Freshness passes if MAC, clock health, and key are valid. |
| M39 | Timestamps -301s or +31s. | Freshness rejected; nonce not reserved. |
| M40 | Identical valid HMAC request replayed. | Nonce already reserved → replay rejected, no side effect. |
| M41 | Same client uses two key versions with identical nonce. | Blocked under CLIENT-MAP-V1 `(clientId,audience,nonce)` scope. |
| M42 | Two independent clients in same tenant happen to use same nonce. | Namespaces separated per client; no cross-blocking. |
| M43 | Two independent regional nonce stores reserve the same nonce. | Test exposes double admission; requires consistency/routing. |
| M44 | Nonce TTL 300s with 300+30 window. | Test exposes premature expiry and replay risk. |
| M45 | Clock health failure or nonce store timeout. | Fail-closed; no principal bound or business work run. |
| M46 | Key REVOKED mid-stream during 500 MB body upload. | Recheck key currency before accept; never pass based on old timestamp. |
| M47 | Client DISABLED between lookup and HMAC completion. | Recheck client currency, reject. |
| M48 | Stale key metadata cache outlives revocation SLO. | Reject acceptance; test invalidation/freshness policy. |
| M49 | Client retries with fresh nonce for same business intent. | HMAC/replay can pass; separate idempotency prevents double effect. |
| M50 | Unsigned Idempotency-Key influences cached result. | Reject/protect under new contract; never leak results cross-client. |
| M51 | Key/client display name changes. | Key mapping/immutable IDs stay intact, audit revisions accurate. |
| M52 | Ownership transferred from t-42→t-52 while old owner knew secret. | Revoke/reissue keys; never reassign old key to new principal. |
| M53 | Key registry and client directory read inconsistent replicas. | Block stale/mismatched mapping or fail-closed. |
| M54 | Attacker sprays one million random key IDs to probe clients. | Rate limit, bounded negative cache, sanitized metrics/errors. |
| M55 | Golden vectors across Java/Go/Node with identical test secret/raw request. | 11-line canonical, raw HMAC/Base64, and client mapping outcomes agree. |
| M56 | HMAC passes while resource controller resolves a different resource than verifier. | Integration test rejects parser differential; authz checks actual route. |

### 15.1 Minimal Golden Vector

A rigorous fixture set needs:

```text
keyId                = kid_checkout_v7
keyRecord.clientId   = cli_checkout_42
client.principalId   = service:merchant-42-checkout
client.ownerTenantId = t-42
client.status        = ENABLED
key.status           = ACTIVE
audience             = payments-api/prod
algorithm            = HmacSHA256
canonicalVersion     = CLIENT-MAP-V1
secret               = exact_test_only_32_random_bytes
method               = POST
rawTarget            = /v1/tenants/t-42/payments?mode=instant
contentType          = application/json
timestamp            = 1767268800
nonce                = 7d46b2dd65d618a32ba74de99da88d80
body                 = UTF8(exact_json_without_final_newline)
canonical            = exact_11_lines_UTF8_LF_no_final_LF
expectedRawHmac      = HMAC_SHA256(secret, canonical)
signature            = base64_standard_padded(expectedRawHmac)

verifyResult         = AUTHENTICATED(clientId=cli_checkout_42)
authorizationResult  = evaluated separately for actual resource
```

Expressions like `exact_test_only...` and `HMAC_SHA256(...)` are **fixture descriptions**, not concrete computed MAC values. Real golden vectors must store **independently computed bytes/hex/Base64**; never share a single canonical builder helper between client and server and treat agreement as proof of interoperability.

### 15.2 Helpful Property-Based Tests for Mapping

In addition to static examples, verify these properties:

- **No unauthenticated principal:** for every input with a bad MAC, business code never sees an authenticated client.
- **One immutable owner per key:** for every issued key ID, record owner never changes over history; any owner update fails.
- **No cross-client secret reuse:** provisioning never reuses identical material across unrelated clients.
- **Exact lookup:** key IDs differing only in case/spacing/encoding never alias each other.
- **Revocation wins:** once a key/client is revoked/disabled at the security decision point, valid signatures do not pass.
- **Resource authz independent:** altering the requested tenant while keeping client identity never turns deny into allow.
- **Rotation continuity:** keys v6/v7 of the same client share client/replay identity but possess distinct cryptographic material.
- **No fail-open:** registry/vault/clock/nonce outages never yield an authenticated principal or side effects.

For mutation testing, deliberately alter `keyRecord.clientId`, `clientRecord.principalId`, `audience`, `secretRef`, and `keyId` and confirm at least one policy/MAC/revision check catches the invalid change.

## 16. Hands-On Scenario: Valid Key, Wrong Client Identified

A payment system has three partners: `cli_checkout_42`, `cli_reconcile_42`, and `cli_checkout_99`. Operations used a temporary lookup table:

```text
keyPrefix          currentClient      secretEnvVar
merchant-42        cli_checkout_42    HMAC_SHARED_42
merchant-99        cli_checkout_99    HMAC_SHARED_99
```

The server splits key ID `merchant-42:v7` at `:` to find the client. After rotation, the team creates two keys `merchant-42:v7` and `merchant-42:v8` pointing to the same `HMAC_SHARED_42` environment variable. Several services also share `HMAC_SHARED_42` with the reconciliation client. The API gateway copies `X-Client-Id` from the request verbatim into `X-Verified-Client-Id` for the backend.

During an incident, the reconciliation client holds `HMAC_SHARED_42` and knows key ID `merchant-42:v8`. That application signs a request with key ID `merchant-42:v8` to create a payment in tenant `t-99`. The gateway verifies the MAC successfully, binds the checkout client by prefix, and the backend trusts `X-Verified-Client-Id` without checking resource permissions. The system also caches client mappings for 30 minutes; an old key was revoked, but node B had not invalidated its cache.

### 16.1 Failure-by-Failure Analysis

1. **Prefix is not ownership proof.** `merchant-42` is a guessable/assertable string; only an exact trusted key record establishes the client.
2. **Secret reuse destroys cryptographic attribution.** If reconciliation knows checkout's secret, it can compute HMACs for checkout's key ID. There is no way to distinguish two parties holding the same secret via MAC alone; issue independent secrets and revoke shared material.
3. **Rotation must issue new material.** Changing key ID from v7 to v8 while keeping `HMAC_SHARED_42` is not meaningful secret rotation. A leaked old secret can still sign under the new ID if the server reuses bytes.
4. **Untrusted client ID header.** Sender-asserted `X-Client-Id` must never become authenticated identity; the gateway must derive it from the trusted mapping after MAC and strip/overwrite inbound headers from the Internet.
5. **Cross-tenant authorization missing.** Even if the checkout client genuinely produced a valid HMAC, that does not authorize payments on `t-99` without a grant. Authorize the actual tenant/resource.
6. **Stale cache prevents timely revocation.** Node B still accepts a revoked key; enforce revisions/invalidation/SLOs and fail-closed if metadata currency cannot be proven.
7. **Nonce/clock still required.** A valid MAC on a signed request does not stop replay; the nonce store must be atomic in the replay domain with TTL covering freshness.
8. **Misattributed audits:** Prefix mapping makes logs say checkout signed the request when reconciliation actually held the secret. Investigate issuance and shared material rather than trusting historical client labels blindly.
9. **Migration:** Create separate immutable key rows per client, fresh random secrets, a clear client directory/IAM for principals/grants, a versioned canonical contract, strict gateway parsing, and golden vectors.
10. **No "try every secret" hotfix.** Trying secrets across both clients to rescue requests only prolongs impersonation and obscures ownership.

### 16.2 Redesign Plan

```text
PHASE 1 — containment:
   revoke compromised/shared keys
   disable affected clients if policy requires
   invalidate all replicas/caches
   verify business effects + audit access

PHASE 2 — identity model:
   client directory with immutable clientId
   credential registry with immutable keyId -> clientId
   separate principal/ownerTenant/permission store
   key-status/client-status revisions

PHASE 3 — provisioning:
   CSPRNG fresh secret per key
   trusted secretRef per credential
   no secret sharing across unrelated clients
   secure delivery + short auditable rollout

PHASE 4 — HMAC verifier:
   exact key lookup -> candidate client
   server canonical + HMAC -> freshness + atomic nonce
   recheck key/client -> authenticated identity
   authorization on actual route/resource

PHASE 5 — integration:
   HTTP/1.1, HTTP/2 gateway, raw URI/query/body
   duplicate header, key rotation/revocation
   cross-client/cross-tenant attempt, side effects
   Redis failover/cache lag/key directory mismatch
```

### Self-Check Questions

1. How do `keyId` and `clientId` differ? Why does knowing a key ID not prove who the caller is?
2. Why does one client often need multiple key versions, yet one key must not belong to multiple clients?
3. If two clients share the same raw HMAC secret, can you tell which one computed a MAC? What are the consequences for auditing/authorization?
4. Why is `clientId = keyId.split(":")[0]` a security anti-pattern?
5. When may an `AuthenticatedClient` be constructed from a `Candidate`?
6. If a client sends `X-Client-Id` alongside a mismatching key ID, what should the verifier do?
7. Why is `ownerTenantId` not automatically permission on the requested resource tenant?
8. How does a SQL schema protect key ID uniqueness and ownership mapping?
9. Should a revoked key ID ever be reissued to a new client? Why?
10. Key is ACTIVE while client is DISABLED: how is a request with a valid HMAC handled?
11. Where should `secretRef` come from? Why not concatenate a raw key ID into a vault path?
12. May key metadata for staging audience verify in production?
13. Why must the canonical request include `x-hmac-key-id` even though the server already used the key ID for lookup?
14. Why avoid sequentially trying multiple secrets when a signature fails?
15. During v6→v7 rotation, should the nonce replay domain depend on key ID or client ID under this lesson's policy?
16. Why are nonce TTL and key metadata cache TTL two distinct policies?
17. A key is revoked mid-stream while reading a body: what must be rechecked before accepting?
18. A gateway verifies HMAC, yet the backend accepts `X-Verified-Client-Id` sent from the Internet: what is the risk?
19. If a principal is authorized on `t-42` but sends a signed request to `t-99`, which step rejects it?
20. Why can a request passing HMAC/time/nonce still cause a double payment on retry?
21. Which fields does a client↔server golden vector need to catch mapping bugs?
22. How would you simulate stale caches and cross-client secret reuse in integration tests?
23. Which audit signals determine which client owned a key at a past time without logging secrets?
24. When transferring ownership between tenants, why is merely updating `clientId`/`principalId` on the key row unsafe?

**Takeaway:** **Mapping a key to a client** is an identity decision grounded in a **trusted key registry**, never guessed from `keyId` or trusted from client-asserted headers. Design **each key ID to be unique, with immutable ownership and an independent secret**, allowing **one client to hold multiple key versions** during rotation while keeping `clientId`, `principalId`, and `ownerTenantId` distinct from permissions on the **actual resource**. The verifier constructs an authenticated client only after **valid HMAC, current key/client, valid timestamp, and atomically reserved nonce**; **authorization** evaluates action/tenant/resource separately. Caching, gateways, cross-client secret reuse, revocation, and multi-region replay are all boundaries that must be tested with realistic data and golden vectors.
