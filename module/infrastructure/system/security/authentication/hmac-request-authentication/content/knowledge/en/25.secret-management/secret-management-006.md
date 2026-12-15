# Secret Rotation: Rotating Secret Keys Used for HMAC HTTP Request Authentication

## 1. Why Must Shared Secrets Be Rotated?

When a client signs an HTTP request with **HMAC**, both client and server possess a **shared secret**. The client constructs a canonical request from method, URI, signed headers, and/or body, then computes the signature. The server retrieves the secret corresponding to the Key ID, recomputes the HMAC, and compares. If the secret leaks, an attacker can craft **new requests with valid HMACs** within that credential's permission scope. Timestamp, nonce, or HTTPS alone cannot remediate a stolen secret.

**Secret rotation** is the process of **issuing a new secret, transitioning clients to it, stopping acceptance of the old secret, and safely handling related state**. Rotation can happen on a schedule, during infrastructure/partner changes, or urgently after a key-leak incident.

The **Secret rotation** lesson belongs to the **Secret management** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module teaches designing HTTP request authentication using **HMAC with a shared secret** and a canonical request including method, URI, headers, or body per signing contract; verifying signatures, preventing replay via timestamp/nonce, managing key rotation, testing proxies/gateways, and distinguishing **authentication** from **authorization**. This lesson focuses on the **HMAC secret lifecycle** and how to transition without weakening request verification.

A real-world scenario:

```text
T0  Merchant A uses credential K1 to sign POST /v1/payments.
T1  Server wants to replace K1 with secret K2 without downtime.
T2  Server issues a new Key ID for K2, accepting both K1 and K2 temporarily.
T3  Client confirms cutover to signing with K2.
T4  Server stops accepting K1, even though HMAC with K1 remains mathematically valid.
```

If **the server swaps the secret immediately under the same Key ID** before clients update, valid requests fail en masse. If **the server keeps K1 forever to avoid errors**, rotation never actually reduces risk. A proper design requires **distinct Key IDs per credential**, explicit validity states, bounded overlap windows, and emergency revocation capability.

### What Secret Rotation Does and Does Not Solve

| Control | Helps solve | Does not solve by itself |
| --- | --- | --- |
| **Rotate secret** | Limits dependency window on old secret; terminates new signing with retired/revoked secret. | Replays under the new secret, compromise of the new credential, business authorization. |
| **New Key ID** | Selects exact matching secret; tracks which clients still use K1. | Not a secret key and proves no identity before MAC is verified. |
| **HMAC over canonical bytes** | Proves request matches secret and signed fields are unaltered. | Does not determine whether secret is revoked or request is fresh. |
| **Timestamp and nonce** | Bounds request age; blocks replays within window if nonce store is atomic. | Cannot block an attacker holding the secret from forging new requests with fresh nonces. |
| **Idempotency** | Prevents duplicate execution of a logical business operation across re-signed retries. | Does not replace HMAC, replay protection, or access control. |
| **Authorization** | Verifies the verified principal has permission on the action/resource. | Does not protect client-side or in-transit secret exposure. |

**Core principle:** a secret is valid only if **server-side credential policy permits it** at verification time. A mathematically valid HMAC under K1 **cannot “rescue” a revoked K1 credential**.

## 2. Terms That Must Be Distinguished

| Term | Meaning in HMAC request authentication |
| --- | --- |
| **Shared secret / key material** | Secret bytes used by both trusted endpoints as the HMAC key; typically issued from a CSPRNG or dedicated key provisioning system. |
| **Key ID / `kid`** | Public identifier of a credential record; used to locate the right secret and policy. |
| **Credential record** | Key ID, secret reference, principal, audience, allowed versions/routes, status, validity window, audit metadata. |
| **Verified principal** | Identity mapped from a verified credential; one principal may hold multiple Key IDs during rotation. |
| **Signature version** | Version of canonicalization/signing protocol; **distinct** from Key ID and secret generation. |
| **Activation / `notBefore`** | Earliest instant the server permits the credential to participate in authentication. |
| **Retirement / `acceptUntil`** | Instant when the server stops accepting the credential; should enforce consistent boundary semantics. |
| **Revocation** | Disabling a credential by policy, possibly urgently, regardless of any prior `acceptUntil`. |
| **Dual acceptance / overlap** | Finite period where the server accepts both K1 and K2 **according to the submitted Key ID**, never trying both secrets for one ID. |
| **Client cutover** | Client updates signer configuration to the new Key ID/secret and emits new requests with new signatures. |
| **Rewrap / re-encryption** | Changing the encryption key protecting secret data at rest; **not the same as** rotating the HMAC shared secret used by clients. |

### Key ID Is a Public Hint; Secrets Must Stay Confidential

For example:

```http
X-Key-Id: kid_newOpaqueCredentialId
X-Signature-Version: hmac-rotation-v1
X-Timestamp: 2026-11-28T10:00:00Z
X-Nonce: <fresh nonce>
X-Signature: <MAC over canonical request>
```

The client **never sends the shared secret**. The server uses the **exact Key ID** to look up the registered credential and its corresponding secret. Never do `SecretKeySpec(keyId.getBytes(...))`: IDs are not secrets. Never read the secret from an `X-Secret` header, a client-supplied URL, or a JSON body field.

### Secret Rotation Differs from Signature Algorithm Migration

Rotating K1 → K2 within signature profile `hmac-rotation-v1` replaces **key material and Key ID**. Switching from `HmacSHA256` to another algorithm/schema is a **signature version migration** with an independent contract. If changing both simultaneously, plan coordination and golden fixtures for every combination.

**Never fall back to HmacSHA1 or a legacy canonicalizer when the MAC with the designated secret mismatches.** Clients have no right to request arbitrary algorithms via a self-asserted `X-Algorithm` header; the server picks from an allowlist per credential and protocol version.

## 3. Threat Model and Objectives of Rotation

Scenarios to address:

1. **Secret leaked via logs, CI/CD, repositories, or memory dumps.** Attackers can mint new MACs; revoke affected credentials, inspect logs/history, and issue a different secret.
2. **Client loses a device or staff/partner departs.** Credentials must be revoked by principal and granted scope, not merely renaming the Key ID.
3. **Old secret active too long without replacement.** Enforce bounded lifetimes, inventory tracking, and controlled automation.
4. **Some verifier nodes have not received revocation state.** They might continue accepting K1; policy propagation itself is a security concern.
5. **Rollout misconfiguration:** client sends K2 before server has the record, or server retires K1 before all clients cut over.
6. **Replay, nonce store failure, gateway rewrite:** rotation does not replace HMAC verification, freshness, anti-replay, or request snapshot consistency.

Design goals:

- **Confidentiality:** secrets never leak through headers, logs, telemetry, exceptions, support tickets, build artifacts, or unprotected distribution channels.
- **Correctness:** server looks up **one** credential by Key ID, verifies status, audience, route, version, and MAC before establishing verified identity.
- **Controlled overlap:** during transition, both secrets are active only for the minimum necessary window with a firm deadline.
- **Emergency cutoff:** able to halt acceptance of the old credential immediately when compromise is suspected; prioritize safety even at the cost of disruption.
- **Auditability:** emit metrics by credential generation and events for provision/activate/cutover/revoke without logging raw secrets.
- **Recovery:** after deploy/secret-store errors, never fall back to a prohibited secret or disable authentication.

## 4. Phased Secret Rotation Workflow

```mermaid
flowchart TD
    A["Inventory K1 and consumers"] --> B["Provision K2 + new Key ID"]
    B --> C["Server registry loads K2, verifies ACL and scope"]
    C --> D["Dual-accept K1/K2 with deadline"]
    D --> E["Deliver K2 to client via protected channel"]
    E --> F["Client uses K2 to sign new attempts"]
    F --> G{"Metrics confirm K1 traffic near zero?"}
    G -->|No| H["Investigate un-migrated clients, do not extend indefinitely"]
    H --> G
    G -->|Yes| I["Retire/revoke K1 system-wide"]
    I --> J["Verify K1 rejected, K2 accepted"]
    J --> K["Clean up old secret per retention and audit policy"]
```

### Phase A — Inventory and Preparation

Identify all consumers using secret K1: client SDKs, batch jobs, webhook integrations, mobile apps, backend services, staging/production. Verify the credential's actual scope: principal, tenant, audience, routes, algorithm/profile, request lifetimes, retries, and idempotency.

Before issuing K2, prepare a **runbook**, overlap deadline, client support channel, alerting, and revocation authority. Any suspected secret leak must follow **emergency rotation**, never keeping a long overlap just to wait for every customer.

### Phase B — Issuing K2

The server/provisioning authority generates a shared secret K2 **independent** of K1, such as **32 random bytes from a CSPRNG** for the illustrative HmacSHA256 profile. Assign a **new Key ID** to K2 and record it in the credential registry:

```text
Credential A:
  keyId = kid_OLD
  secretRef = secrets/orders-api/credential-A
  principalId = merchant-a
  status = ACTIVE
  acceptUntil = cutoverDeadline

Credential B:
  keyId = kid_NEW
  secretRef = secrets/orders-api/credential-B
  principalId = merchant-a
  status = PREPARED -> ACTIVE
  notBefore = activationTime
```

`kid_OLD` and `kid_NEW` here are conceptual labels, **not valid Key IDs for a real production grammar**. In implementation, every ID must match the system's exact format (e.g., prefixed opaque Base64URL) and be unique in the registry.

Never derive `K2 = SHA-256(K1)` or generate secrets from Key ID/timestamps. Even though key derivation can be safe in purpose-built protocols, **the default for HMAC shared-secret rotation is issuing an independent new secret** to avoid cascading exposure if K1 leaks.

### Phase C — Server Accepts K2 Before Client Switches

Register K2, confirm every verifier can look up the new Key ID, validate active policy, and access the secret handle. Test signing/verifying a golden fixture with K2 **before** updating the client signer.

During dual acceptance, the server still verifies **one Key ID per request**:

```text
Request keyId=ID1 -> exact lookup ID1 -> HMAC with K1
Request keyId=ID2 -> exact lookup ID2 -> HMAC with K2

NEVER: request keyId=ID1 -> try K1, if wrong try K2
```

Accepting both K1 and K2 does not allow the verifier to skip signature version, timestamp, nonce, audience, or authorization checks.

### Phase D — Client Cutover to K2

The client updates **Key ID and secret as an atomic configuration pair**, avoiding pairing ID2 with secret K1. On each new HTTP attempt, it generates a fresh timestamp/nonce and computes the MAC with K2. If a logical payment is being retried, **the business idempotency key remains unchanged**, even though Key ID/secret/nonce/MAC changed.

When clients run multiple instances, perform a rolling rollout and ensure all instances obtain the valid credential. Never put multiple secrets into public logs/config snapshots; never tell clients to “disable TLS verification” to reach the provisioning service.

### Phase E — Retiring K1 and Verifying Revocation

At the deadline, or immediately upon compromise, transition K1 to **RETIRED/REVOKED**. New requests claiming ID1 must be rejected even if the HMAC with K1 is valid. Test ingress, verifier caches, secondary regions, and job workers.

Retain **audit metadata** per policy without retaining K1's secret unnecessarily. If old ciphertext must remain temporarily for controlled recovery, enforce strict ACLs, restricted access, and explicit retention; **never** let verifiers keep accepting a retired key merely because its data still sits in Vault.

## 5. Rotation Schedule Example and Time Boundaries

Suppose a partner schedules secret rotation for **2026-11-28**, UTC clock. Times are **illustrative only**, not mandatory for all services:

| UTC Time | Client signer | Server verifier | What to verify |
| --- | --- | --- | --- |
| Before 09:30 | K1 | K1 active | Inventory all consumers still using ID1. |
| 09:30 | K1 | K1 active, K2 prepared | K2 provisioned and tested with fixtures, not necessarily active yet. |
| 10:00 | K1 or K2 as client cuts over | K1/K2 active | Begin dual acceptance per policy. |
| 10:05–10:45 | Increasing K2 ratio | K1/K2 active | Track Key ID distribution and MAC failures; verify canary. |
| 10:45 | Target ~100% K2 | K1/K2 active | Check slow consumers, cron/batch jobs, circuit breakers, retries. |
| 11:00 | K2 | **K1 retired**, K2 active | Every ID1 request rejected after cutoff; verify propagation. |
| After 11:00 | K2 | Only K2 active | Audit, clean up K1 per policy, never reuse ID1. |

**The `acceptUntil` boundary in this lesson is exclusive:** at `now == acceptUntil`, the server **rejects** K1. The check should be `now.isBefore(acceptUntil)`, not `!now.isAfter(acceptUntil)`.

### In-Flight Requests When K1 Expires

```text
Client signs K1 at:   10:59:59Z
Server receives at:   11:00:01Z
acceptUntil(K1):      11:00:00Z
HMAC:                 May be valid
Timestamp:            Still fresh
Credential policy:    RETIRED -> reject
```

This is an intentional trade-off. If the product wants in-flight requests to finish, **set `acceptUntil` late enough** and verify the cutoff cluster-wide; never sneak in per-node fallbacks like “if HMAC matches, accept K1 for 5 extra minutes.”

For **compromise**, never grant a grace window just for convenience: the attacker can also sign with K1. Depending on risk, revoke immediately, force client migration to K2, or pause affected endpoints.

### Credential Validity vs. Request Timestamp

The server must check **at least three aspects**:

1. **Key validity at server verification time:** is K1 active, not revoked, with `notBefore <= now < acceptUntil`?
2. **Request freshness:** is the signed timestamp within `now - MAX_AGE` to `now + MAX_FUTURE_SKEW`?
3. **Replay:** was `(credentialId, nonce)` atomically claimed successfully?

Never take the client-declared timestamp as **proof the key is still active**: an attacker with revoked K1 could set a timestamp before the cutoff and re-sign if `now` wasn't checked. In this profile, **revocation/retirement is evaluated at verification time** and cannot be bypassed via an old timestamp within the window.

## 6. Secret Management: Storing and Distributing K2 Securely

Safe rotation starts before computing HMACs. A new secret **leaked through the pipeline** is a failed rotation.

### Provisioning Secrets and Identifiers

```text
provisioning authority
  |
  +-- generate CSPRNG key bytes: K2 (e.g., 32 bytes)
  +-- generate unique opaque Key ID: ID2
  +-- store protected secret under secretRef2
  +-- register (ID2, secretRef2, principal, scope, version, status)
  +-- distribute ID2 + K2 to the authorized client once
  +-- record non-secret audit event
```

**Never derive K2 from ID2** and never use predictable strings like `merchant-2026` as HMAC secrets. If a secret is transported as Base64, the client must **Base64-decode it into real bytes** before `Mac.init`; never pass the UTF-8 bytes of the Base64 string as the secret.

### Secret Manager, Vault, and KMS/HSM

| Storage | Proper usage | Risks to control |
| --- | --- | --- |
| **Secret manager / vault** | Store encrypted secrets, service/tenant ACLs, versions and audits; apps read via authorized identity. | Overly broad read access, apps logging secrets, long caches delaying revocation. |
| **KMS/HSM supporting HMAC operations** | Can compute/verify HMAC inside hardware/service without exporting raw keys if both sides have a valid provisioning protocol. | Not all KMS/HSMs allow **exporting the same shared secret** to clients; check contract, key import/export, and latency. |
| **Encrypted application config** | Acceptable with clear provisioning, rotation, and ACLs, never plaintext in repo. | Decryption key leak, env/config dumps, cross-environment rollout errors. |
| **Environment variable / mounted file** | Platform-specific delivery into process; requires short-lived access, file permissions, rollout, and redaction. | Env vars exposed via process introspection, crash reports, debugging, or misconfiguration; files accidentally backed up/logged. |
| **Client secure storage** | Store secret via OS keystore / secure enclave where appropriate; protected provisioning channel. | Extraction on compromised devices; mobile/public clients distributing secrets across many devices have distinct threat models. |

**Key distinction:** client and server HMAC secrets **must match** under the chosen protocol. A **non-exportable** symmetric HMAC key inside a server HSM cannot automatically become a shared secret on the client; design compatible key provisioning/import or choose a different auth model. Never wave the name “KMS” as proof that secret management is solved.

### Never Log Secrets at Any Hop

Avoid:

```text
DEBUG currentSecret=base64:...
ERROR Mac.init failed for keyId=... secretHex=...
CI log: exported HMAC_SECRET=...
curl -H 'X-Secret: ...'
```

**Controlled** fields safe to log: request ID, signature version, redacted/pseudonymized internal credential ID, rotation phase, error codes `UNKNOWN_KEY`/`REVOKED_KEY`/`BAD_MAC`, lookup latency, and retry metrics. Never log raw secrets, expected MACs, full supplied signatures, or sensitive bodies. Audit tracing, exception serialization, test fixtures, and support bundles — not only the application logger.

### Key Security Invariants of the Credential Store

- Registry enforces **unique exact Key IDs** with exact collation/casing; one ID never maps to multiple secrets.
- **Least-privilege secret read access** per service/identity; rotation operators do not automatically need plaintext read access to every secret.
- Secret references belong to **trusted credential metadata**, never constructing URLs/paths from unverified Key ID inputs.
- Never mutate raw secret bytes under an active ID without a migration protocol. Every new secret gets a new ID.
- Registry updates state **atomically** and propagates revocations to verifiers within a consistency window aligned with risk policy.
- If the secret store disconnects and the verifier cannot confirm key validity, **fail closed**; never fall back to revoked K1.
- Secrets may have multiple copies in Java/JCA provider memory; never promise `Arrays.fill(secret, (byte)0)` erases **every** copy; prioritize limiting access, scope, and lifetime.

## 7. Contract HMAC-ROTATION-V1 Binding Key ID to Canonical Request

To connect rotation to request verification, this lesson uses a **custom teaching profile**, not an automatic HTTP standard:

```http
POST /v1/payments?dryRun=false HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000
X-Key-Id: kid_AAAAAAAAAAAAAAAAAAAAAA
X-Signature-Version: hmac-rotation-v1
X-Timestamp: 2026-11-28T10:00:00Z
X-Nonce: AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
X-Signature: <64 lowercase hex characters>

{"paymentId":"P-42","amount":90000,"currency":"VND"}
```

`kid_A...A` and the all-`A` nonce are **syntactically valid placeholders**, never to be issued since they carry zero entropy. Real signers use server-issued credential Key IDs, fresh 24-byte CSPRNG nonces per HTTP attempt, and business IDs per contract.

### Exact Profile

| Component | `hmac-rotation-v1` rule |
| --- | --- |
| Method / target | Exact `POST`, raw target `/v1/payments?dryRun=false` in demo. |
| Audience | `https://api.example.test` from trusted routing config, never taken arbitrarily from caller-supplied `Host` or `X-Forwarded-Host`. |
| Content-Type | Single `application/json` field; UTF-8 JSON body, no `Content-Encoding` supported in demo. |
| Key ID | Exact one `X-Key-Id`; format `kid_` + unpadded Base64URL of 16 bytes, case-sensitive, exact lookup. |
| Version | Exact one `X-Signature-Version: hmac-rotation-v1`; server-chosen algorithm `HmacSHA256`. |
| Timestamp | Single UTC `YYYY-MM-DDTHH:mm:ssZ`, max age 300s, future skew 30s, both bounds inclusive. |
| Nonce | Single unpadded Base64URL nonce, 24 CSPRNG bytes → 32 ASCII chars, **fresh per attempt**. |
| Idempotency-Key | Lowercase UUID v4, signed in canonical; **kept constant for the logical payment** on retries, even after key rotation. |
| Signature | Single `X-Signature` as **64 lowercase hex** for 32-byte HMAC-SHA256; never sign the signature field itself. |
| Headers | All signed fields must appear exactly once, matched case-insensitively by name. |
| Body | SHA-256 over exact **body bytes after stripping transfer framing, before parsing/reformatting**; demo max 1 MiB. |
| Framing | Canonical lines joined by LF (`0A`), UTF-8, no trailing LF; signed header names lowercased. |

Canonical message **in exact line order**:

```text
HMAC-ROTATION-V1
POST
https://api.example.test
/v1/payments?dryRun=false
content-type:application/json
idempotency-key:550e8400-e29b-41d4-a716-446655440000
x-key-id:kid_AAAAAAAAAAAAAAAAAAAAAA
x-signature-version:hmac-rotation-v1
x-timestamp:2026-11-28T10:00:00Z
x-nonce:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
<lowercaseHex(SHA-256(bodyBytes))>
```

The last line is a **placeholder**, to be replaced by **64 hex chars of the actual digest**; do not include `<`/`>`. The client computes:

```text
secretBytes    = secret for ID2 (from protected client credential store)
bodyDigest     = SHA-256(bodyBytes)
canonicalBytes = UTF8(canonical request with bodyDigestHex)
signatureBytes = HMAC-SHA256(secretBytes, canonicalBytes)
signatureHex   = lowercaseHex(signatureBytes)
```

The server **receives no secret from the client**: it parses Key ID, looks up the exact valid credential record, fetches the secret for that exact ID, computes MAC over the **exact same canonical bytes**, and compares with a constant-length, non-short-circuit byte comparison (e.g., `MessageDigest.isEqual` over 32-byte MACs). Only then does it check freshness, atomic nonce claim, and authorization.

### Why Include Key ID in the Canonical Request?

K1 and K2 use **two different Key IDs**, and the same principal can be authenticated by either during overlap. If an attacker swaps `X-Key-Id` while keeping the MAC, the reconstructed canonical changes and the lookup selects a different secret → the request must fail. This prevents key confusion / credential swapping.

**Dual acceptance does not mean arbitrary dual-MAC trial:** a request declares **one** Key ID and must verify with **its exact matching secret**. Never run `for (secret : allSecrets) if (hmacMatches) accept`, as that destroys credential ID binding, scoping, status, and policy.

### Retries During Rotation

```text
Logical operation = payment P-42, idempotency key I1

Attempt A (before cutover):
  Key ID = ID1, secret K1, timestamp=T1, nonce=N1, signature=S1

Attempt B (after cutover):
  Key ID = ID2, secret K2, timestamp=T2, nonce=N2, signature=S2

Server:
  authenticates each attempt against its exact credential
  replay cache scoped by immutable credential ID + nonce
  business idempotency scoped by verified principal + operation + I1
```

If attempt A created the payment but the response was lost, attempt B **must not create a second payment** just because the Key ID changed. Business idempotency must bind to the **principal stable across rotation**; conversely, the HMAC nonce replay store may bind to the **immutable credential ID** per contract. These are two namespaces serving different purposes.

## 8. Java 17 Example: Provision, Dual-Accept, Retire, and Revoke

The example below is a **standalone Java 17 class**, `HmacSecretRotationDemo.java`. It demonstrates:

- **Server provisioning:** generates two opaque Key IDs and **two independent secrets** via `SecureRandom`; registers two credential records sharing the same verified principal.
- **Client signing:** keeps Key ID and secret as **a pair**, generates fresh nonce/timestamp, and signs the exact published canonical request.
- **Server verification:** parses single-valued headers, validates Key ID, looks up the **exact credential**, checks status/route/version, computes `HmacSHA256`, compares MAC bytes with `MessageDigest.isEqual`, verifies timestamp, and atomically claims the nonce.
- **Cutover:** before the deadline both K1 and K2 authenticate **their respective requests**; at and after `acceptUntil(K1)`, K1 is rejected even when its MAC is valid.
- **Revoke:** server immediately stops accepting the revoked Key ID; no fallback to other secrets.

**Limitation note:** the registry and nonce cache are **single-JVM simulations**, lacking durable credential storage, KMS, distributed nonce consistency, eviction policies, or revocation propagation. `Request` is a snapshot produced by a trusted HTTP adapter; production adapters must validate HTTP framing, duplicate signed headers before framework coalescing, route/authority, body transformations, and the provenance of forwarded metadata. Never use this sample in place of a production security implementation.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeParseException;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSecretRotationDemo {
    private static final String VERSION = "hmac-rotation-v1";
    private static final String AUDIENCE = "https://api.example.test";
    private static final String TARGET = "/v1/payments?dryRun=false";
    private static final String CONTENT_TYPE = "application/json";
    private static final HexFormat HEX = HexFormat.of();
    private static final Duration MAX_AGE = Duration.ofSeconds(300);
    private static final Duration FUTURE_SKEW = Duration.ofSeconds(30);
    private static final Duration NONCE_TTL = Duration.ofSeconds(360);
    private static final Set<String> REQUIRED = Set.of(
            "content-type", "idempotency-key", "x-key-id",
            "x-signature-version", "x-timestamp", "x-nonce",
            "x-signature");

    public record HeaderLine(String name, String value) {}

    public record Request(
            String method, String rawTarget, String trustedAudience,
            List<HeaderLine> headers, byte[] body) {
        public Request {
            headers = List.copyOf(
                    Objects.requireNonNull(headers, "headers"));
            body = body == null ? null : body.clone();
        }
        @Override public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    public record ClientCredential(String keyId, byte[] secret) {
        public ClientCredential {
            secret = secret == null ? null : secret.clone();
        }
        @Override public byte[] secret() {
            return secret == null ? null : secret.clone();
        }
    }

    // Server-side secret record; never return raw record to HTTP callers.
    public record Credential(
            String keyId, String immutableId, String principal,
            byte[] secret, String audience,
            Instant notBefore, Instant acceptUntil,
            boolean revoked, Set<String> allowedTargets,
            Set<String> allowedVersions) {
        public Credential {
            secret = secret == null ? null : secret.clone();
            allowedTargets = Set.copyOf(allowedTargets);
            allowedVersions = Set.copyOf(allowedVersions);
        }
        @Override public byte[] secret() {
            return secret == null ? null : secret.clone();
        }
        public Credential retiredAt(Instant deadline) {
            return new Credential(keyId, immutableId, principal,
                    secret, audience, notBefore, deadline, revoked,
                    allowedTargets, allowedVersions);
        }
        public Credential revokedCopy() {
            return new Credential(keyId, immutableId, principal,
                    secret, audience, notBefore, acceptUntil, true,
                    allowedTargets, allowedVersions);
        }
    }

    // Demo registry: atomic updates within one JVM.
    public static final class CredentialRegistry {
        private final ConcurrentHashMap<String, Credential> store =
                new ConcurrentHashMap<>();

        public ClientCredential provision(
                String principal, SecureRandom random,
                Instant notBefore, Instant acceptUntil) {
            Objects.requireNonNull(principal);
            Objects.requireNonNull(random);
            if (!notBefore.isBefore(acceptUntil)) {
                throw new IllegalArgumentException("Invalid lifetime");
            }
            for (int attempt = 0; attempt < 5; attempt++) {
                byte[] opaque = new byte[16];
                byte[] secret = new byte[32];
                random.nextBytes(opaque);
                random.nextBytes(secret); // Independent key material.
                String keyId = "kid_" + Base64.getUrlEncoder()
                        .withoutPadding().encodeToString(opaque);
                Credential record = new Credential(
                        keyId, keyId, principal, secret, AUDIENCE,
                        notBefore, acceptUntil, false,
                        Set.of(TARGET), Set.of(VERSION));
                if (store.putIfAbsent(keyId, record) == null) {
                    return new ClientCredential(keyId, secret);
                }
            }
            throw new IllegalStateException("Key ID collision");
        }

        public Credential findExact(String keyId) {
            return store.get(keyId);
        }

        public void retireAt(String keyId, Instant deadline) {
            store.computeIfPresent(keyId, (id, current) -> {
                if (!current.notBefore().isBefore(deadline)
                        || deadline.isAfter(current.acceptUntil())) {
                    throw new IllegalArgumentException(
                            "Retirement deadline invalid");
                }
                return current.retiredAt(deadline);
            });
        }

        public void revoke(String keyId) {
            store.computeIfPresent(
                    keyId, (id, current) -> current.revokedCopy());
        }
    }

    private record NonceKey(String credentialId, String nonce) {}

    public interface NonceStore {
        boolean claim(String credentialId, String nonce,
                Instant now, Duration ttl) throws NonceStoreException;
    }

    public static final class NonceStoreException extends Exception {
        public NonceStoreException(String message) {
            super(message);
        }
    }

    // In-memory atomic claim, NOT for multi-instance production.
    public static final class DemoNonceStore implements NonceStore {
        private final ConcurrentHashMap<NonceKey, Instant> used =
                new ConcurrentHashMap<>();

        @Override public boolean claim(
                String credentialId, String nonce, Instant now,
                Duration ttl) {
            NonceKey key = new NonceKey(credentialId, nonce);
            AtomicBoolean inserted = new AtomicBoolean(false);
            used.compute(key, (k, oldExpiry) -> {
                if (oldExpiry == null || !oldExpiry.isAfter(now)) {
                    inserted.set(true);
                    return now.plus(ttl);
                }
                return oldExpiry;
            });
            return inserted.get();
        }
    }

    public record Verified(
            String principal, String credentialId, byte[] body) {
        public Verified {
            body = body.clone();
        }
        @Override public byte[] body() {
            return body.clone();
        }
    }

    // Opaque Key ID: prefix + canonical unpadded Base64URL(16 bytes).
    private static boolean validKeyId(String candidate) {
        if (candidate == null
                || !candidate.matches("kid_[A-Za-z0-9_-]{22}")) {
            return false;
        }
        String encoded = candidate.substring(4);
        try {
            byte[] raw = Base64.getUrlDecoder().decode(encoded);
            return raw.length == 16
                    && encoded.equals(Base64.getUrlEncoder()
                            .withoutPadding().encodeToString(raw));
        } catch (IllegalArgumentException bad) {
            return false;
        }
    }

    private static boolean validNonce(String candidate) {
        if (candidate == null
                || !candidate.matches("[A-Za-z0-9_-]{32}")) {
            return false;
        }
        try {
            byte[] raw = Base64.getUrlDecoder().decode(candidate);
            return raw.length == 24
                    && candidate.equals(Base64.getUrlEncoder()
                            .withoutPadding().encodeToString(raw));
        } catch (IllegalArgumentException bad) {
            return false;
        }
    }

    private static String trimOws(String value) {
        int begin = 0;
        int end = value.length();
        while (begin < end && (value.charAt(begin) == ' '
                || value.charAt(begin) == '\t')) begin++;
        while (end > begin && (value.charAt(end - 1) == ' '
                || value.charAt(end - 1) == '\t')) end--;
        return value.substring(begin, end);
    }

    private static Map<String, String> readSignedHeaders(
            List<HeaderLine> rawLines) {
        Map<String, String> found = new HashMap<>();
        for (HeaderLine line : rawLines) {
            if (line == null || line.name() == null
                    || !line.name().matches("[A-Za-z0-9-]{1,128}")
                    || line.value() == null) {
                throw new IllegalArgumentException("Malformed header");
            }
            String name = line.name().toLowerCase(Locale.ROOT);
            // Sample does not support content transforms or unsigned headers.
            if (!REQUIRED.contains(name)
                    && !"host".equals(name)) {
                throw new IllegalArgumentException(
                        "Unsupported header: " + name);
            }
            String value = trimOws(line.value());
            for (int i = 0; i < value.length(); i++) {
                char c = value.charAt(i);
                if (c < 0x20 || c > 0x7e) {
                    throw new IllegalArgumentException(
                            "Unsafe header value");
                }
            }
            if (REQUIRED.contains(name)
                    && found.putIfAbsent(name, value) != null) {
                throw new IllegalArgumentException(
                        "Duplicate signed header: " + name);
            }
        }
        if (!found.keySet().equals(REQUIRED)) {
            throw new IllegalArgumentException(
                    "Missing signed header");
        }
        return Map.copyOf(found);
    }

    private static Instant parseTimestamp(String raw) {
        if (raw == null || !raw.matches(
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")) {
            throw new IllegalArgumentException("Bad UTC timestamp");
        }
        try {
            Instant value = Instant.parse(raw);
            if (value.getNano() != 0
                    || !value.toString().equals(raw)) {
                throw new IllegalArgumentException(
                        "Noncanonical UTC timestamp");
            }
            return value;
        } catch (DateTimeParseException bad) {
            throw new IllegalArgumentException(
                    "Invalid timestamp", bad);
        }
    }

    private static boolean validFields(Map<String, String> f) {
        return CONTENT_TYPE.equals(f.get("content-type"))
                && f.get("idempotency-key").matches(
                    "[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-"
                    + "[89ab][0-9a-f]{3}-[0-9a-f]{12}")
                && validKeyId(f.get("x-key-id"))
                && VERSION.equals(f.get("x-signature-version"))
                && validNonce(f.get("x-nonce"))
                && f.get("x-signature").matches("[0-9a-f]{64}");
    }

    private static byte[] canonicalBytes(
            Request r, Map<String, String> f)
            throws GeneralSecurityException {
        String bodySha256 = HEX.formatHex(
                MessageDigest.getInstance("SHA-256").digest(r.body()));
        String canonical = String.join("\n",
                "HMAC-ROTATION-V1",
                r.method(),
                AUDIENCE,
                r.rawTarget(),
                "content-type:" + f.get("content-type"),
                "idempotency-key:" + f.get("idempotency-key"),
                "x-key-id:" + f.get("x-key-id"),
                "x-signature-version:" + f.get("x-signature-version"),
                "x-timestamp:" + f.get("x-timestamp"),
                "x-nonce:" + f.get("x-nonce"),
                bodySha256);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmacSha256(
            byte[] secretBytes, byte[] canonical)
            throws GeneralSecurityException {
        // Fresh Mac instance per call; never share across threads.
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));
        return mac.doFinal(canonical);
    }

    // Client may only use provisioned keyId/secret pairs.
    public static Request sign(
            ClientCredential client, String idempotencyKey,
            byte[] serializedBody, Instant now, SecureRandom random)
            throws GeneralSecurityException {
        if (client == null || !validKeyId(client.keyId())
                || client.secret() == null
                || client.secret().length < 32
                || random == null || now == null
                || idempotencyKey == null
                || !idempotencyKey.matches(
                    "[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-"
                    + "[89ab][0-9a-f]{3}-[0-9a-f]{12}")
                || serializedBody == null
                || serializedBody.length == 0
                || serializedBody.length > 1_048_576) {
            throw new IllegalArgumentException("Invalid signer input");
        }
        byte[] nonceBytes = new byte[24];
        random.nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(nonceBytes);
        String timestamp = now.truncatedTo(
                ChronoUnit.SECONDS).toString();

        List<HeaderLine> fields = new ArrayList<>(List.of(
                new HeaderLine("Content-Type", CONTENT_TYPE),
                new HeaderLine("Idempotency-Key", idempotencyKey),
                new HeaderLine("X-Key-Id", client.keyId()),
                new HeaderLine("X-Signature-Version", VERSION),
                new HeaderLine("X-Timestamp", timestamp),
                new HeaderLine("X-Nonce", nonce)));
        Request unsigned = new Request(
                "POST", TARGET, AUDIENCE, fields, serializedBody);
        Map<String, String> inputs = Map.of(
                "content-type", CONTENT_TYPE,
                "idempotency-key", idempotencyKey,
                "x-key-id", client.keyId(),
                "x-signature-version", VERSION,
                "x-timestamp", timestamp,
                "x-nonce", nonce);
        String signatureHex = HEX.formatHex(hmacSha256(
                client.secret(), canonicalBytes(unsigned, inputs)));
        fields.add(new HeaderLine("X-Signature", signatureHex));
        return new Request(
                "POST", TARGET, AUDIENCE, fields, serializedBody);
    }

    // Server returns verified identity ONLY after MAC, key policy, and nonce.
    public static Optional<Verified> verify(
            Request r, CredentialRegistry registry,
            NonceStore nonces, Clock clock)
            throws GeneralSecurityException {
        if (r == null || registry == null
                || nonces == null || clock == null
                || r.method() == null || r.rawTarget() == null
                || r.trustedAudience() == null || r.body() == null) {
            return Optional.empty();
        }
        if (!"POST".equals(r.method())
                || !TARGET.equals(r.rawTarget())
                || !AUDIENCE.equals(r.trustedAudience())
                || r.body().length == 0
                || r.body().length > 1_048_576) {
            return Optional.empty();
        }

        final Map<String, String> f;
        final Instant issuedAt;
        try {
            f = readSignedHeaders(r.headers());
            if (!validFields(f)) return Optional.empty();
            issuedAt = parseTimestamp(f.get("x-timestamp"));
        } catch (IllegalArgumentException invalid) {
            return Optional.empty();
        }

        String keyId = f.get("x-key-id");
        Credential key = registry.findExact(keyId);
        Instant serverNow = clock.instant();

        // Important: credential state relies on SERVER NOW.
        // Never use client timestamp to resurrect a revoked key.
        if (key == null || key.revoked()
                || !keyId.equals(key.keyId())
                || key.immutableId() == null || key.principal() == null
                || !AUDIENCE.equals(key.audience())
                || serverNow.isBefore(key.notBefore())
                || !serverNow.isBefore(key.acceptUntil())
                || issuedAt.isBefore(key.notBefore())
                || !key.allowedTargets().contains(TARGET)
                || !key.allowedVersions().contains(VERSION)) {
            return Optional.empty();
        }
        byte[] secret = key.secret();
        if (secret == null || secret.length < 32) {
            return Optional.empty();
        }

        // Strict 64 lowercase hex -> 32 MAC bytes.
        byte[] supplied = HEX.parseHex(f.get("x-signature"));
        byte[] expected = hmacSha256(
                secret, canonicalBytes(r, f));
        if (expected.length != 32 || supplied.length != 32
                || !MessageDigest.isEqual(expected, supplied)) {
            return Optional.empty();
        }

        // Valid HMAC may still be too old or have a future timestamp.
        if (issuedAt.isBefore(serverNow.minus(MAX_AGE))
                || issuedAt.isAfter(serverNow.plus(FUTURE_SKEW))) {
            return Optional.empty();
        }

        try {
            if (!nonces.claim(key.immutableId(), f.get("x-nonce"),
                    serverNow, NONCE_TTL)) {
                return Optional.empty();
            }
        } catch (NonceStoreException unavailable) {
            // Unknown claim outcome: fail closed, never call handler.
            return Optional.empty();
        }
        return Optional.of(new Verified(
                key.principal(), key.immutableId(), r.body()));
    }

    private static Request replaceKeyId(
            Request original, String replacement) {
        List<HeaderLine> changed = new ArrayList<>();
        for (HeaderLine line : original.headers()) {
            if ("x-key-id".equalsIgnoreCase(line.name())) {
                changed.add(new HeaderLine(line.name(), replacement));
            } else {
                changed.add(line);
            }
        }
        return new Request(original.method(), original.rawTarget(),
                original.trustedAudience(), changed, original.body());
    }

    private static void require(
            boolean condition, String explanation) {
        if (!condition) throw new AssertionError(explanation);
    }

    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();
        CredentialRegistry registry = new CredentialRegistry();
        NonceStore nonces = new DemoNonceStore();

        Instant start = Instant.parse("2026-11-28T10:00:00Z");
        Instant retirement = Instant.parse("2026-11-28T11:00:00Z");
        String idempotencyKey =
                "550e8400-e29b-41d4-a716-446655440000";
        byte[] body = (
                "{\"paymentId\":\"P-42\",\"amount\":90000,"
                + "\"currency\":\"VND\"}")
                .getBytes(StandardCharsets.UTF_8);

        // Two independent credential records/secrets, same principal.
        ClientCredential k1 = registry.provision(
                "merchant-a", random,
                start.minus(Duration.ofHours(1)),
                retirement.plus(Duration.ofMinutes(30)));
        ClientCredential k2 = registry.provision(
                "merchant-a", random,
                start, start.plus(Duration.ofDays(1)));
        require(!k1.keyId().equals(k2.keyId()),
                "Rotation requires different Key IDs");

        // Planned cutoff: K1 no longer accepted from 11:00:00Z.
        registry.retireAt(k1.keyId(), retirement);

        Request r1 = sign(k1, idempotencyKey, body, start, random);
        Request r2 = sign(k2, idempotencyKey, body,
                start.plusSeconds(1), random);
        Clock duringOverlap = Clock.fixed(
                start.plusSeconds(2), ZoneOffset.UTC);

        Verified v1 = verify(r1, registry, nonces, duringOverlap)
                .orElseThrow();
        Verified v2 = verify(r2, registry, nonces, duringOverlap)
                .orElseThrow();
        require("merchant-a".equals(v1.principal())
                && v1.principal().equals(v2.principal()),
                "Both keys must map to the same principal");

        // Two attempts have two distinct nonces; replaying one verbatim
        // is still blocked by the replay cache.
        require(verify(r1, registry, nonces, duringOverlap)
                        .isEmpty(),
                "Duplicate signed request must be rejected");

        // Swap to another Key ID without re-signing: MAC must fail.
        Request swapped = replaceKeyId(r1, k2.keyId());
        require(verify(swapped, registry, nonces, duringOverlap)
                        .isEmpty(),
                "Changing signed Key ID without resign must fail");

        // Correct new Key ID but accidentally paired with old secret.
        Request mismatchedPair = sign(
                new ClientCredential(k2.keyId(), k1.secret()),
                idempotencyKey, body, start.plusSeconds(3), random);
        require(verify(mismatchedPair, registry, nonces,
                Clock.fixed(start.plusSeconds(3), ZoneOffset.UTC))
                .isEmpty(),
                "Mismatched keyId/secret pair must fail");

        // Two lines with same name (different case) must fail before lookup.
        List<HeaderLine> duplicateFields = new ArrayList<>(r2.headers());
        duplicateFields.add(
                new HeaderLine("x-key-id", k2.keyId()));
        Request duplicate = new Request(
                r2.method(), r2.rawTarget(), r2.trustedAudience(),
                duplicateFields, r2.body());
        require(verify(duplicate, registry, nonces, duringOverlap)
                        .isEmpty(),
                "Duplicate signed Key ID header must fail");

        // Exact retire boundary: K1 forbidden even when freshly signed,
        // while K2 works with fresh nonce if credential is not revoked.
        Instant afterRetirement = retirement.plusSeconds(1);
        Clock later = Clock.fixed(
                afterRetirement, ZoneOffset.UTC);
        Request oldAfterDeadline = sign(
                k1, idempotencyKey, body, afterRetirement, random);
        Request newAfterDeadline = sign(
                k2, idempotencyKey, body, afterRetirement, random);
        require(verify(oldAfterDeadline, registry, nonces, later)
                        .isEmpty(),
                "Retired K1 must be rejected even with correct MAC");
        require(verify(newAfterDeadline, registry, nonces, later)
                        .isPresent(),
                "Active K2 must still authenticate");

        // Emergency revoke K2: no credentials accepted anymore.
        registry.revoke(k2.keyId());
        Instant afterRevocation = afterRetirement.plusSeconds(1);
        Request revokedRequest = sign(
                k2, idempotencyKey, body, afterRevocation, random);
        require(verify(revokedRequest, registry, nonces,
                Clock.fixed(afterRevocation, ZoneOffset.UTC))
                .isEmpty(),
                "Revoked K2 must not authenticate");

        // Nonce store error: cannot treat nonce as unused.
        NonceStore unavailable = (id, nonce, now, ttl) -> {
            throw new NonceStoreException("Store unavailable");
        };
        // Test while server registry still has K1 active during overlap.
        Request validForOutage = sign(
                k1, idempotencyKey, body, start.plusSeconds(4), random);
        require(verify(validForOutage, registry, unavailable,
                Clock.fixed(start.plusSeconds(4), ZoneOffset.UTC))
                .isEmpty(),
                "Unavailable replay store must fail closed");

        System.out.println("Dual acceptance K1/K2: PASS");
        System.out.println("Replay and key swapping: REJECTED");
        System.out.println("Retired/revoked credentials: REJECTED");
        System.out.println("Nonce store error: FAIL CLOSED");
    }
}
```

### Reading the Example: What Does Rotation Change?

| Test line | Key ID / secret | Verification outcome |
| --- | --- | --- |
| Before cutoff, K1 active | ID1/K1 | Valid MAC, time/nonce pass → authenticated principal `merchant-a`. |
| Before cutoff, K2 active | ID2/K2 | Valid MAC, time/nonce pass → **same principal**. |
| Replay verbatim K1 request | ID1/K1, old nonce | **Replay rejected** even though HMAC is still valid. |
| Replace header ID1 with ID2, keep K1 MAC | ID2 with MAC from K1 | **MAC mismatch**, no fallback. |
| Use ID2 with secret K1 | ID2/K1 | **MAC mismatch**, client misconfigured credential pair. |
| Send duplicate `X-Key-Id` | Two field lines | Parser rejects before lookup. |
| After `acceptUntil(K1)` | ID1/K1 | **Credential rejected**, even if signer computes mathematically valid MAC. |
| K2 still active after cutoff | ID2/K2 | Authenticates if time/nonce/scope pass. |
| K2 revoked | ID2/K2 | **Credential rejected** even when MAC/time are valid. |
| Replay store unavailable | K1 active at check time | **Fail closed**, returns no verified identity. |

### How to Run the Sample and Limitations to Understand

Save the class in a Java 17 practice environment, then compile and run with your local Java tooling. This document provides self-contained code **requiring no libraries outside the JDK**; it does not replace integration tests against real HTTP servers, databases, and production Vaults.

The code uses `ConcurrentHashMap.compute` for nonces, sufficient to show **atomicity within a single JVM** but offering no guarantees across multiple nodes/regions. The in-memory credential registry also does not propagate revocation automatically: production needs an **authoritative registry/secret manager**, cache invalidation, or controlled epochs. If the nonce store loses data or evicts entries before TTL, previously accepted requests can be replayed while still within the freshness window.

In the demo, `CredentialRegistry.provision` returns key bytes in `ClientCredential` inside the same JVM to simulate a provisioning channel; **production must never return secrets from any unauthenticated endpoint or write them to logs**. Use a protected enrollment/distribution mechanism with separate access controls.

## 9. Planned Rotation, Rollback, and Emergency Rotation

There is no single “roll back to K1” procedure for every situation. You must distinguish **routine rollout errors** from **secret compromise**:

| Event | Sensible action | What must never be done |
| --- | --- | --- |
| K2 not yet registered in one region. | Pause client cutover; fix registry propagation, verify canary. | Let ID2 requests pass without a credential record. |
| Client just switched to K2 but paired ID2/K1 by mistake. | Fix signer config to ID2/K2; if K1 is still safe and active, may **temporarily roll back client to ID1/K1** within approved overlap. | Server tries K1 for requests claiming ID2. |
| K2 distribution broken; K1 still trusted and before cutoff. | Halt rollout, limit blast radius, time-bound rollback per runbook. | Extend K1 indefinitely or re-open a revoked key without risk sign-off. |
| K1 already retired on schedule, no signs of compromise. | Fix K2 / restore distribution per runbook; changing cutoff requires explicit policy decision and auditing. | Automatically accept all K1 requests merely because K2 errored. |
| **K1 suspected leaked**. | Revoke K1 quickly, block old requests, issue K2/K3 from independent source, investigate compromise scope. | Keep K1 active to avoid downtime or allow falling back to K1. |
| K2 also leaked during rollout. | Revoke K2, issue independent K3, consider pausing sensitive operations, rotate related permissions. | Reuse K2 or treat changing Key ID while keeping the same secret as rotation. |
| Credential registry/secret manager unavailable. | Fail closed, return service error per policy, trigger incident procedure. | Skip status checks, accept bad MACs, or fall back to a default secret. |

### Emergency Rotation: Secret Compromised

When K1 is compromised, **the overlap window must be shortened or eliminated**. Typical steps:

1. **Contain:** disable affected credentials in the authoritative registry; push updates to all nodes/regions per emergency revocation policy.
2. **Issue:** generate K2 from independent entropy inside an uncompromised trust boundary; if the provisioning source or issuer server was compromised, remediate the root cause before trusting K2.
3. **Distribute:** deliver the new Key ID and new secret over a protected channel to the authenticated client; instruct signer update.
4. **Detect:** inspect requests authenticated with K1 during the suspected exposure window, analyze event/nonce/operation IDs via safe logs, and check business effects.
5. **Verify cutoff:** actively send test requests with K1 and confirm rejection at every edge/region; verify K2 passes within scope.
6. **Reconcile:** audit related transactions/payments, tokens, credential caches, job queues, and business outcomes; never assume rotating keys undoes forged requests already processed.
7. **Recover controls:** rotate exposed permissions/ACLs, close leak paths, update scanners and runbooks; never reuse old IDs/secrets.

If an attacker already holds K1, they can mint **new timestamps, new nonces, and new HMACs**. The replay cache **cannot stop** such forgery while the key remains active. Authoritative revoked status must be enforced even when requests carry valid MACs inside the freshness window.

### Rollback Does Not Mean “Undo Revoke”

During a planned rotation without compromise, rolling a client back to K1 **is safe only while K1 remains permitted and uncompromised**. After an emergency revocation, re-enabling K1 is equivalent to **letting the attacker use the leaked secret again**. Runbooks must classify incidents and specify approval authority, never letting the system automatically re-enable revoked credentials on deployment errors.

## 10. Credential Caches and Enforcing Revocation Across Instances

In practice, verifiers may not call Vault/DB on every request. A `Key ID -> credential snapshot` cache lowers latency yet introduces a risk: one node keeps `active=true` after the center revoked the key.

```mermaid
sequenceDiagram
    participant O as Security operator
    participant R as Authoritative registry
    participant V1 as Verifier A
    participant V2 as Verifier B

    O->>R: Revoke credential ID1
    R-->>O: Recorded with version / epoch
    R->>V1: Push invalidate / new policy epoch
    Note over V2: May still hold K1 active in cache if not yet updated
    V1->>V1: K1 rejected
    V2->>R: Refresh / validate policy epoch
    R-->>V2: ID1 revoked
    V2->>V2: K1 rejected
```

One design stores a **credential state version/epoch** alongside Key ID, then:

- Uses a **controlled short cache TTL** when risk level permits.
- Supports **push invalidation** on revoke/retire with retries/acks and auditing.
- On sensitive endpoints, requires **authoritative checks** or tighter policy freshness for revocation state.
- If the cache cannot prove key state remains valid under committed policy, **fail closed** rather than trusting “last known good” indefinitely.
- Tests **partitioned regions, gateways holding old records, process restarts, long-lived connections, and clock drift**.

No single cache setting guarantees “instant global revocation” across arbitrary distributed networks without explicit consistency/availability trade-offs. Publish and monitor a **revoke propagation SLO**, define behavior when a region cannot reach the authority, and prioritize safety on sensitive operations.

### Replay Cache Across Rotation

In the illustrative profile, a replay cache key can look like:

```text
replay:v1:<immutable-credential-id>:<nonce>
```

It **excludes** timestamp, signature, or body digest: reusing the same nonce with another timestamp must still be blocked for that credential. A new credential K2/ID2 gets its own nonce namespace; that does not make it **a different business operation**. Business idempotency must use a stable principal/action/idempotency key for post-rotation retries.

Nonce TTL must cover **max age + future skew + margin**, e.g., `300 + 30 + 30 = 360s`. If entries evict before the request expires, replays can slip through. Retiring K1 must never trigger **flushing the entire replay cache** for active K2 or breaking cross-region consistency.

## 11. Gateway/Proxy: Where Does Verification Happen During Rotation?

A deployment can have multiple verification points:

```text
Client SDK -> CDN -> API gateway -> service mesh -> backend -> business handler
```

If **the gateway verifies**, the gateway itself must look up ID1/ID2, enforce active/revoked states, and claim nonces. After authentication, the gateway forwards **verified principal/credential scope/route** over a protected channel (e.g., mTLS) to the backend; the backend must block direct access and **never trust client-asserted `X-Verified-Principal` headers**.

If **the backend verifies**, the gateway must preserve `X-Key-Id`, signed timestamp/nonce, request target/body snapshot, and protect forwarded metadata. A proxy that mutates paths/queries, lowercases Key ID values, or reserializes JSON causes HMAC mismatches; that must **never** be “fixed” by trying other secrets until a MAC matches.

| Gateway bug during rotation | Consequence | Control |
| --- | --- | --- |
| Edge A knows ID2 while edge B lacks it. | K2 clients fail sporadically by region. | Stage ID2 at all verifiers before client cutover; canary per region. |
| Edge B keeps K1 active after revoke. | K1 requests may still be accepted. | Revoke invalidation + policy epoch/authoritative checks + regional negative tests. |
| Gateway strips `X-Key-Id`. | Backend cannot select credential. | Reject missing header; no default secret or scanning all keys. |
| Proxy merges two differently cased `X-Key-Id` headers. | Verifier/handler may read different IDs. | Reject duplicates at ingress while raw field lines are visible. |
| HTTP/2 sends lowercase `x-key-id`. | Case-sensitive header lookup misses ID. | Field names are case-insensitive; **values remain case-sensitive**. |
| CDN rewrites URI/query before verification. | Client/server canonicals differ; MAC fails. | Verify before rewrite or use a versioned logical canonical target and trusted metadata. |
| Proxy decompresses/reserializes body. | Body hash diverges or handler sees different bytes than signed. | Verify over the exact protected body snapshot per contract; no surprise transforms. |
| Gateway trusts caller-sent `X-Original-URI`. | Audience/target confusion, verifying wrong route. | Strip untrusted forwarded headers; trust only authenticated ingress metadata. |
| Cache serves private response pre-auth. | Sensitive results returned without checking Key ID/revoke/rights. | Disable unauthenticated cache hits; consider `Cache-Control: no-store` for sensitive responses. |
| Backend caches payments by Key ID rather than principal. | Post-rotation retry causes duplicate or leaks data. | Scope idempotency by verified principal and current authorization. |

### Never Use Untrusted `Host` to Select Secrets

If a credential is issued only for `payments.example.test`, the server must bind **audience from trusted routing** and credential policy. Never take an Internet caller's `X-Forwarded-Host` to steer lookups into another tenant's secret or bypass audience checks. Key ID is a **public lookup hint**, not a license to read across vaults or regions.

### Key Rotation and HTTP 401/403

- **Unknown/revoked/retired Key ID, invalid HMAC, invalid timestamp:** typically an authentication failure (e.g., `401` per API contract). When returning `401`, emit an appropriate `WWW-Authenticate` scheme/challenge.
- **Authenticated yet unauthorized to create payment:** authorization failure, typically `403` or an equivalent resource-hiding policy.
- **Credential store/nonce store cannot guarantee outcome:** service failure, typically `5xx` or equivalent policy, **never accepting the request**.
- **Malformed HTTP framing/signed headers:** ingress may return `400` before starting HMAC verification.

In public errors, avoid revealing “this Key ID exists,” “K1 was revoked at 10:42,” expected MACs, or secret source paths. Internal metrics may distinguish error codes and generations to guide safe rollouts.

## 12. Monitoring and Cutover Decision Criteria

A rotation may be deployed yet not truly **finished** if clients still send K1. Monitor:

| Metric / signal | Interpretation | Related decision |
| --- | --- | --- |
| `hmac_verified_by_credential_generation` | Successful HMAC requests by ID1/ID2 (pseudonymized IDs). | Shows fraction of traffic cut over to K2. |
| `hmac_unknown_key_total` | Client sent Key ID unknown to verifier. | Check rollout order and regions missing ID2. |
| `hmac_bad_mac_total` | ID lookup succeeded, MAC mismatched. | Check client pairing ID2 with K1, body/canonical mismatch, proxy rewrites. |
| `hmac_revoked_key_attempts_total` | Requests claiming K1 after revocation. | Identify lagging clients or abuse; never auto-re-enable K1. |
| `credential_state_version_lag` | Policy/key status sync lag across verifiers. | Assess compliance with revoke propagation SLO. |
| `secret_lookup_latency` / errors | Secret manager/KMS slow or unavailable. | Ensure capacity/cache plan and fail-closed incident handling. |
| `hmac_stale_timestamp_total` | Timestamps too old or in the future. | Check client clocks and retry SDKs; never widen time windows indefinitely. |
| `hmac_replay_detected_total` | Nonce reused. | Distinguish verbatim retries from malicious replays. |
| `payment_idempotency_reuse_total` | Retries of already-committed logical operations. | Verify post-rotation business consistency. |
| `rollout_client_acknowledgment` | Consumer confirmed switching to K2. | Pair with real metrics; never trust self-reports alone. |

**How to decide cutoff:** combine **actual K1 usage signals**, batch-job consumer schedules, in-flight request durations, signer errors, key-revoke propagation, and policy deadlines. Never rely solely on “99% of traffic uses K2”: **the remaining 1%** might be critical clients. Yet never leave K1 active forever because one consumer didn't upgrade.

In emergencies, **risk/security decisions** may prioritize immediate revocation even if some clients have not cut over. In planned rotations, publish a hard cutoff per SLA with advance notice and migration support, never letting individual nodes pick different deadlines.

### Audit Trail: What Should Be Recorded?

A control-plane rotation event can include:

```text
event_type         = CREDENTIAL_PROVISIONED | ACTIVATED |
                     CLIENT_CUTOVER | RETIRED | REVOKED
internal_cred_id   = stable server-side identifier
principal_id       = sanitized/authorized view
state_version      = monotonically increasing policy version
effective_at       = UTC instant
actor              = authorized operator / automation identity
approval_ticket    = reference if policy requires
reason_code        = SCHEDULED | COMPROMISE | ACCESS_CHANGE
result             = APPLIED | REJECTED | PARTIAL
```

Never write **raw secrets, KMS plaintext material, expected MACs, or full authentication headers** to audit logs. When compliance evidence is required, store **key generation metadata and policy change records** under appropriate access controls — never store the secret itself as “evidence.”

## 13. Golden Fixtures and Secret Rotation Test Matrix

The test suite should have at least two independent credential records:

```text
K1: keyId=ID1, secret=test-secret-1, principal=merchant-a
K2: keyId=ID2, secret=test-secret-2, principal=merchant-a

serverNow = fixed UTC Clock
keyStatus = active / retired / revoked / notBefore
canonicalBytes = known UTF-8 bytes per request
nonceStoreState = new / already-used / unavailable
expectedOutcome = authentication and business verdict
```

**`test-secret-1` and `test-secret-2` are labels**, not literal secrets for computing HMAC; real fixtures must use **fixed random byte arrays or non-sensitive test vectors**. Never put any production secret into golden fixtures.

| Test case | Expected |
| --- | --- |
| Only K1 active before K2 provisioned. | ID1/K1 authenticates; ID2 unknown → rejected. |
| K2 provisioned with `notBefore` in the future. | ID2/K2 rejected before activation time. |
| At `notBefore(K2)`, K2 active. | ID2/K2 passes status + HMAC when freshness/nonce pass. |
| Dual-accept K1/K2, each request matching its Key ID/secret. | Both authenticate **their respective requests**, same verified principal. |
| K2 issued, yet region B lacks updated registry. | Integration test catches ID2 lookup miss in B; block full cutover until ready. |
| Request declares ID2 while MAC computed with K1. | HMAC mismatch; **never try K1** to rescue request. |
| Request declares ID1 with K2 MAC. | HMAC mismatch; no fallback to K2. |
| Swap `X-Key-Id` from ID1 to ID2 keeping original signature. | HMAC mismatch because Key ID is signed and lookup secret differs. |
| Well-formed ID1 without registry record. | Exact lookup miss rejects; no default secret. |
| ID1 sent twice, as `X-Key-Id` and `x-key-id`. | Reject duplicate even if values match. |
| K1 valid HMAC at `10:59:59Z`, received before deadline. | K1 accepted if all other policies pass. |
| K1 valid HMAC and fresh timestamp, received at `11:00:00Z`. | **Reject retired** due to exclusive `acceptUntil`. |
| Request signed with K1 before cutoff, arriving after cutoff. | Reject by **server verification time**; never “revive” K1 via signed timestamp. |
| K1 emergency revoked; attacker signs fresh timestamp and nonce. | Reject credential status **before business handler** despite valid MAC. |
| K2 remains active after K1 retires. | K2 continues authenticating; zero-downtime rotation if properly rolled out. |
| K2 revoked while secret remains in Vault. | Reject K2; ciphertext presence does not mean credential active. |
| Client SDK caches new Key ID with old secret. | MAC mismatch; metrics surface pair misconfiguration. |
| Client SDK updates secret while still sending old Key ID. | MAC mismatch; never scan all secrets. |
| Key IDs differing only in case. | Exact/case-sensitive registry lookup; never lowercase values. |
| Base64-encoded secret; client uses UTF-8 text instead of decoding. | MAC mismatch; tests provisioning encoding. |
| Client signs K2 over canonical target/body rewritten by gateway. | HMAC mismatch; verify byte fixtures across proxy. |
| Valid HMAC with timestamp older than 300s. | Reject stale; K2 never bypasses freshness. |
| Valid HMAC with timestamp > 30s ahead of server. | Reject future skew; never accept “post-dated” requests. |
| Same signed request ID2/nonce N1 replayed. | Replay store rejects N1 even while K2 is active. |
| Nonce store fails while K2/MAC/timestamp are valid. | Fail closed; no payment created. |
| Two concurrent requests with same nonce hit two servers. | At most one atomic claim wins under published scope. |
| Replay cache evicts before TTL during overlap. | Test catches replay risk; local caches are insufficient. |
| K1/K2 share same nonce under distinct immutable credential IDs. | Each credential has its own replay namespace per contract; still generate fresh nonces per attempt. |
| Retry same logical payment I1 across K1 → K2. | Each attempt re-signed with fresh nonce; business idempotency stays keyed by verified principal/I1. |
| Client loses permission after K1→K2. | HMAC may PASS yet **authorization FAILS**; new Key ID confers no permissions. |
| K1 revoked at authority, edge B lacks update. | Test detects stale credential state; verify SLO/fail-closed. |
| Secret manager temporarily unavailable. | Never fall back to retired K1 or default secret; fail closed. |
| Planned rollback while K1 still active and uncompromised. | May revert signer to ID1/K1 per time-bounded runbook; verifier still looks up exact record. |
| Attempted rollback to K1 after compromise/revocation. | **Forbidden**; never re-enable compromised credential. |
| Logging middleware prints raw `secret` or expected MAC. | Security test/scan catches and requires redaction. |
| Client uses valid HMAC to access another merchant. | Authentication PASSES; authorization still denies. |

### Checking Validity Boundaries in Java

```java
import java.time.Instant;

Instant cutoff = Instant.parse("2026-11-28T11:00:00Z");
Instant before = cutoff.minusNanos(1);
Instant exactly = cutoff;
Instant after = cutoff.plusNanos(1);

assert before.isBefore(cutoff);   // credential may still be active
assert !exactly.isBefore(cutoff); // retired at exact deadline
assert !after.isBefore(cutoff);   // retired after deadline
```

These assertions only demonstrate **`acceptUntil` exclusive** boundary semantics. In practice, every HMAC test must use full byte fixtures and verified credential policies. If using Java `assert`, enable `-ea` or use JUnit; never treat an isolated timestamp comparison as a full-system test.

## 14. Hands-On Exercises

### Exercise A — Designing a Planned Rotation Runbook

You operate an API with 200 partners using K1 and need to migrate to K2. Describe the steps **inventory → provision → distribute → dual-accept → cutover → retire → audit**. Define:

- Who issues the new Key ID/secret and how is client identity verified?
- Who approves the deadline and maximum overlap duration?
- Which metrics confirm clients migrated; are batch jobs covered?
- If the deadline arrives before all clients cut over, what risk policy governs the decision?

### Exercise B — Mismatched Key ID / Secret Pair

A client holds `keyId=ID2` with `secret=K1` and signs a request with valid timestamp/nonce. Predict the verifier outcome:

```text
parse ID2 -> lookup record K2 -> HMAC(expected with K2)
client signature -> HMAC(K1)
```

Why must you never try K1, overwrite ID2 in the registry, or fall back to ID1 just to “boost success rate”?

### Exercise C — Retirement Cutoff and In-Flight Requests

Given `acceptUntil(K1)=11:00:00Z`, timestamp `10:59:59Z`, and request arrival at `11:00:01Z`. HMAC with K1 is valid and nonce is fresh. Explain why it is still rejected; if a grace window is desired, design an upfront published deadline rather than bypassing credential policy.

### Exercise D — K1 Compromised

A secret appears in a CI log. Draft a runbook covering **containment, secret rotation, revocation propagation, fraud/audit, client notification, and business reconciliation**. Explain why timestamp/nonce cannot stop an attacker holding active K1 from minting new requests, and why rolling back to K1 is forbidden after the incident.

### Exercise E — Gateway Verification Across Two Regions

Region A has received ID2 and the revocation of ID1; region B still holds a stale credential snapshot. Design a test sending **ID1/K1 and ID2/K2** to both regions, recording verdicts, and halting rollout when policy propagation lags.

### Exercise F — Retrying a Payment Across Rotation

A client calls payment I1 with K1, the server commits, yet the response times out. The client has rotated to K2. Present how to retry with **ID2/K2 and a new nonce/timestamp/signature while keeping idempotency key I1 and the business body**; explain why the server uses the **verified principal** to look up I1 rather than Key ID to recognize the existing operation.

### Exercise G — Distinguishing Re-Encryption from Secret Rotation

Infrastructure rotates the KMS key encrypting the database holding HMAC secrets **without changing K1's secret bytes**. Analyze: key-encryption-key rotation occurred, yet are HMAC requests still signed with **the exact same shared secret**? When must clients actually receive a new Key ID/secret?

## 15. Secret Rotation Implementation Checklist

- [ ] Maintain an **inventory** of all active credentials, consumers, principals, audiences, routes, and signature versions.
- [ ] Rotation issues an **independent new secret** from proper entropy, with a unique **new Key ID** and never reusing old IDs.
- [ ] Key ID is only a public lookup hint; secrets reside in an appropriate vault/secret manager/KMS with least-privilege ACLs and plaintext-free audits.
- [ ] Client provisioning channels are authenticated, encrypted, and access-controlled; never transmit secrets in logs, URLs, or support tickets.
- [ ] Clients update Key ID and secret **atomically as a pair**, preventing ID2/K1 or ID1/K2 mismatches.
- [ ] Server registers K2 at **every relevant verification point** before client cutover; verify K2 HMACs with canary/golden fixtures.
- [ ] Planned rotation enforces a **bounded overlap, deadline, ownership, and runbook**, never keeping K1 active indefinitely.
- [ ] Key validity uses **server UTC `now`** with `notBefore <= now < acceptUntil`; signed timestamps never resurrect revoked keys.
- [ ] Emergency rotation can **revoke K1 immediately**, never preserving a grace window merely to avoid disruption once a secret leaks.
- [ ] Revocation propagates and is verified across gateways/backends/regions/caches under explicit SLOs; store errors or untrusted states fail closed.
- [ ] HMAC verifier **looks up one exact credential by Key ID**, never trying all secrets on MAC failure or falling back to legacy algorithms.
- [ ] Key ID, signature version, method, target, trusted audience, timestamp, nonce, signed headers, and body digest are bound in the canonical request.
- [ ] MAC computed with `HmacSHA256` per contract using **properly decoded secret bytes** and fixed-length `MessageDigest.isEqual`.
- [ ] HTTP ingress blocks duplicate headers, malformed framing, value normalization, proxy rewrites, and out-of-contract body transforms.
- [ ] Timestamp freshness, CSPRNG nonces, and atomic replay claims are enforced **on every attempt**, including during dual acceptance.
- [ ] Nonce store uses `(immutableCredentialId, nonce)` scope with TTL covering max age + future skew + margin; no premature eviction.
- [ ] Business idempotency uses verified principal/action/idempotency key **stable across K1→K2**, preventing duplicate payments on retries.
- [ ] Authorization evaluates verified principal/current scopes; a new Key ID grants no extra resource permissions.
- [ ] Rollback procedures distinguish **planned rollout failures** from **compromise**; never auto-re-enable revoked K1 or fall back when K2 fails.
- [ ] Metrics track key generation, bad MACs, unknown/revoked keys, secret lookup latency, policy propagation, stale timestamps, nonce replays, and idempotency reuse.
- [ ] Secrets never appear in repositories, CI logs, traces, unprotected memory dumps, support bundles, or error responses; secret scanning/redaction active.
- [ ] Tests cover **K1 active, K2 prepared, dual acceptance, cutoff, revocation, region lag, crashes, store outages, gateway/HTTP versions, and business effects**.
- [ ] Verify resource/rate limits and HTTPS/TLS; secret rotation **does not replace authentication verification, replay protection, or authorization**.

## 16. Summary

**Secret rotation** is not as simple as swapping the contents of an `HMAC_SECRET` variable. It is a **stateful transition** between two credentials with distinct **Key IDs, shared secrets, validity windows, and policies**. The server should provision K2 before client cutover, accept K1/K2 by Key ID during a controlled overlap, then stop accepting K1 via explicit policy and verify revocation takes effect across every verifier.

For every HTTP attempt, the client still must sign **canonical method, URI, signed headers, body, Key ID, timestamp, and nonce** with the matching secret; the server looks up **one exact secret**, compares MACs, and validates freshness/replay. A payment retried across rotation uses a **new nonce/timestamp/MAC**, while preserving its business idempotency key to avoid duplicate side effects.

**Key takeaway:** **A new Key ID must point to a new secret; a valid HMAC is insufficient once a credential is retired or revoked.** Rotation must protect secret distribution, cache/registry propagation, deadlines, rollbacks, replay, and authorization. When an old secret leaks, **immediate revocation per risk policy** carries far greater security value than an extended overlap aimed solely at preserving request success rates.
