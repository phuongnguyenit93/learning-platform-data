# Client capability in Algorithm agility for HMAC HTTP request authentication

## 1. Context and objectives

In the **Algorithm agility** chapter, the **Client capability** lesson explains how clients and servers recognize which signing algorithm suites/modes each side **can implement**, select one that complies with **server policy**, and safely transition signing suites across versions without breaking supported clients.

This belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module: authenticating HTTP requests via **HMAC with a shared secret**; building a **canonical request** from method, URI, headers, and/or body; verifying signatures, preventing replay via timestamps/nonces, managing key rotation, testing through proxies/gateways, and separating **authentication** from **authorization**.

A common requirement: an API initially uses HMAC-SHA256; later the engineering team wants to add HMAC-SHA512, revise canonicalization rules, or retire an older version. Java clients, mobile SDKs, partners, and long-running machines may not upgrade at the same time. If the server simply switches algorithms without a compatibility contract, valid requests start receiving 401. Conversely, if the server "tries every algorithm/key until one matches", the system can introduce **downgrade paths**, parser ambiguity, and unbounded verification cost.

**Learning objectives:**

- Distinguish **capability** (what the client can execute), **preference** (what the client prefers), **server policy** (what the server permits), and **negotiated/selected suite** (what a given request actually uses).
- Design a set of **versioned suite IDs** binding the algorithm, tag format, canonical request, secret/key scope, and acceptance policy.
- Understand how to advertise support via SDK documentation, provisioning/configuration, or capability discovery without handing security choices to unauthenticated headers.
- Prevent `none`, policy-disallowed SHA-1, "try all", silent fallback, and signature confusion.
- Understand when an algorithm change requires a separate **key rotation**, when it requires a new canonical contract version, and how to migrate client by client.
- Implement Java/JCA examples checking suites against an allowlist, comparing MACs byte-by-byte, handling timestamps/nonces, and integrating with Spring Security.
- Write contract tests, compatibility matrices, gateway tests, rollback/runbooks, and metrics that never leak shared secrets.

In this lesson, **capability is not proof of identity**: a client header self-declaring "I support HMAC-SHA512" does not prove the client knows the key. Only a verified signature using the **right suite, right key, and right message** provides cryptographic proof for a request.

## 2. Terminology: capability vs. acceptance policy

Suppose the system defines two versions:

- `HMAC-V1`: canonical contract V1 + HMAC-SHA256, full 32-byte tag.
- `HMAC-V2`: canonical contract V2 + HMAC-SHA512, full 64-byte tag.

These names are **illustrative API conventions**, not standard suite IDs automatically published by Java or Spring Security. HMAC-SHA512 does not automatically make an entire system more secure if the secret is weak, fields are omitted from signing, or the nonce guard is skipped. Changing algorithms must be driven by the threat model and compatibility requirements.

| Concept | Decided by whom? | Example | Security meaning |
| --- | --- | --- | --- |
| Client capability | Client SDK/runtime and configuration | `supports=["HMAC-V1","HMAC-V2"]` | Only states what the client **can** execute, not what the current request uses. |
| Client preference | Client within permitted bounds | `preferred="HMAC-V2"` | Helps pick an option, but cannot override server policy. |
| Server-supported suites | Server implementation and deployment | `implemented={"HMAC-V1","HMAC-V2"}` | The set of suites verifier code is capable of handling. |
| Server-allowed suites | Security policy per API/client/key/time | `allowed={"HMAC-V2"}` after sunset | **Mandatory restriction**; clients cannot expand it themselves. |
| Credential binding | Trusted credential store | Key `k-22` only uses `HMAC-V2` | Prevents a key from being interpreted under a disallowed suite. |
| Selected suite | Explicitly declared per request | `X-Hmac-Version: HMAC-V2` | Must be checked against policy and **included in signed data**. |
| Deployment readiness | State of backends/gateways/nodes | 100% of verifiers support V2 | Ensures rollout does not cause sporadic 401s. |
| Authorization | Permission policy after authentication | `orders:write` | Cannot be inferred from capability or a stronger algorithm. |

Selection can be modeled as:

```text
clientImplemented = {HMAC-V1, HMAC-V2}
serverAllowedForCredential = {HMAC-V2}
endpointAllowed = {HMAC-V2}
usable = intersection(clientImplemented,
                      serverAllowedForCredential,
                      endpointAllowed)

selected = HMAC-V2   # if in usable
```

Set intersection is a configuration computation, **not an automatically secure cryptographic negotiation protocol**. Every server-allowed set must originate from trusted configuration/credential state, never from an `X-Client-Capabilities` header sent by an unauthenticated caller.

## 3. Client capability covers more than a hash name

A client claiming to "support HMAC-SHA512" is not guaranteed to interoperate with a V2 server. Capability must reflect the entire set of compatibility rules:

| Capability dimension | Question to answer | Consequence if overlooked |
| --- | --- | --- |
| HMAC algorithm | Java `HmacSHA256` or `HmacSHA512`; which crypto provider? | Client cannot compute MAC or picks the wrong algorithm. |
| Secret/key representation | Is the key provisioned as raw bytes, UTF-8, Base64-decoded, or hex-decoded? | Identical config text yields different key bytes. |
| Signature encoding | 32/64-byte tag, padded standard Base64 or hex? | Verifier rejects or decodes ambiguously. |
| Canonical request version | Line order, trailing LF, URI percent-encoding, signed header grammar? | Different MAC despite matching algorithm. |
| Body support | Raw body, `SHA-256(body)`, identity content-encoding, streaming/chunk signing? | Failures on uploads, JSON serializers, gzip. |
| Timestamp | Integer UTC seconds, milliseconds, allowed clock skew? | Requests rejected as expired/future, broken replay window. |
| Nonce | Format, uniqueness, header placement, replay namespace? | Replay window gaps or 401s from nonce collisions. |
| TLS/gateway | Public URI/authority, header forwarding, verify before/after rewrite? | Signatures only pass when bypassing the gateway. |
| Key lifecycle | Active/verify-only/revoked, key ID, and validity period? | Client selects an expired or out-of-scope key. |
| Platform support | JDK/provider, legacy devices, firmware, and rollout constraints? | A cohort of clients cannot upgrade to V2 on time. |

Therefore, use a **suite ID tied to a versioned contract** instead of passing a bare algorithm string and hoping all components interpret it identically.

For example, `HMAC-V2` can uniquely specify: `HmacSHA512`, 64-byte tag in standard Base64, 10-line canonical format without trailing LF, integer UTC seconds timestamp, mandatory nonce, and SHA-256 body digest of body bytes. Using SHA-256 to hash the body in a suite with HMAC-SHA512 is **not a technical defect**, but it must be defined and reviewed explicitly; never infer the body hash algorithm merely from the HMAC name.

## 4. From capability to selected suite without downgrade

### 4.1. A safe suite selection flow

In the illustrative design:

1. The SDK ships with a **built/tested** capability list, e.g., supporting V1 and V2.
2. The client learns its **minimum policy** from trusted provisioning/config: this partner requires at least V2 from the cutover date and must not use V1 afterward.
3. The server publishes or provisions currently allowed suites with versions/validity windows. The client verifies the **trusted source and expiration** of that metadata.
4. The client picks the preferred suite **within the intersection of client-implemented and server-allowed**, following the published priority order.
5. The client retrieves the exact key ID/secret dedicated to that suite, builds the version-specific canonical request, and signs **version and suite identity** along with the remaining fields.
6. The server reads the suite ID as *untrusted* data, checks the allowlist per endpoint/client/key, and verifies tag, timestamp, and nonce. Only when all pass does it establish an authenticated principal.
7. If the intersection is empty, the client **fails closed / reports incompatibility**, rather than dropping to an older version prohibited by policy.

```mermaid
flowchart TD
    A["Tested SDK capabilities"] --> C["Intersect per trusted server/client policy"]
    B["Server allowed suites + key policy"] --> C
    C --> D{"Permitted suite exists?"}
    D -->|No| X["Fail closed; upgrade client or provision key"]
    D -->|Yes| E["Select suite by defined priority order"]
    E --> F["Sign version, suite, method, URI, headers/body, timestamp, nonce"]
    F --> G["HTTP request over TLS/gateway"]
    G --> H["Verifier checks suite and key binding per policy"]
    H --> I["Canonical bytes + HMAC verify"]
    I --> J["Timestamp/nonce replay guard"]
    J --> K["Authenticated principal -> authorization"]
```

Priority order is part of policy, not a generic rule that "a longer tag is always better". HMAC-SHA256 with a high-entropy key can still satisfy current policy; HMAC-SHA512 has a longer output that increases tag size and can affect performance/interoperability. What matters is an **intentional choice pinned per request**.

### 4.2. Clients must not downgrade on 401

An anti-pattern:

```text
Client sends HMAC-V2
Server returns 401 / timeout
Client retries HMAC-V1
Server accepts V1
```

The problem: 401 can stem from a bad MAC, timestamp, revoked key, nonce replay, or proxy; a timeout can be an infrastructure issue. Automatically downgrading on any error lets clients be steered into a legacy suite even when the server can handle V2.

**Rule:** never change suites simply because of 401, 403, 429, or 5xx. During an official migration, a client only switches suites after obtaining policy metadata from a trusted source and verifying its expiration, version policy, and minimum security level. If a proxy or third party alters `X-Hmac-Version`, the MAC must fail because suite/version are signed.

### 4.3. Downgrade can happen even when version is signed

Signing the suite ID prevents tampering with the version of an **already-signed request** while keeping the tag valid. However, it **does not prevent** a client holding the shared secret from creating a brand-new V1 request if the server still accepts V1. Thus, downgrade cannot be stopped merely by "putting the algorithm in the MAC".

All three layers are needed:

- **Integrity:** version/suite is bound into the canonical request.
- **Authorization of suite:** server policy per credential/endpoint/client/time dictates which suites remain permitted.
- **Client minimum policy:** clients do not use a suite below the minimum allowed by trusted provisioning/config, even when the server still supports legacy for other clients.

An unsigned, unauthenticated capability header is only diagnostic input, **never** a reason for the server to relax its allowlist.

## 5. Where to store and how to publish capabilities

There is no single mandatory mechanism across all HMAC APIs. Depending on the environment, you can combine:

### 5.1. Capabilities built into the SDK

A Java library declares the suites it has tested (e.g., `HMAC-V1` and `HMAC-V2`), along with contract versions and JDK/crypto provider compatibility notes.

**Pros:** no per-request network discovery; straightforward distribution of golden vectors and minimized parser ambiguity. **Limitations:** being able to run an algorithm does not mean the client already holds a V2 key or that the server allows it; coordination with credential lifecycle is required.

### 5.2. Per-client/tenant provisioning

When creating a credential, the server can provide metadata:

```json
{
  "client_id": "partner-a",
  "credential_id": "key-v2-2026-12",
  "signature_suite": "HMAC-V2",
  "status": "ACTIVE",
  "not_before": "2026-12-01T00:00:00Z",
  "not_after": "2027-03-01T00:00:00Z"
}
```

This is **illustrative metadata**; **never** place secrets in public responses or logs. Secrets must be provisioned over a separate secure channel with access control and rotation procedures. Timestamps are examples only and do not reflect a real environment.

Suite-level key binding enables the verifier to reject requests using the wrong algorithm **even if the client sends a header with an otherwise valid suite ID**. If a key is permitted to use both suites during a transition window, that permission must live in policy, be time-bounded, and be monitored.

### 5.3. Protected discovery endpoint

The server may publish a non-secret policy document:

```json
{
  "schema_version": 1,
  "policy_id": "partners-2026-12",
  "preferred_suite": "HMAC-V2",
  "accepted_suites": ["HMAC-V2", "HMAC-V1"],
  "sunset": {
    "HMAC-V1": "2027-02-01T00:00:00Z"
  },
  "expires_at": "2026-12-15T00:00:00Z"
}
```

This response must be fetched over **TLS with certificate/hostname verification** from the right trusted endpoint. When metadata is used offline, traverses intermediaries, or stays cached for long periods, a **server signature on the metadata** and separate rollback/replay protections may be necessary. Clients must never trust a response modified by an arbitrary host or unverified DNS/URL.

**Critical timing:** discovery must not sit on the critical path of every HTTP request; use time-bounded caching and a refresh/expiry plan. However, an expired policy cache must never become an excuse to use a disallowed V1 suite. When new policy cannot be fetched and old policy has expired, **fail closed** or fall back only to a well-defined trusted minimum configuration; never quietly switch to a weaker suite.

### 5.4. Do not let clients appoint server policy

A request may carry `X-Client-Capabilities: HMAC-V1,HMAC-V2`, which is **not** authentication evidence. If used for telemetry/negotiation, treat it as untrusted data, bound its length, grammar, and element count; never source `allowedSuites` from it. Avoid building metric labels directly from raw client-supplied strings.

## 6. Designing an agile signature contract

This lesson uses **two illustrative suites**:

| Attribute | HMAC-V1 | HMAC-V2 |
| --- | --- | --- |
| JCA algorithm | `HmacSHA256` | `HmacSHA512` |
| Wire algorithm ID | `HMAC-SHA-256` | `HMAC-SHA-512` |
| Tag | 32 bytes, standard Base64 | 64 bytes, standard Base64 |
| Canonical version line | `HMAC-V1` | `HMAC-V2` |
| Content to sign | Method, raw target, authority, signed headers, body digest, timestamp/nonce | Same data scope in this demo, but **different version ID** for domain separation. |
| Body digest | SHA-256(raw body bytes) lowercase hex | SHA-256(raw body bytes) lowercase hex |
| Timestamp | Integer UTC seconds | Integer UTC seconds |
| Nonce | Mandatory, signed with request | Mandatory, signed with request |
| Key | Separate tenant/client/key ID scope and policy | Separate tenant/client/key ID scope and policy |
| Server policy | Legacy during published window | Preferred once client/key are ready |

**This only illustrates an algorithm change.** When a real V2 also changes canonicalization rules, the specification must document them completely and provide separate golden vectors. Having V1 and V2 share line structure while differing in version/algorithm does not make them the same contract.

### 6.1. Example HTTP request

```http
POST /api/v1/orders?source=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Hmac-Version: HMAC-V2
X-Hmac-Algorithm: HMAC-SHA-512
X-Client-Id: partner-a
X-Key-Id: key-v2-2026-12
X-Timestamp: 2026-12-02T03:00:00Z
X-Nonce: d53291e2-804c-4f68-a0d8-a2f5a40914bc
X-Signature: <64-byte Base64 tag>

{"orderId":"O-100","amount":1000}
```

This is a request fixture; `<64-byte Base64 tag>` is a placeholder, not a computed signature. In production, provide verifiable signatures using test secrets when generating golden vectors.

### 6.2. Illustrative canonical bytes

V2 has **11 lines**, joined by LF `0x0A`, **with no trailing LF**:

```text
HMAC-V2
algorithm:HMAC-SHA-512
POST
/api/v1/orders?source=partner
authority:api.example.test
content-type:application/json
x-client-id:partner-a
x-key-id:key-v2-2026-12
x-timestamp:2026-12-02T03:00:00Z
x-nonce:d53291e2-804c-4f68-a0d8-a2f5a40914bc
body-sha256:<lowercase 64-char hex SHA-256 of exact body bytes>
```

V1 has the same number and order of lines in the demo, except using `HMAC-V1` and `algorithm:HMAC-SHA-256` with a 32-byte tag.

- `X-Hmac-Version` must **match** the version line and map on the server to the allowlisted suite.
- `X-Hmac-Algorithm` must **match** the suite's algorithm ID. Clients cannot claim `HMAC-V2` while sending `HMAC-SHA-256`.
- Method is ASCII uppercase and request-target follows the **contract-defined public target**. Never arbitrarily sort query parameters or decode/encode outside the contract.
- `authority` uses the public authority from a trusted point; when a proxy rewrites Host or prefixes, specify clearly whether the verifier runs at the gateway before rewrites or at the backend using protected metadata.
- Signed header names are fixed lowercase ASCII with grammar-validated values. Reject duplicate headers, CRLF, or malformed formats; do not allow different parsers at each hop.
- Body digest is SHA-256 of the **exact HTTP entity bytes transmitted**, not a re-serialized JSON object. If content-encoding can alter bytes, the contract must specify it; the demo uses identity encoding.
- Base64 is the **only** wire format; decoding must reject variants/whitespace and verify tag length matches the suite.
- Client ID, key ID, timestamp, nonce, and version are all covered by the MAC; the signature header **never** signs itself.

**Why sign both version and algorithm ID?** To bind the meaning of the verified bytes to the exact suite. However, that only protects the integrity of the **signed request**; it does not replace server policy disabling V1 after sunset.

### 6.3. Selecting the key by suite

Looking up credentials often requires `X-Client-Id` and `X-Key-Id` before the MAC is proven. At that stage they are **untrusted lookup hints**, granting neither principal nor authority. The server must:

1. Constrain format/length, rejecting duplicate key IDs/headers or values containing CR/LF.
2. Look up within the configured client/tenant scope, never using a global key ID to fetch another tenant's secret.
3. Check credential status and allowed suites **from the server-side record**.
4. Construct canonical bytes using the exact requested version/algorithm and HTTP data per contract.
5. Compare the MAC with an appropriate primitive, validate the timestamp, and atomically reserve the nonce.
6. Only afterward establish the authenticated principal for authorization.

If a key is revoked, even if the client uses a supported suite and computes the right MAC, the request must be rejected. Key rotation and algorithm migration are **two independent lifecycles** that must be coordinated.

## 7. Where client capability fits in the authentication flow

```mermaid
sequenceDiagram
    autonumber
    participant S as Server policy/provisioning
    participant C as Client SDK
    participant G as TLS gateway
    participant V as HMAC verifier
    participant K as Scoped key store
    participant N as Shared nonce store
    participant A as Authorization/handler

    S-->>C: Trusted allowed suites + key binding (no secret in logs)
    C->>C: Intersect supported suites with trusted policy
    C->>C: Select suite, fresh timestamp/nonce, sign canonical bytes
    C->>G: HTTPS signed request + suite ID
    G->>V: Forward safely / or verify before rewrite
    V->>K: Scope key lookup and allowed suite policy
    K-->>V: Key metadata + secret
    V->>V: Check suite/format, canonicalize, HMAC compare
    alt Invalid version/key/tag/time
        V-->>C: Authentication failure (e.g., 401)
    else Verified MAC and freshness
        V->>N: Atomic reserve nonce + TTL
        alt Duplicate nonce
            N-->>V: Replay
            V-->>C: 401
        else Store unavailable
            N-->>V: Infrastructure error
            V-->>C: Fail closed (e.g., 503)
        else Nonce new
            N-->>V: Reserved
            V->>A: Authenticated principal
            A-->>C: Business response or 403
        end
    end
```

This diagram illustrates **policy authority**: the client knows its capability, while the server never trusts unproven capabilities to grant permissions. If a proxy/gateway verifies HMAC at the edge, the key/replay steps may reside at the gateway; the backend only trusts identity assertions when the gateway itself is authenticated and direct-backend bypass is blocked.

## 8. Java: representing suites with a fixed data type

Java JCA uses algorithm names such as `HmacSHA256`/`HmacSHA512`. On the wire, the API may choose different IDs suited to its contract; there must be an **explicit one-to-one mapping**.

```java
import java.util.Arrays;

enum HmacSuite {
    V1("HMAC-V1", "HMAC-SHA-256", "HmacSHA256", 32),
    V2("HMAC-V2", "HMAC-SHA-512", "HmacSHA512", 64);

    final String version;
    final String wireAlgorithm;
    final String jcaAlgorithm;
    final int tagLength;

    HmacSuite(String version,
              String wireAlgorithm,
              String jcaAlgorithm,
              int tagLength) {
        this.version = version;
        this.wireAlgorithm = wireAlgorithm;
        this.jcaAlgorithm = jcaAlgorithm;
        this.tagLength = tagLength;
    }

    static HmacSuite parseExact(String version, String algorithm) {
        return Arrays.stream(values())
            .filter(s -> s.version.equals(version)
                      && s.wireAlgorithm.equals(algorithm))
            .findFirst()
            .orElseThrow(() ->
                new IllegalArgumentException("Unsupported HMAC suite"));
    }
}
```

**Points to watch:**

- Never call `Mac.getInstance(headerValue)` with an arbitrary algorithm string from HTTP. Only use **hard-coded** JCA names from the enum allowlist.
- Never include `NONE`, `NULL`, raw `SHA-1`, or accept undocumented synonyms. Every suite change requires security policy review and golden vectors.
- `tagLength` must be checked against the suite. Do not try URL-safe Base64 or hex if the protocol specifies standard Base64.
- `HMAC-V1` and `HMAC-V2` map from **both version and algorithm**; reject sending version V2 with V1's algorithm.
- Do not determine `allowedSuites` from this enum alone: this is what the implementation supports, whereas credential/endpoint permissions come from server policy.

A client SDK can statically declare its supported capabilities:

```java
import java.util.EnumSet;
import java.util.Set;

final class ClientCapabilities {
    static Set<HmacSuite> supportedByThisSdk() {
        return Set.copyOf(EnumSet.of(
            HmacSuite.V1, HmacSuite.V2));
    }
}
```

On older platforms or environments with restricted crypto providers, **genuinely test** `Mac` initialization and run known-answer vectors during SDK build/release; having V2 in an enum does not guarantee the actual runtime supports it. If unsupported, exclude the suite from capability rather than waiting for production requests to fail.

## 9. Java: selecting a suite from trusted policy

This example covers only the **client suite selection** step before signing. `ServerPolicy` here is data obtained from a trusted source, checked for expiration, and bound to the right API/client—**not** `X-Client-Capabilities` from an arbitrary request.

```java
import java.util.List;
import java.util.Set;

record ServerPolicy(
    Set<HmacSuite> allowedForClient,
    HmacSuite preferred,
    boolean metadataTrusted,
    boolean notExpired) {}

final class SuiteSelector {

    HmacSuite select(
            Set<HmacSuite> clientImplemented,
            ServerPolicy policy) {

        if (!policy.metadataTrusted() || !policy.notExpired()) {
            throw new IllegalStateException(
                "Trusted HMAC policy unavailable");
        }

        if (clientImplemented.contains(policy.preferred())
                && policy.allowedForClient().contains(
                    policy.preferred())) {
            return policy.preferred();
        }

        // Do not automatically pick a legacy suite when preferred is unavailable.
        // If transition fallback is permitted by policy, it needs an explicit
        // separate rule and a provisioned minimum suite.
        throw new IllegalStateException(
            "No approved compatible HMAC suite");
    }
}
```

The sample intentionally **does not fall back** to the first element in `allowedForClient`. Where V1 clients must be supported during a transition window, provisioning can set **preferredPerClient=V1** for that client, or maintain an ordered allowlist paired with a clear minimum security level. Never build "if V2 gets 401, just try V1" into the SDK.

### 9.1. Capability mismatch is not a signature error

If a client only has `HMAC-V1` while policy mandates V2, the inability to construct a request is a **client-side compatibility/configuration error**. Never emit a V1 request "to let the server decide" if the client minimum policy already forbids it.

If the client sent V2 and the server returned 401, that is an **authentication failure**, possibly from timestamp, key, MAC, or nonce; never assume "the server doesn't support V2" and downgrade.

## 10. Java: verifying signatures by suite and key binding

The following code focuses on **selecting an algorithm from the allowlist, checking key binding, and comparing the MAC**. It is an illustrative core, not a complete HMAC filter: HTTP format validation, canonicalization, key lookup, timestamps, nonces, exception mapping, and authorization still belong in their respective components.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

record VerificationKey(
    byte[] secretBytes,
    Set<HmacSuite> allowedSuites,
    boolean activeOrVerifyOnly) {}

final class HmacSuiteVerifier {

    boolean matches(
            String declaredVersion,
            String declaredAlgorithm,
            byte[] canonicalBytes,
            String signatureBase64,
            VerificationKey key)
            throws GeneralSecurityException {

        HmacSuite suite = HmacSuite.parseExact(
            declaredVersion, declaredAlgorithm);

        // Policy is server-held, not from an HTTP capability header.
        if (!key.activeOrVerifyOnly()
                || !key.allowedSuites().contains(suite)) {
            return false;
        }

        // In a complete implementation, canonicalBytes must be built
        // from the actual version, algorithm, method, URI, signed
        // headers/body, timestamp, and nonce per suite grammar (never
        // trusting pre-built bytes sent by the client).
        byte[] receivedTag;
        try {
            receivedTag = Base64.getDecoder()
                .decode(signatureBase64);
        } catch (IllegalArgumentException ex) {
            return false;
        }

        if (receivedTag.length != suite.tagLength) {
            return false;
        }

        Mac mac = Mac.getInstance(suite.jcaAlgorithm);
        mac.init(new SecretKeySpec(
            key.secretBytes(), suite.jcaAlgorithm));

        byte[] expectedTag = mac.doFinal(canonicalBytes);

        return MessageDigest.isEqual(
            expectedTag, receivedTag);
    }
}
```

**Integration constraints:**

- `matches` does not verify that `canonicalBytes` conform to the contract. A **trusted caller** must construct canonical bytes from the grammar-validated HTTP request and include the **declared suite/version** in those bytes; positive and negative tests must verify this.
- `VerificationKey` carries neither principal nor authority until the tag is verified. If secrets are stored in mutable byte arrays, production code should use a proper secret container/lifecycle; never print records via `toString()` or log `secretBytes`.
- Keys must be looked up server-side by client/tenant/key ID. Unverified `clientId`/`keyId` headers are lookup hints only, granting no authority.
- After a MAC match, freshness, atomic nonce reservation in a shared store, key state/time policy, and authorization are still required. The `activeOrVerifyOnly` check in the sample **does not replace** real validity windows and revocation metadata.
- A strict parser must bound header/tag lengths and ensure Base64 matches the **exact wire grammar** (e.g., mandatory padding if specified). `Base64.getDecoder()` does not automatically enforce all API-specific padding or canonical representation rules; run regex/round-trip normalization or a strict parser before decoding.
- Use a separate `Mac` per calculation or a concurrency-safe lifecycle; never share a `static Mac` across concurrent requests. Secret rotation must not leave a cached `Mac` holding an old key indefinitely.
- `MessageDigest.isEqual` is appropriate for comparing tag bytes, but does not make the entire execution path strictly constant-time. Prevent leaks via distinct responses for key existence/nonexistence, bound inputs, and apply rate limiting.

### 10.1. Binding the algorithm into canonical bytes

One way to construct V2 canonical bytes in a trusted layer:

```java
String canonical = String.join("\n",
    "HMAC-V2",
    "algorithm:HMAC-SHA-512",
    "POST",
    "/api/v1/orders?source=partner",
    "authority:api.example.test",
    "content-type:application/json",
    "x-client-id:partner-a",
    "x-key-id:key-v2-2026-12",
    "x-timestamp:2026-12-02T03:00:00Z",
    "x-nonce:d53291e2-804c-4f68-a0d8-a2f5a40914bc",
    "body-sha256:" + bodySha256Hex);

byte[] canonicalBytes =
    canonical.getBytes(StandardCharsets.UTF_8);
```

`bodySha256Hex` must be computed over the **exact raw HTTP body bytes** per contract and be 64 lowercase hex characters. This is a demo with fixed values; production **must not** hard-code the method, URI, headers, or timestamp of a real request. `String.join` adds no trailing LF, matching the lesson's V2 rule.

Tests should compare the **entire canonical bytes** in hex and the HMAC tag against **independently** generated golden vectors, rather than only asserting status 200 when signer and verifier call the exact same canonicalization method.

## 11. Spring Security: capabilities do not grant a principal

In Spring Security MVC, a custom filter/provider can execute the flow:

```text
Header/size/format validation
  -> suite lookup and server-side allowlist
  -> scoped credential/key lookup
  -> canonical request on trusted bytes
  -> HMAC compare
  -> timestamp / nonce / replay guard
  -> create authenticated Authentication
  -> AuthorizationFilter / method authorization
  -> controller
```

An `X-Hmac-Algorithm: HMAC-SHA-512` header is **not an authority** like `ROLE_ADMIN`. Once the MAC is valid, the system fetches permissions from the server-side credential/principal store; never grant elevated privileges simply because a client uses a newer suite.

In Spring MVC/Servlet, the relative order of `OncePerRequestFilter` and `ExceptionTranslationFilter` affects how `AuthenticationException` is handled. If a custom filter throws outside the region wrapped by `ExceptionTranslationFilter`, configure an appropriate failure handler/`AuthenticationEntryPoint`. Avoid registering the same HMAC filter in both the Servlet container and `SecurityFilterChain`, which would verify twice and trigger false nonce replay failures.

In Spring WebFlux, use `AuthenticationWebFilter`/`ReactiveAuthenticationManager` or a properly designed `WebFilter`, attaching the identity to `ReactiveSecurityContextHolder`/Reactor Context; never use the Servlet ThreadLocal `SecurityContextHolder` as an identity source in a reactive pipeline. If the canonical request signs the body, handle `Flux<DataBuffer>` with size limits, replay/decorate it for the handler, avoid `block()` on the event loop, and release pooled buffers on cancel/error.

### HTTP errors when the client is incompatible

| Scenario | Layer | Sample response |
| --- | --- | --- |
| Version/algorithm unimplemented or rejected by policy | Authentication verifier | 401 under illustrative HMAC scheme; may be 400 if API defines malformed version as a request syntax error. |
| Key not permitted to use declared suite | Authentication | 401, without disclosing detailed key existence/allowed-suite state. |
| MAC mismatch or malformed tag | Authentication | 401 (or defined syntax error) and issue no principal. |
| Timestamp expired/future, nonce replay | Authentication | 401 and handler does not run. |
| Replay/credential store unavailable | Security infrastructure | Fail closed; may return 503 per API contract. |
| Valid HMAC, principal lacks endpoint permission | Authorization | 403 Forbidden. |
| Client only supports V1 while config requires V2 | Before sending request | Fail locally/config error; do not downgrade automatically. |

HTTP 401 carries challenge semantics (`WWW-Authenticate`) under HTTP authentication. If an API relies solely on custom `X-*` headers, publish an appropriate authentication/challenge mechanism rather than arbitrarily advertising an undefined standard scheme. **Never distinguish existing vs. nonexistent key IDs in public errors** just to help clients pick a suite.

## 12. Two-phase policy migration from V1 to V2

A safe rollout can use **suite pinning** and **credential versioning** to avoid impacting all clients simultaneously.

### Phase A — Prepare compatibility

- Specify V2 accurately: canonical bytes, tag length, JCA algorithm, encoding, timestamp/nonce, credential binding.
- Generate V1 and V2 golden vectors from two independent implementations.
- Deploy verifiers supporting V2 across **all** gateways/backends authorized to verify, without requiring clients to switch immediately.
- Provision V2 keys/credentials and per-client preferred policies; never leak production secrets through logs or public docs.
- Verify Spring MVC/WebFlux/security chains, proxy TLS/Host/URI rewrites, multi-node nonce stores, and error semantics.
- Publish the timeline to SDKs/partners: V1 support window, preferred switchover date, and V1 retirement date.

### Phase B — Gradual switch and policy enforcement

- Migrate a cohort of V2-capable clients with appropriate key binding and client minimum policy.
- Monitor V1/V2 ratios, key/suite/timestamp errors, signature mismatches, replays, 401/403s, and latency; avoid using raw client IDs or key IDs as high-cardinality metric labels.
- If V2 errors spike, debug signer/canonicalization/proxy/key state using test vectors. **Never** automatically downgrade requests to V1 after 401.
- With sufficient compatibility evidence, raise that cohort's `minimum suite` to V2 in server policy and lock out V1 for those specific clients/credentials.
- After the published transition deadline, stop accepting V1 in the relevant scope and revoke V1 keys per credential lifecycle.
- Maintain rollback capability **within security bounds**: software rollback must never silently reopen a suite/key banned due to a security incident.

A migration plan cannot simply state "server supports both V1/V2". It must specify **who may use which suite, until when, through which verification path**, and when policy changes.

### 12.1. Algorithm version vs. key version

| Event | What changes? | Must canonical contract change? |
| --- | --- | --- |
| Rotate HMAC-SHA256 shared secret | Secret bytes, key ID, key state | No, if the signature protocol remains V1. |
| Switch `HmacSHA256` to `HmacSHA512` | Algorithm/tag length/suite | Requires a documented suite ID and contract/version; demo uses V2. |
| Change order of signed headers | Canonical bytes | Yes, usually requires versioning the contract. |
| Change body hashing from raw bytes to normalized JSON | Signed input | Yes, requires a new threat model and vectors. |
| Change timestamp window/replay TTL | Freshness/security policy | Requires review and contract tests; does not necessarily change algorithm. |
| Revoke key due to log exposure | Credential state | No algorithm change required, but must revoke promptly and check caches. |

If both key rotation and suite migration must occur, design a test matrix covering both variables. Changing everything at once makes it hard to tell whether a 401 comes from a wrong secret, an unsupported suite, or a canonical mismatch.

## 13. Preventing downgrade across multiple HMAC verification points

A system may verify HMAC at the gateway, backend, or both. Risks:

- The new gateway requires V2, while an old backend still accepts V1 via an unblocked **direct-backend path**.
- Backend A rejects V1, while Backend B in a rolling deployment still accepts it, leading to inconsistent policy.
- The gateway strips `X-Hmac-Version` and the backend defaults "missing version to V1"; attackers exploit the fallback.
- A proxy alters `Host`/URI or signed headers causing V2 to fail; ops permanently re-enables V1 to silence 401s.
- A client self-injects `X-Authenticated-Client` and the backend trusts it as a gateway-verified assertion.

Remediation:

1. **One authoritative policy** per endpoint/client/key, deployed uniformly to every verification point.
2. **No legacy default** on missing version/algorithm; malformed or unsupported suites are rejected per contract.
3. If the gateway verifies before rewriting, the backend only trusts assertions protected via mTLS/service authentication; block direct bypass or enforce an independent check.
4. Version/suite are signed. Proxy-generated forwarding metadata must be stripped/overwritten at the edge and source-authenticated.
5. Run integration tests through the real gateway per suite and routing path, not only `MockMvc` directly against the backend.
6. Verify the shared nonce store and key state apply consistently while V1 and V2 coexist.

**TLS termination does not replace HMAC:** HTTPS encrypts transit, but does not govern suite selection, canonical byte scope, or authorization. Proxies after TLS termination see plaintext HTTP, so logging/tracing must redact signatures, secrets, nonces, and bodies.

## 14. Testing client support: don't just check a Java enum

To declare an SDK supports `HMAC-V2`, **prove it by testing** on the target runtime:

- `Mac.getInstance("HmacSHA512")` has an available provider.
- The HMAC primitive returns expected tags in independent known-answer tests.
- The V2 signer produces exact canonical bytes and Base64 tags matching golden vectors.
- UTF-8 bodies, empty bodies, and signed headers/URIs with percent-encoding are signed accurately.
- Tags decode to exactly 64 bytes; V1 tags decode to 32 bytes; reject truncated or extended tags outside contract.
- Timestamp/nonce generation follows grammar and uniqueness across threads and device instances.
- Key provenance/encoding matches provisioning, without reusing V1 keys by default to sign V2 when policy forbids it.
- No automatic fallback to V1 on timeout/401/5xx.
- If capability discovery uses caching, test policy expiry, trusted origin, and offline behavior.
- When upgrading the SDK, clients still permitted V1 during the support window continue producing valid V1 requests.

A Java primitive test example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class HmacClientCapabilityTest {
    @Test
    void hmacSha256PrimitiveKnownAnswer() throws Exception {
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0b);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));

        byte[] actual = mac.doFinal(
            "Hi There".getBytes(StandardCharsets.US_ASCII));

        assertEquals(
            "b0344c61d8db38535ca8afceaf0bf12b" +
            "881dc200c9833da726e9376c2e32cff7",
            HexFormat.of().formatHex(actual));
    }
}
```

This vector tests the **HMAC-SHA256 primitive**, not V2; proving V2 requires adding an independently verified HMAC-SHA512 vector plus full V2 canonical request tests. A suite that merely "has a Mac provider" without passing full integration must not be advertised as supported.

### 14.1. Client/server contract test matrix

| Client capability | Client selected suite | Server policy/key | Expected |
| --- | --- | --- | --- |
| V1 only | V1 | V1 still permitted, V1 key active | Pass if MAC/time/nonce/permissions are valid. |
| V1 + V2 | V2 | V2 allowed, V2 key active | Pass. |
| V1 + V2 | V1 | Client's minimum suite is already V2 | Reject even if V1 MAC is valid. |
| V1 only | None selectable | V2-only | Fail locally per trusted policy; do not send legacy request. |
| V1 + V2 | V2 | Key bound only to V1 | Reject; do not compute MAC with an arbitrary key. |
| V1 + V2 | V2 | V2 version + SHA256 algorithm header | Reject due to suite mismatch. |
| V1 + V2 | V2 | Base64 signature decodes to 32 bytes | Reject wrong V2 tag length. |
| V1 + V2 | V2 | Key is revoked | Reject even if tag computes validly. |
| V1 + V2 | V2 | Key scoped to another tenant | Reject; do not take principal from header. |
| V1 + V2 | V2 | Expired timestamp with valid MAC | Reject for freshness. |
| V1 + V2 | V2 | Reused nonce | Reject replay; zero side effects. |
| V1 + V2 | V2 | Replay store error | Fail closed; infrastructure error. |
| V1 + V2 | V2 | Valid MAC, missing `orders:write` | 403 authorization, not signature failure. |
| V1 + V2 | V2 | Proxy rewrites signed URI/body | Follows verify point/contract; never silently drop signed fields. |
| V1 + V2 | V2 | Unsupported algorithm `none` or `HMAC-SHA-1` | Reject; no fallback/downgrade. |
| V1 + V2 | V2 | Server A has V2, Server B only V1 | Release blocker for V2 rollout; must align readiness. |

When testing authenticated success across two nodes sharing a replay store, use a **separate fresh nonce per positive request**; replaying the exact same signed request against node B rightly produces 401 due to **correct** replay protection, not a capability failure.

## 15. Negative tests against algorithm confusion

Do not test only the happy path. The tests below lock down dangerous bypass paths:

1. **Missing algorithm:** omit `X-Hmac-Algorithm`; do not default to V1, do not infer from tag length.
2. **Unknown algorithm:** `HMAC-SHA-999`, `none`, values with CR/LF or excessive length; reject in allowlist parser.
3. **Version/algorithm mismatch:** `HMAC-V2` paired with `HMAC-SHA-256`; reject before granting a principal.
4. **Header mutation:** sign V2, change `X-Hmac-Version` to V1 while keeping the tag; must reject.
5. **Duplicate algorithm header:** two differing `X-Hmac-Algorithm` values; never pick "first" or "last".
6. **Truncated MAC:** V2 tag shortened to 16/32 bytes; never accept as an undocumented suite.
7. **Key confusion:** identical text key ID across two tenants; never fetch Tenant B's secret when claiming Tenant A.
8. **Key bound to V2 only:** send a V1 MAC computed with the exact same key bytes; policy still rejects.
9. **Removed signed body:** sign body A then send body B; request must not pass merely because V2 suite is used.
10. **Legacy policy sunset:** V1 request with valid MAC outside the support window must be rejected.
11. **Discovery rollback:** client pinned to minimum V2 receives stale metadata suggesting V1; must not downgrade.
12. **Retry after 401:** client never automatically retries with an old suite; retrying the same operation requires re-signing with fresh timestamp/nonce under the proper suite and idempotency policy.
13. **Gateway rewrite:** public URI/authority changes; test V1/V2 through edge without trusting untrusted forwarding headers.
14. **Concurrent replay:** two identical requests hit two verifiers; at most one valid nonce reservation succeeds.
15. **Untrusted identity header:** client injects `X-Authenticated-Client`; backend does not bypass HMAC.
16. **Authorization:** valid MAC lacking authority returns 403, distinct from unsupported algorithm.

### 15.1. Gateway tests need an independent signer

If the test signer and backend share a buggy canonicalizer, a 200 test can yield a "false green". Use golden vectors reviewed/cross-checked by an independent implementation, send requests with **exact raw body bytes** through a real TLS gateway, and test public target/authority, percent-encoding, duplicate signed headers, and body mutations.

### 15.2. Do not abuse HTTP 401 as an oracle

A 401 rejection alone does not prove algorithm policy was the cause; it could result from a bad signature, expired timestamp, revoked key, or used nonce. When verifying internal contracts, use an internal **reason enum/test probe** to confirm the exact failing step; public responses should still avoid leaking sensitive key/suite state.

## 16. Performance and the cost of algorithm agility

Supporting multiple algorithm suites can affect performance:

| Cost source | Risk | Management approach |
| --- | --- | --- |
| HMAC-SHA512 tag longer than HMAC-SHA256 | Slight increase in header size, decoding, and network bytes. | Measure under realistic workloads; never truncate tags to save bytes. |
| Trying multiple algorithms per request | CPU scales linearly with suites; easy abuse vector. | Select **one** suite from allowlist and verify exactly once. |
| Version-dependent canonicalization | Multiple parsing branches, divergence risk, allocations. | Clear per-version spec, golden vectors, keep supported suites finite. |
| Credential lookup by client/key/suite | Cache misses, DB/KMS latency, enumeration risk. | Scoped bounded caches, revocation consistency, rate limits. |
| Body hashing/buffering | CPU, heap/direct memory, GC pressure on large bodies. | Body-size limits, streaming/spooling per contract, measure allocations. |
| Nonce store per key/suite | Network RTT, increased Redis keys during migration. | Shared atomic store, adequate TTL, capacity planning. |
| Capability discovery | Network/refresh/cache TTL overhead. | Never discover per request; use trusted cache with expiry. |
| Multi-version observability | Time-series explosion if labeled by client ID. | Version/algorithm are finite sets; exclude keys/nonces/signatures. |

HMAC-SHA512 is not guaranteed to be faster or slower than HMAC-SHA256 across all CPUs/JDKs/providers. If performance drives selection, benchmark primitives with JMH and run HTTP load tests across the gateway, key cache, body hash, and nonce store. Never benchmark `Mac.doFinal()` alone and extrapolate to the full API.

Switching suites is also no excuse to drop nonces. If the shared replay store times out, an API requiring replay protection must **fail closed**; trading away replay safety for throughput invalidates the security model.

## 17. Observing migration without logging secrets

Safe metrics and logs should answer:

- Which suites/versions are in use and what share of V1 remains before sunset?
- How many rejections stem from `UNSUPPORTED_SUITE` or `KEY_SUITE_MISMATCH` versus `SIGNATURE_INVALID`?
- Do `TIMESTAMP_INVALID`, `NONCE_REPLAY`, `REPLAY_STORE_UNAVAILABLE`, or 401/403 rates spike after cutover?
- Are mismatches concentrated on a specific route or verification point (gateway/backend)?
- Does authentication latency differ noticeably by suite after upgrade?

Illustrative counters:

```text
hmac_auth_requests_total{suite="HMAC-V2",route="orders_create",outcome="accepted"} 3500
hmac_auth_requests_total{suite="HMAC-V1",route="orders_create",outcome="accepted"} 120
hmac_auth_requests_total{suite="HMAC-V2",route="orders_create",outcome="rejected",reason="signature_invalid"} 15
hmac_auth_requests_total{suite="unsupported",route="orders_create",outcome="rejected",reason="unsupported_suite"} 8
```

All values are **dummy data**. `suite` must be mapped through the server-defined allowlist enum, never copied from raw client headers. `unsupported` groups unknown values. `route` comes from server route IDs/templates, not raw URIs/queries.

Never log shared secrets, full signatures, expected tags, raw nonces, full canonical requests, raw bodies, or credential headers. For debugging, use test vectors with dummy keys; if a secret leaks into logs, treat it as a credential compromise incident: rotate/revoke and check copies in log sinks/backups.

## 18. Case study: upgrading to V2 while one gateway remains on V1

### Scenario

The system has two edge gateways. Gateway A supports V2; Gateway B has not been upgraded yet. A client has been provisioned a V2 key and starts signing `HMAC-V2 / HMAC-SHA-512`. Requests via A succeed; via B they return 401. An operational suggestion proposes "just let the client fall back to V1 for stability".

**Why is this proposal dangerous?** It defeats the migration goal, hides readiness failures, and may force reusing V1 credentials/keys scheduled for retirement. Even if V1 is permitted for some other clients, that **does not** grant this client permission to downgrade.

### Resolution

1. Mark the client V2 migration as **not ready** until every verification point supports V2.
2. Maintain traffic under the currently authorized policy; if not yet cut over, continue V1 within the formal transition phase. No ad-hoc fallback based on HTTP status codes.
3. Deploy the V2 verifier across all gateways/backends first; test V1 and V2 suites, signed URI/body, timestamp/nonce, and key scoping.
4. Confirm key provisioning, shared nonce store, logging/metrics, and policy caches are deployed uniformly.
5. Migrate clients to V2 by cohort, monitoring 401/403s, signature mismatches, and replays.
6. Once stable, pin minimum suite V2 for the cohort and retire V1 on the published schedule.

### Lesson learned

Capability deployment is a **property of the entire verification path**, not just a Java library running on one node. A client can support V2 and a backend can support V2, yet requests still fail if a critical hop neither understands V2 nor preserves it intact.

## 19. Case study: capability header altered by a proxy

### Scenario

Client sends headers:

```http
X-Hmac-Version: HMAC-V2
X-Hmac-Algorithm: HMAC-SHA-512
```

A proxy inadvertently rewrites `X-Hmac-Algorithm` to `HMAC-SHA-256`. The verifier receives version V2 with a V1 algorithm header.

**Correct outcome:** the request is rejected by suite mapping grammar and/or MAC binding. The server must never reinterpret the tag under the remaining algorithm or try V1 "for convenience".

**Testing:** send a validly signed V2 request through the gateway and assert pass; mutate only the algorithm header post-signing and assert rejection with zero handler execution. If 401s spike after a gateway deployment, inspect forwarding configuration using synthetic requests and golden vectors; never turn on logging of real customer full signatures or canonical texts.

### Extending to identity headers

If the gateway passes `X-Authenticated-Client` to the backend, the backend must verify that the header was inserted by an **authenticated gateway** over a protected channel, not injected by the client. A V2 algorithm cannot fix a broken trust boundary where the backend trusts forged headers.

## 20. Client capability design and release checklist

- [ ] Suites are specified by versioned IDs covering JCA algorithm, wire ID, tag length, Base64 grammar, and canonical bytes.
- [ ] Client capability reflects tested code/runtime, not just an algorithm name in docs.
- [ ] Server policy exists per endpoint/client/credential/time and **never** pulls allowed suites from unauthenticated client headers.
- [ ] Key IDs and secrets are bound to tenant/client, key state, and allowed suites; revoked keys cannot be used.
- [ ] Client minimum suite is provisioned from a trusted source; no automatic downgrade on 401/timeout.
- [ ] Suite/version/algorithm along with clientId/keyId/timestamp/nonce are in signed data; body/method/URI/headers match the signed field scope.
- [ ] Verifier uses a hard-coded allowlist mapping, never passing raw algorithm headers directly to `Mac.getInstance`.
- [ ] `none`, truncated tags, or unbounded multi-suite/multi-key trial fallbacks are rejected.
- [ ] Capability discovery uses TLS with certificate validation, cache expiry, and rollback protection fitting the threat model.
- [ ] Client/gateway/backend compatibility matrix is explicit, covering multi-node rolling deployments and direct-backend bypass.
- [ ] Only after a valid HMAC is the nonce atomically checked/claimed; timestamp freshness, replay TTL, key rotation, and fail-closed behavior are enforced.
- [ ] Authentication and authorization remain separate; stronger suites never confer higher privileges.
- [ ] Independent V1/V2 golden vectors, JCA known-answer tests, and mutation tests for algorithm/version/body/URI/headers exist.
- [ ] HTTP tests run through TLS proxy covering Host/authority, query encoding, forwarded headers, and body transforms.
- [ ] Cohort rollout, sunset dates, key provisioning plans, rollbacks that never reopen banned suites, and 401 runbooks are prepared.
- [ ] Logs/metrics use only bounded route, version/suite enum, and reason/outcome values; never log secrets, nonces, signatures, or live canonical bytes.

## 21. Self-assessment questions

1. What is the difference between "a client can use HMAC-V2" and "the server permits that client to use HMAC-V2"?
2. Why can an `X-Client-Capabilities` header never prove identity or grant the right to pick a suite?
3. Must a suite ID fix canonical request, signature encoding, and tag length, or just the hash name?
4. Why is passing `Mac.getInstance(request.getHeader("X-Hmac-Algorithm"))` directly a risky design?
5. Does signing `X-Hmac-Version` alone stop a client holding an old key from crafting a V1 request while the server still permits V1?
6. During migration, why is a V2 401 not a signal to retry V1 automatically?
7. If a client only supports V1 while minimum policy is already V2, what should the client do?
8. Why is a secret `"aabbcc"` in UTF-8 different from secret bytes decoded from hex `AA BB CC`?
9. Does `HMAC-V2` using `HmacSHA512` require changing the body digest to SHA-512?
10. Both versions are deployed, but a V2-only key is used to sign V1: how should the server respond?
11. Why must the server not try every tenant's secrets until a MAC matches?
12. When a gateway rewrites Host/path, where can the canonical public target be verified accurately?
13. If Gateway A supports V2 while Gateway B only supports V1, what must happen before migrating a client cohort?
14. How many bytes long is a full HMAC-SHA512 tag, and what happens if the API accepts a 32-byte tag in V2?
15. Is a valid MAC with a reused nonce or expired timestamp enough to create an authenticated principal?
16. Why can a stronger algorithm suite never replace the `orders:write` authorization check?
17. How can capability discovery suffer downgrade or metadata replay if source/expiry are unchecked?
18. Which test inputs catch duplicate headers, algorithm mismatch, and body tampering?
19. Why are independent golden vectors necessary instead of testing only with a signer and verifier sharing one canonicalizer?
20. What is the difference between shared secret rotation and canonical/algorithm suite migration?
21. After V1 sunset, should a software rollback automatically re-enable V1?
22. Which metrics distinguish unsupported suite, key/suite mismatch, invalid signature, and replay store unavailable?
23. When a client retries a side-effecting request, why does a new nonce not replace a business idempotency key?
24. What proves a client SDK genuinely supports HMAC-V2 on every target runtime?

**Takeaway:** **Client capability** is a technical ability of the client, **not authority to choose the authentication algorithm**. Safe algorithm agility requires **explicit suites/versions, server-side per-credential policies, selection from trusted sources, binding the suite into canonical bytes, zero silent fallback**, and end-to-end compatibility testing across client, gateway, and server. Whether using HMAC-SHA256 or HMAC-SHA512, a request is authenticated only when the MAC is valid, the key is active, and timestamp/nonce anti-replay passes; business permissions must still be checked independently.
