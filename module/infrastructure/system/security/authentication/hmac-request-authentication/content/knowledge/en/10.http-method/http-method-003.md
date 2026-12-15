# PUT Requests in HTTP Authentication with HMAC

## Learning Objectives

After this lesson, you will be able to:

- Explain the meaning of HTTP `PUT`: the client requests to **create or replace the state of the target resource** with the enclosed representation, according to the API contract.
- Distinguish `PUT` from `POST`, `PATCH`, and `GET`; understand its **idempotent** property and its limits when requests are resent.
- Show why the **HTTP method `PUT` must be included in the canonical request** when using HMAC for per-request authentication.
- Design a signing contract for a `PUT` request containing the method, URI, conditional header `If-Match`, authentication headers, and raw body digest.
- Safely handle conditional updates with `ETag`, prevent lost updates, prevent replay with timestamps/nonces, and support retries.
- Write Java code using `javax.crypto.Mac` to generate and verify HMAC-SHA256 for `PUT` requests.
- Test transformations of method, URI, body, and headers across proxies/gateways and distinguish authentication from authorization.

**Context:** This lesson belongs to the **HTTP method** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module designs HTTP request authentication using shared secrets and canonical requests containing the method, URI, and headers/body per signing contract. This lesson specifically focuses on **`PUT`** as a business action that must be bound by HMAC, while also addressing key rotation, replay, gateways, and authorization where directly relevant.

## 1. What does HTTP `PUT` mean?

By HTTP semantics, `PUT` requests that the server **create or replace the state of the target resource** with the state described in the request representation. **The target URI identifies the resource to act upon**; the client typically knows this exact URI.

Example of a warehouse configuration API:

```http
PUT /v1/warehouses/WH-17/settings HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"allowBackorder":false,"reorderThreshold":20}
```

Under this hypothetical API contract, the body above is the **complete representation of the settings** at `/v1/warehouses/WH-17/settings`. If the request is valid and the caller is authorized, the server stores the new state for that resource.

Compare `PUT` with common methods:

| Method | General meaning | Key detail to remember when signing with HMAC |
|---|---|---|
| `GET` | Retrieve a representation of a resource | A GET tag must never be usable to execute PUT |
| **`PUT`** | Create/replace the state of the resource identified by the URI | Method and URI are critical data that must be signed |
| `POST` | Request the server to process the representation per target resource rules, often creating an action or child resource | Not idempotent by default |
| `PATCH` | Request applying a set of changes to a resource | May or may not be idempotent depending on patch semantics |
| `DELETE` | Request removing the association/state of the target resource | A PUT tag must never authorize DELETE |

**Common misconception:** `PUT` does not mean "always update just a few fields." If an API wants partial updates, define `PATCH` or a separate explicit contract. With `PUT`, the client should send a complete representation **as defined by the API's resource model**; omitted fields may be treated as missing, reset, or rejected depending on the contract. Never silently assume "the server keeps omitted fields."

### When does `PUT` create a new resource?

If the target URI does not yet exist and the API allows client-chosen URIs, `PUT` can create the resource. Common HTTP status codes:

- **`201 Created`**: resource created successfully at the target URI;
- **`200 OK`** or **`204 No Content`**: existing resource state modified or replaced successfully, depending on whether a representation is returned.

An API may also **disallow** resource creation via `PUT`; if so, state that clearly in the contract and return an appropriate response. Never use the `PUT` method as a way to bypass resource creation/modification policies.

## 2. Idempotency of `PUT` does not mean replay protection

**Idempotent** means the intended server-side effect of executing **multiple identical requests** is the same as executing the request once, per the method's semantics. For example:

```text
PUT /v1/warehouses/WH-17/settings
{"allowBackorder":false,"reorderThreshold":20}

Call 1: settings become (false, 20)
Call 2: settings remain (false, 20)
Call 3: settings remain (false, 20)
```

However:

1. **Idempotent does not mean the request is processed exactly once.** The server may still write audit logs multiple times, recompute data, or trigger improper side effects if implemented poorly.
2. **Idempotent does not mean a signed request can be safely replayed.** An attacker can replay an old request at a dangerous moment—for example, overwriting a new configuration with an old state.
3. **Same URI with different bodies are different requests.** Two closely spaced `PUT`s can overwrite one another without concurrency control.
4. **Retries of the same operation with a new timestamp/nonce still need contract-defined handling.** For an API with additional side effects, an idempotency key and transaction may be needed to avoid repeating effects beyond replacing the resource.

**Lost update example:** client A reads configuration version 7. Client B updates it to version 8. If A sends a `PUT` based on version 7 data and the server accepts it unconditionally, it can overwrite B's change. That is not an HMAC bug; it is a **concurrency control** bug.

### Distinguishing three goals

| Goal | Primary mechanism | What does it prevent? |
|---|---|---|
| **Integrity and authentication** | HMAC over the canonical request | Tampering with signed fields or spoofing without knowing the secret |
| **Replay protection** | Signed timestamp + signed nonce + atomic nonce store | Reusing the same signed request within the acceptance window |
| **Concurrency control** | `ETag` + `If-Match`, atomic version check | Overwriting state just updated by another client |

These three mechanisms **complement each other**; they do not replace one another.

## 3. Conditional `PUT`: `ETag` and `If-Match`

For updating an existing resource, APIs often use a **precondition** to prevent lost updates.

An example flow:

1. Client calls `GET /v1/warehouses/WH-17/settings` and receives the representation along with `ETag: "v7"`.
2. Client modifies the representation to the desired state.
3. Client sends `PUT` with `If-Match: "v7"`, asking the server to replace only if the current version **still matches**.
4. Server checks the precondition **within the same consistency boundary as the update operation**; if the resource has already changed to `"v8"`, the update is not applied.

```http
PUT /v1/warehouses/WH-17/settings HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "v7"

{"allowBackorder":false,"reorderThreshold":20}
```

If the `If-Match` precondition is not met, the response is typically **`412 Precondition Failed`**. If the API **requires** update requests to carry a precondition and the client omits it, the API may return **`428 Precondition Required`**.

To create a resource **only if it does not yet exist**, an API can use `If-None-Match: *` with `PUT`. If the resource already exists, the request must not overwrite it under this condition. This is a **different** contract from updating with `If-Match`; never accidentally mix the two modes.

### Why is `If-Match` important for HMAC?

If the client signs `method + URI + body` but **does not sign `If-Match`**, an intermediary can strip or alter the precondition without invalidating the signature. The server could then execute a conditional operation as if it were unconditional, creating a lost-update risk.

**Principle:** if a client-controlled HTTP header **changes the business or security semantics of `PUT`**, that header should be in the signing contract or established by an equivalent trusted context. `If-Match` is a classic example.

Additional note: `ETag` is an **opaque validator** from the server. Do not strip quotes, lowercase, or alter the bytes of `If-Match` during canonicalization. `If-Match` uses *strong comparison* per HTTP semantics; clients should use an appropriate strong ETag. If the backend uses weak tags or handles validators improperly, fix the contract before deployment.

## 4. Why must the HTTP method be in the HMAC-signed data?

Suppose a client signs only the body:

```text
HMAC(K, bodyBytes)
```

Then the same body could be sent to `POST /v1/warehouses`, `PUT /v1/warehouses/WH-17/settings`, or another endpoint and **the tag would still match the body**. If the system looks only at the signature without binding method and target URI, the tag is reused in the wrong context.

In a safer contract:

```text
HMAC(K, canonical(method, targetUri, signedHeaders, bodyDigest, ...))
```

Changing `PUT` to `POST` or `PATCH` after signing alters the canonical bytes, so the server's recomputed HMAC no longer matches. This is **request binding**: the signature is bound to **a specific action, a specific target, and specific content**.

### Avoiding uncontrolled method override

Some infrastructure supports `X-HTTP-Method-Override` or a parameter indicating a spoofed method. If the verifier signs the **outer method `POST`** while the router/backend executes **`PUT`** based on the override header, the HMAC check and the executed action no longer match.

Safeguards:

- Disable method override on HMAC-authenticated endpoints unless there is a clear requirement.
- If support is mandatory, define the **effective method** in the contract, sign the data controlling the override, and ensure both verifier and backend interpret it identically.
- Never allow a gateway/proxy to execute a different method than the one verified.

**Do not merely check `request.getMethod().equals("PUT")` at one hop and assume all other hops see `PUT`.** Tests must traverse the real HTTP path.

## 5. A canonical contract for resource-updating `PUT`

For a consistent example, suppose the system defines the signing contract **`hmac-put-v1`** for **replacing existing settings**. Every `PUT` of this kind **requires `If-Match`**.

| Order | Canonical line | Source and rules |
|---|---|---|
| 1 | `PUT` | HTTP method, fixed uppercase; only exact `PUT` is accepted at this endpoint |
| 2 | `/v1/warehouses/WH-17/settings` | Path + raw query per defined representation, without auto-sorting/decoding |
| 3 | `host:api.example.test` | Public host determined by trusted infrastructure; lowercase rule fixed |
| 4 | `content-type:application/json` | Requires the exact specified media type |
| 5 | `if-match:"v7"` | Preserves opaque validator, **including quotes** |
| 6 | `x-client-id:partner-17` | Self-asserted client ID; bound by signature |
| 7 | `x-key-id:k2` | Secret version belonging to the client and environment |
| 8 | `x-timestamp:<unix-seconds>` | Unix timestamp, signed so request age cannot be altered |
| 9 | `x-nonce:<random-nonce>` | Nonce signed to prevent replay |
| 10 | `body-sha256:<digest>` | Unpadded Base64URL of SHA-256 over **raw body bytes** |

Assembly rules:

- Header line names are lowercase exactly as shown in the table; **line order is fixed**.
- Lines are separated by an LF byte (`\n`), with **no trailing LF after the last line**.
- Encode the entire canonical string in **UTF-8**.
- Compute the body hash from the exact bytes sent by the client per contract, not from parsed and re-serialized JSON.
- HMAC = `HMAC-SHA256(secretK, canonicalBytes)`, returning 32 bytes; `X-Signature` header = unpadded Base64URL of those 32 bytes.
- Each required header **appears exactly once**; reject malformed formats, duplicate headers, and ambiguous values.
- `X-Signature` **must not be included in the signed data itself** to avoid circularity.

**Important:** this is a **narrowly scoped illustrative contract**, not a universal HMAC format. A creating `PUT` with `If-None-Match: *` requires an **explicitly specified and signed variant** (or a different contract version); do not drop `If-Match` and accept it ad hoc.

### Sample request

```http
PUT /v1/warehouses/WH-17/settings HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "v7"
X-Client-Id: partner-17
X-Key-Id: k2
X-Timestamp: <current-unix-seconds>
X-Nonce: <random-nonce>
X-Signature: <base64url-hmac-tag>

{"allowBackorder":false,"reorderThreshold":20}
```

Items in `<...>` are **placeholders**; before sending a real request, the client must substitute properly formatted timestamp, nonce, and tag values. Assume the transmitted body has no trailing newline. The corresponding canonical string:

```text
PUT
/v1/warehouses/WH-17/settings
host:api.example.test
content-type:application/json
if-match:"v7"
x-client-id:partner-17
x-key-id:k2
x-timestamp:<current-unix-seconds>
x-nonce:<random-nonce>
body-sha256:<base64url-sha256-of-exact-body-bytes>
```

Only when **all bytes** on the client and verifier match identically will the HMAC results match.

## 6. Client -> gateway -> verifier -> backend flow for `PUT`

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway / Ingress
    participant V as HMAC verifier
    participant K as Secret store
    participant N as Nonce store
    participant A as Backend / resource
    C->>A: GET settings to obtain representation and ETag
    A-->>C: ETag "v7", representation
    C->>C: Prepare new body, If-Match "v7"
    C->>C: Generate timestamp/nonce, canonicalize PUT, HMAC
    C->>G: HTTPS PUT + signed headers/body + signature
    G->>V: Request after ingress controls
    V->>V: Validate format, method, timestamp window
    V->>K: Lookup(clientId, keyId, environment)
    K-->>V: Valid key for the right client
    V->>V: Rebuild canonical PUT, compare HMAC tag
    alt Invalid HMAC or revoked key
        V-->>C: Authentication failure
    else Valid HMAC
        V->>N: Atomic insert-if-absent(clientId, nonce)
        alt Reused nonce or store error
            V-->>C: Reject replay / fail closed
        else Fresh nonce
            N-->>V: Inserted
            V->>A: Request + authenticated principal
            A->>A: Authorization by warehouse/tenant
            A->>A: Atomic If-Match check and replace settings
            alt ETag changed
                A-->>C: 412 Precondition Failed
            else Update succeeded
                A-->>C: 200 OK or 204 No Content
            end
        end
    end
```

The diagram separates **request authentication** at the verifier from **authorization, precondition, and business logic** at the backend. In practice, the `GET` step is an independent request that also requires authentication/authorization per API policy; the diagram merely highlights how the client acquires the ETag before updating.

**Takeaway from the diagram:** a request with a valid HMAC **does not guarantee** the client has permission to modify warehouse `WH-17`, nor that `If-Match` will pass. The server must check each condition at the proper layer.

## 7. Java/JCA: signing and verifying a conditional `PUT`

The following Java 17+ snippet illustrates the **cryptography and canonicalization for the `hmac-put-v1` contract**. It uses `javax.crypto.Mac` and `MessageDigest` with no web framework dependencies.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.Locale;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignedPutV1 {
    private static final String ALGORITHM = "HmacSHA256";
    private static final Base64.Encoder BASE64URL =
            Base64.getUrlEncoder().withoutPadding();

    private SignedPutV1() {}

    public record Parts(
            String method, String rawTarget, String publicHost,
            String contentType, String ifMatch, String clientId,
            String keyId, String timestamp, String nonce, byte[] rawBody) {}

    public static String canonical(Parts p)
            throws GeneralSecurityException {

        if (!"PUT".equals(p.method())) {
            throw new IllegalArgumentException("Only PUT is supported");
        }
        // Caller must validate header cardinality, request-target,
        // trusted host, If-Match strong ETag, and contract values.
        if (!"application/json".equals(p.contentType())) {
            throw new IllegalArgumentException("Invalid content type");
        }

        byte[] bodyHash = MessageDigest.getInstance("SHA-256")
                .digest(p.rawBody());
        String digestText = BASE64URL.encodeToString(bodyHash);

        return String.join("\n",
                "PUT",
                p.rawTarget(),
                "host:" + p.publicHost().toLowerCase(Locale.ROOT),
                "content-type:" + p.contentType(),
                "if-match:" + p.ifMatch(),
                "x-client-id:" + p.clientId(),
                "x-key-id:" + p.keyId(),
                "x-timestamp:" + p.timestamp(),
                "x-nonce:" + p.nonce(),
                "body-sha256:" + digestText);
    }

    private static byte[] hmac(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(canonicalBytes);
    }

    public static String sign(byte[] secret, Parts p)
            throws GeneralSecurityException {
        byte[] message = canonical(p).getBytes(StandardCharsets.UTF_8);
        return BASE64URL.encodeToString(hmac(secret, message));
    }

    public static boolean verify(
            byte[] secret, Parts received, String encodedSignature)
            throws GeneralSecurityException {

        // 32-byte HMAC-SHA256 => 43 unpadded Base64URL characters.
        if (encodedSignature == null ||
                !encodedSignature.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }

        final byte[] tag;
        try {
            tag = Base64.getUrlDecoder().decode(encodedSignature);
        } catch (IllegalArgumentException invalidEncoding) {
            return false;
        }

        if (tag.length != 32 ||
                !BASE64URL.encodeToString(tag).equals(encodedSignature)) {
            return false;
        }

        byte[] message = canonical(received)
                .getBytes(StandardCharsets.UTF_8);
        byte[] expected = hmac(secret, message);
        return MessageDigest.isEqual(expected, tag);
    }
}
```

### Client and server usage pattern

**Client:** Serialize the body to bytes **once**, pick the URI and headers, then build `Parts` with `method="PUT"`, the current `If-Match`, and a fresh timestamp/nonce. Call `SignedPutV1.sign(secret, parts)` and send **the exact method, URI, headers, and body** used for signing over HTTPS.

**Verifier:** Never trust a pre-built canonical string sent by the client. From the actually received request, extract the **effective method as the handler will execute it**, the raw target, the trusted public host, valid-cardinality headers, and the raw body; construct `Parts`. Look up the key by `(environment, clientId, keyId)`, check its status, and call `verify`. Only then record the nonce and establish the principal.

This snippet **is not a complete HTTP security filter**: it does not yet check timestamps, nonces, key rotation, tenant permissions, ETag validity, body size limits, duplicate headers, or proxy transformations. Those responsibilities must be implemented in the gateway/verifier/backend. Separating them helps learners see that **HMAC merely computes a tag over the prepared byte string**.

### Why use `MessageDigest.isEqual`?

A standard string comparison can exit early on the first differing character. For HMAC signatures, **decode the tag in fixed format -> verify 32 bytes -> compare bytes with `MessageDigest.isEqual`**. This is proper tag-handling practice, though it does not automatically make the entire endpoint "constant-time"; key lookup, parsers, and networking still have different execution branches.

## 8. Canonical `PUT` across proxies and API gateways

An HMAC signature is bound to the **bytes of the signing contract**, not to an abstract "REST meaning." A proxy can cause the client and verifier to stop signing the same thing:

| Scenario | Impact | Mitigation |
|---|---|---|
| Gateway strips `/api` prefix from URI | Client signs `/api/v1/...`, verifier sees `/v1/...` | Verify before rewrite or forward the original target via a trusted mechanism |
| Proxy replaces public `Host` with internal hostname | `host:` line in canonical request differs | Clear contract for public host source; trust only authorized proxies |
| Proxy decodes `%2F` or alters query | Signed URI differs from routed URI | Fixed percent-encoding/query rules; reject ambiguous inputs |
| Body is decompressed or JSON is re-serialized | `SHA-256(rawBody)` differs | Specify exact representation bytes that are signed and consumed by the handler |
| `If-Match` header is stripped or altered | Precondition protecting against lost updates is lost | Sign `If-Match` and reject if missing/mismatched |
| Duplicate `If-Match` or `X-Key-Id` headers | Different layers may read different values | Reject duplicate headers at ingress/verifier |
| Proxy or framework supports method override | Verifier checks one method, backend runs another | Disable override or bind effective method into the signing contract |

`Forwarded`, `X-Forwarded-Host`, or `X-Original-URI` headers **are not inherently trustworthy** when arriving from the Internet: clients can inject them directly. Only consume values created or overwritten by an **authorized** proxy over a protected internal hop.

**Crucial testing point:** run real requests end-to-end from client through ingress, proxy, verifier, and backend. Unit tests over two Java HMAC functions can pass while the production gateway alters the method, host, path, or body.

## 9. Replay, retry, and concurrency with `PUT`

Three situations may look alike yet require different decisions.

### 9.1. Replaying a signed request (*replay*)

An attacker can capture a valid `PUT` request and resend the **exact same method, URI, body, timestamp, nonce, and signature**. The HMAC still matches because the data has not changed.

Controls:

- Timestamp and nonce **must be inside the signed canonical request**.
- Verifier accepts timestamps only within a defined window (e.g., ±300 seconds with synchronized clocks).
- After the HMAC passes, record `(clientId, nonce)` via an **atomic insert-if-absent** operation in a store shared across all replicas.
- Nonce TTL must extend until the timestamp can no longer be valid, even for requests arriving early in the window.
- When the nonce store fails, sensitive update endpoints should **fail closed**: never execute `PUT` without replay protection.

### 9.2. Client retry after timeout

Suppose the first `PUT` **already updated** settings, but the response was lost:

- Resending the **same timestamp/nonce/signature**: the verifier may return a replay error. The client still does not know whether the prior operation succeeded.
- Re-signing the request with a **new nonce** and keeping `If-Match: "v7"`: if the first attempt updated the ETag to `"v8"`, the next attempt may receive **`412`**. That is expected optimistic concurrency behavior and does not by itself prove the first attempt failed.
- Recovery: the client performs an authenticated **GET of the current state**, compares it with the desired state, and proceeds to update only per policy and the new ETag. Never drop `If-Match` to force a retry to succeed.

### 9.3. Two clients updating concurrently

Both A and B read `ETag: "v7"`. Both sign distinct `PUT` requests with distinct nonces and the same `If-Match: "v7"`. The server must check the precondition and replace state **atomically**: one operation can succeed, while the other must receive `412` once the ETag has changed. Checking `If-Match` first and performing the update in a separate step without a transaction/concurrency guard can still suffer from lost updates.

**Remember:** the idempotency of the `PUT` method, nonce-based replay protection, and the `If-Match` condition solve **three different problems**.

## 10. Key rotation and authorization for `PUT`

### Key rotation

During key rotation, a client may sign a `PUT` with `keyId=k1` (old) or `keyId=k2` (new), depending on allowed configuration. The verifier looks up the **exact secret by `(environment, clientId, keyId)`** without trying all keys and without picking another tenant's key. The `X-Key-Id` header is **signed** in the canonical request.

Operational steps:

1. Provision the new secret `k2` over a protected channel; maintain isolation by tenant/environment.
2. Allow the verifier to validate `k2` and temporarily `k1` during a bounded transition period if policy permits.
3. Migrate the client to sign new `PUT`s with `k2`.
4. Revoke `k1`, invalidate stale caches, and monitor for requests still using the retired key.

If a key is compromised, an attacker can sign **new requests** with fresh timestamps/nonces; replay protection **does not replace key revocation**.

### Authentication is not authorization

For example, `partner-17` validly signs:

```http
PUT /v1/warehouses/WH-99/settings HTTP/1.1
X-Client-Id: partner-17
X-Key-Id: k2
If-Match: "v4"
X-Signature: <valid-tag-of-partner-17>
```

If `WH-99` belongs to another tenant, the verifier can authenticate **partner-17** via HMAC, yet the backend must still **deny permission to update warehouse WH-99**. A valid signature is not a license to update every resource. The backend trusts only the principal established by the verifier over a protected internal channel, never a client-supplied `X-Authenticated-Principal` header.

An "authenticated and well-formed" `PUT` can also be rejected due to body validation errors, an unsatisfied `If-Match` precondition, or business policy. Statuses `401` and `403` should be distinguished conceptually: **not validly authenticated** differs from **authenticated but unauthorized**.

## 11. Common errors and HTTP status codes

| Condition | Typical appropriate outcome | Notes |
|---|---|---|
| `PUT` succeeds creating a new resource | `201 Created` | Only when the API supports creation via `PUT` |
| `PUT` updates successfully with response representation | `200 OK` | May return the new representation |
| `PUT` updates successfully with no response body | `204 No Content` | Does not mean the client needs no business outcome verification |
| Malformed body or headers | `400 Bad Request` | Or error matching the API contract |
| Invalid signature/key | `401 Unauthorized` | Do not leak secrets or key-probing details |
| Principal lacks permission on resource | `403 Forbidden` | Separate authorization step |
| ETag mismatch when `If-Match` is sent | `412 Precondition Failed` | Resource is not replaced |
| API requires `If-Match` and request omits it | `428 Precondition Required` | If enforced by contract |
| Other business state conflict | `409 Conflict` | Do not conflate with `412` |
| Request overloaded or replay-store infrastructure failure | Per API policy, typically temporary failure | Never skip replay checks to "let it through" |

The table describes **common behavior**; exact status mappings belong to the service contract. Regardless of the error returned, the handler must make no state changes when authentication, replay protection, or authorization fails.

## 12. Integration test matrix for signed `PUT`

| Test | How to test | Expected result |
|---|---|---|
| Happy path | `PUT` with valid HMAC, fresh nonce, current `If-Match`, authorized | Updates once, returns success |
| Method altered | Sign `PUT`, send `POST`/`PATCH` with same body and signature | Rejected; other method is not executed |
| Method override | Send `POST` with `X-HTTP-Method-Override: PUT` outside contract | Rejected or never executed under an identity signed for another method |
| URI altered after signing | Change `WH-17` to `WH-99`, or modify query | HMAC fails if URI is signed |
| Body altered after signing | Modify `reorderThreshold` or add whitespace | HMAC fails when raw body digest is signed |
| Strip or alter `If-Match` | Sign `"v7"` then delete or change to `"v8"` | HMAC fails or rejected for missing header |
| Duplicate `If-Match` | Two different values through real proxy | Rejected; do not pick arbitrarily |
| Stale request | `If-Match: "v7"` while current ETag is `"v8"` | `412`; state unchanged |
| Two competing clients | Two different `PUT`s both with `If-Match: "v7"` | At most one update succeeds with atomic check |
| Bad timestamp | Expired/future timestamp | Does not reach handler |
| Sequential replay | Resend exact already-accepted request | Duplicate nonce; not executed again |
| Cross-replica replay | Two duplicate-nonce requests sent concurrently | At most one request passes the replay gate |
| Revoked key | Validly signed with `k1` secret after revocation | Rejected |
| Cross-tenant key | `clientId` B signed with secret A | Not authenticated as B |
| Valid HMAC, wrong permission | A signs `PUT` to a resource owned by B | Authn passes, authz denies |
| Proxy rewrite | Modify `Host`, path prefix, query encoding, or body | Canonical contract consistent or rejected |
| Retry after timeout | Sign new nonce with old ETag | May get `412`; client GETs to reconcile without dropping precondition |

In particular, **test through the real gateway/proxy**: unit tests on two Java HMAC functions will not catch method override, URI rewrites, or two frameworks parsing `If-Match` differently.

### Java tests at the canonical layer

For the `SignedPutV1` class in Section 7, you can test these properties:

```java
// Test pseudocode, assuming valid Parts and secret key are built:
String tag = SignedPutV1.sign(secret, validPut);
assert SignedPutV1.verify(secret, validPut, tag);

// Clone Parts but alter body bytes:
assert !SignedPutV1.verify(secret, tamperedBodyPut, tag);

// Clone Parts but alter If-Match:
assert !SignedPutV1.verify(secret, tamperedIfMatchPut, tag);

// If method is not PUT, canonical() must reject.
```

This is **test pseudocode**: `validPut`, `tamperedBodyPut`, and `tamperedIfMatchPut` are fixtures created by the learner. Tests for replay, ETag, key stores, and authorization must run outside `SignedPutV1`.

## 13. Hands-on exercise: safe warehouse configuration update

Design an API exposing `PUT /v1/warehouses/{warehouseId}/settings`. Each client belongs to a tenant and has `clientId`, `keyId`, and an HMAC-SHA256 shared secret. The API runs behind a reverse proxy with three verifier replicas, a shared nonce store, and ETag-managed resources.

Implement and verify the following:

1. Define the `settings` representation and clarify what state `PUT` **replaces**; explain how `PATCH` would differ.
2. Define the `hmac-put-v1` canonical contract including `PUT`, raw request-target, host, `Content-Type`, `If-Match`, client/key ID, timestamp, nonce, and body SHA-256.
3. Write a Java client that serializes the body once, fetches the ETag, generates a fresh nonce, computes HMAC with `javax.crypto.Mac`, and sends the exact signed request over HTTPS.
4. Write the verifier flow: reject duplicate headers and method overrides, look up the properly scoped key, compare tags safely, check timestamp/nonce, and create the principal.
5. Design the backend to verify `principal` authorization for `warehouseId` and then check `If-Match` **atomically** before writing.
6. Simulate a request that succeeds while its response is lost; describe why resending the same nonce is blocked, whereas sending a new nonce with the old ETag may receive `412`.
7. Test proxy path/host rewrites, changing `PUT -> POST`, modifying `If-Match`, altering body bytes, and sending duplicate nonces across two verifiers.
8. Describe rotating from `k1` to `k2`, revoking the old key, and testing that another tenant's warehouse cannot be accessed.

**Completion criteria:** Learners must be able to explain why **`PUT` is idempotent yet still requires HMAC, replay protection, and concurrency control**; fields shaping the `PUT` action must be signed; the backend must not execute tampered or unauthorized requests; retries must respect ETag.

---

## Key Takeaways

In `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, **`PUT` is an HTTP method with resource-state-replacement semantics**, so **the `PUT` method and target URI must be bound in the HMAC-signed canonical request**. For safe updates, you must also sign consequential headers such as `If-Match` and the raw body digest, combined with **timestamp/nonce replay protection**, **key rotation**, **gateway testing**, and separate **authorization**. **The idempotency of `PUT` does not replace any of those security or concurrency control mechanisms.**
