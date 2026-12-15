# Multi-client

An HTTP API using **HMAC request authentication** may serve a single client, but in practice there are usually **multiple independent clients**: integration partners, microservices, devices, jobs, or applications across multiple tenants calling the same endpoint. In that case, the requirement is not only “verify that the HMAC is valid” but also ensure **the request is bound to the right client**, each client has its own secret and policy, and cannot borrow another client's identity/permissions/nonce.

The lesson **Multi-client** belongs to the **Multi-client** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module teaches how to design HTTP request authentication using HMAC with a shared secret and a **canonical request** consisting of method, URI, signed headers, or body according to a signing contract; as well as signature verification, replay protection with timestamps/nonces, key rotation management, proxy/gateway testing, and distinguishing **authentication** from **authorization**.

> **Core principle:** A request carrying a `keyId` only **proposes** that the server use a credential. The server looks up the **exact key ID** from a trusted registry, retrieves the secret and principal/tenant/audience bound to that record, computes the HMAC over the **canonical bytes of the actually received request**, and only then determines the caller. Do not use one shared secret for all clients when isolation is needed, do not let the client self-assert an effective principal, and do not fall back an unknown key ID to another client's secret.

## 1. Learning objectives

After this lesson, you can:

1. Explain the security requirements when scaling HMAC authentication from one client to multiple clients.
2. Distinguish **client**, **credential**, **key ID**, **shared secret**, **principal**, **tenant**, **audience**, **scope**, and **operation ID**.
3. Design a **many clients → many credentials** registry in which each key ID selects exactly one secret and one principal.
4. Build a shared HMAC-HTTP-V1 contract without forcing all clients to share the same key.
5. Analyze **cross-client impersonation**, **cross-tenant access**, **credential confusion**, **cross-service replay**, and independent key rotation.
6. Choose a replay namespace and atomic nonce store so requests across multiple verifiers/multiple clients do not leak isolation.
7. Implement a Java 17 signer/verifier using `javax.crypto.Mac`, `SecretKeySpec`, `SecureRandom`, and `MessageDigest.isEqual`.
8. Design per-client rate limits, caching, auditing, and credential lifecycles without using client-supplied labels as authority.
9. Test gateways/proxies, concurrent requests, malformed headers, rotation, and registry outages.
10. Distinguish HMAC client authentication from **tenant/resource authorization** and **business idempotency**.

## 2. From one client to multiple clients

In a single-client model, an application might store one secret in configuration:

~~~text
API verifier
  secret = K
  verify request MAC using K
~~~

This model is insufficient for multiple independent clients if the same secret is issued to all of them:

~~~text
Client A --- shared K ---+
Client B --- shared K ---+---> API
Client C --- shared K ---+
~~~

With a global shared K, anyone holding K has the ability to produce a valid HMAC just like the remaining clients. If one client is compromised, stopping acceptance of K can cause **all clients to stop working**. Moreover, the HMAC tag does not distinguish which party holding the secret generated the tag.

Desired model:

~~~mermaid
flowchart LR
    A[Client A, key A3, secret KA3] --> G[API gateway]
    B[Client B, key B1, secret KB1] --> G
    C[Client C, key C7, secret KC7] --> G
    G --> V[HMAC verifier cluster]
    V --> R[Trusted credential registry]
    V --> N[Shared nonce replay authority]
    V --> P[Authorization policy]
    P --> X[Business API]
~~~

**Each client has its own credential**, and may even have multiple keys for rotation. The API can use **the same signing contract**, but will compute the expected HMAC using the **secret selected by exact key ID**.

### 2.1. Mandatory design questions

- Does the system identify a client by application install, organization, partner, or workload identity?
- How many credentials may a client own? Is rotation overlap permitted?
- Is a secret shared between **two clients** or **two environments**?
- Is a key ID globally unique across the system or unique within a namespace?
- May a client call multiple services/audiences?
- Who assigns principal/tenant/scope? Can they change without changing the secret?
- Within what scope is nonce uniqueness enforced?
- How many gateways, pods, or regions receive requests concurrently?
- If the registry or nonce store is unavailable, how does the API fail closed?
- When one client is revoked, how do we ensure **the remaining clients are unaffected**?

## 3. Identity model: do not conflate client, key ID, and tenant

| Concept | Example | Meaning |
| --- | --- | --- |
| **Client** | `client-a-service` | Party integrating with the API |
| **Credential** | `client-a-k3` | A key version with its own status/lifecycle |
| **Key ID** | `client-a-k3` | Selector on the HTTP request; **untrusted** |
| **Shared secret** | Secret bytes of k3 | Material to compute HMAC; must not be logged |
| **Principal** | `partner-A-app` | Identity established after authentication |
| **Tenant** | `tenant-A` | Data/organization boundary |
| **Audience** | `orders-api` | Service the credential is permitted to use |
| **Scope** | `orders:create` | Action permitted by policy |
| **Nonce** | 16 random bytes | One-time request admission within scope |
| **Operation ID** | `order-create-42` | Business idempotency, not a nonce |

One client can have **multiple keys**:

~~~text
client-a-service
  keyId=client-a-k2  status=RETIRING
  keyId=client-a-k3  status=ACTIVE
~~~

And one tenant can have **multiple client applications**:

~~~text
tenant-A
  partner-A-webhook-consumer: key A3
  partner-A-payment-worker:   key A4
  partner-A-report-job:      key A5
~~~

Do not name a `keyId` such as `tenant-A-admin` and infer admin privileges by string parsing. A key ID is a selector string; **principal, tenant, scopes, and audience must come from the trusted credential record/policy**.

### 3.1. Key ID is a public selector, not proof of identity

An attacker may guess or observe `client-a-k3` and still be unable to compute a new HMAC without knowing secret KA3. However, if the server sees a valid ID and sets the security context before checking the MAC, the attacker can impersonate principal A.

**Do not establish an authenticated principal from the key ID alone.**

### 3.2. Credential and principal are not necessarily 1:1

Rotation may cause two credentials k2/k3 to both map to principal A during a short overlap. During verification, each ID must still select **its own exact secret/version**, without trying all keys of the principal.

## 4. Threat model for multi-client HMAC

In a sound design, an attacker is a party that can:

- Send HTTP requests to the endpoint.
- Self-assert key ID, timestamp, nonce, route, headers, and body.
- Possess the **valid secret of client B itself**.
- Know client A's key ID but **not** know secret KA.
- Observe logs or old signed requests if a boundary is exposed.
- Exploit gateway rewrites, duplicate headers, parser differentials, or faulty caches.

Defense goals:

1. B can only sign requests under **identity B**; B cannot pick A's key ID and use secret B.
2. Clients A and B do not share key material without a specific governance reason.
3. Compromise of secret B does not compromise/escalate credential A.
4. The same nonce from A and B may exist in separate namespaces **if the protocol defines it that way**, but duplicate nonces under the same credential must be blocked.
5. A valid HMAC from B **does not** grant access to tenant A's resources.
6. A revoked key must be rejected even if the attacker knows the secret and generates a fresh timestamp/nonce.
7. The same secret must not allow cross-service requests outside the signed audience and policy.
8. The server does not select a secret using a client-provided algorithm, principal, or signed-header list missing mandatory fields.

### 4.1. Cross-client impersonation scenario

~~~text
Client A:
  keyId = client-a-k3
  secret = KA3

Client B:
  keyId = client-b-k1
  secret = KB1

Attacker controls B and sends:
  X-Key-Id = client-a-k3
  signature = HMAC(KB1, canonicalRequestIncludingAKeyId)
~~~

The verifier must look up **client-a-k3**, use KA3 to compute the expected tag, and **reject** on mismatch. If the code tries KB1 when KA3 fails, an attacker can get a request claiming key ID A accepted using secret B.

### 4.2. Cross-tenant authorization scenario

~~~text
Client B signs using its own valid KB1.
Request path: /v1/tenants/tenant-A/orders
HMAC: PASS for client B
Replay: nonce is new
Authorization: MUST REJECT if B lacks rights over tenant-A
~~~

**Authentication** verifies proof of possession of secret B. **Authorization** checks whether B has permission for the requested action/resource/tenant. Permissions cannot be inferred merely because the HMAC is valid.

## 5. One shared signing contract, many different secrets

An illustrative protocol **HMAC-HTTP-V1** (not a general RFC authentication scheme) specifies the same canonicalization method for all clients. Each request contains:

~~~http
POST /v1/tenants/tenant-A/orders?dryRun=false HTTP/1.1
Host: orders.example.test
Content-Type: application/json
X-Key-Id: client-a-k3
X-Timestamp: 1800000030
X-Nonce: 0123456789abcdef0123456789abcdef
X-Signature: <43-char-base64url-hmac-sha256>

{"orderId":"O42","amount":250000}
~~~

Illustrative canonical text:

~~~text
HMAC-HTTP-V1
POST
/v1/tenants/tenant-A/orders
dryRun=false
audience:orders-api
host:orders.example.test
content-type:application/json
key-id:client-a-k3
timestamp:1800000030
nonce:0123456789abcdef0123456789abcdef
body-sha256:<sha256-lowercase-hex-of-raw-body>
~~~

**Example** rules:

- Lines are joined by LF and UTF-8 encoded, **with no trailing LF**.
- Method, path, query, and host are the request semantics at the **agreed signing boundary**.
- `audience` must match the service/credential registry, not be arbitrarily taken from an untrusted header.
- `content-type` is an exact, validated HTTP field.
- `key-id`, `timestamp`, and `nonce` are signed so an attacker cannot swap the credential selector or freshness metadata.
- `body-sha256` is the digest the server computes from the **actually received raw body bytes**.
- Signature is the full **32-byte HMAC-SHA256**, Base64URL encoded **without padding**, 43 characters.
- HMAC input **does not** contain `X-Signature` itself because that is the output tag.
- Query/path percent encoding, Unicode, duplicate query parameters, and proxy rewrites must have an explicit standard **agreed upon by client and server**. Do not arbitrarily sort/decode using framework defaults.

Throughout the lesson, examples use clients A/B with the same **signing protocol**, yet:

\[
\operatorname{tag}_A=\operatorname{HMAC}_{KA3}(\operatorname{canonical}(R_A))
\]

\[
\operatorname{tag}_B=\operatorname{HMAC}_{KB1}(\operatorname{canonical}(R_B))
\]

There is no “shared secret of HMAC-HTTP-V1”. Version V1 describes the **wire contract**, while the secret comes from the selected credential.

### 5.1. Why sign the key ID?

If the client sends `X-Key-Id` outside the canonical signed bytes, swapping the ID can cause key/identity confusion across layers, especially during aliases/secret reuse/rotation. Bind the selector into the HMAC, look up the exact key record, and reject fallback.

### 5.2. Signed audience prevents cross-service reuse

A key issued for `orders-api` should not be usable to sign requests for `payments-api` merely because both use the same HMAC algorithm. The audience needs to be bound in the signed request and validated by the registry, while the router checks the actual service/host/path. Sharing the same secret across services widens blast radius; prefer separating credentials by audience when appropriate.

### 5.3. Contracts must be shared, not guessed

All client SDKs and verifiers must use the **same canonicalization version**. If a client sends re-serialized JSON, changes percent encoding, or adds extra whitespace to a signed header while the server signs differently, the signature may not match. Do not fix a mismatch by trying multiple canonicalizations until a MAC matches; version the protocol and test against independent fixtures.

## 6. Credential registry model for multiple clients

A registry may contain:

| Key ID (exact) | Client/principal | Tenant | Audience | Key state | Algorithm |
| --- | --- | --- | --- | --- | --- |
| `client-a-k2` | `client-a-service` | `tenant-A` | `orders-api` | RETIRING | HmacSHA256 |
| `client-a-k3` | `client-a-service` | `tenant-A` | `orders-api` | ACTIVE | HmacSHA256 |
| `client-b-k1` | `client-b-service` | `tenant-B` | `orders-api` | ACTIVE | HmacSHA256 |
| `client-c-k7` | `client-c-worker` | `tenant-C` | `payments-api` | ACTIVE | HmacSHA256 |
| `client-d-k4` | `client-d-job` | `tenant-D` | `orders-api` | REVOKED | HmacSHA256 |

Secret bytes and secret references **must not be displayed in real user-facing tables**, beyond the metadata required for control.

A logical mapping:

~~~text
keyId -> credential record:
  principalId
  tenantId
  allowedAudience
  allowedAlgorithms/signingVersion
  allowedScopes
  status + notBefore + notAfter + optional verifyUntil
  secretRef/secretBytes
  recordRevision
~~~

### 6.1. Exact lookup, no fallback

~~~text
lookup("client-a-k3") -> record A3
lookup("client-b-k1") -> record B1
lookup("client-a-k999") -> MISSING
registry outage -> UNAVAILABLE (not MISSING)
~~~

Do not:

~~~text
lookup unknown -> use first ACTIVE credential
signature mismatch -> try every client secret
lookup key ID by prefix/substring
lookup key ID after unexpected lowercase/trim/percent-decode
choose secret using untrusted X-Tenant-Id or X-Role
~~~

Each key ID should be unique service-wide or belong to a **well-defined namespace** bound in the request. Key IDs matching `[A-Za-z0-9_-]{1,64}` are easy to parse, though production may use a different grammar as long as it is strict and consistent.

### 6.2. One client has multiple keys; one key should not represent multiple clients

During planned rotation, the same principal A may have k2/k3. Both records must point to their own secrets, with separate states and expiries. Avoid issuing secret bytes to B and copying them to A: if B is compromised, A is also affected despite having different key IDs.

### 6.3. Registry is the identity source, not the contents of the key ID

An attacker claiming `client-a-admin-k3` in a request does not cause the server to grant admin rights. Only the trusted registry maps a key ID to a principal and scopes; authorization still checks the resource and action.

## 7. Provisioning and revoking credentials per client

To operate multi-client, a lifecycle with clear ownership for each credential is needed:

~~~mermaid
stateDiagram-v2
    [*] --> PROVISIONED
    PROVISIONED --> ACTIVE: authorized activation
    ACTIVE --> RETIRING: planned rotation
    RETIRING --> REVOKED: overlap ends
    ACTIVE --> REVOKED: compromise/revoke
    ACTIVE --> DISABLED: administrative suspension
    DISABLED --> ACTIVE: re-enable only if trusted
    REVOKED --> [*]
~~~

### 7.1. New client onboarding workflow

1. Verify the organization or workload owner authorized to integrate.
2. Create `clientId` and a **unique new key ID**; never reuse another client's key ID.
3. Generate an **independent shared secret** using a CSPRNG with sufficient entropy, e.g., 32 random bytes for HMAC-SHA256.
4. Assign trusted `principalId`, `tenantId`, audience, allowed actions/scopes, and key validity.
5. Store the secret in a secret manager/KMS under least privilege and audit access; keep raw secrets out of logs/source/issue trackers.
6. Deliver the secret to the client over an authenticated, encrypted channel; define who is responsible for storing/rotating it.
7. Provide a sample canonical request and an independent HMAC test vector to verify the client SDK.
8. Test the first request against the exact gateway/endpoint, checking timestamp/nonce, HMAC, authorization, and logging.
9. Record the key owner, rotation schedule, emergency contact, and revocation mechanism.
10. Activate the credential on schedule and according to policy.

### 7.2. Do not copy secrets from client A to B

If two clients share a secret while carrying different key IDs:

~~~text
client-a-k3 -> shared secret K
client-b-k1 -> same shared secret K
~~~

then B can compute an HMAC with K for a canonical request claiming key ID A. Even a signed key ID **does not create cryptographic isolation** because both use K; if server policy differs by key ID, an attacker knowing K can attempt to switch identities.

**Separate key IDs only provide meaningful security when secret material and capabilities are also properly separated.**

### 7.3. Independent rotation

Client A needing to rotate its key must not cause downtime for B. For example:

~~~text
A: client-a-k2 RETIRING (verify until T)
A: client-a-k3 ACTIVE
B: client-b-k1 ACTIVE and unchanged
~~~

Client A uses k3 to sign new requests; the verifier can still verify k2 during the controlled overlap. Client B does not need to change keys. At time T, k2 is REVOKED while k3 and B1 continue working.

If secret A is compromised, do not keep exposed k2/k3 active just for normal overlap: **emergency revoke** the affected credentials and issue a new secret. If one client is revoked, do not disable other key IDs merely for sharing the same tenant unless policy or suspected broader exposure requires it.

### 7.4. Validity by server clock

A reasonable contract:

\[
\mathrm{validAt}(t) \iff \mathrm{notBefore} \le t < \mathrm{notAfter}
\]

For a RETIRING key, additionally enforce `t < verifyUntil`. Time boundaries must be tested accurately, UTC/clocks synchronized across verifier nodes, and a REVOKED key must not be accepted merely because the signed client timestamp precedes revokedAt: a client holding a leaked secret can backdate the signed timestamp within the freshness window.

## 8. Replay protection with multiple clients

A valid HMAC does not mean the request has never been received before. With multiple clients, replay state must have a **consistent namespace** and **shared atomic admission** across pods/gateways.

For example:

~~~text
hmac-replay:v1:orders-api:client-a-k3:0123456789abcdef0123456789abcdef
hmac-replay:v1:orders-api:client-b-k1:0123456789abcdef0123456789abcdef
~~~

Here, the same text nonce value in A and B resides in **two different credential scopes**, so they do not collide. Within the same credential `client-a-k3`, a second use of the old nonce must be rejected during the retention window.

### 8.1. The namespace is part of the contract

An illustrative policy:

~~~text
replayKey = "hmac-replay:v1:"
          + trustedAudience + ":" + validatedKeyId + ":" + nonceHex
~~~

- `trustedAudience` is determined by the server/credential policy.
- `validatedKeyId` must be bound inside the HMAC signature.
- `nonceHex` is lowercase hex for 16 random bytes, signed.
- Do not derive the replay namespace from arbitrary caller-supplied `X-Tenant` or `X-Client-Id`.
- Do not use `nonce` as a system-wide unique key if the protocol allows multiple independent credentials.
- Do not arbitrarily add routes to the replay key if the contract intends a **one-time nonce across the entire credential**.
- If namespacing by `principalId` instead of key ID, clearly define rotation/cross-key semantics.
- If a key ID may contain arbitrary delimiters, use length-prefixed encoding or a structured hash to prevent collisions.

### 8.2. Atomic claim, not GET then SET

In an illustrative Redis command:

~~~redis
SET hmac-replay:v1:orders-api:client-a-k3:0123456789abcdef0123456789abcdef seen NX EX 360
~~~

`NX` + `EX` in **a single command** makes the absent→present check and expiration atomic **on the primary handling the key**. Do not use `GET` to check absence followed by `SET`, because two verifiers may concurrently observe the key as absent.

However, **atomicity on a Redis primary does not automatically guarantee durable acknowledged writes across all asynchronous replica failovers**. If the system requires strong replay protection across failovers or multiple regions, choose a replay authority with matching durability/consistency, test real failovers, and fail closed when outcomes are uncertain.

### 8.3. Timestamp freshness and TTL

Let:

- `A` = maximum accepted past age.
- `F` = allowed future skew.
- `M` = safety margin for clock/scheduling/delay.

Freshness:

\[
t_{now}-A \le t_{signed} \le t_{now}+F
\]

A conservative retention TTL measured from claim time:

\[
\mathrm{nonceTTL} \ge A+F+M
\]

For example, `A=300`, `F=30`, `M=30` seconds → 360-second TTL. If the TTL were only 300s, a request signed with a timestamp near the future edge could still be fresh **after the nonce entry has expired**.

### 8.4. Client time skew must not become a policy downgrade

A client B whose clock drifts by 10 minutes may hit many `STALE`/`TOO_FUTURE` errors. Do not loosen the freshness window uncontrollably based on client-sent values. Require the client to synchronize its clock, record per-key metrics on validated skew, use `Clock.fixed` in tests, and maintain a clear shared policy. If a special client requires a different window, treat it as a controlled server-side credential/protocol policy and evaluate the corresponding TTL.

### 8.5. A replay store does not replace business idempotency

Two requests from client A with nonces N1 and N2 but the same `orderId=O42` can both pass the replay gate. If business logic requires creating an order without duplicates, use a durable idempotency key scoped by `principalId + operationId` and a database transaction. Do not rely on nonces to guarantee exactly-once business effects.

## 9. Authorization by client, tenant, action, and resource

After HMAC + freshness + nonce admission, the server establishes the authenticated principal from the registry:

~~~text
keyId=client-b-k1
verified secret=KB1
trusted principal=client-b-service
trusted tenant=tenant-B
allowed scopes=["orders:create", "orders:read"]
~~~

Request B calls:

~~~http
POST /v1/tenants/tenant-A/orders HTTP/1.1
X-Key-Id: client-b-k1
X-Timestamp: 1800000030
X-Nonce: fedcba9876543210fedcba9876543210
X-Signature: <valid-B-tag>
~~~

The MAC may be completely valid for KB1; the nonce is new; the timestamp is fresh. Yet policy must check:

~~~text
authorize(
  trustedPrincipal=client-b-service,
  operation=orders:create,
  requestedTenant=tenant-A,
  resource=/v1/tenants/tenant-A/orders
) -> DENY
~~~

### 9.1. Authentication differs from authorization

| Check | Example result |
| --- | --- |
| Key ID B1 FOUND, ACTIVE | May proceed |
| Algorithm/audience match | May proceed |
| HMAC tag matches secret B1 | **Authenticated request from holder of B1** |
| Timestamp/nonce pass | Fresh request admission |
| Scope includes orders:create | Permitted for the action in general |
| Is Tenant-B allowed to write tenant-A? | **DENY**, unless there is a formal delegation |
| Does Operation ID already exist? | Business idempotency per policy |

Do not trust caller-supplied `X-Tenant-Id`/`X-Role` as the source of authority, even when the header is inside signed fields: HMAC only proves **the caller signed that request**, not that the server granted the permission.

### 9.2. Do not use a key ID prefix to determine the tenant

Incorrect:

~~~java
String tenant = keyId.substring(0, keyId.indexOf('-'));
~~~

A key name is just a selector string. Naming conventions can change, a principal may manage multiple tenants, and cross-tenant delegation may exist. Tenant and authorization facts must come from the trusted record and policy.

### 9.3. Delegated/cross-tenant access is a separate policy

A client serving multiple tenants may be granted specific cross-tenant permissions. HMAC does not validate delegation on its own; it requires trusted grants/consent/tokens with issuer validation, specific scopes, expiration, and auditing. Do not let a client unilaterally assert `X-On-Behalf-Of: tenant-A` and receive permissions.

### 9.4. Gateway-authenticated identity must cross a trust boundary

If a gateway verifies the HMAC and adds `X-Authenticated-Principal`, it must strip any caller-supplied values from the Internet before creating the trusted header, and the backend must accept traffic/context only from the protected gateway (mTLS or an integrity-protected assertion). Never allow callers to hit the backend directly and self-assert principal B or A.

## 10. Java 17: canonicalizing requests for multiple clients

The Java 17 example below is an **intentionally scoped** V1 contract for easy testing. Production may require more complete URI canonicalization, but must define an explicit version with independent fixtures rather than trying multiple canonicalizations until a MAC matches.

### 10.1. Separating request and metadata

~~~java
import java.util.Objects;

public record SignedHttpParts(
        String method,
        String rawPath,
        String rawQuery,
        String host,
        String contentType,
        byte[] rawBody) {

    public SignedHttpParts {
        Objects.requireNonNull(method);
        Objects.requireNonNull(rawPath);
        Objects.requireNonNull(host);
        Objects.requireNonNull(contentType);
        Objects.requireNonNull(rawBody);
        rawBody = rawBody.clone();
    }

    @Override
    public byte[] rawBody() {
        return rawBody.clone();
    }
}
~~~

~~~java
public record SignatureMetadataV1(
        String keyId, long timestampSeconds, String nonceHex) {}
~~~

`SignedHttpParts` represents data at the **trusted HTTP signing boundary**. On the verifier side, an adapter must construct these components from the **actually received** HTTP request, rather than accepting a client-sent canonical string or body hash and trusting it directly.

### 10.2. Illustrative V1 canonicalizer

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.regex.Pattern;

public final class HmacHttpV1Canonicalizer {
    private static final Pattern KEY_ID =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");
    private static final Pattern NONCE =
            Pattern.compile("[0-9a-f]{32}");
    private static final Pattern PATH =
            Pattern.compile("/v1/tenants/[A-Za-z0-9_-]+/orders");
    private static final Pattern QUERY =
            Pattern.compile("dryRun=(?:true|false)");

    private HmacHttpV1Canonicalizer() {}

    public static byte[] canonicalBytes(
            SignedHttpParts request,
            SignatureMetadataV1 meta)
            throws NoSuchAlgorithmException {

        if (request == null || meta == null
                || meta.keyId() == null
                || !KEY_ID.matcher(meta.keyId()).matches()
                || meta.nonceHex() == null
                || !NONCE.matcher(meta.nonceHex()).matches()
                || meta.timestampSeconds() < 0
                || !"POST".equals(request.method())
                || !PATH.matcher(request.rawPath()).matches()
                || (request.rawQuery() != null
                    && !QUERY.matcher(request.rawQuery()).matches())
                || !"orders.example.test".equals(request.host())
                || !"application/json".equals(request.contentType())
                || request.rawBody().length > 1_048_576) {
            throw new IllegalArgumentException(
                    "Outside HMAC-HTTP-V1 contract");
        }

        String query = request.rawQuery() == null
                ? "" : request.rawQuery();
        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                    .digest(request.rawBody()));

        String canonical = String.join("\n",
                "HMAC-HTTP-V1",
                request.method(),
                request.rawPath(),
                query,
                "audience:orders-api",
                "host:" + request.host(),
                "content-type:" + request.contentType(),
                "key-id:" + meta.keyId(),
                "timestamp:" + meta.timestampSeconds(),
                "nonce:" + meta.nonceHex(),
                "body-sha256:" + bodyHash);

        return canonical.getBytes(StandardCharsets.UTF_8);
    }
}
~~~

**Scope limit:** V1 only accepts POST to `/v1/tenants/{id}/orders`, an absent query or `dryRun=true/false`, and fixed host and content-type. It does not yet support arbitrary RFC 3986 URIs, percent encoding, duplicate query names, JSON streaming, or Unicode. The goal is to demonstrate **the same canonical contract with different key IDs and secrets**.

### 10.3. All clients use the same protocol marker

Callers with keys A3 and B1 can use the same `HmacHttpV1Canonicalizer` but with a different `SignatureMetadataV1.keyId` and **a different secret to compute the tag**. The `X-Signature` field containing the output tag is excluded from the canonical bytes that produce the tag itself.

If a gateway strips a path prefix or alters JSON body bytes, verification must happen at the appropriate signing boundary or define a trusted mapping. Do not take a router-decoded request-target if the handler interprets semantics differently from the signed bytes.

## 11. Java 17: client signer using its own secret

A Java client should select the credential **belonging to that client**, load its key ID + secret from secure configuration, generate a random nonce, and sign the canonical bytes according to the contract.

### 11.1. Envelope holding metadata and tag

~~~java
public record SignedEnvelopeV1(
        SignatureMetadataV1 metadata,
        String signatureBase64Url) {}
~~~

~~~java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.time.Clock;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacClientSignerV1 {
    private final String keyId;
    private final byte[] secret;
    private final Clock clock;
    private final SecureRandom random;

    public HmacClientSignerV1(
            String keyId, byte[] secret,
            Clock clock, SecureRandom random) {
        if (keyId == null || secret == null || secret.length < 16
                || clock == null || random == null) {
            throw new IllegalArgumentException("Invalid signer setup");
        }
        this.keyId = keyId;
        this.secret = secret.clone();
        this.clock = clock;
        this.random = random;
    }

    public SignedEnvelopeV1 sign(SignedHttpParts request)
            throws GeneralSecurityException {

        byte[] nonce = new byte[16];
        random.nextBytes(nonce);

        var metadata = new SignatureMetadataV1(
                keyId,
                clock.instant().getEpochSecond(),
                HexFormat.of().formatHex(nonce));

        byte[] canonical =
                HmacHttpV1Canonicalizer.canonicalBytes(
                        request, metadata);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] tag = mac.doFinal(canonical);

        String encoded = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(tag);
        return new SignedEnvelopeV1(metadata, encoded);
    }
}
~~~

`HmacClientSignerV1` generates a new nonce per request and uses the client's clock. Test/production secrets must never be printed in logs, sent in the HTTP request, or leaked via exceptions. Cloning the array prevents caller mutation of the original, but does not replace a secret manager; production needs in-memory key lifecycle management and safe rotation mechanisms.

### 11.2. Two client signers with separate keys

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

public final class TwoClientsDemo {
    public static void main(String[] args) throws Exception {
        Clock testClock = Clock.fixed(
                Instant.ofEpochSecond(1_800_000_030L),
                ZoneOffset.UTC);

        // Fixture only; DO NOT use these two literals as real secrets.
        byte[] secretA = "test-only-independent-secret-A"
                .getBytes(StandardCharsets.US_ASCII);
        byte[] secretB = "test-only-independent-secret-B"
                .getBytes(StandardCharsets.US_ASCII);

        var clientA = new HmacClientSignerV1(
                "client-a-k3", secretA, testClock, new SecureRandom());
        var clientB = new HmacClientSignerV1(
                "client-b-k1", secretB, testClock, new SecureRandom());

        var requestA = new SignedHttpParts(
                "POST", "/v1/tenants/tenant-A/orders",
                "dryRun=false", "orders.example.test",
                "application/json",
                "{\"orderId\":\"O42\"}".getBytes(StandardCharsets.UTF_8));

        var requestB = new SignedHttpParts(
                "POST", "/v1/tenants/tenant-B/orders",
                "dryRun=false", "orders.example.test",
                "application/json",
                "{\"orderId\":\"O99\"}".getBytes(StandardCharsets.UTF_8));

        SignedEnvelopeV1 a = clientA.sign(requestA);
        SignedEnvelopeV1 b = clientB.sign(requestB);

        System.out.println(a.metadata().keyId());
        System.out.println(b.metadata().keyId());
        // Never log raw signatures/secrets in real systems.
    }
}
~~~

Each envelope holds its own key ID. Even if clients A and B sign at the same instant and both use HMAC-SHA256, **the tag must be computed with each client's own secret and canonical bytes of its own request**.

### 11.3. Do not choose a secret from the request target

Client code should not contain logic like:

~~~text
if (path.contains("tenant-A")) useSecret(A)
else useSecret(B)
~~~

Which secret is used is a decision of the **client credential configuration**. If a client is authorized to serve multiple tenants, explicit delegation/credential scoping must exist. Do not extract a tenant ID from the raw path and silently use another client's secret when unauthorized.

## 12. Java 17: key registry and per-client policy

### 12.1. Lifecycle record with defensive copy

~~~java
public enum KeyStatusV1 {
    PROVISIONED, ACTIVE, RETIRING, DISABLED, REVOKED
}
~~~

~~~java
import java.time.Instant;
import java.util.Objects;

public record ClientCredentialV1(
        String keyId,
        String principalId,
        String tenantId,
        String audience,
        String algorithm,
        KeyStatusV1 status,
        Instant notBefore,
        Instant notAfter,
        Instant verifyUntil,
        byte[] secret) {

    public ClientCredentialV1 {
        Objects.requireNonNull(keyId);
        Objects.requireNonNull(principalId);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(audience);
        Objects.requireNonNull(algorithm);
        Objects.requireNonNull(status);
        Objects.requireNonNull(notBefore);
        Objects.requireNonNull(notAfter);
        Objects.requireNonNull(secret);

        if (!notBefore.isBefore(notAfter) || secret.length == 0) {
            throw new IllegalArgumentException("Invalid record");
        }
        secret = secret.clone();
    }

    @Override
    public byte[] secret() {
        return secret.clone();
    }
}
~~~

Note that a `record` holding a raw secret is suitable as a test fixture; **never log `record.toString()`** or emit the record into telemetry. Production may hold a `secretRef` and require KMS/HSM to perform operations inside a protected boundary; look up the secret by **exact key ID/version**, never using the “tenant's latest secret”.

### 12.2. Registry distinguishing MISSING from UNAVAILABLE

~~~java
import java.util.Optional;

public interface ClientCredentialRegistryV1 {
    /**
     * Empty = exact ID does not exist at the trusted source.
     * Timeouts/partitions must NOT be converted to Empty.
     */
    Optional<ClientCredentialV1> findExact(String keyId);
}
~~~

~~~java
public final class RegistryUnavailableV1
        extends RuntimeException {
    public RegistryUnavailableV1(String message) {
        super(message);
    }
}
~~~

A test registry can throw `RegistryUnavailableV1` when the data source is lost. The server must **fail closed**, never construct a principal from a bare key ID, and never fall back to a default secret or another client's secret.

### 12.3. Key status, audience, and algorithm policy

~~~java
import java.time.Instant;

public final class ClientCredentialPolicyV1 {
    private ClientCredentialPolicyV1() {}

    public static boolean allowsVerify(
            ClientCredentialV1 record,
            String expectedAudience, Instant now) {

        if (record == null || expectedAudience == null || now == null
                || !record.audience().equals(expectedAudience)
                || !"HmacSHA256".equals(record.algorithm())
                || now.isBefore(record.notBefore())
                || !now.isBefore(record.notAfter())) {
            return false;
        }

        return switch (record.status()) {
            case ACTIVE -> true;
            case RETIRING -> record.verifyUntil() != null
                    && now.isBefore(record.verifyUntil());
            case PROVISIONED, DISABLED, REVOKED -> false;
        };
    }
}
~~~

An unexpired ACTIVE key is still only verified if **audience and algorithm** match. A RETIRING key has a cutoff. A REVOKED key is rejected regardless of whether the HMAC tag is valid or the client timestamp was set prior to revocation.

## 13. Java 17: replay store contract for multiple verifiers

Separate replay admission from the registry and HMAC so atomicity can be tested clearly:

~~~java
import java.time.Duration;

public interface ReplayStoreV1 {
    enum Claim { NEW, REPLAY, UNKNOWN }

    /**
     * Atomic insert-if-absent with TTL, shared by every verifier
     * that could receive the same signed request.
     */
    Claim claimOnce(String replayKey, Duration ttl);
}
~~~

A production Redis adapter needs semantics equivalent to `SET key value NX EX seconds` **in a single operation**; duplicates must not reset the TTL. If a store timeout/failover makes the outcome uncertain, return `UNKNOWN` and **do not execute business logic**.

`ReplayStoreV1` does not claim that single-primary Redis async replication is durable across every failover. If strong double-admission prevention is required, select a replay authority with appropriate consistency/durability and test lost acknowledged writes.

### 13.1. Key-scoped, not nonce-only

~~~text
Client A nonce=N, key=client-a-k3:
  hmac-replay:v1:orders-api:client-a-k3:N

Client B nonce=N, key=client-b-k1:
  hmac-replay:v1:orders-api:client-b-k1:N
~~~

A test must prove that A's N does not block B on the same nonce, whereas **two requests with the same ID A3 and nonce N** result in at most one admission within the retention window. This is an **illustrative contract**; if a one-time nonce per principal is desired, version the scope and test accordingly.

### 13.2. Do not claim the nonce before the MAC is valid

If an attacker asserts key ID A and nonce N with a bad tag, N must not be claimed in the replay store: otherwise the attacker could poison A's namespace to block legitimate requests. The correct order is: **strict parse → key policy → HMAC → freshness → atomic nonce claim → trusted principal → authorization**.

## 14. Java 17: verifier selecting the exact secret by key ID

### 14.1. Authentication result carries a principal only on success

~~~java
public record VerifiedClientV1(
        String principalId, String tenantId,
        String keyId, String audience) {}
~~~

~~~java
public enum MultiClientOutcomeV1 {
    ACCEPTED, INVALID_REQUEST, UNKNOWN_KEY,
    KEY_NOT_ALLOWED, BAD_SIGNATURE, STALE, REPLAY, UNAVAILABLE
}
~~~

~~~java
public record MultiClientResultV1(
        MultiClientOutcomeV1 outcome,
        VerifiedClientV1 authenticatedClient) {

    public static MultiClientResultV1 reject(
            MultiClientOutcomeV1 outcome) {
        return new MultiClientResultV1(outcome, null);
    }

    public static MultiClientResultV1 accept(
            VerifiedClientV1 client) {
        return new MultiClientResultV1(
                MultiClientOutcomeV1.ACCEPTED, client);
    }
}
~~~

`authenticatedClient` must be null if the outcome is not `ACCEPTED`. Internal codes serve testing/metrics; external responses should limit leaking key existence/status and expected tags.

### 14.2. Full Java 17 verifier

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Duration;
import java.util.Base64;
import java.util.Optional;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class MultiClientVerifierV1 {
    private static final Pattern TAG =
            Pattern.compile("[A-Za-z0-9_-]{43}");

    private static final long MAX_AGE = 300;
    private static final long MAX_FUTURE = 30;
    private static final Duration NONCE_TTL =
            Duration.ofSeconds(360);

    private final ClientCredentialRegistryV1 registry;
    private final ReplayStoreV1 replayStore;
    private final Clock clock;

    public MultiClientVerifierV1(
            ClientCredentialRegistryV1 registry,
            ReplayStoreV1 replayStore,
            Clock clock) {
        this.registry = registry;
        this.replayStore = replayStore;
        this.clock = clock;
    }

    /**
     * PRECONDITION: HTTP edge rejects duplicate/ambiguous signed
     * headers and makes SignedHttpParts from the received request.
     * Key ID, timestamp, nonce, audience are bound in MAC bytes.
     */
    public MultiClientResultV1 verify(
            SignedHttpParts http,
            SignatureMetadataV1 meta,
            String presentedBase64Url) {

        final byte[] canonical;
        try {
            canonical =
                HmacHttpV1Canonicalizer.canonicalBytes(http, meta);
        } catch (IllegalArgumentException
                 | java.security.NoSuchAlgorithmException bad) {
            return MultiClientResultV1.reject(
                    MultiClientOutcomeV1.INVALID_REQUEST);
        }

        if (presentedBase64Url == null
                || !TAG.matcher(presentedBase64Url).matches()) {
            return MultiClientResultV1.reject(
                    MultiClientOutcomeV1.BAD_SIGNATURE);
        }

        final byte[] presented;
        try {
            presented = Base64.getUrlDecoder()
                    .decode(presentedBase64Url);
            if (presented.length != 32
                    || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(presented)
                        .equals(presentedBase64Url)) {
                return MultiClientResultV1.reject(
                        MultiClientOutcomeV1.BAD_SIGNATURE);
            }
        } catch (IllegalArgumentException malformed) {
            return MultiClientResultV1.reject(
                    MultiClientOutcomeV1.BAD_SIGNATURE);
        }

        // ONE exact record. No fallback to another client key.
        final Optional<ClientCredentialV1> found;
        try {
            found = registry.findExact(meta.keyId());
        } catch (RegistryUnavailableV1 unavailable) {
            return MultiClientResultV1.reject(
                    MultiClientOutcomeV1.UNAVAILABLE);
        }

        if (found.isEmpty()) {
            return MultiClientResultV1.reject(
                    MultiClientOutcomeV1.UNKNOWN_KEY);
        }

        ClientCredentialV1 credential = found.get();
        if (!credential.keyId().equals(meta.keyId())
                || !ClientCredentialPolicyV1.allowsVerify(
                    credential, "orders-api", clock.instant())) {
            return MultiClientResultV1.reject(
                    MultiClientOutcomeV1.KEY_NOT_ALLOWED);
        }

        final byte[] expected;
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(
                    credential.secret(), "HmacSHA256"));
            expected = mac.doFinal(canonical);
        } catch (GeneralSecurityException cryptoFailure) {
            return MultiClientResultV1.reject(
                    MultiClientOutcomeV1.UNAVAILABLE);
        }

        if (!MessageDigest.isEqual(expected, presented)) {
            return MultiClientResultV1.reject(
                    MultiClientOutcomeV1.BAD_SIGNATURE);
        }

        long now = clock.instant().getEpochSecond();
        try {
            long oldest = Math.subtractExact(now, MAX_AGE);
            long newest = Math.addExact(now, MAX_FUTURE);
            if (meta.timestampSeconds() < oldest
                    || meta.timestampSeconds() > newest) {
                return MultiClientResultV1.reject(
                        MultiClientOutcomeV1.STALE);
            }
        } catch (ArithmeticException overflow) {
            return MultiClientResultV1.reject(
                    MultiClientOutcomeV1.STALE);
        }

        String nonceKey = "hmac-replay:v1:orders-api:"
                + meta.keyId() + ":" + meta.nonceHex();

        final ReplayStoreV1.Claim claim;
        try {
            claim = replayStore.claimOnce(nonceKey, NONCE_TTL);
        } catch (RuntimeException uncertain) {
            return MultiClientResultV1.reject(
                    MultiClientOutcomeV1.UNAVAILABLE);
        }

        if (claim == ReplayStoreV1.Claim.REPLAY) {
            return MultiClientResultV1.reject(
                    MultiClientOutcomeV1.REPLAY);
        }
        if (claim != ReplayStoreV1.Claim.NEW) {
            return MultiClientResultV1.reject(
                    MultiClientOutcomeV1.UNAVAILABLE);
        }

        return MultiClientResultV1.accept(new VerifiedClientV1(
                credential.principalId(),
                credential.tenantId(),
                credential.keyId(),
                credential.audience()));
    }
}
~~~

### 14.3. Verifier invariants

- All clients use **the same verification pipeline**; never hardcode secrets by client name.
- `keyId` is untrusted; exact lookup must return a record whose ID matches the input.
- Never try client B's secret if the tag mismatches secret A.
- Key status/audience/algorithm/expiry are enforced before the MAC can authenticate.
- Tag uses strict Base64URL without padding, full 32 bytes, and `MessageDigest.isEqual`.
- Nonce key is built from the signed key ID and trusted audience; atomic claim occurs **after** a valid HMAC.
- Never construct `VerifiedClientV1` on unknown key, bad tag, stale timestamp, or store outage.
- `ACCEPTED` is authentic request admission, **not yet authorization**.
- Code illustrates `A=300`, `F=30`, TTL=360s (30s margin). Tune according to real clock/retention assumptions.
- `MessageDigest.isEqual` does not make the entire key lookup/HTTP parsing constant-time; avoid leaking key status in errors and measure timing if the threat model demands it.

### 14.4. What else must a production HTTP adapter do?

1. Reject malformed HTTP framing, CR/LF control bytes, parser ambiguity, and duplicated signed headers.
2. Ensure each of `X-Key-Id`, `X-Timestamp`, `X-Nonce`, and `X-Signature` has exactly one occurrence, with case-insensitive header names.
3. Parse decimal canonical timestamps: no leading zeros, plus signs, overflow, or millisecond confusion.
4. Never pick a key ID from two conflicting sources (`Authorization` vs `X-Key-Id`).
5. Recompute the body digest from raw body bytes; never trust a client-provided canonical string or hash.
6. Ensure host/authority comes from the trusted signing boundary, not a caller-asserted `X-Forwarded-Host`.
7. Limit header/body sizes before hashing/verifying to defend against resource exhaustion.
8. Separate internal error codes from generic public errors to avoid key enumeration and secret leaks.

### 14.5. Independent authorization

~~~java
public final class TenantOrderPolicyV1 {
    private TenantOrderPolicyV1() {}

    // Illustrates only a 1-client-per-1-tenant model.
    public static boolean canCreateOrder(
            VerifiedClientV1 client, String requestedTenant) {
        return client != null
                && client.tenantId().equals(requestedTenant);
    }
}
~~~

In production, authorization also requires action, scope, resource ownership, and delegation, not merely string-comparing tenant IDs. Client B with a valid MAC targeting tenant A's path must still be denied.

## 15. Consistency and dependency limits of the example

`MultiClientVerifierV1` is only as reliable as the real registry adapter and replay authority:

- Stale ACTIVE state after revocation can cause the verifier to accept a compromised credential.
- Negative caching for newly provisioned clients can delay activation, but must never fall back.
- Registry outages must never turn into MISSING or a default secret.
- Secret manager lookup must bind `secretRef`/version to the exact key ID, never fetching the “client's latest key”.
- A per-pod replay store does not block requests routed to another node.
- A Redis primary ACK does not guarantee nonce durability across failover.
- Independent eventual stores across multiple regions can both claim the same nonce before replication.
- Tokens/sessions derived from an HMAC request may need separate revocation if the credential is compromised.

These failure modes require integration/chaos tests on the real topology and cannot be verified by single-process unit tests alone.

## 16. JUnit 5: testing isolation between client A and client B

The most important multi-client test is not “both valid clients are accepted”, but that **swapping key IDs/secrets/tenants across clients is rejected at the proper layer**. The snippets below use JUnit Jupiter, Java 17, and the classes from Sections 10–15. Place each public class/record/enum in its corresponding Java file in a real project.

### 16.1. Fake registry and fake replay store

~~~java
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

public final class FakeClientCredentialRegistry
        implements ClientCredentialRegistryV1 {

    private final Map<String, ClientCredentialV1> keys =
            new ConcurrentHashMap<>();
    private volatile boolean unavailable;

    public void put(ClientCredentialV1 key) {
        keys.put(key.keyId(), key);
    }

    public void setUnavailable(boolean value) {
        unavailable = value;
    }

    @Override
    public Optional<ClientCredentialV1> findExact(String id) {
        if (unavailable) {
            throw new RegistryUnavailableV1("Test registry outage");
        }
        return Optional.ofNullable(keys.get(id));
    }
}
~~~

~~~java
import java.time.Duration;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

public final class FakeReplayStoreV1 implements ReplayStoreV1 {
    private final Set<String> keys =
            ConcurrentHashMap.newKeySet();
    private volatile boolean unavailable;

    public void setUnavailable(boolean value) {
        unavailable = value;
    }

    public int size() {
        return keys.size();
    }

    @Override
    public Claim claimOnce(String key, Duration ttl) {
        if (unavailable) return Claim.UNKNOWN;
        // Atomic ONLY inside this JVM; NO TTL or failover durability.
        return keys.add(key) ? Claim.NEW : Claim.REPLAY;
    }
}
~~~

**Fake scope:** An in-process map/set tests key-namespace semantics and local concurrency. It **does not** prove cluster-wide replay protection, expiry, failover, or Redis durability. Those properties must be tested with a real shared store.

### 16.2. Test fixture with two independent secrets

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

public final class MultiClientVerifierV1Test {
    private static final long EPOCH = 1_800_000_030L;
    private static final Instant NOW = Instant.ofEpochSecond(EPOCH);
    private static final Clock CLOCK =
            Clock.fixed(NOW, ZoneOffset.UTC);

    private static final byte[] SECRET_A =
            "test-only-secret-A-independent"
                .getBytes(StandardCharsets.US_ASCII);
    private static final byte[] SECRET_B =
            "test-only-secret-B-independent"
                .getBytes(StandardCharsets.US_ASCII);

    private static final String NONCE =
            "0123456789abcdef0123456789abcdef";
    private static final String NONCE_TWO =
            "fedcba9876543210fedcba9876543210";

    private FakeClientCredentialRegistry registry;
    private FakeReplayStoreV1 replay;
    private MultiClientVerifierV1 verifier;

    private static ClientCredentialV1 credential(
            String keyId, String principal, String tenant,
            byte[] secret, KeyStatusV1 status) {

        return new ClientCredentialV1(
                keyId, principal, tenant, "orders-api",
                "HmacSHA256", status,
                NOW.minusSeconds(600),
                NOW.plusSeconds(600),
                NOW.plusSeconds(300),
                secret);
    }

    private static SignedHttpParts request(String tenant) {
        return new SignedHttpParts(
                "POST",
                "/v1/tenants/" + tenant + "/orders",
                "dryRun=false",
                "orders.example.test",
                "application/json",
                "{\"orderId\":\"O42\"}"
                    .getBytes(StandardCharsets.UTF_8));
    }

    private static SignatureMetadataV1 meta(
            String keyId, String nonce) {
        return new SignatureMetadataV1(
                keyId, EPOCH, nonce);
    }

    private static String sign(
            SignedHttpParts request,
            SignatureMetadataV1 meta,
            byte[] secret) throws GeneralSecurityException {

        byte[] canonical =
                HmacHttpV1Canonicalizer.canonicalBytes(
                        request, meta);
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(mac.doFinal(canonical));
    }

    @BeforeEach
    void setUp() {
        registry = new FakeClientCredentialRegistry();
        registry.put(credential(
                "client-a-k3", "client-A", "tenant-A",
                SECRET_A, KeyStatusV1.ACTIVE));
        registry.put(credential(
                "client-b-k1", "client-B", "tenant-B",
                SECRET_B, KeyStatusV1.ACTIVE));

        replay = new FakeReplayStoreV1();
        verifier = new MultiClientVerifierV1(
                registry, replay, CLOCK);
    }

    @Test
    void clientAAndBWithOwnSecretsAreAccepted()
            throws Exception {

        var httpA = request("tenant-A");
        var httpB = request("tenant-B");
        var a = meta("client-a-k3", NONCE);
        var b = meta("client-b-k1", NONCE);

        var verifiedA = verifier.verify(
                httpA, a, sign(httpA, a, SECRET_A));
        var verifiedB = verifier.verify(
                httpB, b, sign(httpB, b, SECRET_B));

        assertEquals(MultiClientOutcomeV1.ACCEPTED,
                verifiedA.outcome());
        assertEquals("client-A",
                verifiedA.authenticatedClient().principalId());

        assertEquals(MultiClientOutcomeV1.ACCEPTED,
                verifiedB.outcome());
        assertEquals("client-B",
                verifiedB.authenticatedClient().principalId());

        // Same text NONCE, different key ID -> independent replay scope.
        assertEquals(2, replay.size());
    }

    @Test
    void sameClientAndNonceCannotBeAdmittedTwice()
            throws Exception {

        var http = request("tenant-A");
        var a = meta("client-a-k3", NONCE);
        String tag = sign(http, a, SECRET_A);

        assertEquals(MultiClientOutcomeV1.ACCEPTED,
                verifier.verify(http, a, tag).outcome());
        assertEquals(MultiClientOutcomeV1.REPLAY,
                verifier.verify(http, a, tag).outcome());
        assertEquals(1, replay.size());
    }

    @Test
    void clientBSecretCannotImpersonateClientA()
            throws Exception {

        var http = request("tenant-A");
        var claimsA = meta("client-a-k3", NONCE);
        String forgedTag = sign(http, claimsA, SECRET_B);

        var result = verifier.verify(http, claimsA, forgedTag);

        assertEquals(MultiClientOutcomeV1.BAD_SIGNATURE,
                result.outcome());
        assertNull(result.authenticatedClient());
        assertEquals(0, replay.size());
    }

    @Test
    void unknownKeyDoesNotFallBackToClientASecret()
            throws Exception {

        var http = request("tenant-A");
        var unknown = meta("client-a-k99", NONCE);
        String signedWithA = sign(http, unknown, SECRET_A);

        assertEquals(MultiClientOutcomeV1.UNKNOWN_KEY,
                verifier.verify(http, unknown, signedWithA)
                    .outcome());
        assertEquals(0, replay.size());
    }

    @Test
    void clientBHasValidMacButCannotActOnTenantA()
            throws Exception {

        var http = request("tenant-A");
        var b = meta("client-b-k1", NONCE);
        String tag = sign(http, b, SECRET_B);

        var result = verifier.verify(http, b, tag);
        assertEquals(MultiClientOutcomeV1.ACCEPTED,
                result.outcome());

        assertFalse(TenantOrderPolicyV1.canCreateOrder(
                result.authenticatedClient(), "tenant-A"));
    }

    @Test
    void revokingADoesNotDisableB()
            throws Exception {

        registry.put(credential(
                "client-a-k3", "client-A", "tenant-A",
                SECRET_A, KeyStatusV1.REVOKED));

        var httpA = request("tenant-A");
        var a = meta("client-a-k3", NONCE);
        assertEquals(MultiClientOutcomeV1.KEY_NOT_ALLOWED,
                verifier.verify(httpA, a,
                        sign(httpA, a, SECRET_A)).outcome());

        var httpB = request("tenant-B");
        var b = meta("client-b-k1", NONCE_TWO);
        assertEquals(MultiClientOutcomeV1.ACCEPTED,
                verifier.verify(httpB, b,
                        sign(httpB, b, SECRET_B)).outcome());
    }

    @Test
    void invalidSignatureMustNotPoisonReplayStore()
            throws Exception {

        var http = request("tenant-A");
        var a = meta("client-a-k3", NONCE);

        assertEquals(MultiClientOutcomeV1.BAD_SIGNATURE,
                verifier.verify(http, a,
                        sign(http, a, SECRET_B)).outcome());
        assertEquals(0, replay.size());

        assertEquals(MultiClientOutcomeV1.ACCEPTED,
                verifier.verify(http, a,
                        sign(http, a, SECRET_A)).outcome());
    }

    @Test
    void registryOutageMustNotAuthenticate()
            throws Exception {

        registry.setUnavailable(true);
        var http = request("tenant-A");
        var a = meta("client-a-k3", NONCE);

        var result = verifier.verify(
                http, a, sign(http, a, SECRET_A));
        assertEquals(MultiClientOutcomeV1.UNAVAILABLE,
                result.outcome());
        assertNull(result.authenticatedClient());
        assertEquals(0, replay.size());
    }

    @Test
    void replayStoreOutageMustFailClosed()
            throws Exception {

        replay.setUnavailable(true);
        var http = request("tenant-A");
        var a = meta("client-a-k3", NONCE);

        var result = verifier.verify(
                http, a, sign(http, a, SECRET_A));
        assertEquals(MultiClientOutcomeV1.UNAVAILABLE,
                result.outcome());
        assertNull(result.authenticatedClient());
    }
}
~~~

### 16.3. What the test suite proves

- A and B sending the same nonce N **do not collide** because the namespace includes the key ID.
- A resending the exact same signed request N is blocked.
- Secret B **cannot** verify a request claiming key ID A.
- An unknown key ID does not fall back to an existing secret.
- A valid HMAC from B **does not** grant permissions on tenant A.
- Revoking A does not stop B from authenticating.
- A request with a bad MAC does not consume a legitimate client's nonce.
- Registry/replay store unavailability does not establish a principal or run business logic.

### 16.4. What the test suite does not yet prove

- An in-process fake set has no TTL and is not exposed to Redis primary failover.
- Unit tests cannot observe duplicate HTTP headers already merged/dropped by a gateway.
- It does not prove secret manager/KMS permissions are configured correctly.
- It does not prove business callbacks are idempotent across crashes/retries.
- It does not prove the absence of timing side channels.
- It does not prove full canonicalization across all valid URIs.

**STEP 4 is the documentation authoring stage; JUnit or dedicated QA has not been executed yet**. When using these examples in a real project, create the required files/packages, run build/tests, and add integration tests matching the deployment topology.

## 17. Concurrency test: same nonce for one client

With a shared replay authority, when 50 HTTP requests carrying the **same signed request from client A** arrive at 50 verifier threads/nodes, the requirement is:

~~~text
HMAC verification: all copies have valid MAC
freshness: all copies fresh
atomic nonce claims:
    exactly one NEW under authority guarantee
    all other claims REPLAY or explicit safe failure
business handler:
    at most one execution for that signed request
~~~

A local fake can test atomicity within a JVM:

~~~java
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.ArrayList;

public final class ConcurrentNonceDemo {
    public static void main(String[] args) throws Exception {
        ReplayStoreV1 store = new FakeReplayStoreV1();
        String key = "hmac-replay:v1:orders-api:client-a-k3:nonce-N";
        int n = 30;

        var ready = new CountDownLatch(n);
        var go = new CountDownLatch(1);
        var pool = Executors.newFixedThreadPool(n);

        try {
            var futures = new ArrayList<Future<ReplayStoreV1.Claim>>();
            for (int i = 0; i < n; i++) {
                futures.add(pool.submit(() -> {
                    ready.countDown();
                    go.await();
                    return store.claimOnce(
                            key, Duration.ofSeconds(360));
                }));
            }

            ready.await();
            go.countDown();

            int winners = 0;
            for (var f : futures) {
                if (f.get() == ReplayStoreV1.Claim.NEW) {
                    winners++;
                }
            }

            if (winners != 1) {
                throw new AssertionError(
                        "Expected one nonce winner: " + winners);
            }
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

This is a **unit-level concurrency demonstration**. Production tests must use **at least two verifier processes/containers** backed by a Redis/DB authority, send near-simultaneous requests through the gateway, and test A/B key namespaces, store outages, sharding, replication lag, and failover.

## 18. Gateway/proxy when multiple clients access concurrently

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant G as Shared API gateway
    participant V as Verifier cluster
    participant R as Credential registry
    participant N as Nonce store
    participant S as Orders API

    A->>G: Key A3, HMAC(KA3, request A)
    B->>G: Key B1, HMAC(KB1, request B)
    G->>V: Validated signed HTTP semantics
    V->>R: findExact(keyId), policy, secret
    R-->>V: Exact credential
    V->>V: Rebuild canonical bytes and compare HMAC
    V->>N: Atomic claim audience:keyId:nonce
    N-->>V: NEW / REPLAY / UNKNOWN
    V->>S: Trusted principal after successful admission
    S->>S: Authorize tenant and action, idempotency
~~~

### 18.1. Header multiplicity and scheme confusion

A gateway might receive:

~~~http
X-Key-Id: client-a-k3
x-key-id: client-b-k1
~~~

HTTP field names are **case-insensitive**. If the gateway applies first-wins while the backend applies last-wins, the two layers may select **two different clients**. Do not accept ambiguity: reject duplicate `X-Key-Id`, `Authorization`, and all critical signed fields at the edge **before** the proxy merges or drops them.

If the API also supports Basic/Bearer, the HMAC endpoint must have an explicit **authentication scheme routing policy**, never “try each scheme” until one succeeds, and never let a client elevate its principal via a header it sets.

### 18.2. HTTP/1.1, HTTP/2, and canonical method/URI

A gateway may alter:

- HTTP/2 `:authority` into Host.
- Public API path prefixes into internal routes.
- Percent-encoded bytes, query order, or duplicate query params.
- Header name casing and whitespace.
- Body framing or JSON serialization.

Define the signing boundary: verify **before** any rewrites affecting signed semantics, or establish a versioned, trusted mapping understood by both client and server. Never trust Internet-supplied `X-Original-URI`, `X-Forwarded-Host`, or `X-Authenticated-Client`.

### 18.3. Per-client routing and authentication owner

If clients A and B are routed across two backend pools, both pools must still use the same registry policy/key state for the corresponding audience. If the gateway verifies the HMAC and claims the nonce, the backend must not accidentally re-claim in the same namespace and reject a valid request. Establish a single **owner of replay admission** and a trust boundary protecting the authenticated context.

### 18.4. Gateway retries and idempotency

A gateway may send request A, time out, and retry the exact signed request to another verifier. If the first attempt already claimed the nonce, the second is a replay and must be rejected per the protocol. The client needs an operation-status lookup or a signed retry with a new nonce and the **same business idempotency key** to determine the result; do not disable the replay gate for gateway retries.

## 19. Rate limiting, quotas, and resource fairness

When an API has hundreds or thousands of clients, one misbehaving or compromised client can consume excessive resources. HMAC only authenticates **possession of a secret**, and does not inherently control request rate, CPU hashing, registry lookups, nonces, or business quotas.

### 19.1. Rate limiting before and after authentication

| Stage | Rate-limit key | Notes |
| --- | --- | --- |
| **Pre-auth** | Trusted edge source network / connection / coarse route | Do not use an unverified key ID as the sole identity |
| **Auth parsing** | Global malformed request budget / header-size limits | Defend against random key-ID floods, avoid high-cardinality state |
| **Post-auth** | Trusted principal ID, credential ID, audience | Rate limit per authenticated client |
| **Authorization** | Principal + action/resource/tenant | Separate read and write risk |
| **Business** | Tenant, operation, transaction amount | Enforce quotas, fraud/risk controls, and idempotency |

Do not let a caller send `X-Client-Tier: platinum` and receive a higher quota if the server has not verified entitlement. Client tier/contract comes from server-side policy.

### 19.2. Global limits and per-client limits

An API must protect all of:

- Total system capacity (global cap).
- Each client/credential (fair-share).
- Each tenant/account/resource (preventing one client from exhausting shared resources).
- Sensitive endpoints such as payment/order creation (transaction controls).
- Registry/KMS lookup rates and HMAC CPU/buffer allocation.

If `client-a-k3` bursts to 5,000 RPS, it should not take down `client-b-k1` simply because shared caches/queues fill up. Use isolation pools, per-principal quotas, backpressure, and alerting, while testing concurrency/throughput on the **real topology**.

### 19.3. Invalid key IDs are untrusted input

An attacker can send millions of random key IDs, causing cache/registry misses. Do not create unbounded per-key metric labels or cache entries for every raw key ID sent from the Internet. Use pre-auth size/syntax/rate limits, bounded negative caching, and high-cardinality-safe telemetry. Never treat a “plausible-looking ID” as proof of a paying client or grant higher quota.

### 19.4. Rate limiting does not replace revocation

A leaked key can still sign valid requests below quota; per-client limits only **reduce blast radius**. Once credential compromise is identified, revoke the affected key and enforce denial per policy. Never treat “throttling low enough” as a substitute for cryptographic authentication.

## 20. Key rotation, compromise, and per-client incident isolation

### 20.1. Rotation without affecting other clients

Suppose:

~~~text
A: k2 RETIRING, k3 ACTIVE
B: k1 ACTIVE
C: k7 REVOKED
~~~

Respectively:

- k2 is valid **only** within overlap and with the right secret-v2.
- k3 is valid per key-v3 and audience/scope.
- B1 is unchanged when A rotates.
- C7 cannot be used to sign new requests even when the tag is valid under secret C7.

There is no loop “try all secrets in the tenant” when a request claims A3. If it has a bad MAC, **reject**, never fall back to A2 or B1.

### 20.2. Compromised client A

When secret A3 is leaked, an attacker can generate fresh timestamps/nonces and completely valid HMAC tags. **Anti-replay is not enough**. Procedure:

1. Identify key A3, principal, tenant, audience, and actions/permissions.
2. Revoke/disable A3 in the trusted registry; ensure all gateways/verifiers observe the revocation within SLA.
3. If caches may hold stale ACTIVE state, use invalidation/version fencing or temporarily fail closed on risky paths.
4. Generate an **independent** secret A4, not merely a renamed key ID or re-encoded A3.
5. Distribute A4 over a secure channel, remediate the leak root cause, and check copies/backups.
6. Test requests with A4, and verify A3 is rejected on every admission path.
7. Audit suspicious business requests within the exposure window.
8. Keep unrelated clients B and C running unless the threat model indicates broader secret/registry compromise.

### 20.3. Key sharing breaks incident isolation

If the same secret bytes are used for clients A and B, revoking key ID A while still accepting B with the **same secret** may fail to protect identity A if the system has ID confusion or canonicalization bugs. It is best **never to reuse key material across clients**, while signing and exact-mapping the key ID. Maintain an inventory to know which credentials actually share key material.

### 20.4. Revocation cache consistency

Stale ACTIVE state on one node can let requests from revoked client A through even though B on another node already sees the revocation. For strong emergency revocation requirements, use authoritative checks, version/revision-based invalidation, and fail-closed behavior when state is untrusted. Never claim “instant revocation” if replication/caches have uncontrolled propagation delay.

### 20.5. Do not reuse key IDs for new secrets

During rotation, issue `client-a-k4` rather than silently swapping bytes behind `client-a-k3` whenever possible. Overlapping secret versions under the same key ID in cached verifiers can cause some nodes to verify A3 with the old secret and others with the new one; auditing and emergency revocation become hard to control.

## 21. Failure semantics and fail-closed policy

A multi-client API has many dependencies: gateway, registry, secret manager, clock sync, replay authority, and authorization store. Behavior on failure must be explicitly defined.

| Failure | Safe behavior |
| --- | --- |
| Unknown key ID | Reject; do not try other secrets |
| Invalid key ID grammar | Reject before lookup |
| Duplicate Authorization/Key-ID | Reject HTTP ambiguity |
| Registry `MISSING` | Reject |
| Registry timeout/partition | Fail closed; classify internally as UNAVAILABLE |
| Secret manager unavailable | Do not use a default/old secret outside policy |
| Key revoked/disabled | Reject even if tag is valid |
| Stale verifier cache | Meet revocation guarantee; never use stale state indefinitely |
| Disallowed algorithm | Reject; do not downgrade |
| Malformed/truncated signature | Reject; do not compare HMAC prefix |
| Large server/client clock skew | Reject out-of-window timestamp; alert/config support |
| Replay store UNKNOWN | Fail closed for sensitive APIs |
| Redis eviction before TTL | Replay risk; alerting/capacity policy |
| Multi-region network partition | Do not allow two independent authorities to double-admit if strong admission is required |
| Malformed gateway framing | Reject at HTTP edge |
| Tenant authorization store unavailable | Never default to granting access |
| Business response lost | Use operation status/idempotent retry; do not disable replay gate |
| Client quota exhausted | Rate-limit/backpressure per policy; do not grant other capabilities |
| Key A compromised | Revoke A and related keys; avoid disrupting B if unaffected |

### 21.1. Public errors and internal reason codes

Externally, do not return secretRef, expected MAC, or “key A exists but signature B does not match”. Use generic unauthorized/invalid-signature semantics per contract; internally classify redacted reason codes:

~~~text
AUTH_ID_INVALID
AUTH_KEY_UNKNOWN
AUTH_KEY_DISABLED_OR_REVOKED
AUTH_KEY_LOOKUP_UNAVAILABLE
AUTH_MAC_MISMATCH
AUTH_TIMESTAMP_STALE
AUTH_NONCE_REPLAY
AUTH_NONCE_STORE_UNAVAILABLE
AUTHZ_TENANT_DENIED
RATE_LIMIT_EXCEEDED
~~~

Avoid exposing the exact status/ownership of a key ID to unauthenticated callers. Yet if all errors are lumped together indistinguishably in metrics, operations will not know whether it is facing a compromise, client clock skew, or a registry outage.

### 21.2. Timing side channels and key enumeration

An unknown key may reject quickly while a known key requires secret lookup and HMAC computation, creating timing differences. `MessageDigest.isEqual` makes tag byte comparison safer, but **does not make the entire verifier constant-time**. Consider the threat model, generic error shapes, uniform limits, rate limiting, and monitoring to mitigate key enumeration; do not claim a few small-sample benchmarks prove the absence of timing leaks.

## 22. Observability, auditing, and per-client capacity

### 22.1. Metrics should be layered

| Metric | Meaning |
| --- | --- |
| `hmac_verify_success_total` | Requests with a valid MAC under a trusted key record |
| `hmac_verify_failure_total` | Bad/malformed MAC; can be split by reason |
| `credential_lookup_error_total` | Registry/secret manager outages |
| `credential_status_reject_total` | Key not ACTIVE/valid overlap |
| `nonce_claim_new/replay/unknown` | Anti-replay behavior |
| `client_authz_denied_total` | Principal had valid MAC but lacked permissions |
| `client_rate_limited_total` | Fairness/quota enforcement |
| `gateway_header_ambiguity_total` | Duplicate/invalid fields |
| `clock_skew_reject_total` | Timestamp freshness issues |
| `key_rotation_lag_seconds` | Remaining old-key traffic after rollout |
| `revocation_effective_lag_seconds` | Delay for REVOKED state to reach all verifiers |
| `business_idempotency_conflict_total` | Same operation with different request/nonce |

### 22.2. Do not use raw key IDs as unbounded labels

Raw `X-Key-Id` before authentication is caller-controlled and can generate millions of distinct values, causing a metrics cardinality explosion. For successful/authenticated requests, trusted key/client IDs can be attached if cardinality is managed; unauthenticated requests should be aggregated by error code or safe bounded dimensions.

### 22.3. Do not log shared secrets or full signed requests

Key IDs are typically not secrets, though they can reveal partners/tenants. Logs should be redacted/masked per policy, containing correlation ID, trusted principal, route, outcome, and incident-supporting metadata. Never log HMAC secrets, full raw Authorization headers, expected tags, or sensitive bodies; a still-valid signed request can be replayed if it leaks to an insecure location and replay protection is insufficient.

### 22.4. Nonce store capacity

An estimate:

\[
\text{activeNonceEntries} \approx
\sum_{c \in \text{clients}}
\mathrm{acceptedRps}_c \times \mathrm{retentionSeconds}_c
\]

For example, 8,000 total accepted RPS and a 360-second TTL → roughly **2,880,000 active nonce entries**, before overhead for key strings, TTL metadata, replication, persistence, buffers, fragmentation, and traffic bursts.

Do not shrink the TTL below the freshness window just to save memory. Scale/shard the keyspace properly, monitor evictions, and verify failure behavior according to the architecture.

## 23. Multi-client HMAC test matrix

| Group | Scenario | Expected |
| --- | --- | --- |
| Onboarding | New client A provisioned with own A3 secret | A3 signs validly, does not affect B |
| Onboarding | Two clients share the same secret by mistaken copy | Provisioning controls/checks detect it |
| Identity | Key A3 + secret A3 | Can authenticate |
| Identity | Key A3 + secret B1 | MAC mismatch |
| Identity | Key B1 + secret A3 | MAC mismatch |
| Identity | Unknown key ID + tag from secret A3 | Reject, no fallback |
| Identity | Case variant `CLIENT-A-K3` | Treated as different exact ID or rejected |
| Identity | Signed key ID modified, tag kept | MAC mismatch |
| Identity | Registry record returns ID different from requested | Reject |
| HTTP | Duplicate `X-Key-Id` with different case | Reject at ingress |
| HTTP | Two `Authorization` fields | Reject ambiguity |
| HTTP | CRLF/invalid signed header | Reject |
| HTTP | Basic/Bearer scheme on HMAC-only endpoint | Reject per endpoint policy |
| Canonical | Same request + exact secret | Matching tag |
| Canonical | Method/path/query/body changed | MAC mismatch/contract reject |
| Canonical | Gateway rewrites signed path | Signer/verifier boundary must agree |
| Canonical | Percent encoding, Unicode, duplicate query keys | Per strict contract, reject ambiguity |
| Algorithm | Client declares algorithm=none | Does not alter server policy |
| Audience | Orders credential calls payments | Reject |
| Lifecycle | A3 ACTIVE and B1 ACTIVE | Independent, no secret confusion |
| Lifecycle | A2 RETIRING inside overlap | Can verify A2 up to cutoff |
| Lifecycle | A2 past cutoff | Reject |
| Lifecycle | A3 REVOKED with valid MAC | Reject A3 |
| Lifecycle | A3 revoked while B1 active | B1 continues working |
| Lifecycle | Stale ACTIVE after revoke | Not accepted outside guarantee |
| Cache | Negative cache of new ID | Activation meets SLA |
| Cache | Refresh v9 overwrites REVOKED v10 | Test detects/fences |
| Registry | Outage | Fail closed |
| Secret manager | Missing/timeout | Fail closed, no fallback |
| Replay | A3 nonce N first time | NEW |
| Replay | A3 nonce N second time | REPLAY |
| Replay | B1 nonce N when A3 already used N | NEW in key-scoped namespace |
| Replay | Bad MAC with fresh nonce N | Does not claim N |
| Replay | Shared store outage/UNKNOWN | Do not execute business logic |
| Replay | Two verifier nodes receive same A3 nonce N | At most one admission per guarantee |
| Replay | Failover loses acknowledged nonce | Detect limitation, choose suitable authority |
| Time | Timestamp now-A / now+F | Per inclusive policy |
| Time | Timestamp stale/too future | Reject |
| Authorization | Valid B1 calls tenant A | Deny |
| Authorization | A3 with read scope calls delete | Deny |
| Idempotency | A3 N1/N2 with same orderId | Business dedup by operationId |
| Quota | A exceeds limit | Rate-limit A, avoid disrupting B |
| Gateway | Client-supplied authenticated principal header | Strip/reject spoof |
| Gateway | Direct backend-access bypass | Blocked |
| Audit | Unknown ID flood | Bounded-cardinality metrics |
| Audit | HMAC secret in logs | Never |
| Incident | Secret A compromised | Revoke A, issue new secret, evaluate B independently |

## 24. Real-world scenario: three partners sharing one Orders API

A system serves:

~~~text
Client A (tenant-A): order management system
Client B (tenant-B): third-party checkout
Client C (tenant-C): reporting worker

Public API: orders.example.test
Gateway: G1, G2
Verifier pods: V1, V2, V3
Credential registry: shared managed store
Nonce replay authority: shared atomic store
~~~

Credentials:

~~~text
A3: client-a-k3, secret KA3, audience orders-api, status ACTIVE
B1: client-b-k1, secret KB1, audience orders-api, status ACTIVE
C7: client-c-k7, secret KC7, audience orders-api, status ACTIVE
~~~

### 24.1. Clients A and B sign requests concurrently

~~~text
T1: Client A signs request for tenant-A with A3 + KA3
T2: Client B signs request for tenant-B with B1 + KB1
T3: Both requests reach shared gateway
T4: Verifier selects exact credential by signed key ID
T5: Both HMAC tags match their respective secrets
T6: Replay store claims nonce independently per credential
T7: Authorization allows matching tenant actions
~~~

This is the **happy path**. The API does not need to spin up a completely separate HTTP endpoint per client, but must create an **independent** principal/security context per authenticated request. Never store a process-wide mutable static `currentClientId` shared across threads.

### 24.2. B deliberately claims A's ID

B knows secret KB1 but sends `X-Key-Id: client-a-k3` and computes the HMAC with KB1. Exact lookup selects KA3, so the tag mismatches. The verifier **does not** try KB1 even though B is also a valid client.

If code “tries all keys sequentially until one tag matches”, the system could inadvertently accept B's signature on a request claiming identity A, corrupting audits and principals. Negative tests must catch this.

### 24.3. B signs validly but targets tenant A

B uses key B1, secret KB1, and a fresh timestamp/nonce; the canonical path is `/v1/tenants/tenant-A/orders`. The verifier authenticates B successfully, yet authorization denies if B lacks a grant for tenant A. This is a **403 authorization** outcome per the API contract, not an HMAC error.

### 24.4. A suffers a secret leak while B keeps operating

The security team revokes A3, issues independent secret A4, and verifies that all gateways/pods stop accepting A3. Client B using B1 continues operating. If an old verifier pod accepts A3 due to a stale cache, consistency/fail-closed must be addressed; HMAC-SHA256 on that pod may be mathematically valid, yet **credential lifecycle policy is broken**.

### 24.5. One client overloads the entire API

Client A sends request volume exceeding its quota; the system must protect global capacity and prevent A from starving B/C's pool. Post-auth per-principal rate limits and coarse pre-auth limits support isolation, while raw unverified key IDs must never be used as trusted identity.

### 24.6. Assumptions to verify in production

- KA3/KB1/KC7 are never shared.
- The key registry returns the right record and secret for each ID.
- Gateways G1/G2 interpret signed HTTP fields identically.
- The replay store is shared across V1/V2/V3; nonces are never stored per-pod.
- Clients can send the same nonce text in key-scoped namespaces without confusion.
- Passing HMAC never implies cross-tenant access.
- When A is revoked, B/C are not disconnected due to secret coupling or an overly broad global kill switch.
- Audits record the post-authentication trusted client ID, never identity from untrusted headers.

## 25. Common implementation mistakes

### 25.1. “Use one secret for every client for easier management”

Increases blast radius, makes per-client revocation difficult, and causes identity confusion. Issue independent secrets per client/credential boundary.

### 25.2. “The key ID has prefix tenant-A so this is principal A”

An ID name does not grant authority. Registry and authorization policy determine principal/tenant/scopes.

### 25.3. “If the signature fails, try another client's secret”

Breaks the invariant **key ID selects exactly one secret**, increases identity-confusion risk, creates timing oracles, and undermines revocation control. Perform exact lookup and reject mismatches.

### 25.4. “Header X-Client-Id is the identity if HMAC-signed”

A header value is a caller-supplied assertion. The server can sign it as data needing integrity, yet the authenticated principal must come from the verified credential's trusted record and be cross-checked against all signed client ID claims per contract.

### 25.5. “Every client uses a shared nonce, yet the nonce map is local to each pod”

Local caches are not shared; replays can slip through when hitting another pod. Use a shared atomic store and a well-defined namespace.

### 25.6. “The same nonce N from A must block B”

Not under this lesson's key-scoped contract. The replay namespace includes the key ID, so A and B are independent. If business logic requires global nonce uniqueness, that is a different policy that must be documented and tested.

### 25.7. “Redis SET NX EX guarantees exactly-once across every failure”

Single-primary atomicity differs from durability under async replication/failover and from exactly-once business effects. Real guarantees and separate idempotency must be evaluated.

### 25.8. “Rotating A requires rotating B in sync”

Not when clients use independent credentials. Rotate/revoke within the proper scope; only broaden if evidence shows registry/shared-secret impact.

### 25.9. “A leaked secret is still safe thanks to timestamps/nonces”

An attacker holding the secret can sign fresh timestamps and new nonces. Emergency revocation is the primary control, not anti-replay alone.

### 25.10. “Valid HMAC from B means B can modify tenant A's orders”

False. Authenticating B does not replace authorization by tenant/resource/operation.

### 25.11. “The gateway already checked HMAC so every X-Authenticated-* header is trustworthy”

Not if clients can send those headers themselves or bypass the gateway. Strip caller-provided identity headers, protect internal context, and enforce the backend trust boundary.

### 25.12. “Client timestamp is off so just widen the window indefinitely”

Expands the replay window and nonce storage requirements. Use clock synchronization and versioned policy; never accept values arbitrarily far in the future.

### 25.13. “Log the full Authorization header and body for debugging”

Can expose credentials, MAC tags, still-valid signed requests, or sensitive data. Redact at the gateway, server, tracing, and exception handling.

### 25.14. “Place per-client rate limits on raw key ID before HMAC”

Callers can spoof key IDs and create unbounded cardinality. Pre-auth limits use coarse trusted edge identity, whereas per-client quotas should use the post-auth trusted principal.

### 25.15. “Client A has order-create scope so checking object owner is unnecessary”

Action scope is insufficient. Authorization also needs tenant, account, resource ownership, delegation, and business rules.

## 26. Hands-on exercises

### Exercise 1 — Design a three-client registry

Create a table/trusted registry for A/B/C containing unique key IDs, independent secret refs, principal, tenant, audience, algorithm, status, and validity. Diagram the flow from signed key ID to authenticated principal, pointing out where client-sent data must not be trusted.

### Exercise 2 — Cross-client signature test

Use different secrets A3 and B1. Compute valid HMACs for A and B, then build a request claiming ID A3 with a tag computed using secret B1. The test must return BAD_SIGNATURE and neither establish a principal nor claim a nonce.

### Exercise 3 — Nonce namespace

Clients A and B use nonce N (identical 16-byte hex). With namespace `audience:keyId:nonce`, verify both can be claimed on first use; resending A's exact request must return REPLAY. Explain why this is a key-scoped contract rather than global nonce uniqueness.

### Exercise 4 — Tenant authorization

Give B `orders:create` in tenant B, then send a POST request to tenant A. After MAC + freshness + nonce pass, authorization must deny. If B holds a delegated grant for tenant A, describe what evidence must come from trusted policy rather than self-asserted headers.

### Exercise 5 — Independent key rotation

Move A2 to RETIRING and A3 to ACTIVE, leaving B1 unchanged. Test that A2 passes only during overlap, A3 passes, B1 passes, A2 after cutoff is rejected, and there is no secret fallback A2→A3.

### Exercise 6 — Compromise

Assume secret A3 is leaked. Construct a new request using A3 with a fresh timestamp and unused nonce; show that anti-replay would treat it as NEW, yet **REVOKED status** must reject the request. Issue independent secret A4 and verify B1 is unaffected.

### Exercise 7 — Concurrent replay

Use two verifier containers and one Redis/DB replay authority. Send 100 copies of the same request A. Assert at most one admission within the documented guarantee. Repeat with the same nonce for different client B to verify namespacing.

### Exercise 8 — Gateway HTTP/2 downgrade

Send A/B requests through an HTTP/2→HTTP/1.1 gateway with case-variant duplicated Key-ID/Authorization headers and proxy path rewrites. Test rejecting ambiguity and signing/verifying over the same request semantics.

### Exercise 9 — Registry outage

Have the fake registry throw a timeout when looking up A3. The request must return UNAVAILABLE, never fall back to B1, never establish a principal, and never write replay state. Then test B1 once the registry stabilizes to ensure B operates normally.

### Exercise 10 — Metrics cardinality

Simulate a valid client sending 10,000 requests and an unauthenticated source sending 100,000 random key IDs. Design metrics that do not emit a label per random key ID while still accurately counting verified per-client requests.

### Exercise 11 — Business idempotency

Client A sends two signed requests with nonces N1/N2 and the same orderId O42. Anti-replay may admit both, yet business logic must enforce unique principal+operationId or an equivalent transaction, preventing two orders from being created.

### Exercise 12 — Independent test vectors

Verify the HMAC primitive with RFC 4231 known-answer vectors, then construct a canonical request fixture independently of the signer implementation and compare byte-for-byte with the verifier. If client and server share the same buggy canonicalizer, happy-path tests may still pass; independent fixtures catch protocol bugs.

## 27. Multi-client HMAC implementation checklist

- [ ] Each client/trust boundary has its own credential; never use an arbitrary global shared secret.
- [ ] Every rotation creates a new key ID and independent secret material.
- [ ] Key IDs enforce strict grammar, clear uniqueness scope, and exact-match lookup.
- [ ] Registry records contain principal, tenant, audience, algorithm, status, validity, secret reference, and owner.
- [ ] Key ID, timestamp, nonce, and version marker are HMAC-bound in the canonical request.
- [ ] Client/server use a consistent canonicalization version for method, URI, headers/body.
- [ ] HMAC tag uses strict Base64URL decode, full byte-length check, and a constant-time comparison API.
- [ ] Unknown/malformed key IDs never fall back to another client's secret.
- [ ] Each request selects at most one credential record/secret.
- [ ] Credential statuses ACTIVE/RETIRING/REVOKED/DISABLED are enforced per policy.
- [ ] Key rotation/revocation is independent per client; cache invalidation carries explicit guarantees.
- [ ] Registry/KMS failures fail closed; never establish a principal from unverified input.
- [ ] Principal/tenant/scopes come from trusted records and server-side policy.
- [ ] Authorization checks action, resource/tenant/object ownership, and delegation separately.
- [ ] Replay namespace version+audience+keyId+nonce is unambiguous.
- [ ] Replay claims are atomic on a shared authority, with TTL covering freshness+future skew+margin.
- [ ] Redis failover/multi-region consistency is evaluated and tested in practice.
- [ ] Nonces are written only after valid MAC; UNKNOWN outcomes are never bypassed.
- [ ] Gateway rejects duplicate authentication/signed headers, framing ambiguity, and control characters.
- [ ] Proxy rewrites do not alter signed request semantics outside the contract.
- [ ] Client-supplied identity headers are stripped; internal auth context is protected.
- [ ] Rate limits/quotas use trusted post-auth principal; pre-auth limits defend against random key-ID floods.
- [ ] Per-client monitoring does not create unbounded cardinality from unauthenticated IDs.
- [ ] Never log secrets, full replayable signed requests, or expected tags.
- [ ] Business idempotency prevents duplicate operations despite new nonces.
- [ ] Tests cover cross-secret, unknown-key fallback, revoked-key, replay isolation, and tenant authorization.
- [ ] E2E tests cover multiple verifier nodes and gateways, including failures, clock skew, failover, and rotation.

## 28. Self-check questions

1. **Why should multiple clients not share one HMAC secret?** Because anyone holding the secret can compute valid tags, breaking isolation and expanding blast radius.
2. **Does a key ID prove who the client is?** No; it is an untrusted selector.
3. **How does the verifier select a secret?** Exact-match key ID → trusted credential record → exact secret/version/policy.
4. **Can HMAC tag A be computed with secret B?** Not to authenticate A if secrets are independent and the verifier does not fall back.
5. **Why must the key ID be included in signed metadata?** To prevent selector swapping/identity confusion and bind the credential to the canonical request.
6. **Can one client own multiple keys?** Yes, such as during rotation overlap, yet each ID selects its own secret.
7. **Does client B with a valid HMAC have access to tenant A?** No, unless authorization policy has an appropriate grant.
8. **Does the same nonce N across A and B necessarily collide as a replay?** Not under this lesson's key-ID-scoped contract.
9. **Is storing nonces in a local map on each pod sufficient?** No, if requests can hit another pod.
10. **Does Redis SET NX EX automatically guarantee exactly-once across all failovers?** No; primary atomicity differs from durable admission across failover.
11. **What happens if the nonce store returns UNKNOWN?** Fail closed per security policy; do not run business logic.
12. **If a client clock is 10 minutes skewed, should the server widen the window automatically?** Not arbitrarily; use policy and clock sync.
13. **If key A is revoked, must B be revoked too?** Not by default when credentials are independent; assess blast radius and shared dependencies.
14. **Is an attacker holding stolen secret A blocked by nonces when signing a new request?** No, a fresh nonce can pass; revocation must take effect.
15. **Once the gateway verifies HMAC, can it trust a client-sent X-Role header?** No; roles/grants must come from trusted policy.
16. **Why not try all secrets on an HMAC mismatch?** It can cause identity confusion and bypass revocation.
17. **Should per-client rate limits use an unverified key ID?** Not as authoritative identity; use the trusted principal after auth.
18. **How does a key registry timeout differ from an unknown key?** A timeout yields no trusted answer; both reject, yet monitoring differs.
19. **Can two valid requests with different nonces and the same orderId create two orders?** Yes, if business logic lacks idempotency.
20. **Is a unit test where HMAC signer/verifier share the same canonicalizer enough?** No; independent fixtures, gateway, and multi-node tests are required.
21. **Why must secrets of two clients also be separated in KMS permissions?** To limit cross-client compromise and unauthorized signing capability.
22. **Is it safe for a public API to return details of the expected HMAC?** No; avoid leaking information and key-existence oracles.
23. **Is a case-sensitive key ID contradictory to case-insensitive HTTP header names?** No; the two layers have separate rules.
24. **Does a valid MAC mean the request is authorized?** Not yet; freshness/replay and authorization remain.
25. **What does the ability to revoke a single client depend on?** Independent credential/secret scopes, exact lookup, and proper revocation propagation.

## 29. References

- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication.** Symmetric MAC with a shared secret and the role of secret isolation.
- **RFC 4231 — HMAC-SHA-224/256/384/512 Test Vectors.** Known-answer tests for the HMAC primitive.
- **RFC 9110 — HTTP Semantics.** HTTP authentication, fields, method, and request-target semantics.
- **RFC 9112 / RFC 9113 — HTTP/1.1 / HTTP/2.** Request framing, header normalization, and gateway conversion.
- **RFC 3986 — Uniform Resource Identifier: Generic Syntax.** Path/query/percent encoding when defining canonicalization.
- **NIST SP 800-57 Part 1 — Recommendation for Key Management.** Key lifecycle, rotation, compromise, and key management policy.
- **OWASP Secrets Management Cheat Sheet.** Per-credential key handling, provisioning, storage, access control, and auditing.
- **OWASP API Security guidance.** Authentication, authorization, and preventing cross-tenant/cross-client access.
- **Java SE 17 API — `javax.crypto.Mac`, `SecretKeySpec`, `MessageDigest.isEqual`, `SecureRandom`, `Clock`.** Java primitives used in the examples.
- **JUnit Jupiter User Guide.** Fixtures and assertions for negative, boundary, concurrency, and integration testing.

**Conclusion:** To authenticate **multiple clients** with HMAC, use **one unified signing contract yet independent credentials and secrets**, select the record by **exact signed key ID**, bind the audience and canonical HTTP semantics, and then perform full-tag verification, timestamp/nonce replay protection, and trusted principal construction. Equally important are **tenant/resource authorization**, per-client rotation/revocation, quotas, gateway consistency, and business idempotency. Only when these boundaries are tested against cross-client scenarios and failure modes does HMAC protect each client's true identity rather than merely proving “someone knows a system secret”.
