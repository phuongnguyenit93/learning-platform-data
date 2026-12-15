# PATCH Requests: Partial Resource Updates and Accurate Action Authentication with HMAC

In the **HTTP method** chapter, `PATCH` is the method that requests the server to apply a **patch document** to a target resource. For example, a client sends `PATCH /v1/orders/42` to update delivery instructions without resending the entire order. `PATCH` does not merely mean "edit a few JSON fields"; the **media type of the body** dictates how changes are applied, while operation permissions and version preconditions are controlled by the API.

This is the **PATCH request** lesson in the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module's goal is authenticating HTTP requests using **HMAC with a shared secret** and a **canonical request** including the method, URI, headers, or body per signing contract; verifying signatures, preventing replay with timestamps/nonces, managing key rotation, testing proxies/gateways, and distinguishing authentication from authorization. Therefore, this lesson examines both **PATCH semantics** and **which bytes must be signed** so an update request cannot be turned into another action.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Distinguish `PATCH` from `PUT` and `POST`; explain why PATCH is **not idempotent by default** and requires **atomic** update processing.
2. Read JSON Patch and JSON Merge Patch, analyzing `Content-Type`, JSON Pointer, operations, and the risk of modifying unintended fields.
3. Design an HMAC contract that signs exact `PATCH`, raw path/query, media type, `If-Match`, body digest, timestamp, nonce, and audience.
4. Combine `If-Match`/strong ETag to prevent lost updates; distinguish **precondition**, **replay prevention**, and **idempotency**.
5. Implement HMAC-SHA256 signing/verification core logic in Java 17; structure tests for proxies, gateways, the JSON Patch engine, and field-level authorization.

## 2. HTTP PATCH Semantics

Per RFC 5789, the body of a PATCH contains a set of instructions for modifying a resource. The server must understand the patch document format published by the API:

```http
PATCH /v1/orders/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json-patch+json
If-Match: "order-42-v7"

[{"op":"replace","path":"/deliveryInstructions","value":"Leave at reception"}]
```

Intent: update only `deliveryInstructions` on order 42, **provided** the current resource still matches strong ETag `"order-42-v7"`.

| Method | Typical behavior | Key point to note |
| --- | --- | --- |
| `GET` | Retrieve a representation of a resource. | Safe; reading may still require HMAC and authorization. |
| `PUT` | Create/replace target resource state with the submitted representation. | Idempotent in HTTP semantics. |
| **`PATCH`** | Apply modification instructions from a patch document. | **Not idempotent by default**; depends on specific operations. |
| `POST` | Process representation per target resource semantics. | Often creates or triggers an action; not equivalent to PATCH. |
| `DELETE` | Request removal of target resource association. | Idempotent in HTTP semantics; still requires delete permission. |

A `PATCH` `replace /status` with the same value can produce the same state when called repeatedly. Conversely, `add /tags/-` appending an element to the end of an array will create duplicates if reapplied. Therefore, do not assume every PATCH is idempotent merely because it is a "partial update."

**Atomicity:** PATCH must be applied **all-or-nothing**; if the third operation fails, the effects of the first two operations must be rolled back. Never let another request observe a partially applied update. With databases, place the version check and changes inside the same transaction or equivalent conditional update mechanism.

A successful response may be `204 No Content` or `200 OK` when returning the updated representation. The server may return a new ETag, such as `ETag: "order-42-v8"`, for the client to use as the precondition on the next edit.

## 3. JSON Patch and JSON Merge Patch are not the same

`PATCH` specifies the method, whereas **`Content-Type`** specifies how to interpret the body. Two common formats:

### 3.1. JSON Patch — `application/json-patch+json`

JSON Patch (RFC 6902) is an **ordered array of operations**:

```json
[
  {"op":"test","path":"/status","value":"draft"},
  {"op":"replace","path":"/deliveryInstructions","value":"Leave at reception"},
  {"op":"add","path":"/tags/-","value":"priority"}
]
```

| Operation | Meaning | Processing risk |
| --- | --- | --- |
| `add` | Add/set a value. | `/tags/-` can append duplicates on retry. |
| `remove` | Remove value at path. | Must verify existence and delete permission. |
| `replace` | Replace value at existing path. | Check field edit permission and value constraints. |
| `move` | Move from `from` to `path`. | Check read/delete permission on source and write permission on destination. |
| `copy` | Copy from `from` to `path`. | Prevent copying sensitive data to a less-protected location. |
| `test` | Compare current value and fail if mismatched. | Must not ignore a failed test; roll back the entire patch. |

`path` and `from` use **JSON Pointer** (RFC 6901), which differs from a URL path. A key named `a/b` is represented as `/a~1b`; `~` is escaped as `~0`. The backend must validate paths **after the engine decodes the JSON Pointer**. Checking permissions against the raw string while letting the engine resolve a different path can create an authorization bypass vulnerability.

Never execute operations partially. If `test` fails, or the final operation is invalid, the server must reject the entire patch leaving no intermediate changes.

### 3.2. JSON Merge Patch — `application/merge-patch+json`

JSON Merge Patch (RFC 7396) uses an object describing the portion to merge:

```json
{
  "deliveryInstructions": "Leave at reception",
  "secondaryPhone": null
}
```

In Merge Patch, a member with value `null` means **delete that member** from the target object; it does not generally mean "write a null value." Arrays are typically **replaced wholesale**, with no append-at-`-` operation like JSON Patch. Merge Patch suits certain simple property updates, though caution is needed for resources with many legitimate null values or large arrays.

**The V1 contract throughout this lesson selects JSON Patch.** The endpoint accepts only `application/json-patch+json`. If an API supports Merge Patch, it must declare a separate media type and test the corresponding parser, validation, and authorization. Never allow the same signature to remain valid if an intermediary changes `Content-Type` so the body is interpreted under a different format.

An `Accept-Patch` header can be used in `OPTIONS` responses to advertise supported patch media types. Authentication policy for `OPTIONS`/preflight is a separate routing concern.

## 4. If-Match and ETag: protecting the state that PATCH will modify

PATCH often depends on **current state**. If clients A and B both read a resource at version `v7` and client B updates first, a PATCH from A could overwrite the new change if not version-bound.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Order API
    A->>S: GET /orders/42
    S-->>A: 200 + ETag "order-42-v7"
    B->>S: PATCH + If-Match "order-42-v7"
    S-->>B: 204 + ETag "order-42-v8"
    A->>S: PATCH + If-Match "order-42-v7"
    S-->>A: 412 Precondition Failed
```

`If-Match` uses **strong comparison** against the current representation's entity-tag. Weak ETags of the form `W/"..."` do not satisfy strong comparison for `If-Match`. If the precondition no longer holds, the server typically returns **`412 Precondition Failed`**. If the API requires a precondition and the client omits it, it can return **`428 Precondition Required`**.

An ETag is an **opaque token** issued by the server. Strings like `"order-42-v7"` are just easy-to-read examples; do not build business logic by parsing `"v7"` out of the ETag.

Checking the ETag and applying changes must be **one atomic operation on resource state**. Reading the ETag in one transaction and applying the patch in another can create a race condition.

**In this lesson's HMAC contract, `If-Match` is a signed header.** If the signature protects only method/URI/body while omitting `If-Match`, an intermediary could alter the update condition in transit while the signature stays valid. When a client decides to update against the new version after a `412`, it must create a **new request, new timestamp/nonce, and new signature**.

## 5. Selecting which PATCH components to sign

There is no universal canonical request across all HMAC systems. Sender and receiver must follow the same contract, named **HMAC-SHA256-V1** here:

| Data part | Illustrative rule |
| --- | --- |
| Algorithm | HMAC-SHA256, **full 32-byte** tag. |
| Signature format | `X-Signature: v1=<standard padded Base64>`. |
| Key ID | `X-Key-Id` header referencing an ACTIVE credential and client secret. |
| Method | Exact **`PATCH`**, never auto-converting `patch` to `PATCH`. |
| Request target | Raw origin-form path + raw query if present; preserve ordering and percent-encoding. |
| Audience | Fixed value `orders-api-prod` signed to bind environment/service. |
| Content type | Single header value, exact `application/json-patch+json`. |
| Update precondition | Strong ETag from `If-Match`, signed. |
| Timestamp/nonce | Signed `X-Timestamp` and `X-Nonce` headers, checked for freshness/replay. |
| Body | Lowercase hex of SHA-256 over **raw body bytes**. |
| Line joining | UTF-8, LF (`\n`) between lines; **no trailing LF**. |

Outbound request:

```http
PATCH /v1/orders/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json-patch+json
If-Match: "order-42-v7"
X-Key-Id: partner-a-202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: Zq8DxKtUokcwPGNj3d_yvQ
X-Signature: v1=<BASE64_HMAC_SHA256>

[{"op":"replace","path":"/deliveryInstructions","value":"Leave at reception"}]
```

Corresponding canonical string:

```text
HMAC-SHA256-V1
orders-api-prod
PATCH
/v1/orders/42
content-type:application/json-patch+json
if-match:"order-42-v7"
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:Zq8DxKtUokcwPGNj3d_yvQ
sha256:<LOWERCASE_HEX_OF_SHA256_RAW_BODY>
```

Segments in `<...>` are **placeholders**, not actual signature or digest values. The client computes SHA-256 over the **exact JSON Patch bytes sent**, fills the digest into the last line, and then computes:

\[
\text{signatureBytes} = \operatorname{HMAC}_{\mathrm{SHA256}}
  (\text{sharedSecret}, \operatorname{UTF8}(\text{canonicalRequest}))
\]

The signature is Base64-encoded and prefixed with `v1=`. The server must **reconstruct the canonical request itself from the received method/URI/headers/body**, look up the shared secret via key ID, and recompute the HMAC for comparison. The `X-Signature` header is not included in the signed data.

### What changes must produce a different signature?

| Change | Why the MAC changes |
| --- | --- |
| `PATCH` -> `PUT` or `POST` | Method is a signed line. |
| `/v1/orders/42` -> `/v1/orders/43` | Raw request target is signed. |
| `If-Match: "order-42-v7"` -> `"order-42-v8"` | Version precondition is signed. |
| JSON Patch -> JSON Merge Patch | Media type is signed, and parser semantics change as well. |
| Add whitespace, reorder operations, or alter body values | Raw body digest differs, even if JSON may sometimes be semantically equivalent. |
| Change timestamp/nonce | Signed data differs and freshness must be checked. |

Never hash a parsed and re-serialized JSON object if the contract requires **raw body**. SDKs must transmit the exact bytes they signed.

## 6. PATCH processing flow: authentication vs. updating

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway/HMAC verifier
    participant K as Credential registry
    participant N as Shared nonce store
    participant B as Business API/DB
    C->>G: PATCH + keyId + If-Match + nonce + signature + body
    G->>K: Look up keyId for right audience and validity
    K-->>G: Secret + clientId
    G->>G: Build canonical bytes and verify full HMAC
    G->>N: Atomic nonce claim after valid MAC
    N-->>G: Fresh or replay
    alt Authenticated + fresh
        G->>B: Authenticated principal + request
        B->>B: Check tenant/resource/field permissions
        B->>B: Atomic strong ETag check + apply all operations
        B-->>C: 204 + new ETag or PATCH/precondition error
    else Invalid signature or replay
        G-->>C: Reject, produce no side effects
    end
```

Processing order in the backend:

1. **Validate HTTP:** accept only exact-byte `PATCH` token, valid raw target, non-duplicate signed headers, exact Content-Type, body within size limits.
2. **Look up credential:** key ID must be ACTIVE, match audience/environment, not be revoked, and map to **one** secret. Never use unverified `X-Key-Id` as client identity.
3. **Verify HMAC:** hash raw body directly, build canonical request, compute HMAC-SHA256; compare all 32 bytes using a safe comparison API.
4. **Check freshness:** timestamp within window; claim `(keyId, nonce)` atomically in a shared store **after signature validation and before mutation**.
5. **Authorize:** verify client permissions on the resource and every field/JSON Pointer that the patch reads, writes, removes, or moves.
6. **Conditional atomic patch:** verify current strong ETag with `If-Match` inside a transaction, then apply all operations or roll back. Return status/ETag per contract.

If `If-Match` mismatches, the verified request's nonce may **already have been claimed**. The client re-reads the state, decides on the new patch, generates a new timestamp/nonce, and re-signs; never reuse the old signature/nonce.

## 7. Java 17: generating canonical PATCH and verifying HMAC-SHA256

The following example focuses on the **cryptographic core**. It does not include a JSON Patch engine, HTTP middleware, credential registry, nonce store, or transactions. `PatchRequest` must be built by the HTTP adapter from the method, raw target, headers, and **actual raw body bytes received** at the trust boundary.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignedPatchV1 {
    private static final String ALGO = "HmacSHA256";
    private static final String PREFIX = "v1=";
    private static final String MEDIA_TYPE = "application/json-patch+json";

    private SignedPatchV1() {}

    public record PatchRequest(
            String method,
            String rawTarget,
            String contentType,
            String ifMatch,
            String keyId,
            String timestamp,
            String nonce,
            byte[] rawBody) {}

    private static void validate(PatchRequest r) {
        if (r == null || !"PATCH".equals(r.method())
                || !MEDIA_TYPE.equals(r.contentType())
                || r.rawTarget() == null
                || !r.rawTarget().startsWith("/")
                || r.rawTarget().startsWith("//")
                || r.rawTarget().length() > 4096
                || r.keyId() == null
                || !r.keyId().matches("[A-Za-z0-9:_-]{1,80}")
                || r.ifMatch() == null
                || !r.ifMatch().matches("\"[A-Za-z0-9._-]{1,128}\"")
                || r.timestamp() == null
                || !r.timestamp().matches(
                    "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                    + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
                || r.nonce() == null
                || !r.nonce().matches("[A-Za-z0-9_-]{22,128}")
                || r.rawBody() == null
                || r.rawBody().length > 65536) {
            throw new IllegalArgumentException("Invalid PATCH signing fields");
        }
        // Minimal check only; adapter/gateway must still prevent
        // path normalization, encoded delimiters, and parser ambiguity.
        for (int i = 0; i < r.rawTarget().length(); i++) {
            char c = r.rawTarget().charAt(i);
            if (c < 0x21 || c > 0x7e || c == '#' || c == '\\') {
                throw new IllegalArgumentException("Unsafe raw target");
            }
            if (c == '%') {
                if (i + 2 >= r.rawTarget().length()
                        || Character.digit(r.rawTarget().charAt(i + 1), 16) < 0
                        || Character.digit(r.rawTarget().charAt(i + 2), 16) < 0) {
                    throw new IllegalArgumentException("Invalid percent escape");
                }
                i += 2;
            }
        }
    }

    public static byte[] canonicalBytes(PatchRequest r)
            throws GeneralSecurityException {
        validate(r);
        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(r.rawBody()));
        String canonical = String.join("\n",
                "HMAC-SHA256-V1",
                "orders-api-prod",
                r.method(),
                r.rawTarget(),
                "content-type:" + r.contentType(),
                "if-match:" + r.ifMatch(),
                "x-key-id:" + r.keyId(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                "sha256:" + bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] secret, byte[] data)
            throws GeneralSecurityException {
        // Production credential policy for the example: >= 32 random bytes.
        if (secret == null || secret.length < 32) {
            throw new IllegalStateException("Invalid HMAC credential");
        }
        Mac mac = Mac.getInstance(ALGO);
        mac.init(new SecretKeySpec(secret, ALGO));
        return mac.doFinal(data);
    }

    public static String sign(byte[] secret, PatchRequest request)
            throws GeneralSecurityException {
        return PREFIX + Base64.getEncoder().encodeToString(
                hmac(secret, canonicalBytes(request)));
    }

    public static boolean verify(
            byte[] activeSecret, PatchRequest received, String header)
            throws GeneralSecurityException {
        if (header == null || !header.startsWith(PREFIX)) {
            return false;
        }
        String encoded = header.substring(PREFIX.length());
        byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(encoded);
        } catch (IllegalArgumentException badBase64) {
            return false;
        }
        if (supplied.length != 32
                || !Base64.getEncoder().encodeToString(supplied).equals(encoded)) {
            return false;
        }
        byte[] expected = hmac(activeSecret, canonicalBytes(received));
        return MessageDigest.isEqual(expected, supplied);
    }

    public static void main(String[] args) throws Exception {
        byte[] testSecret = new byte[32]; // For test only
        Arrays.fill(testSecret, (byte) 0x4b);
        byte[] body = ("[{\"op\":\"replace\",\"path\":\"/deliveryInstructions\","
                + "\"value\":\"Leave at reception\"}]")
                .getBytes(StandardCharsets.UTF_8);
        PatchRequest original = new PatchRequest(
                "PATCH", "/v1/orders/42", MEDIA_TYPE, "\"order-42-v7\"",
                "partner-a-202611", "2026-11-28T02:00:00Z",
                "Zq8DxKtUokcwPGNj3d_yvQ", body);

        String signature = sign(testSecret, original);
        if (!verify(testSecret, original, signature)) {
            throw new AssertionError("Valid PATCH rejected");
        }

        PatchRequest changedIfMatch = new PatchRequest(
                "PATCH", original.rawTarget(), MEDIA_TYPE, "\"order-42-v8\"",
                original.keyId(), original.timestamp(), original.nonce(), body);
        if (verify(testSecret, changedIfMatch, signature)) {
            throw new AssertionError("If-Match tampering accepted");
        }

        PatchRequest changedTarget = new PatchRequest(
                "PATCH", "/v1/orders/43", MEDIA_TYPE, original.ifMatch(),
                original.keyId(), original.timestamp(), original.nonce(), body);
        if (verify(testSecret, changedTarget, signature)) {
            throw new AssertionError("Target tampering accepted");
        }
        System.out.println("PATCH HMAC sample checks passed.");
    }
}
```

In this example, Java's `MessageDigest.isEqual` compares the **MAC output in bytes**, whereas Base64 is merely how the 32 bytes are transmitted in the HTTP header. The contract requires standard padded Base64, so the code checks by re-encoding and comparing against the input to reject non-canonical forms. Signature mismatch returns `false`; secret/provider errors are infrastructure configuration errors to be handled separately.

**Limitations to address during integration:**

- The HTTP adapter must reject duplicate signed headers, validate request target and method from a trusted parser, enforce body/header limits, and preserve raw bytes. This code does not by itself address all forms of path traversal, double decoding, or router discrepancies.
- The registry maps `keyId` to **exactly one** ACTIVE secret, along with audience/environment and client ID. Secrets must be provisioned from a cryptographic random generator and managed securely.
- Timestamp must be parsed with `Instant.parse` and compared against the server clock; nonce must have sufficient entropy (e.g., 128 random bits) and be claimed atomically in a shared store. Regex checks in the example **only validate format** and do not enforce replay prevention.
- The JSON Patch engine parses per RFC 6902, checks paths and field-level permissions, and applies changes atomically with the `If-Match` check. The cryptographic core does not execute patches.
- With `PatchRequest` holding `byte[]`, avoid mutating the body after signing; in a production layer, copy the array on receipt/read or use an immutable byte container.
- If adding `Idempotency-Key` to headers governing retry behavior, include it in the signing contract and bind the key to client/target/request fingerprint.

### Java HttpClient sending the PATCH method

Java 17's `java.net.http.HttpRequest.Builder` can send PATCH using `method("PATCH", BodyPublishers.ofByteArray(rawBody))`:

```java
// uri, rawBody, timestamp, nonce, and signature are built from the same request.
java.net.http.HttpRequest request =
        java.net.http.HttpRequest.newBuilder(uri)
        .header("Content-Type", "application/json-patch+json")
        .header("If-Match", "\"order-42-v7\"")
        .header("X-Key-Id", "partner-a-202611")
        .header("X-Timestamp", timestamp)
        .header("X-Nonce", nonce)
        .header("X-Signature", signature)
        .method("PATCH",
                java.net.http.HttpRequest.BodyPublishers.ofByteArray(rawBody))
        .build();
```

This is an **integration snippet**, not a standalone runnable class: `uri`, `rawBody`, and header variables must be constructed from the exact dataset the client signed. Test the actual URI transmitted (especially `:path` in HTTP/2), body bytes, and proxy request transformations to ensure the verifier reconstructs the identical canonical string.

## 8. Replay, retry, ETag, and idempotency solve different problems

| Mechanism | What does it protect? | PATCH example |
| --- | --- | --- |
| **HMAC** | Integrity of signed components and possession of the shared secret. | Changing `PATCH` to `POST` or altering body while keeping old signature is blocked. |
| **Timestamp + nonce** | Bounds age and blocks resending the **same signed request**. | Copying the exact request and nonce a second time is rejected. |
| **`If-Match`** | Updates only if the resource version still matches. | If ETag changed from `v7` to `v8`, returns `412`. |
| **Idempotency key** (if supported) | Retries of the same business intent are not executed multiple times. | `add /tags/-` re-signed with a new nonce is not inserted twice unexpectedly. |

With a **±300-second** timestamp window, a request timestamped 300 seconds in the future can be received early and remain valid up to roughly 600 seconds after initial receipt. The nonce must be retained **until after `timestamp + window`, plus a safety margin**, or have a sufficiently long TTL; keeping it for 300 seconds from first receipt can reopen the replay window. The nonce store must be shared across instances, claim atomically (*insert-if-absent*), and **fail closed** if the store fails.

On retry, the client should generate a fresh timestamp/nonce and recompute the signature. If the PATCH is non-idempotent, business idempotency or re-checking the version via ETag is required. `If-Match` helps prevent updates against stale versions, though it does not guarantee protection against all repeated side effects—for example, an operation that does not change the ETag or emits events outside the resource.

## 9. Key rotation does not change permissions on PATCH

During rotation, a client may have two credential versions:

| Key ID | Secret | Client principal | Status |
| --- | --- | --- | --- |
| `partner-a-202611` | Secret A | `partner-a` | ACTIVE during overlap period. |
| `partner-a-202702` | Secret B | `partner-a` | New ACTIVE. |
| `partner-a-202608` | Revoked | `partner-a` | REVOKED; rejected. |

Whichever key ID the request declares, the verifier uses **only that key ID's secret**. Never try all secrets when a signature fails. Once a credential is revoked, propagate status quickly to gateways/caches; if a secret leaks, replace the actual secret rather than just renaming the key ID.

**Authentication is not authorization:** a valid HMAC under principal `partner-a` does not grant permission to edit every field in an order. For example, a client allowed to edit only `/deliveryInstructions` sends:

```json
[{"op":"replace","path":"/totalAmount","value":0}]
```

The server must **deny due to insufficient permissions**, even when signature, timestamp, nonce, and ETag are all valid. For `move` and `copy`, inspect both `from` and `path`; avoid copying data like `paymentToken` into a public field. JSON Pointers must be parsed/decoded per specification before applying field policies. Beyond authorization comes business validation: order status, monetary values, editability after shipment, etc.

## 10. Testing PATCH through proxies/gateways

| Intermediate transformation | Impact on authentication and execution |
| --- | --- |
| `PATCH` changed to `POST` or middleware uses `X-HTTP-Method-Override`. | Canonical method differs; disallow overrides outside signing contract. |
| Gateway rewrites `/public/v1/orders/42` to `/v1/orders/42`. | Raw target differs; verify before rewrite or forward original raw target over a trusted channel. |
| Proxy alters `If-Match`. | When the header is properly signed, HMAC detects the change. |
| `Content-Type` modified or duplicate headers merged. | May switch media type parser or canonical bytes; reject ambiguity. |
| JSON Patch parsed and re-serialized. | Raw body bytes/digest change, causing MAC mismatch. |
| HTTP/2 `:method`/`:path` translated to HTTP/1.1. | Must preserve method and raw target per contract; test percent-encoding/queries too. |
| External client sends forged `X-Authenticated-Client`. | Gateway must strip self-asserted headers; backend trusts principal only from protected internal channel. |

Choose the HMAC verification point along a **trust boundary before rewrites** whenever possible. If the backend verifies after rewrites, design an explicit trusted channel carrying original data and test it end-to-end. Never take client-supplied `X-Original-URI` or `X-Forwarded-*` as the source for the canonical request.

## 11. Error codes and safe error reporting

| Situation | Usually appropriate HTTP code |
| --- | --- |
| Missing/invalid signature, invalid credential, or replay | `401 Unauthorized` or corresponding auth error code per contract. |
| Valid HMAC, lacking resource/field permission | `403 Forbidden`. |
| Malformed JSON or invalid JSON Patch structure | `400 Bad Request`. |
| Unsupported PATCH media type | `415 Unsupported Media Type`. |
| Syntactically valid patch violating content/business constraints | `422 Unprocessable Content`. |
| Resource state conflict outside specific precondition error | `409 Conflict` when appropriate. |
| Strong ETag in `If-Match` does not match | `412 Precondition Failed`. |
| Endpoint requires `If-Match` and request omits it | `428 Precondition Required`, if enforced by API. |
| Success without body / with body | `204 No Content` / `200 OK`. |

Non-existent resources typically return `404 Not Found`. On secret manager/provider or nonce store failures, **fail closed** and record appropriate operational errors (`5xx` when appropriate), rather than turning infrastructure outages into claims that "the client signed wrongly." External error messages must never contain secrets, canonical requests with sensitive data, key registry details, or full MACs.

## 12. PATCH request test matrix

| Test case | Expected result |
| --- | --- |
| Valid PATCH, ACTIVE key, matching strong ETag, fresh nonce, authorized. | Authenticated and updated atomically; returns new ETag. |
| Keep PATCH signature but change method to `POST`/`PUT`. | Method/signature rejected under V1. |
| Change `/v1/orders/42` to `/v1/orders/43`. | Old MAC does not match. |
| Change `application/json-patch+json` to `application/merge-patch+json`. | MAC differs and/or media type rejected. |
| Modify `If-Match` while keeping signature. | Old MAC does not match. |
| Valid HMAC, but strong ETag changed from v7 to v8. | `412`; data untouched. |
| Valid HMAC, but `If-Match` missing on required endpoint. | Rejected (`428` per policy). |
| JSON Patch `test` fails before a later operation. | Whole patch rolled back; no partial update. |
| Third operation fails after two valid operations. | Zero changes remain in DB. |
| `add /tags/-` retried with a new nonce. | Idempotency or business logic prevents unintended duplicate insertion. |
| `copy` from forbidden field to allowed field. | Rejected for lacking permission on `from`. |
| Patch edits `totalAmount` outside scope. | Authentication may succeed; authorization denies. |
| Semantically identical body with different order/whitespace. | If raw bytes differ, digest and MAC differ. |
| Replay same nonce to two gateways simultaneously. | Atomic nonce store allows only one claim. |
| Timestamp outside window or REVOKED credential. | Rejected even if signature was computed with the old secret. |
| Gateway alters method, URI, signed header, or body. | Integration test detects mismatch and confirms router executes the exact signed target/method. |

Maintain **cross-language test vectors** with test secret, method, raw target, signed headers, timestamp, nonce, raw body bytes, body hash, canonical UTF-8, and HMAC output in hex/Base64. Also run integration tests through the gateway, JSON Patch engine, and DB transactions; unit testing HMAC on a pre-built string will not catch parser, concurrency, or field-authorization bugs.

## 13. Self-check exercises

**Exercise 1 — Is retrying PATCH safe?** The body contains `{"op":"add","path":"/tags/-","value":"rush"}`. The client resends with a new nonce. Is it guaranteed that the resource will not change further?

*Answer:* No. An `add` to the end of an array can append a second element. HMAC and nonces authenticate and prevent request replay; they do not automatically provide business idempotency.

**Exercise 2 — Must If-Match be signed?** A client signs method/path/body without signing `If-Match`. A proxy alters `"order-42-v7"` to `"order-42-v8"`. Will HMAC detect it?

*Answer:* No, because HMAC protects only fields included in the canonical request. In V1, `If-Match` must be signed to bind the precondition and update policy.

**Exercise 3 — JSON Pointer and authorization.** A client is permitted to edit `/deliveryInstructions` but sends JSON Patch `{"op":"copy","from":"/paymentToken","path":"/deliveryInstructions"}`. The signature is valid. Should it be accepted?

*Answer:* No. You must check read permission on the source, write permission on the destination, and protection of sensitive data; authentication does not grant automatic authorization.

**Exercise 4 — Why does `412` still consume the nonce?** A request passed HMAC verification and claimed the nonce, but the ETag did not match. Can the client resend using the same nonce?

*Answer:* No. That nonce has already been consumed by that request. The client reads the resource again, decides on an updated patch, issues a new timestamp/nonce, and signs a new request.

**Exercise 5 — Middleware turns PATCH into POST.** The verifier sees PATCH, while the backend executes POST. Can this be "fixed" by uppercasing/changing the method inside the canonical string?

*Answer:* No. The verified method must be preserved all the way to the handler, or a dedicated contract must bind both original and effective methods; never silently alter semantics after signature verification.

## 14. Key Takeaways

**PATCH requests applying a patch document according to a specific media type, with atomic updates, and is not idempotent by default.** JSON Patch and JSON Merge Patch have different semantics; the backend must enforce the proper format and check permissions across all modified paths.

For HMAC HTTP authentication, sign **`PATCH` + raw request target + `Content-Type` + `If-Match` + raw body digest + timestamp/nonce + audience** according to a fixed contract. Verifying the signature only proves the credential and integrity of signed fields. Making PATCH safe also requires freshness, key rotation, strong ETags in transactions, resource/field-level authorization, payload limits, and real testing across proxies/gateways.
