# HMAC and digital signatures

## 1. Why distinguish these two concepts?

In module **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION**, the client signs an HTTP request using **HMAC with a shared secret**. The server reconstructs the canonical request from method, URI, headers, and body per the signing contract, then checks the signature to authenticate the caller. The word "signature" appears in header names like `X-Signature` or in phrases like "HMAC signing," yet cryptographically, **HMAC is a *Message Authentication Code* (MAC)**, distinct from a **digital signature**.

The most important difference lies in **who holds the key and who can generate authentication proof**:

- **HMAC:** both the MAC creator and the MAC verifier know the **same symmetric secret**. Any party holding the secret can produce a valid MAC.
- **Digital signature:** the signer uses a **private key**, and the verifier uses the corresponding **public key**. A party holding only the public key can verify a signature yet cannot create a new valid signature, assuming secure algorithms and keys.

Both detect message tampering and authenticate the holder of the **corresponding key type**. Neither **encrypts the body**, replaces TLS, prevents replay automatically, or grants business permissions.

After this lesson, you can explain the trust models of both mechanisms, choose the right approach for client–server APIs, write basic Java signing/verification code, design a canonical request with timestamp/nonce, and evaluate key rotation, proxies/gateways, and authentication vs. authorization.

## 2. Two formulas, two key models

### 2.1. HMAC: symmetric

Given message `M` and secret `K`:

```text
tag = HMAC-SHA256(K, M)

Sender:   holds K -> computes tag
Receiver: holds K -> recomputes expectedTag
Result:   compares tag with expectedTag
```

HMAC is built on a cryptographic hash function in a keyed construction; HMAC-SHA256 uses SHA-256 internally. **HMAC is not simply `SHA256(secret || message)`**: never invent a concatenated hash formula to replace HMAC.

```mermaid
flowchart LR
    A["Client<br/>holds secret K"] -->|"M + HMAC(K,M)"| B["Server<br/>also holds secret K"]
    B --> V["Recompute HMAC(K,M)<br/>and compare"]
```

Because both client and server hold the secret, the server can **generate a tag itself** for any message. Thus a valid tag cannot serve as non-repudiation proof that **only the client** could have created the message. If the secret leaks to a third party, that party can also forge new requests and tags, even with valid timestamps/nonces.

### 2.2. Digital signature: asymmetric

Given key pair `(SK, PK)`:

```text
signature = Sign(privateKey = SK, message = M)

Signer:   keeps SK secret, generates signature
Verifier: holds PK properly bound to the subject
          Verify(PK, M, signature) -> true/false
```

```mermaid
flowchart LR
    A["Client<br/>holds private key SK"] -->|"M + Sign(SK,M)"| B["Server<br/>holds public key PK"]
    B --> V["Verify(PK,M,signature)"]
    P["Trusted public key store<br/>client ID -> key ID -> PK"] --> B
```

**Public keys can be shared**, yet that does not mean the server may trust any public key a caller self-submits. The server must know **which client that key is registered to**, whether its status is active, and its granted scope. If a request sends an arbitrary public key alongside a self-declared `X-Client-Id: admin`, simply succeeding on Verify **does not prove** the caller is admin.

Common digital signature examples: Ed25519, ECDSA, and RSA-PSS. The Java examples below use **Ed25519** because modern JDKs support it directly via `java.security.Signature`. Algorithms differ in key generation, parameters, and encoding; never swap them merely by renaming a header.

### 2.3. Side-by-side comparison

| Criterion | HMAC-SHA256 | Digital signature (e.g., Ed25519) |
| --- | --- | --- |
| Key type | **One shared secret** for both sides | **Private key** to sign, **public key** to verify |
| Who can create a tag/signature? | Any party knowing the shared secret | The party holding the corresponding private key |
| Who verifies? | A party knowing the secret | Any party with a **trusted public key properly bound to identity** |
| Key distribution | Must provision and protect the secret at **both client and verifier** | Must protect private key at signer; distribute and authenticate public-key mapping at verifier |
| Key exposure impact at verifier | Leaking the secret allows forging requests for that credential | Leaking the public key alone does not allow signing; leaking the private key remains dangerous |
| Message integrity | Yes, for **MAC-protected data** | Yes, for **signed data** |
| Body confidentiality | **No** | **No** |
| Replay protection | **Not built-in** | **Not built-in** |
| Evidence about signer | Confirms only that creator knows the shared secret; verifier can also create tags | Provides technical proof that the matching private key signed; identity and non-repudiation also rely on key governance, certification, device protection, and operational records |
| Computational cost | Typically low, suited for high-frequency internal requests | Signing/verification cost varies by algorithm; benchmark under real load |
| Verifier scaling | Each verifier holds the secret or calls a central verification service | Can distribute public keys to many verifiers without handing out private keys |
| Revocation | Revoke secret version across all verifiers; provision new secret over secure channel | Revoke public key/key ID mapping; client generates/provisions new key pair through trusted workflow |

**Do not equate "digital signature" with "signature in an HTTP header."** `X-Signature: ...` may hold an HMAC or a digital signature; you must inspect the **algorithm, key model, canonicalization contract, and verification flow** to know the actual security mechanism.

## 3. What is protected in an HTTP request?

In APIs, signing an arbitrary verbatim string can introduce vulnerabilities. You need a **canonical request**: a unique, consistent representation of the components affecting security and business behavior.

Suppose a request:

```http
POST /v1/orders?dryRun=false HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: key-2026-11
X-Auth-Alg: hmac-sha256
X-Timestamp: <unix-epoch-seconds>
X-Nonce: <unique-random-nonce>
X-Signature: <base64url-signature>

{"orderId":"ord-91","amount":250000}
```

**The lesson's illustrative signing contract** specifies:

1. Line 1: signing algorithm identifier from `X-Auth-Alg`, e.g., `hmac-sha256` or `ed25519`; never pick an algorithm blindly from unvalidated data.
2. Line 2: uppercase HTTP method, e.g., `POST`.
3. Line 3: raw URI path observed at the verification point prior to rewriting, e.g., `/v1/orders`.
4. Line 4: raw query string at the same point, e.g., `dryRun=false`; empty string if there is no query. This contract preserves order and percent-encoding.
5. Next lines: signed headers in fixed order, lowercase names, syntax-validated values: `content-type`, `x-client-id`, `x-key-id`, `x-timestamp`, `x-nonce`.
6. Final line: lowercase hex SHA-256 of the **exact body bytes** per contract (after HTTP transfer decoding, before middleware that alters content).
7. Join lines with LF (`\n`), no trailing LF; UTF-8 encode before passing into HMAC or the signing algorithm.

```text
hmac-sha256
POST
/v1/orders
dryRun=false
content-type:application/json
x-client-id:merchant-42
x-key-id:key-2026-11
x-timestamp:<unix-epoch-seconds>
x-nonce:<unique-random-nonce>
<sha256-hex-of-raw-body-bytes>
```

Switching to Ed25519 changes the first line to `ed25519`, and credential lookup retrieves the registered **public key**. The signature is computed over the same canonical structure, yet must use the exact algorithm **bound to the key ID in the credential store**. Never let a client declare an arbitrary algorithm and force the server to process the key differently.

**Note:** the above is an illustrative contract, not a universal standard format for all APIs. Before implementing, explicitly specify rules for duplicate/repeated headers, missing headers, casing, whitespace, duplicate query keys, control characters, percent-encoding, trailing slashes, dot segments in paths, empty bodies, multipart, charsets, and content-encoding. For undefined inputs, the safe choice is usually to **reject** rather than guess how to canonicalize.

A request tampered in an **unsigned** field can still pass HMAC/digital signature verification. For instance, if `dryRun=false` controls order persistence yet the query string is excluded from the canonical request, an attacker can alter the query without changing the signature. Neither HMAC nor digital signatures can compensate for a **signing contract missing critical fields**.

## 4. Crucial similarity: replay protection must be separate

Fundamentally, both HMAC and digital signatures confirm a message matches a key, without knowing **how many times the message has appeared**.

For example:

- An attacker captures a valid order-creation request along with its signature.
- One minute later, they resend the **verbatim request** without altering method, URI, body, or signature.
- HMAC or digital signature verification can still succeed, since every signed byte remains unchanged.

You must combine:

- **Signed timestamp:** bounds validity duration, e.g., server accepts skew within ±300 seconds. Server clocks must be reliable with an explicit clock-skew policy.
- **Signed nonce:** a sufficiently unpredictable, non-repeating value per client. Once the signature validates, the server *atomically claims the nonce* in a shared store, e.g., Redis `SET key value NX EX ttl`, rejecting subsequent claims. TTL must cover the entire window in which a request may be accepted, including skew.
- **Business idempotency:** an `orderId` or `Idempotency-Key` processed under an idempotent contract. It protects legitimate retries or race conditions at the business layer; it does not replace timestamp/nonce at the authentication layer.

```mermaid
flowchart TD
    A["Receive request"] --> B["Validate format and data limits"]
    B --> C["Look up trusted credential<br/>by client ID + key ID + algorithm"]
    C --> D{"Key active,<br/>owner and scheme match?"}
    D -- "No" --> X["Reject"]
    D -- "Yes" --> E["Build canonical request"]
    E --> F{"HMAC or digital signature valid?"}
    F -- "No" --> X
    F -- "Yes" --> G{"Timestamp within window?"}
    G -- "No" --> X
    G -- "Yes" --> H{"Nonce unused,<br/>atomic claim succeeded?"}
    H -- "No" --> X
    H -- "Yes" --> I["Build authenticated principal"]
    I --> J["Check authorization per resource"]
    J --> K["Idempotency and business execution"]
```

Never write a nonce to the store **before verifying the signature**: a caller without the key could send forged requests to consume the client's nonces. If the nonce store fails, sensitive endpoints should **fail-closed** rather than skipping replay checks.

Timestamp + nonce block anyone merely **copying an old request**, yet cannot stop an attacker **who has already obtained the HMAC secret or private key** from crafting new requests with valid timestamps/nonces. Key exposure requires **revoking the key version and issuing a new credential**.

## 5. Java 17: signing and verifying HMAC and Ed25519 on the same canonical bytes

The code below demonstrates the cryptographic primitives in Java 17. The HTTP protocol layer, raw URI/header validation, credential store, nonce TTL, authorization, and key rotation must be implemented alongside it before production use.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.Signature;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class RequestCrypto {
    private RequestCrypto() {}

    public record SignableRequest(
        String algorithm,
        String method,
        String rawPath,
        String rawQuery,
        String contentType,
        String clientId,
        String keyId,
        String timestamp,
        String nonce,
        byte[] body
    ) {}

    // Use only with requests validated and normalized per the signing contract.
    // rawQuery is an empty string when the URL has no query string.
    public static byte[] canonicalBytes(SignableRequest r)
            throws GeneralSecurityException {
        String bodyHash = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(r.body())
        );
        String canonical = String.join("\n",
            r.algorithm(),
            r.method(),
            r.rawPath(),
            r.rawQuery(),
            "content-type:" + r.contentType(),
            "x-client-id:" + r.clientId(),
            "x-key-id:" + r.keyId(),
            "x-timestamp:" + r.timestamp(),
            "x-nonce:" + r.nonce(),
            bodyHash
        );
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    // 1. HMAC: signer and verifier both know the secret.
    public static byte[] hmacSha256(byte[] sharedSecret, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(sharedSecret, "HmacSHA256"));
        return mac.doFinal(message);
    }

    public static boolean verifyHmac(
            byte[] sharedSecret, byte[] message, byte[] suppliedTag)
            throws GeneralSecurityException {
        if (suppliedTag == null || suppliedTag.length != 32) {
            return false;
        }
        byte[] expectedTag = hmacSha256(sharedSecret, message);
        return MessageDigest.isEqual(expectedTag, suppliedTag);
    }

    // 2. Digital signature: only the private-key holder can sign.
    public static byte[] signEd25519(PrivateKey privateKey, byte[] message)
            throws GeneralSecurityException {
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(privateKey);
        signer.update(message);
        return signer.sign();
    }

    public static boolean verifyEd25519(
            PublicKey publicKey, byte[] message, byte[] signature)
            throws GeneralSecurityException {
        if (signature == null) return false;
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(publicKey);
        verifier.update(message);
        return verifier.verify(signature);
    }

    // Demo credential creation only: provisioning secrets and private keys needs a secure channel.
    public static void demo() throws GeneralSecurityException {
        byte[] secret = new byte[32]; // 256 bits from a secure random source
        new SecureRandom().nextBytes(secret);

        KeyPair pair = KeyPairGenerator.getInstance("Ed25519")
                .generateKeyPair();

        byte[] message = "POST\n/v1/orders\n...".getBytes(
                StandardCharsets.UTF_8);

        byte[] hmacTag = hmacSha256(secret, message);
        boolean hmacOk = verifyHmac(secret, message, hmacTag);

        byte[] digitalSignature = signEd25519(pair.getPrivate(), message);
        boolean signatureOk = verifyEd25519(
                pair.getPublic(), message, digitalSignature);

        if (!hmacOk || !signatureOk) {
            throw new IllegalStateException("Crypto demo failed");
        }
    }
}
```

Key points when reading the code:

- Both signing paths receive the same `byte[] message`; these must be **identical canonical bytes** on both ends. Never parse JSON and re-serialize it unless the contract explicitly defines JSON canonicalization rules.
- HMAC server recomputes the tag from the **shared secret** and uses `MessageDigest.isEqual` for comparison. Never use `String.equals` for direct HMAC signature comparison when timing side channels can be avoided.
- Ed25519 uses `Signature.sign()` with the private key and `Signature.verify()` with the public key; the server needs no private key to verify. The provider checks cryptographic validity; the system must still verify **client/key ID, trusted public key, status, and permissions**.
- `demo()` only exercises the primitives on a sample message without verifying timestamp/nonce. Real applications must safely Base64url-decode, enforce size/format limits, check matching algorithm/key-type, and block replays before constructing a principal.
- HMAC secrets should be generated via CSPRNG and isolated per client/environment; private keys must stay confidential on the client and never be sent in requests. Public keys must be registered on the server through an authenticated channel.

A simple manual sanity check: create two copies of `message` differing by **exactly one byte**, then verify using the tag/signature of the first copy; both mechanisms must report **invalid** when signed content changes.

### 5.1. Signature transport header and algorithm selection

Example of encoding signature bytes into an HTTP header:

```java
import java.util.Base64;

String encoded = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(signatureBytes);

byte[] decoded = Base64.getUrlDecoder().decode(encoded);
```

Base64url padding rules must be consistent; signature and tag lengths vary by algorithm. In real applications, check maximum length, registered signing type, and standard Base64url format; never accept arbitrary algorithms chosen by the client.

**Prevent algorithm confusion:** for `(clientId, keyId)`, the credential store must specify `algorithm = HMAC-SHA256` with `secret bytes` **or** `algorithm = Ed25519` with `public key`. Upon receiving `X-Auth-Alg`, the verifier checks it against the credential's algorithm and only then runs the matching verification branch. The algorithm header should be bound into the canonical request as shown to prevent changing the meaning of a signed request.

## 6. Roles of each key, client, and server

### 6.1. HMAC for server-to-server APIs

Typical deployment model:

```text
Client merchant-42                   API Gateway / Service
------------------                   ---------------------
clientId = merchant-42      --->     look up (clientId, keyId)
keyId = k1                           check state / secret
shared secret K                      shared secret K
canonical request M         --->     reconstruct M independently
HMAC(K, M)                   --->     recompute HMAC(K, M)
                                     check timestamp + nonce
                                     create VerifiedPrincipal(merchant-42)
                                     authorize then execute
```

**Pros:** straightforward protocol, fast primitives, both sides only need to agree on secret and canonicalization. **Trade-off:** every verifier holding the secret can also generate MACs. If many gateways, services, or support tools hold the secret, the number of places needing secret protection grows.

Limit blast radius by issuing **distinct secrets per client and environment**, separating purpose and scope as needed, storing them in a secret manager, restricting read permissions, and keeping secrets out of logs/CI/repositories. If only a single gateway actually needs to verify, do not distribute the secret indiscriminately to every microservice.

### 6.2. Digital signatures when multiple parties need to verify

One client holds the private key; the gateway and multiple services receive the corresponding public key:

```text
Client merchant-42            Gateway           Audit verifier
------------------            -------           --------------
private key SK                 public key PK     public key PK
Sign(SK, M)                    Verify(PK, M)      Verify(PK, M)
                              key state         key state / provenance
```

This helps when multiple verifiers need to **verify** a message without gaining the **ability to sign** as the client. Still, the server must distribute the right client's public key and enforce key ID, revocation status, environment, validity, and algorithm policy. If the client's private key is compromised, an attacker can still sign; you must **revoke the key ID** and register a new key pair.

Digital signatures can support stronger auditing since verifiers lack the private key, yet they do not automatically establish legal proof of a human signer. Subject identity verification, private-key protection, logging, trusted timestamps, and key issuance/revocation procedures determine legal weight and non-repudiation.

### 6.3. Authentication is not authorization

Whether using HMAC or digital signatures, after successful verification the server only knows the request maps to a **registered credential**. It must still check whether the principal holds the scope and permission for the specific action/resource:

```text
Cryptographic verification PASS
    -> authenticated principal: merchant-42
    -> scopes: orders:create
    -> endpoint: POST /v1/orders
    -> resource owner matches?  yes/no
    -> business limits allowed? yes/no
    -> execute only if authorization PASS
```

A client with `orders:read` validly signing `POST /v1/orders` must be rejected with **403 Forbidden** for insufficient permissions. A request missing authentication proof, referencing a nonexistent/expired key, or carrying an invalid signature fails authentication (typically **401 Unauthorized**). Never let a service trust `X-Client-Id` or `X-Verified-Principal` attached by the caller prior to verification.

## 7. Key rotation and key compromise: operational differences

| Scenario | HMAC | Digital signature |
| --- | --- | --- |
| **Initial provisioning** | Generate a random secret and deliver to both client + verifier over a secure channel | Client generates key pair or receives private key via secure process; server registers public key linked to a trusted identity |
| **Routine rotation** | Generate new secret with new key ID; allow old key during a **defined** transition window if no compromise is suspected | Generate new key pair; register new public key; optionally allow old key during a defined transition window |
| **Emergency revocation** | Secret compromised: **disable old key across all verifiers**, stop accepting signatures from that secret | Private key compromised: **disable public-key record/key ID** across all verifiers; reject signatures made with old private key |
| **Key caching** | Secret cache and revoked status must update accurately | Public key cache and revoked status must update accurately |
| **Loss of key store access** | Sensitive endpoints should fail-closed if key state cannot be checked | Likewise, do not accept keys whose verification state cannot be confirmed |
| **Data requiring confidentiality** | Shared secret at both client and verifier | Private key at signer; public key need not be secret, yet ID/key mapping integrity is required |

Both key rotation schemes should have explicit states, such as `ISSUED → ACTIVE → DEPRECATED → RETIRED` for routine rotation, and `ACTIVE/DEPRECATED → REVOKED` immediately on suspected compromise. **Never grant a grace period for a credential known or suspected to be compromised.** Adding a new key while still accepting the old key means the attacker can keep authenticating.

For HMAC, key ID helps the server select the right secret, yet **is not the secret**. For digital signatures, key ID helps select the right public key; never "try all public keys" and assign permissions based on a self-declared `X-Client-Id`. For both, bind `clientId + keyId + algorithm + scope + environment + state` in a trusted credential store.

## 8. Gateways/proxies: a valid signature does not mean layers agree

A client application might sign:

```text
POST /public/v1/orders?dryRun=false
```

while the gateway rewrites so the backend receives:

```text
POST /v1/orders?dryRun=false
```

If the client signs the external raw path while the backend builds canonical strings from the internal path, **both HMAC and digital signatures fail** even with the right keys. Worse, if the verifier and business handler interpret URI/query/headers differently, a gap opens in **what was actually authenticated**.

Necessary measures:

1. Define the **verification point** and whether URI/body representations are taken before or after proxy transforms. A common pattern is verifying at ingress **before rewriting**, then forwarding the authenticated principal to the backend.
2. If the backend verifies, the gateway must forward the needed raw data over a **trusted internal mechanism** protected against forgery; never trust `X-Original-URI` or `X-Forwarded-*` set by external clients.
3. Reject duplicate/ambiguous signed headers, duplicate query parameters when disallowed by contract, inconsistent percent-encoding, arbitrary body re-serialization, and mismatched content-types across sides.
4. If the gateway forwards `X-Verified-Client` to downstream services, it must **strip any same-named header from external clients** before setting the verified value; the backend must accept it only from the gateway over an authenticated channel (e.g., mTLS or a verified internal assertion).
5. Decide **which layer owns the nonce store**. Never have the gateway claim a nonce and then the downstream service claim the same nonce again as if it were a fresh request; propagate authentication results across trust boundaries or design separate internal authentication layers.

TLS protects **confidentiality and integrity in transit** up to TLS termination. HMAC/digital signatures protect the fields in the canonical request. **Neither mechanism protects secrets/private keys printed to logs, leaked in source code, or extracted from a client device.**

## 9. Threat model: choosing based on goals

| Adversary / incident | Proper HMAC + TLS + nonce | Proper digital signature + TLS + nonce | Notes |
| --- | --- | --- | --- |
| Sniffing traffic outside HTTPS | TLS hides HTTP payload; HMAC checks integrity of signed fields | TLS hides HTTP payload; signature checks integrity of signed fields | Over plain HTTP, neither **encrypts** the body |
| Modifying signed body or URI without key | Old HMAC signature becomes invalid | Old digital signature becomes invalid | Applies only to data actually signed |
| Replaying signed request verbatim | Nonce/timestamp must block | Nonce/timestamp must block | Signing primitive does not prevent replay itself |
| Third party obtains HMAC shared secret | Can forge MACs for new requests | Not applicable if system uses digital signatures exclusively | Revoke compromised HMAC key |
| Verifier key store leaked | If shared secret leaks, client can be impersonated | If only public key leaks, new signatures cannot be forged | If verifier unnecessarily holds private keys, key-separation benefit is lost |
| Client private key leaked | Not applicable to pure HMAC | Attacker can forge new digital signatures | Revoke corresponding public key ID |
| Caller has valid credential but lacks permission | Requires authorization | Requires authorization | 401/403 per authn/authz result |
| Proxy rewrites contrary to signing contract | Verification fails or signed content is misinterpreted | Verification fails or signed content is misinterpreted | Test raw URI, headers, and body across every hop |

There is no blanket rule that "digital signatures are always better than HMAC." When an API communicates between a client and a tightly managed verifier, HMAC works well with simpler operations. When multiple parties must verify without gaining signing capability, a private/public key model fits better. Decide based on **threat model, key distribution, identity, operations, and legal requirements**, not raw algorithm speed alone.

## 10. Hands-on practice and test matrix

Set up a test HTTP API accepting both schemes **via two separate credentials**, such as `hmac-sha256` for `merchant-42` and `ed25519` for `merchant-73`. Never allow the same key ID to mix both schemes. Generate test data; never use production secrets or private keys.

Steps to perform:

1. Generate a secure 32-byte shared secret for HMAC and an Ed25519 key pair for digital signatures. Store secret/private key safely; give the server only the HMAC secret or the Ed25519 public key.
2. Build **one shared canonical request contract** and test cases containing method, path, query, signed headers, body hash, timestamp, and nonce.
3. Compute the MAC/digital signature per credential; send requests through HTTPS/gateway; verify and attach principal only after every check passes.
4. Exercise each mutation in the table; observe responses, logs, and nonce claims.
5. Verify authentication and authorization independently: a valid HMAC/signature must still be blocked if the principal lacks permissions.

| Test | Action | Expected result |
| --- | --- | --- |
| 1. Valid HMAC | Sign request with right shared secret and canonical bytes | Authentication succeeds if timestamp/nonce/key state are valid |
| 2. Valid Ed25519 | Sign with private key, verify with right public key | Authentication succeeds if timestamp/nonce/key state are valid |
| 3. Alter body bytes | Keep old tag/signature, change `amount` | Both reject |
| 4. Alter URI/query | Keep old tag/signature, change `dryRun` or path | Both reject |
| 5. Replay | Send identical valid request twice, optionally across instances | Second attempt rejected by nonce |
| 6. Expired timestamp | Sign request properly but timestamp outside window | Rejected as stale |
| 7. Concurrent nonce | Two requests with same client/nonce to two instances | At most one nonce claim succeeds |
| 8. Wrong HMAC secret | Sign with another client's secret | Rejected |
| 9. Wrong public key | Verify Ed25519 against a different public key | Rejected |
| 10. Algorithm confusion | Send `X-Auth-Alg: ed25519` for an HMAC-registered key or vice versa | Rejected before granting principal |
| 11. Revoked key | Sign with old secret/private key after revoking key ID | Rejected across all gateways/services |
| 12. Missing permission | Client signs properly but lacks order-creation scope | Authentication passes; authorization returns `403` |
| 13. Gateway rewrite | Alter path/query/headers between ingress and backend | Behavior aligns with published signing/verification point |
| 14. Duplicate signed header | Send two `X-Client-Id` or two `X-Key-Id` headers | Ambiguous input rejected |
| 15. Spoofed public key | Caller submits an unregistered public key claiming `merchant-42` | Never authenticated as `merchant-42` |
| 16. Secret/key in logs | Inspect access logs, traces, errors, and CI outputs | Neither shared secret nor private key appears |

### Scenario questions with answers

**Scenario A — Could the server sign on the client's behalf?**

An API uses HMAC-SHA256, where both client and server hold key `K`. During a dispute investigation, the server presents a valid MAC and asserts "only the client could have signed the request."

**Analysis:** That conclusion is unsupported. Because the server also knows `K`, it can generate an identical MAC. HMAC proves the message was produced by **a party knowing the secret**, not exclusively the client. With digital signatures, a verifier holding only the public key cannot sign using only that public key; even then, attribution depends on private-key protection and identity management.

**Scenario B — With digital signatures, can we drop the nonce?**

A webhook has a valid Ed25519 signature; the server verifies the right public key and unaltered content. An outsider captures a copy of the webhook and resends it.

**Analysis:** Ed25519 validates the signature for **that specific content**, not the delivery instance. You still need timestamp/nonce, event ID/idempotency, or suitable replay controls; successful Verify alone does not justify re-executing business logic.

**Scenario C — Is a self-submitted public key sufficient?**

A caller generates their own key pair and sends `X-Client-Id: finance-admin`, their public key, and a valid signature over the body. The backend verifies against the attached public key and grants admin privileges.

**Analysis:** This is a **key-to-identity binding failure**. Any caller can generate a key pair and sign with the matching private key. The server must look up a registered public key or trusted certificate bound to `finance-admin`, validating key ID and status; never grant a principal from a self-asserted public key.

**Scenario D — HMAC secret compromised while the nonce store works well?**

An attacker obtains `merchant-42`'s shared secret and crafts a fresh request each time with the current timestamp, a unique nonce, and a valid HMAC.

**Analysis:** Nonces block **replaying old requests**; they do not block newly forged requests signed with a compromised secret. You must revoke the secret and issue a new key, while auditing authorization, limits, and anomalous transactions.

## 11. Checklist before choosing HMAC vs. digital signatures

- [ ] Identify who signs, who verifies, who must keep keys secret, and how many verifiers exist.
- [ ] Distinguish **symmetric MAC** from **asymmetric digital signature**; never infer from the `X-Signature` header name.
- [ ] Define goals: integrity, caller authentication, transport confidentiality, replay protection, authorization, and audit evidence.
- [ ] Design a clear canonical request covering method, URI/query, selected headers, and body bytes; test proxy/gateway transformations.
- [ ] Bind client ID, key ID, algorithm, environment, scope, and key state in a trusted credential store.
- [ ] Use TLS, signed timestamp and nonce; claim nonce atomically after signature check; enforce business idempotency.
- [ ] HMAC secrets are provisioned and protected at both signer and verifier; Ed25519 private keys stay strictly at the signer, with public keys registered and bound to the right subject.
- [ ] Maintain routine rotation, emergency revocation on key exposure, and state synchronization across all verifiers.
- [ ] Services trust only authenticated principals; always verify authorization by action/resource post-authn.
- [ ] Test tampering of method/URI/headers/body, replay, stale cache, revoked keys, algorithm confusion, proxy rewrites, and secret-free logging.

**Core point:** Both HMAC and digital signatures provide a way to verify **a message bound to a key**, yet differ in signing capability: **HMAC uses the same secret to sign and verify; digital signatures use a private key to sign and a public key to verify**. In HTTP request authentication, either choice still requires consistent canonicalization, anti-replay timestamps/nonces, key rotation, and independent post-authentication authorization.
