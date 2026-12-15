# Key version in HMAC request authentication

## 1. What problem does key version solve?

In an HTTP request authentication system using HMAC, the client and server share a secret to compute and verify a signature over a **canonical request** according to the signing contract. The secret needs to be rotated periodically or when exposure is suspected. During the transition period, one client may still send requests using the old key while newer instances have already switched to the new key.

A **key version** is an identifier label for a specific generation of a key belonging to the same client or integration. It helps the server identify the **exact secret** to use for verifying a request and helps operations distinguish traffic using the old key from traffic using the new key. For example:

| Client | Key version | Actual secret | State | Role |
| --- | ---: | --- | --- | --- |
| partner-a | 3 | Dedicated secret K3 in secret manager | ACTIVE | Key currently in use before rotation |
| partner-a | 4 | Dedicated secret K4 in secret manager | ACTIVE | New key during the transition phase |
| partner-a | 2 | Old secret K2, no longer in use | RETIRED | Historical, rejected during authentication |

From this table, a request declaring `client = partner-a` and `version = 4` must be verified **only with K4**, and then K4 is checked to see if it is still valid. The server must not try all stored secrets sequentially to find a matching signature.

A key version **is not a secret**, must not be treated as a security factor, does not by itself provide cryptographic strength, and does not replace credential state checks. An HMAC signature is trusted only after the server reconstructs the exact canonical request, uses the correct key, validates freshness/replay, and completes the authentication decision.

## 2. Distinguishing easily confused version types

In an HMAC system, several fields bearing the name “version” may appear:

| Attribute | Example | Function |
| --- | --- | --- |
| **Key version** | 4 | Identifies the secret generation used for signing and verification |
| **Key ID** | partner-a-k4 | Identifies a specific credential; can substitute for the client + key version pair |
| **Canonical contract version** | HMAC-REQUEST-V1 | Defines the rules for constructing the canonical request, field ordering, and normalization |
| **HMAC algorithm** | HmacSHA256 | Identifies the MAC function; does not mean version = 256 |
| **Record revision / row version** | 12 | Prevents overwrites when two administrative tasks update metadata concurrently |
| **API version** | /v2/payments | Business interface version; does not determine which secret is used |

Key version and record revision must be kept separate: key version 4 may go through multiple metadata updates (ACTIVE → SUSPENDED → REVOKED), yet it remains the **same secret K4** and remains key version 4. Do not increment key version merely for changing state, renaming a display name, or updating an expiration date; increment key version when issuing a new secret generation.

Similarly, changing the key version does not by default change the canonical contract version. A system can verify both K3 and K4 under the same `HMAC-REQUEST-V1` contract. If the canonical request format itself changes, a separate compatibility and testing plan is required so canonicalization errors are not mistaken for rotation errors.

## 3. Two valid key identification models

### 3.1. A unique Key ID per generation

Each new secret has an immutable key ID, such as `partner-a-k3` or `partner-a-k4`. The request sends the key ID; the server looks up the exact credential. The `key_version` field in the registry mainly serves display, reconciliation, and rotation policy purposes. With this approach, the key ID alone is sufficient to identify the secret; if the request also sends a key version, **the two values must match the metadata**.

Advantage: single-step lookup; easy per-credential revocation. Note: **never reuse a key ID** for a different secret, even after the old secret is RETIRED.

### 3.2. A stable Client ID combined with a key version

The client sends two fields, for example:

~~~http
X-Client-Id: partner-a
X-Key-Version: 4
~~~

The server uses the composite lookup key **(client_id, key_version)**. For the same client, versions 3 and 4 point to two different secrets. This is the model used for illustration in the following sections.

Both models are valid if backed by an explicit contract. Do not treat key ID inconsistently—sometimes as a client ID and other times as a distinct credential. Once the protocol chooses an identifier scheme, the client, gateway, server, and registry must all share the same definition.

### Invariants to uphold

1. **A `(client_id, key_version)` pair maps to at most one secret across all history.** If a secret is leaked, issue a new version and never “swap the secret under the same version”.
2. **Each version has an independent secret with sufficient entropy**, generated using a cryptographic random source; never reuse an old secret or derive K4 by concatenating strings with K3.
3. Versions increase monotonically within the scope of a client and are never reused after deleting/canceling a record; incrementing the number does not make a key more secure, but keeps management unambiguous.
4. A higher version number **is not automatically the currently allowed version**. The server must check state, validity period, and concurrent allowance policy.
5. The client must specify the version explicitly when signing. The server retrieves only the secret of the requested version and never falls back automatically to another version.

## 4. Declaring key version in the request and canonical request

Suppose the `HMAC-REQUEST-V1` contract specifies that the client sends:

~~~http
POST /v1/transfers?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-a
X-Key-Version: 4
X-Timestamp: 2026-11-28T03:00:00Z
X-Nonce: 80696fe4-963b-41f8-8e08-e07fe2cccf74
X-Signature: <base64-of-hmac-sha256>

{"amount":125000}
~~~

This example uses a placeholder for the signature value for illustration, not a verifiable HMAC signature. The signing contract must define exactly how to build the canonical request, for example a UTF-8 string of lines in a fixed order:

~~~text
HMAC-REQUEST-V1
POST
/v1/transfers?currency=VND
partner-a
4
2026-11-28T03:00:00Z
80696fe4-963b-41f8-8e08-e07fe2cccf74
<sha256-hex-of-raw-body>
~~~

The value on the last line must be replaced with the actual SHA-256 digest of the body bytes; the content above is a **structural template**, not a complete signature vector. All parties must lock down rules for uppercase methods, query parameter encoding and ordering, slashes, Unicode characters, normalization, newlines, empty bodies, and proxy rewrites. Signed headers must have a consistent extraction rule; if duplicate headers or ambiguous values occur, apply normalization rules or reject according to the contract.

Formula:

\[
\text{signature} = \operatorname{Base64}\bigl(\operatorname{HMAC\mbox{-}SHA256}(K_4,\ \operatorname{UTF8}(\text{canonicalRequest}))\bigr)
\]

In the example, **both the client ID and key version are inside the canonical request** along with the timestamp, nonce, and body digest. Therefore, changing `X-Key-Version` from 4 to 3 alters the signed data. However, signature verification must still always use the secret identified by the **client ID + version pair of the request**; do not trust a header simply because it appears in the signed string.

If a gateway terminates TLS, routes, or rewrites paths before the server verifies, all parties must agree on where the canonical URI is taken from. Never blindly use caller-supplied forwarded headers to construct the canonical request. For any signed endpoint, changes to normalization rules must be compatibility-tested across client, gateway, and server.

### Avoiding ambiguous versions

Version needs a canonical representation. For example, require positive decimal integers with no plus sign, leading zeros, or whitespace:

| Header | Recommended handling |
| --- | --- |
| X-Key-Version: 4 | Syntactically valid |
| X-Key-Version: 04 | Reject, to prevent two representations of the same version |
| X-Key-Version: +4 | Reject |
| X-Key-Version: 4, 5 or multiple same-named headers | Reject due to ambiguity |
| Missing X-Key-Version | Reject under a contract requiring an explicit version |
| X-Key-Version: latest | Reject; the client must not ask the server to pick automatically |

String-based versions may be used instead of numbers, but still require unique rules for allowed characters, normalization, and immutability. Routing-sensitive key ID/version values should have length and format limits enforced before calling the registry.

## 5. Data model for multiple key versions

An HMAC registry should be able to store multiple versions for the same client simultaneously and manage each credential independently. PostgreSQL example:

~~~sql
CREATE TABLE hmac_key_versions (
    client_id       VARCHAR(128) NOT NULL,
    key_version     INTEGER NOT NULL CHECK (key_version > 0),
    secret_ref      VARCHAR(255) NOT NULL,
    lifecycle_state VARCHAR(16) NOT NULL
        CHECK (lifecycle_state IN
            ('PENDING', 'ACTIVE', 'SUSPENDED', 'RETIRED', 'REVOKED')),
    valid_from      TIMESTAMPTZ NOT NULL,
    expires_at      TIMESTAMPTZ NOT NULL,
    revoked_at      TIMESTAMPTZ,
    canonical_contract_version VARCHAR(32) NOT NULL,
    algorithm_id    VARCHAR(32) NOT NULL,
    row_version     BIGINT NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (client_id, key_version),
    CHECK (expires_at > valid_from)
);

CREATE INDEX hmac_key_versions_active_idx
    ON hmac_key_versions (client_id, lifecycle_state, expires_at);
~~~

Where:

- **secret_ref** points to a protected secret store; never put plaintext secrets into database rows or logs. Restrict read access to least privilege.
- **key_version** is the secret generation identifier; increment only when issuing a new key. Never update `key_version` on an existing record.
- **row_version** supports optimistic locking when changing state. Do not expose this field in place of `X-Key-Version`.
- **valid_from / expires_at** bound each version's validity window using server time.
- **canonical_contract_version / algorithm_id** record the signing contract and supported algorithm, which must be constrained by trusted configuration. Never accept an arbitrary algorithm value from the request and execute it.

This illustrative schema omits the client owner table, RBAC, audit logs, and event outbox. Issuance of new versions must be **serialized per client**, for example by locking the client row as the version allocation point within a transaction, or using controlled retries on primary key conflicts. Do not naively compute `MAX(key_version) + 1` and write across concurrent tasks, because two tasks could pick the same version. When policy allows at most two concurrently ACTIVE versions, the check and update must be executed atomically per client.

The registry must also retain version history or a non-decrementing counter so that deleting old rows never causes old versions to be reused.

## 6. Verification flow using the exact version

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / Verifier
    participant R as Key registry
    participant V as Secret manager
    participant N as Replay store
    C->>G: Request + clientId + version=4 + HMAC
    G->>R: Lookup (clientId, 4)
    R-->>G: Metadata K4, state, secretRef
    G->>G: Check validity of K4
    G->>V: Fetch secret for K4
    V-->>G: Secret K4
    G->>G: Canonicalize and verify HMAC with K4
    G->>G: Validate request timestamp
    G->>N: Register nonce by client/version (atomic)
    N-->>G: Fresh or duplicate nonce
    G->>G: Authenticate principal, then authorize
    G-->>C: Result
~~~

Standard flow:

1. Parse client ID and version in strict format; reject requests with duplicate headers or ambiguous values.
2. Look up the **single** record matching the exact `(client_id, key_version)`. Do not fetch the “latest version” when the client declared a different version.
3. Proceed only if the record is ACTIVE, `valid_from <= server time < expires_at`, and not revoked. Never trust client-supplied time to determine whether a key is still valid.
4. Retrieve the secret for that exact version, build the canonical request under the permitted contract, and compute the HMAC. Compare signatures of equal length using a timing-safe comparison function.
5. Check that the timestamp falls within the acceptance window. Record the nonce in the shared store via an **atomic insert-if-absent** operation after the signature has been verified, with a TTL covering the full window during which the request could be accepted.
6. Establish the authenticated principal and check authorization for the resource/action. A valid HMAC with an ACTIVE version **does not by itself grant additional permissions**.

**Do not try K4 → K3 → K2** when the signature with K4 fails. Such fallback masks client bugs, multiplies HMAC operations, makes revocation policies hard to enforce, and can allow retired secrets to be used. If an old key needs to be supported during a rotation window, have the client explicitly specify the old version **while it is still ACTIVE**; the server verifies that exact version.

### Java 17 sample: selecting only one key version

The following example assumes the framework has extracted the method and canonical URI according to a trusted contract, the body consists of the actual raw bytes, and there are no duplicate headers. It illustrates the decision to use the exact key version and verify the signature. The registry, secret manager, and replay store services must be implemented with appropriate access controls, timeouts, caching, and error handling.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class VersionedHmacVerifier {
    enum State { PENDING, ACTIVE, SUSPENDED, RETIRED, REVOKED }

    record Credential(
        String clientId,
        int keyVersion,
        String secretRef,
        State state,
        Instant validFrom,
        Instant expiresAt,
        boolean revoked
    ) {}

    record SignedRequest(
        String clientId,
        String keyVersionHeader,
        String method,
        String canonicalTarget,
        String timestampHeader,
        String nonceHeader,
        byte[] body,
        String signatureBase64
    ) {}

    interface KeyRegistry {
        Credential findExactly(String clientId, int version);
    }

    interface SecretManager {
        byte[] load(String secretRef);
    }

    // One function checking the signature; timestamp, nonce, and authorization
    // are handled in separate steps after the signature check succeeds.
    static boolean verifySignature(
        SignedRequest request,
        Instant serverNow,
        KeyRegistry registry,
        SecretManager secrets
    ) throws Exception {
        String rawVersion = request.keyVersionHeader();
        if (rawVersion == null || !rawVersion.matches("[1-9][0-9]{0,8}")) {
            return false;
        }

        int version = Integer.parseInt(rawVersion);
        Credential credential =
            registry.findExactly(request.clientId(), version);

        if (credential == null
                || !Objects.equals(credential.clientId(), request.clientId())
                || credential.keyVersion() != version
                || credential.state() != State.ACTIVE
                || credential.revoked()
                || serverNow.isBefore(credential.validFrom())
                || !serverNow.isBefore(credential.expiresAt())) {
            return false;
        }

        byte[] bodyDigest =
            MessageDigest.getInstance("SHA-256").digest(request.body());

        String canonical = String.join("\n",
            "HMAC-REQUEST-V1",
            request.method(),
            request.canonicalTarget(),
            request.clientId(),
            rawVersion,
            request.timestampHeader(),
            request.nonceHeader(),
            HexFormat.of().formatHex(bodyDigest)
        );

        byte[] secret = secrets.load(credential.secretRef());
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] expected = mac.doFinal(
            canonical.getBytes(StandardCharsets.UTF_8)
        );

        byte[] provided;
        try {
            provided = Base64.getDecoder().decode(request.signatureBase64());
        } catch (IllegalArgumentException invalidSignature) {
            return false;
        }
        return provided.length == expected.length
            && MessageDigest.isEqual(provided, expected);
    }
}
~~~

This snippet is intentionally scoped to **verifying the signature using the specified version**. A real system must validate method, canonical target, and headers on the original request (never taking caller-claimed “pre-canonicalized” fields), enforce body size limits, validate timestamp/nonce syntax, enforce replay protection, manage secret bytes safely, and map internal errors to standard responses. When the registry or secret manager cannot prove the credential is currently valid, a safe authentication policy must reject (fail closed).

If the registry is read from a cache, a status update/revocation mechanism with controlled freshness is required. Having `verifySignature` return true based on a stale ACTIVE snapshot does not prove the key is still allowed at the source of truth at that same moment.

## 7. Issuing a new version and transitioning safely

Suppose client `partner-a` is currently signing with K3 (version = 3) and needs to switch to K4 (version = 4).

| Phase | K3 | K4 | Action |
| --- | --- | --- | --- |
| Before rotation | ACTIVE | Does not exist yet | Accept only version 3 |
| Preparation | ACTIVE | PENDING | Generate new secret, store ref, distribute via secure channel |
| Activation | ACTIVE | ACTIVE | Server ready to accept both version 3 and version 4 |
| Gradual client cutover | ACTIVE | ACTIVE | Client begins signing with version 4, monitor remaining version 3 traffic |
| End of window | RETIRED | ACTIVE | Stop accepting version 3 |
| K3 exposure incident | REVOKED | ACTIVE if still safe | Revoke K3 immediately; do not wait for end date |

### Recommended rollout sequence

1. **Create K4 separately.** Allocate version 4 atomically, generate a secret with sufficient randomness from a CSPRNG, and store it in the secret manager. Record K4 as PENDING along with its relationship to K3. Never log the new secret into logs, issues, or monitoring systems.
2. **Sync verifiers first.** Ensure instances/gateways can look up version 4 and that the canonical request contract has been tested. Server-side key registration must complete before the client begins sending traffic with K4.
3. **Activate K4 and distribute the secret.** Deliver only over an authenticated, secure provisioning channel; confirm the client holds the right secret. Keep K3 ACTIVE for the approved overlap window.
4. **Migrate clients in batches.** Each request signs with the secret corresponding to the version declared in the header. Never sign with secret K3 while sending version 4, and never try to “auto-correct” the version after computing the signature.
5. **Observe request counts by version.** Identify which clients still send version 3, failure reasons, signature verification errors, and any out-of-sync instances. Set thresholds/exit criteria for ending the transition before moving K3 to RETIRED.
6. **Close K3's lifecycle.** Once exit criteria are met, stop accepting K3 and retain metadata/audit records according to retention policy. Destroy secret K3 from the store when appropriate under recovery and audit policies. If exposure is suspected, set REVOKED immediately without waiting for the transition window.

Versions **increase in allocation order**, while active usage may be non-contiguous: K4 may be issued defectively and REVOKED, followed by creating K5. Never rename K5 to K4 just to “keep numbers consecutive”.

### How far is rollback permitted?

During the transition, if K4 encounters a deployment issue and K3 is still ACTIVE, the client may revert to signing with K3 under an approved process. This is a rollback **only within the window where K3 is still trusted**.

Once K3 is REVOKED due to compromise or RETIRED under terminal-state policy, never reopen K3 just to work around a rollout bug. Issue K5 with a new secret and fix the client bug. State this rule explicitly in the operational runbook, because a “quick restore” using an old key can defeat the purpose of revocation.

## 8. Common mistakes when using key versions

### Mistake 1: New version header, but signed with the old secret

A client caches secret K3 while its config version has already switched to 4. The signature will fail if K3 and K4 are distinct as required. The server must log an internal error code sufficient for operations to investigate (e.g., `SIGNATURE_MISMATCH` for version 4), without exposing secrets or the state of other clients' versions.

### Mistake 2: Server picks “latest” instead of the version in the request

The server sees the latest version is 4 and uses K4 to verify even a request declaring version 3. As a result, unmigrated clients are unnecessarily rejected; if the server also falls back automatically, the system loses the ability to tell which key was used. Look up the exact `(client, version)` pair and trust only the HMAC result with that key.

### Mistake 3: Swapping the secret directly under an existing version

K3 is overwritten with a new secret while the version stays 3. Instances holding cached old secrets produce conflicting results; audit cannot determine which key generation signed a request. **Issuing K4** is the right operation; K3 keeps its immutable identity and history.

### Mistake 4: Version is signed, but a proxy alters canonical request components

The client signs target `/v1/transfers?currency=VND`, a proxy reorders query parameters or decodes the path, and the server builds different canonical bytes. This is a signing-contract issue across the gateway, not necessarily a key version issue. Test through the proxy with real URIs, queries, headers, and bodies before rotating.

### Mistake 5: Cache continues allowing an old version after revocation

The registry has REVOKED K3, but a gateway still holds ACTIVE in cache. If the system requires near-instant revocation, design versioned/revisioned invalidation, cap TTLs, and verify freshness on critical authentication paths. Do not let caches reinstate older states when events arrive out of order.

### Mistake 6: Allowing the client to choose a weaker algorithm per version

Key version selects a secret, not a signal to “accept whatever algorithm is written in the request”. The signing contract and allowed algorithms must come from server policy. Never support downgrades to a weak algorithm or skip signature checks when a version is not found.

### Mistake 7: Forgetting nonces while two versions are simultaneously ACTIVE

During the rotation window, requests signed with K3 and K4 both require timestamps/nonces. The nonce store should use a sufficiently distinct identifier (`client_id`, `key_version`, `nonce` or principal-scoped policy) with atomic operations across all verifiers. TTL must cover the replay acceptance window based on the timestamp. Record the nonce only after the signature verifies to limit attackers from pre-occupying a client's nonces.

## 9. Versioned logging, metrics, and operational controls

Key versions make transition progress clear, but also increase the metadata that must be protected. A useful dashboard can display:

| Metric | Meaning |
| --- | --- |
| Total successfully authenticated requests by key version | Whether clients have truly migrated to K4 |
| Requests with K3 past the transition deadline | Clients stuck on old versions or suspicious traffic |
| `SIGNATURE_MISMATCH` errors by key version | Wrong secret, version misconfiguration, or canonicalization divergence |
| Requests using REVOKED/RETIRED versions | Detecting use of keys after they lost validity |
| State sync latency and cache versions | Measuring the window during which a revoked key might still be accepted |
| Time remaining before `expires_at` of the ACTIVE version | Preparing the next rotation on time |

Do not put arbitrary high-cardinality client IDs/versions into global metric labels. Use bounded labels for high-level dashboards; per-client and per-version details belong in access-controlled security/audit logs with a defined retention policy. Never log secrets, HMAC key bytes, sensitive bodies, or signature headers.

An audit event for issuing a new version can include client ID, old/new versions, actor, timestamp, reason, ticket/correlation ID, before/after states, and metadata row version. Ensure registry mutations and notification events are reconcilable, e.g., via a transactional outbox.

Reporting that “all clients are on K4” must rely on **actual usage** data and account for log ingestion delay. Absence of K3 requests over a few minutes does not prove a daily batch job has updated; transition duration must cover the activity cycles of all supported clients.

## 10. Mandatory testing

| Scenario | Expected outcome |
| --- | --- |
| Request version 3, valid K3 signature, K3 ACTIVE | Authentication may succeed after timestamp/nonce and other checks pass |
| Request version 4, valid K4 signature, K4 ACTIVE | Same; uses K4 exclusively |
| Header version 4 but HMAC computed with K3 | Reject `SIGNATURE_MISMATCH` |
| Header version 03 | Reject due to non-canonical version representation |
| Non-existent or missing version header | Reject; do not probe other keys |
| Version 3 RETIRED, K3 signature still valid | Reject due to state |
| Version 3 REVOKED, `expires_at` not yet reached | Reject immediately per system freshness requirements |
| Version 4 ACTIVE but before `valid_from` | Reject |
| `ServerNow` equals `expires_at` of K4 | Reject; validity interval is half-open |
| Version 4 ACTIVE, valid HMAC, but nonce already used | Reject replay across all instances |
| Two tasks concurrently allocate version 5 | Only one succeeds with `(client, 5)`; the other retries or reports conflict |
| Revoke K3 and cache events arrive out of order | Never resurrect K3 on another node |
| Client sends version 4 through a URI-mutating proxy | Detect canonical request mismatch and handle per signing contract |
| Registry or secret manager unavailable | Fail closed; raise alert without trying other versions |

Distributed tests should also be added: while K3 and K4 are both ACTIVE, send parallel requests to multiple gateways/regions, then RETIRE or REVOKE K3 and measure the time until all nodes reject it. Specifically test slow clients, instances with different config versions, duplicate headers, overly large version numbers, strange characters, modified bodies, and clock skew.

**Distinguishing authentication from authorization:** after K4 is verified, the server only knows the request came from the principal owning K4 under the authentication policy. That principal must still be authorized for the transfer operation, data read, or specific resource. K4 being newer than K3 does not mean higher privileges.

## 11. Self-check exercise

A partner has K8 ACTIVE and K9 PENDING. The client has updated its config to `X-Key-Version: 9` but still holds secret K8 in memory. Gateway A has K9 metadata; gateway B only has a cached K8. Analyze:

1. Will a version 9 request signed with K8 be accepted at A? If B cannot find K9, how must it handle the request?
2. What rollout sequence avoids downtime when migrating from K8 to K9?
3. If K8 is exposed right before K9 is activated, may K8 continue to be used during an overlap phase?
4. What operational metrics indicate the client has truly switched to K9?

**Hints:** A must reject because K9 is not ACTIVE and the signature does not match secret K9; B must reject safely (fail closed) because version 9 is not found. Prepare the registry/verifiers, distribute secret K9, activate K9, and only then switch the client; keep K8 ACTIVE only while still trusted, and REVOKE immediately if K8 is compromised. Track succeeded/failed requests by version, accounting for infrequent clients and log lag.

Key version delivers value when it **immutably identifies a specific secret**, is explicitly transmitted and bound in the signing contract, is selected accurately during verification, and carries its own lifecycle state. In doing so, HMAC request authentication can rotate keys with a controlled compatibility window while still strictly enforcing credential expiration and revocation.
