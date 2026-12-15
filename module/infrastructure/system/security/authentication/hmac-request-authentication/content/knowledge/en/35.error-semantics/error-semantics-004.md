# Wrong Key ID

In **HMAC** HTTP request authentication, the **key ID** (key identifier, commonly called `kid` or `keyId`) is the value sent by the client so the server can locate the **exact credential record and shared secret** used to verify the signature. A missing, malformed, unknown, swapped, or revoked key ID can prevent a request from authenticating even when an `X-Signature` field is present.

The **“Wrong key ID”** lesson belongs to the **Error semantics** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module teaches how to authenticate HTTP requests using HMAC with a shared secret and a canonical request containing method, URI, headers, or body per the signing contract; verify signatures, guard against replay via timestamps/nonces, manage key rotation, test proxies/gateways, and separate **authentication** from **authorization**.

> **Principle:** A key ID is a **client-declared selector**, not proof of identity and normally not a secret. The server looks up **one** credential record by exact ID, checks lifecycle/audience, computes the expected HMAC using that record's secret, and compares the **entire tag**. If the ID is invalid or no trusted record exists, **reject**; never try a default secret, never scan all secrets, and never derive a principal from a key ID prefix. Internal failures should be detailed enough for operations, while HTTP responses must minimize disclosing which keys exist or are active.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **key ID**, client ID, principal ID, shared secret, audience, and tenant ID.
2. Explain why a key ID is an **untrusted selector**, not sufficient credentials to log in.
3. Classify missing, malformed, duplicate, unknown, wrong-key, revoked, expired, wrong-audience, and lookup-unavailable failures.
4. Design a stable grammar, encoding, case sensitivity, and exact-match lookup.
5. Bind the key ID into the **HMAC-signed canonical request**.
6. Design public HTTP semantics (`400`/`401`/`403`/`503`) and `WWW-Authenticate` per contract.
7. Defend against key-existence enumeration via response status/body/timing and high-cardinality requests.
8. Distinguish a key ID mismatch from a signature mismatch, nonce replay, and tenant authorization denial.
9. Handle key rotation, key compromise, revoked credentials, and cache consistency.
10. Implement a Java 17 parser, registry, verifier, typed outcomes, and JUnit 5 negative tests.
11. Wire outcomes into Spring Security MVC/WebFlux without failing open.
12. Design a test matrix, observability, and an incident runbook.

## 2. What Is a Key ID and What Is It Not?

An illustrative credential record:

~~~text
clientId:      partner-A
principalId:   partner-a-service
keyId:         partner-a-k3
sharedSecret:  <32 secret bytes, issued exclusively for k3>
algorithm:     HmacSHA256
audience:      orders-api
status:        ACTIVE
~~~

The client sends `keyId=partner-a-k3`. The server looks up `partner-a-k3` in a **trusted registry** and computes:

\[
T_{\mathrm{expected}} =
\operatorname{HMAC}_{K_{\mathrm{partner-a-k3}}}
  (\operatorname{CanonicalRequest}(R)).
\]

Only when credential policies pass and the client's full tag equals the expected tag is possession of the secret established. Timestamp and nonce must still satisfy anti-replay rules. Upon success, the **principal comes from the trusted registry**, never inferred from the key ID text.

| Entity | Example | Trusted Before Checking HMAC? |
| --- | --- | --- |
| Key ID HTTP field | `X-Key-Id: partner-a-k3` | No; caller-declared selector |
| Shared secret | Bytes in KMS/secret store | Yes, with trusted provenance |
| Credential record | Key ID → principal/secret/policy | Yes, from trusted registry |
| Presented signature | Base64URL HMAC | No, must be recomputed |
| Timestamp/nonce | `X-Timestamp`/`X-Nonce` | Integrity-bound only after full HMAC |
| Trusted principal | `partner-a-service` | Created only after successful verification |
| Tenant/role claim | `X-Tenant-Id`, `X-Role` | Never self-grants permissions |
| Authorization grants | Trusted server policy | Separate step after authentication |

### 2.1. A Key ID Is Not a Shared Secret

Knowing a key ID only tells an attacker **which label to look up**. It does not help forge a valid HMAC without knowing that record's secret. Never use `registry.exists(keyId)` as the condition for populating `SecurityContext`.

~~~java
// WRONG: an existing key ID does not prove the caller knows the secret.
String id = request.getHeader("X-Key-Id");
if (registry.exists(id)) {
    setAuthenticatedPrincipal(id);
}
~~~

A key ID might reveal a partner name, environment, or tenant if named predictably; hence logging/privacy policies matter. Yet **security must never depend on keeping IDs secret**.

### 2.2. Key ID, Client ID, and Tenant ID Are Not Identical

One client may hold multiple keys during rotation. One principal may hold delegated grants across multiple tenants. A `tenant-a` prefix inside a key ID is not server authorization. Tenant/resource access must rest on **trusted grants, ownership, and action policies** after authentication.

## 3. Practical Scenario

Example registry:

~~~text
Client A:
  partner-a-k2  RETIRING until T, secret KA2
  partner-a-k3  ACTIVE, secret KA3

Client B:
  partner-b-k1  ACTIVE, secret KB1

No record:
  partner-a-k99
~~~

HTTP request:

~~~http
POST /v1/orders?dryRun=false HTTP/1.1
Host: orders.example.test
Content-Type: application/json
X-Key-Id: partner-a-k3
X-Timestamp: 1800000030
X-Nonce: 0123456789abcdef0123456789abcdef
X-Signature: <43-char-Base64URL-HMAC-SHA256-tag>

{"orderId":"O42"}
~~~

Incidents that look similar externally yet have distinct meanings:

- Missing `X-Key-Id` → `KEY_ID_MISSING`.
- Key ID contains whitespace, newlines, or illegal characters → `KEY_ID_MALFORMED`.
- Two `X-Key-Id` occurrences → `KEY_ID_AMBIGUOUS`.
- `partner-a-k99` matches grammar, yet registry confirms non-existence → `KEY_ID_UNKNOWN`.
- Declares k3 yet computes HMAC with secret k2 or B1 → `HMAC_TAG_MISMATCH`; **never re-probe keys**.
- k2 past verify window or k3 REVOKED → `KEY_NOT_ALLOWED` even if the tag matches.
- Registry timeout → `KEY_LOOKUP_UNAVAILABLE`; never treat as unknown or success.
- Valid k3, yet key is scoped to another audience → `KEY_WRONG_AUDIENCE`.
- Valid k3/MAC, yet tenant is not authorized → `AUTHZ_TENANT_DENIED`, **not a key ID error**.

### 3.1. Processing Diagram

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Strict parse key ID and signature fields]
    B --> C{One valid key ID?}
    C -- No --> X[Reject]
    C -- Yes --> D[Registry exact lookup]
    D --> E{Found and allowed?}
    E -- No or unavailable --> X
    E -- Yes --> F[Canonicalize signed request]
    F --> G[Compute expected HMAC using selected secret]
    G --> H{Full tag match?}
    H -- No --> X
    H -- Yes --> I[Validate signed timestamp]
    I --> J[Atomic claim signed nonce]
    J --> K{NEW and reliable?}
    K -- No --> X
    K -- Yes --> L[Create trusted principal]
    L --> M[Authorize action, tenant, resource]
    M --> N[Business handler only if allowed]
~~~

Exact step ordering may vary to save cost, yet **never** create an authenticated principal or claim a nonce from a request with a bad MAC.

## 4. Wrong Key ID Taxonomy

| Internal Outcome | Condition | Classification | Create Authenticated Principal? |
| --- | --- | --- | --- |
| `KEY_ID_MISSING` | Required field absent | Parsing | No |
| `KEY_ID_MALFORMED` | Wrong grammar, encoding, or length | Parsing | No |
| `KEY_ID_AMBIGUOUS` | Duplicate/combined fields | HTTP/gateway | No |
| `KEY_ID_UNKNOWN` | Exact lookup confirms missing | Identification | No |
| `KEY_ID_LOOKUP_UNAVAILABLE` | Timeout/partition/KMS unavailable | Infrastructure | No |
| `KEY_ID_RECORD_INCONSISTENT` | Returned record ID differs from requested | Integrity/infrastructure | No |
| `KEY_NOT_ALLOWED` | Disabled, revoked, expired | Credential policy | No |
| `KEY_WRONG_AUDIENCE` | Key belongs to different intended API | Credential policy | No |
| `HMAC_TAG_MALFORMED` | Invalid encoding/full length | Authentication | No |
| `HMAC_TAG_MISMATCH` | Tag wrong under exact secret | Authentication | No |
| `HMAC_TIMESTAMP_STALE` | Signed timestamp outside window | Freshness | No |
| `HMAC_NONCE_REPLAY` | Nonce already claimed | Replay | No |
| `HMAC_NONCE_UNAVAILABLE` | Store cannot decide | Infrastructure | No |
| `AUTHZ_TENANT_DENIED` | Valid principal lacks grant | Authorization | May authenticate, yet deny action |

### 4.1. Missing, Malformed, Unknown, and Unavailable

**Missing** = no selector present. **Malformed** = selector present with out-of-protocol syntax. **Unknown** = syntactically valid selector where trusted lookup confirms no record exists. **Unavailable** = cannot conclude due to dependency failure; never turn an outage into “does not exist” or fallback success.

### 4.2. A Wrong Key ID Can Be a Valid ID Disallowed by Policy

An ID with an existing record can still be `REVOKED`, `NOT_YET_VALID`, expired, wrong audience, or excluded from the current route. Public errors should normally **collapse with unknown/bad signature** to hinder probing key existence and lifecycle.

### 4.3. HMAC Mismatch Does Not Mean the Server Should Search Other Keys

When a client declares `partner-a-k3`, the verifier **uses KA3 exclusively**. Tags signed with KA2/KB1 cause a MAC mismatch. “Try all secrets until one matches” lets B impersonate A, breaks rotation/revocation, and creates key-enumeration timing oracles.

## 5. Key ID Grammar: A Fixed Contract

Example `HMAC-HTTP-V1`:

~~~text
keyId grammar  = [A-Za-z0-9][A-Za-z0-9._-]{0,63}
encoding       = US-ASCII
length         = 1..64 characters
case           = case-sensitive
whitespace     = forbidden
aliases        = forbidden
normalization  = none
~~~

| Input | V1 Parser | Meaning |
| --- | --- | --- |
| `partner-a-k3` | Valid | Exact ID lookup |
| `Partner-A-K3` | Valid | **Different ID** due to case sensitivity |
| `a` | Valid | Single character |
| `.partner-k3` | Reject | Disallowed leading character |
| ` partner-a-k3` | Reject | Leading whitespace |
| `partner-a-k3 ` | Reject | Trailing whitespace |
| `partner a k3` | Reject | Embedded whitespace |
| `partner/a-k3` | Reject | Slash outside grammar |
| `partner%2Da-k3` | Reject | Percent-encoded IDs unsupported |
| `partnér-k3` | Reject | Non-ASCII |
| Empty | Reject | Missing value |
| 65 ASCII chars | Reject | Exceeds length |
| Value with CRLF/control bytes | Reject | HTTP injection/malformed |
| `partner-a-k3,partner-b-k1` | Reject | Combined field outside V1 |
| Two `X-Key-Id` fields | Reject | Ambiguous input |

### 5.1. Do Not Auto-Trim, Lowercase, or URL-Decode

~~~java
// WRONG unless protocol V1 specifies normalization.
String id = rawId.trim().toLowerCase();
return registry.find(id);
~~~

Mutating input into a different ID creates ambiguous aliases, signer/verifier drift, or DB collation mismatches. Reject it and require the caller to adhere to the contract.

### 5.2. HTTP Field Names Differ from Key ID Values

`X-Key-Id` and `x-key-id` are the **same HTTP field name** because header names are case-insensitive. Yet `partner-a-k3` and `Partner-A-K3` are **two different key IDs** under V1. If a caller sends both occurrences, never “pick the first” or “prefer whichever verifies”.

### 5.3. Unicode, Collations, and Opaque IDs

Restricting to ASCII prevents Unicode normalization and confusable-character issues. If Unicode key IDs are desired, define byte encoding, normalization, length/collation, and canonical signing rules. Even when an ID carries a marker like `client-a-k3`, the prefix aids operations only; the trusted registry must supply principal/tenant/audience/secret/status rather than inferring permissions from the ID string.

## 6. Key ID Must Be Bound Inside the Canonical Request

A classic mistake is signing method/path/body while **omitting the key ID**. An attacker can then swap the selector without directly changing the HMAC input bytes. If two records accidentally share a secret or a fallback key exists, this increases the risk of **key substitution/identity confusion**.

The illustrative **HMAC-HTTP-V1** contract (an internal lesson protocol, **not a universal RFC standard**) uses:

~~~text
HMAC-HTTP-V1
POST
/v1/orders
dryRun=false
audience:orders-api
host:orders.example.test
content-type:application/json
key-id:partner-a-k3
timestamp:1800000030
nonce:0123456789abcdef0123456789abcdef
body-sha256:<lowercase-hex-of-SHA256-raw-body>
~~~

Rules:

- Join lines with **LF**, UTF-8 encoded, with **no** trailing LF.
- Method, raw/canonical path, canonical query, and signed headers follow **one versioned contract**.
- `key-id`, `timestamp`, `nonce`, and audience are all included in the signed bytes.
- Server computes the body digest itself from **actual received raw bytes**, never trusting a caller-declared `X-Body-Sha256`.
- Key ID in the signing input uses the **exact validated parsed value** without trimming or lowercasing.
- Output tag is the full 32-byte HMAC-SHA256 encoded as **unpadded** Base64URL, 43 characters long.
- The `X-Signature` header carries the output tag and **is not part of the HMAC input itself**.
- The secret is selected **by exact key ID from the trusted registry**; algorithm and audience must follow server policy and cannot be downgraded by the client.
- If a gateway rewrites signed URIs/headers, fix the signing boundary and validate with fixtures; never “try variants” until an HMAC matches.

### 6.1. What Happens When Swapping the Key ID?

Suppose the client signs with KA3:

~~~text
key-id:partner-a-k3
HMAC(KA3, canonical-with-A3) -> tag-A3
~~~

An attacker alters the header:

~~~text
key-id:partner-b-k1
presented signature: tag-A3 (unchanged)
~~~

The server looks up B1, retrieves KB1, constructs a canonical request **containing B1**, and computes expected tag-B1. Tags mismatch; **reject**. Even if two clients were misconfigured to share a secret, signing the key ID protects selector integrity—though that **does not make secret sharing acceptable**: distribute independent secret material.

### 6.2. Never Read Key ID from Two Places and Pick Arbitrarily

A design might place the key ID in `Authorization: HMAC ...` or `X-Key-Id`. If the contract permits only **one source**, never accept two sources and let the parser pick arbitrarily.

Example:

~~~http
Authorization: HMAC keyId="partner-a-k3",signature="..."
X-Key-Id: partner-b-k1
~~~

If protocol V1 uses `X-Key-Id` exclusively, reject unexpected `Authorization` schemes on that HMAC-mandatory endpoint. If the protocol uses `Authorization`, define the grammar/key-id binding and reject conflicts/duplicates at every layer. **Never** test whichever scheme/key verifies first.

### 6.3. A Signed Key ID Is Not a Permission

A valid HMAC over `key-id:partner-a-k3` only confirms the request came from someone knowing secret A3; grants to `tenant-B` or `orders:delete` must still come from trusted policy. Fields like `X-Role` or `X-Tenant-Id`, even when signed, remain **caller-supplied claims** rather than entitlements.

## 7. HTTP Error Semantics: Public Contract vs. Internal Reason

Responses for wrong key IDs must balance clarity—so clients can fix integrations—without letting attackers **probe the credential registry**.

### 7.1. Common Status Codes

| HTTP Status | Typical Meaning | Guidance for HMAC |
| --- | --- | --- |
| `400 Bad Request` | Invalid syntax/framing/parameter | Malformed header, duplicate/ambiguous request per public contract |
| `401 Unauthorized` | Missing valid authentication credentials for resource | Missing/unknown/revoked key or MAC mismatch on HMAC-protected API |
| `403 Forbidden` | Server understood request yet **refuses** action | Authenticated principal lacks scope, tenant grant, or object authorization |
| `404 Not Found` | Resource absent or intentionally hidden | Usable post-authorization per policy; never use to expose registry |
| `413 Content Too Large` | Payload exceeds bound | Signed body exceeds bound; reject before expensive HMAC |
| `429 Too Many Requests` | Rate limiting | Flood of malformed/unknown key IDs or abuse per trusted quotas |
| `503 Service Unavailable` | Dependency/security authority outage | Registry/KMS/replay authority unavailable; fail closed per contract |
| `500 Internal Server Error` | Unexpected system error | Crypto provider/config/invariant bug; never silently accept |

There is no single mandatory mapping across all custom HMAC protocols. For example, malformed authentication metadata may map to `400` or collapse into `401` to reduce oracles; **pick and document one contract**. More important than the exact status code is never executing business logic with an untrusted key ID.

### 7.2. Notes on `401` and `WWW-Authenticate`

Per HTTP authentication semantics, a **401** response must carry at least one **`WWW-Authenticate` challenge applicable to the resource**. If you define a custom `HMAC` HTTP authentication scheme, specify its challenge grammar and behavior; this does **not** automatically create a universal standard scheme.

Illustrative example for **an application-defined custom HMAC scheme**:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC realm="orders-api"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Authentication failed","status":401,
 "code":"AUTHENTICATION_FAILED","traceId":"srv-7f22"}
~~~

The challenge sends no secrets, expected signatures, key state, or valid key ID lists. If the API uses custom `X-Key-Id/X-Signature` headers rather than a full HTTP auth-scheme, the team must decide and document how `401`/challenges apply, without assuming adding `HMAC` to a header makes it standard.

### 7.3. One Uniform Public Response for Credential Failures

A useful public contract:

~~~json
{
  "type": "about:blank",
  "title": "Authentication failed",
  "status": 401,
  "code": "AUTHENTICATION_FAILED",
  "traceId": "srv-7f22"
}
~~~

For **unknown key ID**, **revoked key**, **wrong secret**, and **bad signature**, use the same public shape to prevent key-existence oracles. Internal metrics still capture exact server-side verifier reason codes.

### 7.4. Never Disclose Registry State

**Wrong:**

~~~json
{
  "error": "KEY_EXISTS_BUT_REVOKED",
  "clientId": "partner-A",
  "keyId": "partner-a-k3",
  "expectedSignature": "abc...",
  "secretRef": "kms/production/partnerA"
}
~~~

This leaks partner/key existence, lifecycle, secret storage topology, and expected MAC. Instead, emit a **server-generated trace ID** and provide troubleshooting via an authenticated channel (developer console/support portal) once the partner proves authority over that credential.

### 7.5. `403` Does Not Replace `401` When Unauthenticated

If a caller submits an unknown key ID and a wrong MAC, there is no trusted principal yet. Never return `403 Missing scope orders:write` based on `X-Role` or a key-ID prefix, as that implicitly treats the caller as authenticated.

Conversely, a valid key ID + passing HMAC/freshness/replay where the principal lacks `tenant-B` permission is **authorization** and can return `403`. However, a resource non-disclosure policy may return `404` to hide resource existence.

### 7.6. `503` Instead of Fake `401` During Registry Outages

A timeout does not prove a key ID is absent. The system must **fail closed**, yet observability and retry semantics must separate dependency outages from bad credentials. Return `503`/`Retry-After` with a generic body, rate limits, and an idempotent retry contract; never loop retries of a signed request with an old nonce expecting guaranteed success.

## 8. Key-Existence Oracles and Timing Side-Channels

An attacker can probe thousands of IDs:

~~~text
partner-a-k1 -> response A
partner-a-k2 -> response B
partner-a-k3 -> response C
~~~

If the server returns `KEY_NOT_FOUND` for unknown, `BAD_SIGNATURE` for known, and `REVOKED` for disabled, an attacker can map out the key inventory and lifecycle without knowing any secret.

### 8.1. Oracles via Status, Message, or Headers

Indicators:

- Unknown ID → 404; known ID/wrong tag → 401.
- Known ID → public error includes principal/client.
- Revoked ID → adds `X-Key-Revoked-At` or `reason: key-expired`.
- Known ID → different cookie/header from unknown ID.
- Registry miss → shorter error body or different redirect.

**Mitigation:** return identical public status/body/challenge across invalid credential failures, redact internal logs, and secure troubleshooting channels.

### 8.2. Timing Oracles

Unknown keys may reject right after a cache miss, whereas known keys load secrets and compute HMAC, shifting latency. `MessageDigest.isEqual` is a better tag-comparison primitive than an early-exit loop, yet **it does not make the whole HTTP verifier constant-time** due to parsing, lookup, network, JIT/GC, key caches, and replay stores.

Some systems perform **dummy HMAC work with a non-authorizing secret** on unknown IDs to narrow timing differences. If used, guarantee you **never accept an unknown key even if the dummy tag matches**, never use the dummy secret as a fallback, and never claim a simple benchmark eliminates timing oracles. Pair with threat modeling, statistical testing, and rate limiting.

### 8.3. Never Create Unbounded Cache/Metric State from Raw Key IDs

Attackers can send millions of syntactically valid random key IDs, causing registry cache misses, negative-cache growth, or Prometheus label explosions.

Mitigations:
- Cap header lengths and total request header bytes at ingress.
- Coarse pre-auth rate limiting based on trusted network/connection/edge identity.
- Bounded negative caching with short TTLs and eviction policies; never allocate unbounded entries from attacker input.
- Be careful with negative caches when **onboarding new keys**; maintain an explicit invalidation/TTL contract.
- Never use raw unknown key IDs as per-value metric labels.
- Authenticated per-client quotas must rely exclusively on the **trusted principal** post-MAC, never a caller-declared key ID.
- Bound concurrent registry/KMS lookups with timeouts and backpressure.

### 8.4. Key ID Entropy Does Not Replace HMAC

Opaque/random key IDs make enumeration harder than `partner-a-k3`, yet if an attacker obtains a valid ID without the secret, HMAC must still hold the line. If a secret leaks, an unguessable key ID is not a revocation mechanism—terminate the credential and rotate.

## 9. Gateways/Proxies: Key ID Errors Can Stem from HTTP Ambiguity

A gateway might receive:

~~~http
X-Key-Id: partner-a-k3
x-key-id: partner-b-k1
~~~

A downstream proxy/parser might preserve both values, merge them into one value, or pick first/last. If the gateway picks A3 while the app picks B1, errors look like “client signed with wrong key” when the real flaw is **request interpretation mismatch**. That is a serious security boundary issue—never “fix” it by trying both A3 and B1.

### 9.1. Exactly One Field Occurrence

Contract V1 must reject:
- Two `X-Key-Id` fields, regardless of casing or identical values.
- Duplicate `Authorization` headers when using an HMAC auth scheme.
- Conflicts between `X-Key-Id` and a selector inside `Authorization` if both appear.
- Comma-joined values when the field does not allow combined-value grammar.
- CRLF/control bytes, limit overflows, and malformed framing.
- Request-target/Host/auth fields showing ambiguity across HTTP/1.1–HTTP/2 translation.

### 9.2. Applications Cannot Recover Wire Evidence Stripped by Gateways

`HttpServletRequest.getHeaders("X-Key-Id")` and WebFlux `getHeaders().get("X-Key-Id")` only observe the HTTP representation **after** middleware/transport adapters. If a gateway dropped the second field, the backend lacks data to detect the duplicate. Tests must include **raw HTTP ingress tests**, not just in-process MockMvc/WebTestClient.

### 9.3. Never Trust `X-Original-*` or `X-Authenticated-*` from the Internet

The gateway must strip/overwrite sensitive headers like `X-Authenticated-Client`, `X-Original-URI`, or `X-Forwarded-Host` and secure the backend channel. If the gateway verifies HMAC itself and forwards a trusted principal, use mTLS/integrity-protected context and block direct backend bypass access.

### 9.4. URI Rewrites Can Turn a Valid Key ID into “Bad Signature”

The client signs public `/public/v1/orders`, while the backend verifier sees `/v1/orders` after prefix rewriting. Registry lookup for A3 succeeds, yet canonical mismatch triggers `HMAC_TAG_MISMATCH`. Never swap key IDs or try other secrets to resolve this; fix the **signing boundary/versioned URI contract** and test the gateway end-to-end.

## 10. Key Rotation, Revocation, and Wrong Key ID

An illustrative credential lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> PROVISIONED
    PROVISIONED --> ACTIVE: activate
    ACTIVE --> RETIRING: planned rotation
    RETIRING --> REVOKED: revoke/expire verify window
    ACTIVE --> REVOKED: emergency compromise
    ACTIVE --> DISABLED: administrative hold
    DISABLED --> REVOKED: final revoke
~~~

### 10.1. Planned Rotation

~~~text
partner-a-k2 = RETIRING, secret KA2, verifyUntil T
partner-a-k3 = ACTIVE, secret KA3
~~~

Clients using k2 + KA2 before T may verify if overlap policy permits. Clients using k3 + KA3 verify under `ACTIVE`. However:

- Declaring k3 + signing with KA2 → **BAD SIGNATURE**, no fallback to k2.
- Declaring k2 after T → **KEY NOT ALLOWED**, never try KA3.
- Declaring unknown k4 + signing with KA3 → **UNKNOWN KEY**, never guess newest.
- Swapping the key ID after computing the MAC → signed bytes changed; must re-sign from scratch.

### 10.2. Emergency Revocation

When key k3 is compromised, an attacker can forge **fresh** timestamps/nonces and valid HMAC tags. Replay protection cannot stop an attacker holding the secret from signing fresh requests. Revoke k3 at the trusted authority, propagate across all verifiers, and provision k4 with **independent new secret material**.

Never accept k3 simply because `X-Timestamp` claims a time before `revokedAt`: a caller holding the secret can backdate timestamps within the freshness window. Key status is decided strictly by trusted server policy.

### 10.3. Avoid Reusing Key IDs

Swapping secret bytes while keeping k3 causes stale verifier cache drift and breaks auditing. Prefer issuing a new key ID version `k4`, distributing the secret securely, and enforcing clear rollback/overlap policies. When k3 is revoked, never “temporarily point k3 to k4's secret” to help legacy clients.

### 10.4. Multi-Client / Multi-Tenant Isolation

A principal P may serve tenants A and B. Revoking grant P→A is an authorization change and **need not** revoke key P7 or permission P→B. Disabling tenant A means valid HMAC requests from P targeting A must still deny. The key ID selector confers neither tenant nor action permissions.

## 11. Java 17 Design: Internal Outcome and HTTP Adapter

To illustrate cleanly, we separate **Java 17** classes independent of any web framework:

- `KeyIdInputV1`: reads one field occurrence and enforces strict grammar.
- `HmacCanonicalV1`: builds canonical bytes from the parsed request per V1.
- `CredentialRegistryV1`: exact key lookup with typed absence/outage.
- `HmacVerifierV1`: key policy, full MAC, timestamp, nonce, and authenticated principal.
- `PublicErrorMapperV1`: maps **internal failures** to a uniform public response.
- `Spring Security adapter`: sets `Authentication` only after verifier success, never using headers directly as principals.

Each public class/record/enum/interface should reside in its own source file. These examples are **educational** and use test-only byte sources; production deployments require an appropriate secret manager, logging policy, size bounds, HTTP ingress, dynamic key rotation, and shared replay authority.

### 11.1. Typed Failure Codes

~~~java
public enum AuthFailureV1 {
    KEY_ID_MISSING,
    KEY_ID_MALFORMED,
    KEY_ID_AMBIGUOUS,
    KEY_ID_UNKNOWN,
    KEY_ID_NOT_ALLOWED,
    KEY_ID_WRONG_AUDIENCE,
    KEY_ID_RECORD_INCONSISTENT,
    TAG_MALFORMED,
    TAG_MISMATCH,
    TIMESTAMP_INVALID,
    NONCE_REPLAY,
    DEPENDENCY_UNAVAILABLE,
    CONTRACT_VIOLATION
}
~~~

~~~java
public final class AuthRejectedV1 extends RuntimeException {
    private final AuthFailureV1 code;

    public AuthRejectedV1(AuthFailureV1 code) {
        super("HMAC authentication failed");
        this.code = code;
    }

    public AuthFailureV1 code() {
        return code;
    }
}
~~~

**Never** automatically serialize `code` to unauthenticated public callers. Internal reason codes support tests, alerting, and incident triage; public bodies remain uniform. Exceptions here illustrate synchronous processing; in WebFlux, map to `Mono.error` with identical semantics.

### 11.2. Parsing a Header with Exactly One Occurrence

Example adapter receiving **the list of header fields preserved by the HTTP stack**:

~~~java
public record HttpFieldV1(String name, String value) {}
~~~

~~~java
import java.util.List;
import java.util.regex.Pattern;

public final class KeyIdInputV1 {
    private static final Pattern KEY_ID = Pattern.compile(
            "[A-Za-z0-9][A-Za-z0-9._-]{0,63}");

    private KeyIdInputV1() {}

    public static String requireExact(List<HttpFieldV1> fields) {
        if (fields == null) {
            throw new AuthRejectedV1(
                    AuthFailureV1.KEY_ID_MISSING);
        }

        String seen = null;
        int occurrences = 0;

        for (HttpFieldV1 field : fields) {
            if (field == null || field.name() == null) {
                throw new AuthRejectedV1(
                        AuthFailureV1.KEY_ID_MALFORMED);
            }

            // HTTP field names are case-insensitive.
            if ("X-Key-Id".equalsIgnoreCase(field.name())) {
                occurrences++;
                if (occurrences > 1) {
                    throw new AuthRejectedV1(
                            AuthFailureV1.KEY_ID_AMBIGUOUS);
                }
                seen = field.value();
            }
        }

        if (occurrences == 0) {
            throw new AuthRejectedV1(
                    AuthFailureV1.KEY_ID_MISSING);
        }

        if (seen == null || !KEY_ID.matcher(seen).matches()) {
            // No trim, lower-case, URL decode, or alias resolution.
            throw new AuthRejectedV1(
                    AuthFailureV1.KEY_ID_MALFORMED);
        }

        return seen;
    }
}
~~~

If a proxy already merged two headers into one value, the Java adapter **cannot recover the wire occurrence count**. `KeyIdInputV1` does not replace strict ingress duplicate validation, header-size limits, or request-smuggling defenses. Values like `partner-a-k3,partner-b-k1` are rejected by the regex per contract.

### 11.3. Case Sensitivity Is a Registry Requirement, Not Just Parser-Side

A database may use a case-insensitive collation where looking up `Partner-A-K3` accidentally returns `partner-a-k3`. After the registry returns a record, the verifier must still perform an **exact Java string comparison**:

~~~java
if (!record.keyId().equals(presentedKeyId)) {
    throw new AuthRejectedV1(
            AuthFailureV1.KEY_ID_RECORD_INCONSISTENT);
}
~~~

In production, configure appropriate unique keys/collations (binary/case-sensitive as needed), block aliases, and monitor duplicate records. Never work around it with `equalsIgnoreCase`, which alters the protocol.

## 12. Java 17: Credential Record and Exact Lookup

A trusted credential record:

~~~java
public enum KeyStatusV1 {
    PROVISIONED, ACTIVE, RETIRING, DISABLED, REVOKED
}
~~~

~~~java
import java.time.Instant;
import java.util.Objects;

public record HmacCredentialV1(
        String keyId,
        String clientId,
        String principalId,
        String tenantId,
        String audience,
        String algorithm,
        KeyStatusV1 status,
        Instant notBefore,
        Instant notAfter,
        byte[] secret) {

    public HmacCredentialV1 {
        Objects.requireNonNull(keyId);
        Objects.requireNonNull(clientId);
        Objects.requireNonNull(principalId);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(audience);
        Objects.requireNonNull(algorithm);
        Objects.requireNonNull(status);
        Objects.requireNonNull(notBefore);
        Objects.requireNonNull(notAfter);
        Objects.requireNonNull(secret);
        secret = secret.clone();
    }

    @Override
    public byte[] secret() {
        return secret.clone();
    }
}
~~~

**Warning:** Java record auto-generated `toString()` on `byte[]` normally does not print raw secret bytes, yet it can still expose metadata; never rely on that for log hygiene. Production credential/secret models should avoid printing/serializing secrets, enforce ACL/KMS/ref lifecycles, and prefer secret handles over raw `byte[]`.

### 12.1. Exact Lookup and Unavailable

~~~java
import java.util.Optional;

public interface CredentialRegistryV1 {
    /**
     * Empty = authoritative "no such exact ID".
     * Dependency outage must THROW, not return empty.
     */
    Optional<HmacCredentialV1> findExact(String keyId);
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

**A registry lookup timeout is not an unknown key.** Stable APIs separate absence from outages for alerting, retry handling, and cache policy; neither creates an authenticated principal.

### 12.2. Positive/Negative Caches and Revocation

- Positive caches cut registry latency yet risk accepting a `REVOKED` key from a stale `ACTIVE` snapshot.
- Negative caches mitigate unknown-key floods yet can delay new key onboarding.
- Caches require bounded memory, TTLs/leases, versions/revisions, invalidation, and a **revocation effectiveness guarantee**.
- A loader returning an older `ACTIVE` version must never overwrite a newer `REVOKED` version in cache.
- For strict emergency revocation, never accept indefinitely from stale cache when the authoritative registry is unreachable.

### 12.3. A Record Must Enforce Exact Algorithm and Audience

Never trust `X-Algorithm: none` or `X-Audience: admin-api` to choose verifier policy. Server-side records dictate `HmacSHA256` and `orders-api`. A valid key ID with a mismatched audience remains a **credential policy failure**, never an authenticated request.

## 13. Java 17: Canonical Request and Signature Codec

To minimize variables while studying “wrong key ID”, contract V1 illustrates only:

~~~text
method       = POST
rawPath      = /v1/orders
rawQuery     = dryRun=false
host         = orders.example.test
contentType  = application/json
body         = <= 64 KiB raw bytes
algorithm    = HmacSHA256 fixed by server
keyId        = exact V1 grammar
nonce        = 32 lowercase hexadecimal characters
timestamp    = non-negative epoch seconds
~~~

In production, methods/URIs/queries will be richer, yet **a single consistent canonicalization spec must govern signer, verifier, and gateway**.

### 13.1. Parsed Request Value Object

~~~java
import java.util.Objects;

public record SignedRequestV1(
        String method,
        String rawPath,
        String rawQuery,
        String host,
        String contentType,
        String keyId,
        long timestampSeconds,
        String nonceHex,
        String presentedTagB64Url,
        byte[] rawBody) {

    public SignedRequestV1 {
        Objects.requireNonNull(method);
        Objects.requireNonNull(rawPath);
        Objects.requireNonNull(rawQuery);
        Objects.requireNonNull(host);
        Objects.requireNonNull(contentType);
        Objects.requireNonNull(keyId);
        Objects.requireNonNull(nonceHex);
        Objects.requireNonNull(presentedTagB64Url);
        Objects.requireNonNull(rawBody);
        rawBody = rawBody.clone();
    }

    @Override
    public byte[] rawBody() {
        return rawBody.clone();
    }
}
~~~

`SignedRequestV1` is **input data**, not yet an authenticated principal. In a real HTTP adapter, never let the client supply canonical bytes in place of the components the server actually observes.

### 13.2. Canonicalizer Per V1 Contract

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.regex.Pattern;

public final class CanonicalHmacV1 {
    private static final Pattern NONCE =
            Pattern.compile("[0-9a-f]{32}");

    private CanonicalHmacV1() {}

    public static byte[] bytes(SignedRequestV1 request)
            throws NoSuchAlgorithmException {

        if (!"POST".equals(request.method())
                || !"/v1/orders".equals(request.rawPath())
                || !"dryRun=false".equals(request.rawQuery())
                || !"orders.example.test".equals(request.host())
                || !"application/json".equals(
                        request.contentType())
                || request.timestampSeconds() < 0
                || !NONCE.matcher(request.nonceHex()).matches()
                || request.rawBody().length > 65_536) {

            throw new AuthRejectedV1(
                    AuthFailureV1.CONTRACT_VIOLATION);
        }

        byte[] bodyHash = MessageDigest
                .getInstance("SHA-256")
                .digest(request.rawBody());

        String canonical = String.join("\n",
                "HMAC-HTTP-V1",
                "POST",
                "/v1/orders",
                "dryRun=false",
                "audience:orders-api",
                "host:orders.example.test",
                "content-type:application/json",
                "key-id:" + request.keyId(),
                "timestamp:" + request.timestampSeconds(),
                "nonce:" + request.nonceHex(),
                "body-sha256:" + HexFormat.of()
                        .formatHex(bodyHash));

        return canonical.getBytes(StandardCharsets.UTF_8);
    }
}
~~~

To stop a direct service call (bypassing the HTTP adapter) from passing a malformed key ID to the verifier, the verifier in the next section invokes **the key ID's own validator** prior to lookup. In production, use a `ValidatedKeyId` type constructed solely by the strict parser.

### 13.3. Strict 43-Character Base64URL Signature

~~~java
import java.util.Base64;
import java.util.regex.Pattern;

public final class SignatureCodecV1 {
    private static final Pattern TAG =
            Pattern.compile("[A-Za-z0-9_-]{43}");

    private SignatureCodecV1() {}

    public static byte[] decode(String encoded) {
        if (encoded == null || !TAG.matcher(encoded).matches()) {
            throw new AuthRejectedV1(
                    AuthFailureV1.TAG_MALFORMED);
        }

        final byte[] result;
        try {
            result = Base64.getUrlDecoder().decode(encoded);
        } catch (IllegalArgumentException invalid) {
            throw new AuthRejectedV1(
                    AuthFailureV1.TAG_MALFORMED);
        }

        if (result.length != 32
                || !Base64.getUrlEncoder()
                        .withoutPadding()
                        .encodeToString(result)
                        .equals(encoded)) {
            throw new AuthRejectedV1(
                    AuthFailureV1.TAG_MALFORMED);
        }

        return result;
    }
}
~~~

Strict encoding blocks alternative representations of the same tag and rejects padding, illegal characters, or truncation. For `HmacSHA256`, output is always **32 bytes**; prefix matching or accepting 8/16-byte tags is prohibited under this contract.

## 14. Java 17: Full HMAC and Replay Authority

### 14.1. MAC Primitive

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSha256V1 {
    private HmacSha256V1() {}

    public static byte[] expected(
            byte[] trustedSecret, byte[] canonical)
            throws GeneralSecurityException {

        if (trustedSecret == null || trustedSecret.length == 0
                || canonical == null) {
            throw new IllegalArgumentException("Invalid HMAC input");
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(trustedSecret, "HmacSHA256"));
        return mac.doFinal(canonical);
    }

    public static boolean sameFullTag(
            byte[] expected32, byte[] presented32) {

        return expected32 != null && expected32.length == 32
                && presented32 != null && presented32.length == 32
                && MessageDigest.isEqual(expected32, presented32);
    }
}
~~~

`MessageDigest.isEqual` is the appropriate choice for comparing MAC bytes in Java instead of a custom early-exit loop. It **does not prove that lookup, key policy, or the entire HTTP pipeline are constant-time**.

### 14.2. Nonce Store Contract

~~~java
import java.time.Duration;

public interface ReplayStoreV1 {
    enum Claim {
        NEW,
        REPLAY,
        UNKNOWN
    }

    Claim claimOnce(String key, Duration ttl);
}
~~~

`claimOnce` must be an **atomic insert-if-absent** in a shared authority. Redis can use `SET key value NX EX ttl`, though primary failover, replication, and durability must be evaluated against the security guarantee. A local `ConcurrentHashMap` suits single-JVM unit tests only and does not protect against cross-pod replays.

### 14.3. Nonce Namespace Must Not Come from Raw Caller Tenant Headers

~~~text
hmac-replay:v1:orders-api:partner-a-k3:<signed-nonce>
~~~

Scope by protocol version, audience, **exact selected credential ID**, and signed nonce. Never use an unauthenticated caller's `X-Tenant-Id` as the namespace, as swapping tenants would mint new keys. If multiple principals share one secret, that isolation flaw needs fixing rather than omitting nonces.

### 14.4. TTL Must Cover the Freshness Window

With max past age `A=300s`, future skew `F=30s`, and margin `M=30s`, the replay store TTL measured from claim time needs a conservative bound:

\[
TTL_{\text{nonce}} \ge A+F+M = 360\text{ s}.
\]

Never shrink TTL to save memory and accidentally allow a request with the same nonce to be re-accepted before its signed timestamp expires.

## 15. Java 17: Verifier With Zero Fallback on Wrong Key ID

This is an illustrative service adhering to the contract in Sections 13–14. It **does not** replace the HTTP parser/gateway, yet enforces defensive key-ID validation even if called directly.

### 15.1. Trusted Result Exists Only Upon Success

~~~java
public record VerifiedPrincipalV1(
        String principalId,
        String clientId,
        String tenantId,
        String credentialKeyId,
        String audience) {}
~~~

Never deserialize a `VerifiedPrincipalV1` from an HTTP request as `Authentication`. Only the trusted verifier may construct it after full HMAC, freshness, and nonce checks succeed.

### 15.2. HmacRequestVerifierV1

~~~java
import java.security.GeneralSecurityException;
import java.security.NoSuchAlgorithmException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Optional;

public final class HmacRequestVerifierV1 {
    private static final long MAX_PAST_SECONDS = 300;
    private static final long FUTURE_SKEW_SECONDS = 30;
    private static final Duration NONCE_TTL =
            Duration.ofSeconds(360);

    private final CredentialRegistryV1 registry;
    private final ReplayStoreV1 replayStore;
    private final Clock clock;

    public HmacRequestVerifierV1(
            CredentialRegistryV1 registry,
            ReplayStoreV1 replayStore,
            Clock clock) {

        this.registry = registry;
        this.replayStore = replayStore;
        this.clock = clock;
    }

    public VerifiedPrincipalV1 verify(SignedRequestV1 request) {
        // Defensive key-ID grammar check at the service boundary.
        String keyId = KeyIdInputV1.requireExact(List.of(
                new HttpFieldV1("X-Key-Id", request.keyId())));

        // Reject malformed tag before cryptographic work.
        byte[] presented = SignatureCodecV1.decode(
                request.presentedTagB64Url());

        final HmacCredentialV1 key;
        try {
            Optional<HmacCredentialV1> found =
                    registry.findExact(keyId);

            if (found.isEmpty()) {
                throw new AuthRejectedV1(
                        AuthFailureV1.KEY_ID_UNKNOWN);
            }
            key = found.get();
        } catch (RegistryUnavailableV1 unavailable) {
            throw new AuthRejectedV1(
                    AuthFailureV1.DEPENDENCY_UNAVAILABLE);
        }

        // Never accept a case-insensitive/alias lookup result.
        if (!keyId.equals(key.keyId())) {
            throw new AuthRejectedV1(
                    AuthFailureV1.KEY_ID_RECORD_INCONSISTENT);
        }

        Instant now = clock.instant();

        // V1 demo allows only ACTIVE; a production rotation policy
        // can explicitly allow RETIRING until verifyUntil.
        if (key.status() != KeyStatusV1.ACTIVE
                || now.isBefore(key.notBefore())
                || !now.isBefore(key.notAfter())) {

            throw new AuthRejectedV1(
                    AuthFailureV1.KEY_NOT_ALLOWED);
        }

        if (!"orders-api".equals(key.audience())
                || !"HmacSHA256".equals(key.algorithm())) {
            throw new AuthRejectedV1(
                    AuthFailureV1.KEY_WRONG_AUDIENCE);
        }

        final byte[] canonical;
        final byte[] expected;
        try {
            canonical = CanonicalHmacV1.bytes(request);
            expected = HmacSha256V1.expected(
                    key.secret(), canonical);
        } catch (NoSuchAlgorithmException unavailable) {
            throw new AuthRejectedV1(
                    AuthFailureV1.DEPENDENCY_UNAVAILABLE);
        } catch (GeneralSecurityException unavailable) {
            throw new AuthRejectedV1(
                    AuthFailureV1.DEPENDENCY_UNAVAILABLE);
        }

        if (!HmacSha256V1.sameFullTag(expected, presented)) {
            throw new AuthRejectedV1(
                    AuthFailureV1.TAG_MISMATCH);
        }

        // Client signed timestamp is integrity-protected, but
        // freshness is still determined by trusted server clock.
        long nowSeconds = now.getEpochSecond();
        final long oldest, newest;
        try {
            oldest = Math.subtractExact(
                    nowSeconds, MAX_PAST_SECONDS);
            newest = Math.addExact(
                    nowSeconds, FUTURE_SKEW_SECONDS);
        } catch (ArithmeticException overflow) {
            throw new AuthRejectedV1(
                    AuthFailureV1.TIMESTAMP_INVALID);
        }

        if (request.timestampSeconds() < oldest
                || request.timestampSeconds() > newest) {
            throw new AuthRejectedV1(
                    AuthFailureV1.TIMESTAMP_INVALID);
        }

        // Claim only AFTER exact-key, full-MAC and freshness pass.
        String nonceKey = "hmac-replay:v1:orders-api:"
                + keyId + ":" + request.nonceHex();

        final ReplayStoreV1.Claim claim;
        try {
            claim = replayStore.claimOnce(nonceKey, NONCE_TTL);
        } catch (RuntimeException unavailable) {
            throw new AuthRejectedV1(
                    AuthFailureV1.DEPENDENCY_UNAVAILABLE);
        }

        if (claim == ReplayStoreV1.Claim.REPLAY) {
            throw new AuthRejectedV1(
                    AuthFailureV1.NONCE_REPLAY);
        }
        if (claim != ReplayStoreV1.Claim.NEW) {
            // UNKNOWN or null is not "NEW".
            throw new AuthRejectedV1(
                    AuthFailureV1.DEPENDENCY_UNAVAILABLE);
        }

        return new VerifiedPrincipalV1(
                key.principalId(),
                key.clientId(),
                key.tenantId(),
                key.keyId(),
                key.audience());
    }
}
~~~

### 15.3. What Matters Most?

- The parser never repairs key IDs. `KeyIdInputV1` emits an exact string.
- Only one `registry.findExact(keyId)` call; no secret-scanning loops.
- `Optional.empty()` means authoritative absence; `RegistryUnavailableV1` is never swallowed.
- The returned record must satisfy exact `record.keyId().equals(requested)`.
- Status/audience/algorithm come strictly from server credential policy.
- Canonical bytes include the exact signed key ID.
- HMAC mismatch **never** switches the verifier to key k2 or B1.
- Nonce is claimed only after full HMAC and timestamp pass.
- `REPLAY`/`UNKNOWN`/dependency errors never produce a principal.
- The trusted principal is determined by the record, never by tenant/role headers.

### 15.4. An Ordering Caveat

In this example, key policy is checked before MAC, so a known-but-revoked key can return faster than a known-active key with a bad MAC. Public bodies/statuses should stay uniform; timing must still be evaluated separately per threat model. Dummy work or alternate lookup layouts may be used, provided unknown/revoked keys can never become accepted.

### 15.5. Business Errors Are Not Key ID Errors

`verify()` does not check customer ownership or `orders:delete` scope. The business layer must enforce checks on the authenticated principal/tenant/resource. Even when a principal holds a valid key ID and secret, cross-tenant access is not automatically permitted.

## 16. Public Response Mapper: One Layer, Many Internal Reasons

A service must not leak every `AuthRejectedV1.code()` straight over HTTP. Instead, use a mapping layer aligned with the API contract.

### 16.1. PublicErrorV1

~~~java
import java.util.Map;

public record PublicErrorV1(
        int httpStatus,
        Map<String, String> headers,
        String body) {}
~~~

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

public final class PublicErrorMapperV1 {
    private PublicErrorMapperV1() {}

    /**
     * traceId must be server-generated, validated/redacted;
     * never use raw keyId as traceId.
     */
    public static PublicErrorV1 forAuthFailure(
            AuthRejectedV1 error, String traceId) {

        boolean dependency = error.code()
                == AuthFailureV1.DEPENDENCY_UNAVAILABLE
                || error.code()
                == AuthFailureV1.KEY_ID_RECORD_INCONSISTENT;

        Map<String, String> headers = new LinkedHashMap<>();
        headers.put("Content-Type", "application/problem+json");
        headers.put("Cache-Control", "no-store");

        if (dependency) {
            // Optional. Retry policy must address nonce and
            // idempotency; Retry-After alone is not sufficient.
            headers.put("Retry-After", "5");
            return new PublicErrorV1(
                    503, Map.copyOf(headers),
                    """
                    {"type":"about:blank",
                     "title":"Authentication service unavailable",
                     "status":503,
                     "code":"AUTH_SERVICE_UNAVAILABLE"}
                    """);
        }

        // A demo custom auth scheme: challenge grammar must be
        // documented by the API. Not a universal HMAC standard.
        headers.put("WWW-Authenticate",
                "HMAC realm=\"orders-api\"");

        return new PublicErrorV1(
                401, Map.copyOf(headers),
                """
                {"type":"about:blank",
                 "title":"Authentication failed",
                 "status":401,
                 "code":"AUTHENTICATION_FAILED"}
                """);
    }
}
~~~

Java text blocks include LF/whitespace formatting; that is an illustrative response body. `traceId` in the signature is omitted from JSON here to avoid hand-rolled JSON escaping; production should use a JSON serializer and server-generated request correlation IDs.

### 16.2. Which Errors Are Collapsed?

Under this illustrative public mapping, `KEY_ID_MISSING`, `KEY_ID_MALFORMED`, `KEY_ID_UNKNOWN`, `KEY_NOT_ALLOWED`, `TAG_MALFORMED`, `TAG_MISMATCH`, and `NONCE_REPLAY` all share the same public authentication-failed response shape. If an API chooses `400` for syntax violations, document it and evaluate enumeration surface and consistency. **Never** let a public branch disclose key ID existence on its own.

### 16.3. Dependency Errors Must Not Masquerade as Invalid Credentials

Registry outages map to `503` so clients handle service availability per contract; server-side, **business logic still never runs**. If a partial nonce claim succeeded before the response dropped, retrying with the same nonce could hit `REPLAY`: use operation-status lookup or a signed retry with a fresh nonce and the same idempotency key rather than disabling replay protection.

### 16.4. 401 Challenges Must Not Reveal User/Key Existence

Never return different challenges for `unknown key`, `key revoked`, and `bad tag`. A simple `WWW-Authenticate: HMAC realm="orders-api"` suffices for a custom scheme when documented by the contract. Never put `keyId`/status, accepted key lists, or expected signatures in the challenge.

## 17. Integrating Spring Security MVC and WebFlux

### 17.1. Spring MVC/Servlet Filter

A custom `OncePerRequestFilter` or `AuthenticationFilter` reads header fields from `HttpServletRequest`, invokes the parser/verifier, and sets a trusted `Authentication` only after the service returns `VerifiedPrincipalV1`.

Caveats:

- Servlet `getHeader("X-Key-Id")` normally returns only the first value; use `getHeaders` and ingress duplicate validation.
- Raw HMAC-signed bodies must be size-bounded and buffered with a **request wrapper replaying bytes** to the controller.
- If the filter sits ahead of `ExceptionTranslationFilter`, do not assume verifier exceptions are caught downstream; place failure handlers/entry points properly.
- Never double-register the filter in both the Servlet container and the Spring Security chain.
- Authenticated principals need trusted authorities; tenant/object authorization remains separate.

An integration snippet **only after verification passes**:

~~~java
// trustedResult was returned by a PASSING verifier.verify(parsedRequest).
var authentication =
        org.springframework.security.authentication
            .UsernamePasswordAuthenticationToken.authenticated(
                trustedResult,
                null,
                grantedAuthoritiesFromTrustedPolicy);

var context =
        org.springframework.security.core.context
            .SecurityContextHolder.createEmptyContext();

context.setAuthentication(authentication);
org.springframework.security.core.context
        .SecurityContextHolder.setContext(context);

// In a custom filter, manage chain invocation + context cleanup per lifecycle.
~~~

Never populate an authenticated context immediately when `registry.findExact` finds a record.

### 17.2. Spring WebFlux Reactive Stack

In WebFlux, use `AuthenticationWebFilter` + `ServerAuthenticationConverter` + `ReactiveAuthenticationManager` where appropriate, or a specialized `WebFilter` for body capture. `ServerWebExchange` exposes URI/headers and `Flux<DataBuffer>`; bodies must be preserved/replayed if read by the converter.

- Missing/unknown keys on HMAC-mandatory routes must never yield `Mono.empty()`, which could allow anonymous access.
- Unavailable registries and `UNKNOWN` nonce stores must emit authentication/service failures—never `onErrorResume(... -> chain.filter(exchange))`.
- Use `ReactiveSecurityContextHolder`/framework security integration, never thread-local mutable static principals.
- Blocking registry/KMS/Redis APIs must never run on the Netty event loop; use reactive clients or monitored bounded offloads.

### 17.3. Authorization Must Not Always Collapse into 401

If HMAC authenticated the principal yet `AuthorizationManager` denies the tenant/action, the response may be `403` (or a policy-defined non-disclosure status). Never catch all exceptions inside a web filter and report “invalid key ID”; that breaks semantics and hampers troubleshooting.

### 17.4. When Is `WWW-Authenticate` Included?

On HTTP `401`, a challenge is required under HTTP semantics. For custom-header HMAC APIs, define an explicit authentication scheme/challenge contract or an appropriate response strategy. Never send a `Bearer` challenge on an HMAC-only endpoint, which misleads clients into trying JWTs to bypass request signing.

## 18. JUnit 5: Fake Registry and Nonce Store

These examples use **Java 17 + JUnit Jupiter** and the classes from Sections 11–15. Place each public type in its own source file during real integration. Fake stores test **single-JVM** logic only and do not prove TTLs, Redis failover, or KMS ACLs.

### 18.1. FakeCredentialRegistryV1

~~~java
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

public final class FakeCredentialRegistryV1
        implements CredentialRegistryV1 {

    private final Map<String, HmacCredentialV1> keys =
            new ConcurrentHashMap<>();
    private volatile boolean unavailable;

    public void put(HmacCredentialV1 key) {
        keys.put(key.keyId(), key);
    }

    public void putUnderWrongAlias(
            String requested, HmacCredentialV1 actual) {
        keys.put(requested, actual);
    }

    public void setUnavailable(boolean value) {
        unavailable = value;
    }

    @Override
    public Optional<HmacCredentialV1> findExact(String id) {
        if (unavailable) {
            throw new RegistryUnavailableV1("Test lookup outage");
        }
        return Optional.ofNullable(keys.get(id));
    }
}
~~~

### 18.2. FakeReplayStoreV1

~~~java
import java.time.Duration;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

public final class FakeReplayStoreV1 implements ReplayStoreV1 {
    private final Set<String> claimed =
            ConcurrentHashMap.newKeySet();
    private volatile boolean unavailable;

    public int size() { return claimed.size(); }

    public void setUnavailable(boolean value) {
        unavailable = value;
    }

    @Override
    public Claim claimOnce(String key, Duration ttl) {
        if (unavailable) return Claim.UNKNOWN;
        return claimed.add(key) ? Claim.NEW : Claim.REPLAY;
    }
}
~~~

**Limitation:** `ConcurrentHashMap.newKeySet()` is in-process atomic yet lacks retention/expiry, durability, or shared cross-pod authority. Never use this fake for production anti-replay.

## 19. JUnit 5: Testing Wrong Key ID and Cross-Client Impersonation

### 19.1. Two Independent Clients Fixture

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

public final class WrongKeyIdVerifierV1Test {
    private static final long EPOCH = 1_800_000_030L;
    private static final Instant NOW =
            Instant.ofEpochSecond(EPOCH);
    private static final Clock CLOCK =
            Clock.fixed(NOW, ZoneOffset.UTC);

    private static final byte[] KA =
            "test-only-secret-independent-for-A"
                .getBytes(StandardCharsets.US_ASCII);
    private static final byte[] KB =
            "test-only-secret-independent-for-B"
                .getBytes(StandardCharsets.US_ASCII);
    private static final String N =
            "0123456789abcdef0123456789abcdef";

    private FakeCredentialRegistryV1 registry;
    private FakeReplayStoreV1 replay;
    private HmacRequestVerifierV1 verifier;

    private static HmacCredentialV1 key(
            String id, String client, String tenant,
            byte[] secret, KeyStatusV1 status) {
        return new HmacCredentialV1(
                id, client, client + "-principal", tenant,
                "orders-api", "HmacSHA256", status,
                NOW.minusSeconds(600),
                NOW.plusSeconds(600),
                secret);
    }

    private static SignedRequestV1 draft(
            String id, String nonce) {
        String tagPlaceholder =
                Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(new byte[32]);
        return new SignedRequestV1(
                "POST", "/v1/orders", "dryRun=false",
                "orders.example.test", "application/json",
                id, EPOCH, nonce, tagPlaceholder,
                "{\"orderId\":\"O42\"}"
                    .getBytes(StandardCharsets.UTF_8));
    }

    private static SignedRequestV1 sign(
            String id, byte[] secret, String nonce)
            throws Exception {

        var original = draft(id, nonce);
        byte[] tag = HmacSha256V1.expected(
                secret, CanonicalHmacV1.bytes(original));

        return new SignedRequestV1(
                original.method(),
                original.rawPath(),
                original.rawQuery(),
                original.host(),
                original.contentType(),
                id,
                EPOCH,
                nonce,
                Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(tag),
                original.rawBody());
    }

    private static AuthFailureV1 fails(Runnable attempt) {
        return assertThrows(
                AuthRejectedV1.class, attempt::run).code();
    }

    @BeforeEach
    void before() {
        registry = new FakeCredentialRegistryV1();
        registry.put(key(
                "partner-a-k3", "partner-A", "tenant-A",
                KA, KeyStatusV1.ACTIVE));
        registry.put(key(
                "partner-b-k1", "partner-B", "tenant-B",
                KB, KeyStatusV1.ACTIVE));

        replay = new FakeReplayStoreV1();
        verifier = new HmacRequestVerifierV1(
                registry, replay, CLOCK);
    }

    @Test
    void exactAAndBAreAuthenticatedSeparately()
            throws Exception {
        var a = verifier.verify(sign("partner-a-k3", KA, N));
        var b = verifier.verify(sign("partner-b-k1", KB, N));

        assertEquals("partner-A", a.clientId());
        assertEquals("partner-B", b.clientId());
        // Same nonce text N, yet namespaced by key ID.
        assertEquals(2, replay.size());
    }

    @Test
    void unknownIdNeverFallsBackToASecret()
            throws Exception {
        var input = sign("partner-a-k99", KA, N);

        assertEquals(AuthFailureV1.KEY_ID_UNKNOWN,
                fails(() -> verifier.verify(input)));
        assertEquals(0, replay.size());
    }

    @Test
    void clientBSecretCannotImpersonateA()
            throws Exception {
        var input = sign("partner-a-k3", KB, N);

        assertEquals(AuthFailureV1.TAG_MISMATCH,
                fails(() -> verifier.verify(input)));
        assertEquals(0, replay.size());
    }

    @Test
    void changingSignedKeyIdAfterSigningFails()
            throws Exception {
        var signedA = sign("partner-a-k3", KA, N);
        var tampered = new SignedRequestV1(
                signedA.method(), signedA.rawPath(),
                signedA.rawQuery(), signedA.host(),
                signedA.contentType(), "partner-b-k1",
                signedA.timestampSeconds(), signedA.nonceHex(),
                signedA.presentedTagB64Url(), signedA.rawBody());

        assertEquals(AuthFailureV1.TAG_MISMATCH,
                fails(() -> verifier.verify(tampered)));
    }

    @Test
    void revokedAStillAllowsB() throws Exception {
        registry.put(key(
                "partner-a-k3", "partner-A", "tenant-A",
                KA, KeyStatusV1.REVOKED));

        var a = sign("partner-a-k3", KA, N);
        assertEquals(AuthFailureV1.KEY_NOT_ALLOWED,
                fails(() -> verifier.verify(a)));

        var b = sign("partner-b-k1", KB, N);
        assertEquals("partner-B",
                verifier.verify(b).clientId());
        assertEquals(1, replay.size());
    }

    @Test
    void wrongTagDoesNotPoisonNonce()
            throws Exception {
        var bad = sign("partner-a-k3", KB, N);
        assertEquals(AuthFailureV1.TAG_MISMATCH,
                fails(() -> verifier.verify(bad)));
        assertEquals(0, replay.size());

        var good = sign("partner-a-k3", KA, N);
        assertEquals("partner-A",
                verifier.verify(good).clientId());
    }

    @Test
    void sameRequestCannotBeAdmittedTwice()
            throws Exception {
        var good = sign("partner-a-k3", KA, N);
        verifier.verify(good);

        assertEquals(AuthFailureV1.NONCE_REPLAY,
                fails(() -> verifier.verify(good)));
        assertEquals(1, replay.size());
    }

    @Test
    void lookupOutageFailsClosed() throws Exception {
        registry.setUnavailable(true);
        var good = sign("partner-a-k3", KA, N);

        assertEquals(AuthFailureV1.DEPENDENCY_UNAVAILABLE,
                fails(() -> verifier.verify(good)));
        assertEquals(0, replay.size());
    }

    @Test
    void registryAliasRecordMustNotAuthenticate()
            throws Exception {
        registry.putUnderWrongAlias(
                "Partner-A-K3",
                key("partner-a-k3", "partner-A",
                    "tenant-A", KA, KeyStatusV1.ACTIVE));

        var aliasInput = sign("Partner-A-K3", KA, N);
        assertEquals(
                AuthFailureV1.KEY_ID_RECORD_INCONSISTENT,
                fails(() -> verifier.verify(aliasInput)));
    }

    @Test
    void unknownCaseVariantIsNotAutoLowercased()
            throws Exception {
        var input = sign("PARTNER-A-K3", KA, N);

        assertEquals(AuthFailureV1.KEY_ID_UNKNOWN,
                fails(() -> verifier.verify(input)));
    }

    @Test
    void replayStoreUnknownIsNotNew() throws Exception {
        replay.setUnavailable(true);
        var good = sign("partner-a-k3", KA, N);

        assertEquals(AuthFailureV1.DEPENDENCY_UNAVAILABLE,
                fails(() -> verifier.verify(good)));
    }

    @Test
    void malformedAndDuplicateHeadersAreRejected() {
        assertEquals(AuthFailureV1.KEY_ID_MALFORMED,
                fails(() -> KeyIdInputV1.requireExact(
                        List.of(new HttpFieldV1(
                                "X-Key-Id", " partner-a-k3")))));

        assertEquals(AuthFailureV1.KEY_ID_AMBIGUOUS,
                fails(() -> KeyIdInputV1.requireExact(
                        List.of(
                            new HttpFieldV1(
                                    "X-Key-Id", "partner-a-k3"),
                            new HttpFieldV1(
                                    "x-key-id", "partner-b-k1")))));

        assertEquals(AuthFailureV1.KEY_ID_MISSING,
                fails(() -> KeyIdInputV1.requireExact(
                        List.of())));
    }
}
~~~

### 19.2. Invariants Verified

- A and B hold independent secrets; identical nonce text may succeed when key-scoped namespaces differ.
- Unknown IDs never fall back to another key and never claim nonces.
- Secret B cannot sign a request claiming key ID A.
- Changing the key ID after signing triggers a tag mismatch.
- A REVOKED key with a valid MAC is rejected; unrelated client B keeps working.
- Invalid MACs never poison a valid request's nonce.
- Replaying the exact same signed request is blocked.
- Unavailable registries/nonce stores never grant a principal.
- Case-sensitive exact lookup and record alias mismatches are both verified.

### 19.3. What Remains Unproven

This test suite checks the verifier in a single JVM. It **does not** prove the body canonicalizes identically to the gateway, that the Spring Security chain matches accurately, Redis cluster atomicity/durability, anti-enumeration timing, tenant authorization, or the exact client error contract. Because the fixture signer and verifier share `CanonicalHmacV1`, add **independent golden byte fixtures** and RFC 4231 known-answer vectors.

**STEP 4 only authors content**; it does not assert Java tests were executed or STEP 6 Content QA was completed.

## 20. Testing Public HTTP Responses and Spring Security Integration

Unit tests in Section 19 verify verifier properties; they do not prove the public API returns the right `401`/`WWW-Authenticate`. Run integration tests traversing the real **security filter chain** and handlers.

### 20.1. Public HTTP Outcome Matrix

| Scenario | Internal Reason | Illustrative Public Response | Business Side Effect |
| --- | --- | --- | --- |
| Missing `X-Key-Id` | KEY_ID_MISSING | Generic 401 + challenge | None |
| ID violates grammar | KEY_ID_MALFORMED | Generic 401 or policy 400 | None |
| Duplicate Key-ID headers | KEY_ID_AMBIGUOUS | Reject at ingress (e.g., 400) | None |
| Unknown key ID | KEY_ID_UNKNOWN | Generic 401 | None |
| Known ID, wrong secret | TAG_MISMATCH | **Same public 401 as unknown** | None |
| REVOKED/EXPIRED ID | KEY_NOT_ALLOWED | **Same public 401 as unknown** | None |
| ID wrong audience | KEY_WRONG_AUDIENCE | Generic 401 | None |
| Registry timeout | DEPENDENCY_UNAVAILABLE | Generic 503 + retry policy | None |
| Secret manager outage | DEPENDENCY_UNAVAILABLE | Generic 503 | None |
| Non-canonical HMAC tag encoding | TAG_MALFORMED | Generic 401 or contract 400 | None |
| Stale timestamp | TIMESTAMP_INVALID | Generic 401 | None |
| Nonce replay | NONCE_REPLAY | Generic 401 | None |
| Nonce store UNKNOWN | DEPENDENCY_UNAVAILABLE | Generic 503 | None |
| Valid key/MAC, missing scope | AUTHZ_DENIED | 403 or domain non-disclosure policy | None |
| Valid key/MAC, missing resource | RESOURCE_NOT_FOUND | 404 | None |
| Valid/authorized request | ACCEPTED | Business response | Per operation |

All numbers are **suggestions for an illustrative API contract**, not a single universal mapping across HMAC APIs. HTTP 401 requires an appropriate `WWW-Authenticate` challenge; if returning 400 for malformed input, assess enumeration risk and consistency.

### 20.2. Key Integration Assertions

~~~text
POST /v1/orders?dryRun=false
X-Key-Id: partner-a-k99
X-Signature: ...
  -> 401 generic
  -> no principal
  -> no order created

POST /v1/orders?dryRun=false
X-Key-Id: partner-a-k3
X-Signature: tag computed with KB1
  -> same public status/challenge/body shape
  -> no order created

POST /v1/orders?dryRun=false
X-Key-Id: partner-a-k3
X-Signature: correct tag, key REVOKED
  -> same public authentication failure
  -> no order created

POST /v1/orders?dryRun=false
X-Key-Id: partner-a-k3
X-Signature: correct tag, key ACTIVE
  -> HMAC authentication succeeds
  -> resource authorization still enforced
~~~

Beyond status, assert:
- No trusted principal or authorities exist in failure flows.
- Handler/database is never invoked.
- No nonce is recorded on malformed, unknown, or bad-MAC requests.
- No expected MAC, `secretRef`, or key-state details appear in body, headers, or logs.
- Internal metrics separate unknown, mismatch, revoked, and outage.
- No noticeable public response-shape differences driven by credential existence.
- Clients are guided via a **single safe troubleshooting contract**.

### 20.3. MockMvc Can Bypass HMAC When Using Only @WithMockUser

In Spring Security Servlet, an integration test annotated solely with `@WithMockUser` creates a security principal **without running the HMAC filter**. Send real signed request headers and assert verifier invocation counts.

In WebFlux, `WebTestClient` integration must exercise the real `AuthenticationWebFilter`/`ReactiveAuthenticationManager` per test config rather than injecting authentication through a test security context. Body streams must preserve exact bytes and signing boundaries.

### 20.4. Raw HTTP Tests Through a Gateway

`MockMvc` and `WebTestClient.bindToApplicationContext` do not fully simulate:
- Multiple raw `X-Key-Id` fields across HTTP/1.1–HTTP/2 translation.
- Request smuggling/framing ambiguities.
- HTTP/2 `:path` and `:authority` pseudo-headers.
- Proxy path-prefix rewrites.
- Header field merging/normalization.
- Body decompression/re-serialization.
- Alternate ingress paths or direct backend access.

Therefore, test through a **real proxy/gateway**, not just Java parsers.

### 20.5. Identical HTTP Responses Are Not Enough Against Timing Oracles

Even with identical statuses/bodies, known keys may hit KMS lookup + HMAC while unknown keys reject early. Never claim immunity to enumeration simply because `MockMvc` asserts identical public JSON. Combine threat modeling, controlled timing experiments, rate limits, and monitoring.

## 21. Client-Side Diagnostics: Fixing Wrong Key ID Without Exposing Secrets

Partners frequently report “signature invalid” assuming the HMAC algorithm is broken. A safe self-check workflow:

1. Confirm the client targets the right **environment/audience** (production vs. sandbox, orders vs. payments).
2. Compare the configured key ID against portal/credential metadata over an **authenticated channel**—never paste secrets into support tickets.
3. Ensure the key ID string is exact, case-matched, and free of leading/trailing whitespace.
4. Check that the **key ID pairs with the matching secret version**; rotating k2→k3 requires updating both ID and secret.
5. Confirm `X-Key-Id` is transmitted **once** on the HTTP wire.
6. Ensure key ID is bound into the canonical request and signer/verifier share the same canonical version.
7. Check method, public URI/path, query, signed headers, and raw body digest before/after proxies.
8. Verify timestamp uses **epoch seconds**, not milliseconds, and nonce follows format/uniqueness rules.
9. Confirm signature is the full HMAC-SHA256 tag encoded as unpadded Base64URL.
10. Never “fix” failures by trying every secret or removing headers from HMAC input.
11. If key revocation/compromise is suspected, use the secure credential rotation workflow instead of reusing old secrets.
12. Provide the **server-generated trace ID** so support can check the internal reason; never request raw secrets, full `Authorization` headers, or sensitive raw payloads in tickets.

### 21.1. Client Troubleshooting Matrix

| What Client Sees | Safe Client Checks | What Not to Do |
| --- | --- | --- |
| Generic 401 right after rotation | Key ID/secret version pair | Try old secret under new ID |
| 401 in production only | Audience/environment/host/path | Disable signature verification in prod |
| 401 behind gateway | Public URI, query, signed headers/body bytes | Fall back across multiple canonical paths |
| 401 with uppercase ID | Case-sensitive exact ID | Lowercase all key IDs server-side |
| Intermittent 401s | Clock skew, nonce reuse, replica consistency | Stretch freshness infinitely or disable replay |
| 503 from registry | Retry/backoff/idempotency/status lookup | Infinitely loop with same nonce |
| 403 after passing HMAC | Trusted scopes, grants, target tenant | Change `X-Role: admin` to self-grant |
| 413 on signed body | Payload limit, streaming contract | Buffer huge files inside filter |

### 21.2. Debugging Canonical Bytes with Non-Secret Fixtures

Create a **test-only** canonical request fixture with a non-sensitive payload, known test secret, and expected HMAC vector. Compare byte-for-byte in signer/verifier test environments. Never log production canonical requests if they contain sensitive headers, body hashes, or tenant identifiers violating policy.

### 21.3. Never Expose a Public Key-Discovery Endpoint for Unknown IDs

An Internet-facing `GET /keys/{keyId}/exists` endpoint turns the key registry into an enumeration oracle. If you need a credential management dashboard, protect it with **authenticated owner/admin authorization**, tenant-scope restrictions, rate limiting, and full auditing.

## 22. Operations and Incident Response

### 22.1. When KEY_ID_UNKNOWN Spikes

Signals:

~~~text
KEY_ID_UNKNOWN rate increased
many distinct key IDs
same source / ASN / bot-like burst
registry lookup and negative-cache pressure rising
~~~

Actions:
- Inspect pre-auth rate limits, request body/header limits, and identity-independent resource budgets.
- Sample IDs **under audited access** to distinguish partner misconfiguration from enumeration.
- Check whether a newly onboarded key was blocked by an un-invalidated negative cache.
- Inspect URL/env/audience routing and API version migrations.
- Never emit unbounded raw unknown ID labels into metrics.
- Never return lists of valid key IDs to callers.

### 22.2. When KEY_ID_NOT_ALLOWED Spikes

Possible causes:
- A partner has not finished rotation overlap.
- Emergency revocation just took effect.
- Stale caches hold out-of-sync key states.
- A key was disabled/expired while the client keeps sending requests.
- Clock/status policy drift across verifier nodes.

Actions differ from an unknown-ID flood: inspect trusted registry change events, rotation timelines, and revocation propagation. Never re-enable a compromised key just to lower the 401 rate.

### 22.3. When TAG_MISMATCH Spikes for a Known Key

Possibilities:
- Client uses a secret version not matching the key ID.
- Canonical path/query/body drifted after a gateway rewrite.
- Signed header missing or altered encoding/whitespace.
- Confusion between Base64URL and hex/standard Base64.
- JSON body was re-serialized.
- Client altered the key ID after signing.
- Secret store holds the wrong version or corrupted material.
- Inconsistent algorithm/audience policy.

Investigate using controlled test fixtures/canonical byte hashes without asking partners for production secrets. If key material leakage is suspected, follow the incident runbook to revoke and rotate.

### 22.4. When Registry/KMS Outages Occur

A dependency outage **never proves a key does not exist**. Fail closed, enforce timeouts/backpressure, document retry semantics, assess tenant/region blast radius, and prevent stale `ACTIVE` caches from persisting past policy bounds.

If a request already claimed a nonce before the response dropped, the client cannot know if business logic ran. Rely on durable operation IDs/idempotency and status lookups rather than assuming `503` guarantees nothing processed.

### 22.5. When a Key Is Compromised

1. Identify exact impacted key IDs, secrets, clients, and tenants.
2. Revoke exact key IDs at the trusted authority and measure effective denial across all gateways/verifiers.
3. Provision an **independent** new secret alongside a new key ID.
4. Determine the leak source (CI, logs, config, partner device, KMS permissions).
5. Audit accepted requests and business side effects during the exposure window.
6. Confirm unrelated key B stays valid when credential isolation holds.
7. Verify requests signed with the revoked key are denied even if the HMAC is cryptographically valid.
8. Never patch the incident with default/fallback secrets or by bypassing the replay store.

### 22.6. What Should Be Audited?

Write to trusted logs/metrics:
- Server-generated trace/correlation ID.
- Matched route/audience and gateway/node.
- Internal outcome code and bucketed elapsed time.
- Trusted client/principal/key version **only once verified or under privileged audit policy**.
- Registry/policy revision when helpful.
- Incident/change ID when key status changes.

Never log raw shared secrets, expected HMACs, raw authorization/sensitive bodies, or full replayable signed requests. Unknown key IDs are untrusted high-cardinality input and must not be placed verbatim in metric labels.

## 23. Wrong Key ID Test Matrix

| Category | Scenario | Expectation |
| --- | --- | --- |
| Parsing | Missing `X-Key-Id` | Reject, no principal |
| Parsing | Empty key ID | Reject |
| Parsing | Leading/trailing spaces | Reject, no trim |
| Parsing | Unicode/confusable characters | Reject per ASCII V1 |
| Parsing | 65+ characters | Reject early |
| Parsing | Comma-joined IDs | Reject |
| Parsing | Duplicate key headers differing in case | Reject at ingress |
| Parsing | CRLF/control bytes | Reject |
| Parsing | Malformed Authorization HMAC scheme | Reject |
| Lookup | Unknown k99 | Reject, no fallback |
| Lookup | Uppercase variant of valid ID | Distinct ID / unknown |
| Lookup | DB alias returns wrong record ID | Reject, integrity alert |
| Lookup | Registry timeout | Fail closed, internal unavailable |
| Lookup | KMS/secret manager outage | Fail closed |
| Credential | Disabled/revoked key | Reject even with valid MAC |
| Credential | Not-yet-valid/expired key | Reject |
| Credential | Wrong audience/algorithm | Reject |
| Credential | Key rotation A2→A3 | Each ID uses its own secret |
| Credential | A3 tag signed with secret A2 | MAC mismatch, no fallback |
| Credential | Key A3 revoked, B1 active | B1 unaffected |
| Canonical | Key ID modified after signing | MAC mismatch |
| Canonical | Method/path/query modified | MAC mismatch |
| Canonical | Gateway rewrites signed public URI | Contract mismatch caught |
| Canonical | Body bytes altered after signing | MAC mismatch |
| Canonical | Missing mandatory signed key ID | Reject |
| HMAC | Full valid 32-byte tag | Eligible to pass authentication |
| HMAC | Truncated/prefix tag | Reject |
| HMAC | Invalid Base64URL/padding | Reject |
| HMAC | Secret B signing under ID A | Reject |
| Replay | Bad MAC with fresh nonce | Must not claim nonce |
| Replay | Same signed request twice | Second rejected as replay |
| Replay | A and B share nonce text | Independent key-scoped NEW |
| Replay | Replay store UNKNOWN | Fail closed |
| HTTP | Unknown ID vs. known bad MAC | Identical public auth failure shape |
| HTTP | Revoked ID vs. unknown ID | No public key-state oracle |
| HTTP | 401 challenge | Appropriate `WWW-Authenticate` |
| HTTP | Registry outage | Unavailable semantics, never auth success |
| HTTP | Authenticated but unauthorized tenant | 403 / non-disclosure policy |
| Gateway | Two Key-ID headers in HTTP/1.1 | Reject |
| Gateway | HTTP/2 host/path translation | Identical signed semantics |
| Gateway | Direct backend access | Cannot bypass trusted auth |
| Concurrency | Random key-ID flood | Bounded registry/cache/metrics |
| Concurrency | 100 identical nonces across two nodes | At most one admission per declared guarantee |
| Incident | Stale ACTIVE revocation cache | No acceptance past policy guarantee |
| Incident | Response dropped after nonce claim | Retry/idempotency policy preserves correctness |

## 24. Common Implementation Pitfalls

### 24.1. “Key ID Is the API Secret”

False. Key ID selects the credential; the HMAC secret is the cryptographic key material. If knowing the key ID alone grants access, the system is not performing HMAC authentication.

### 24.2. “Fall Back to a Default Key When Not Found”

A default secret introduces **fail-open and identity-confusion risks**. Unknown IDs must reject without routing requests to a “global” principal.

### 24.3. “Scan All Secrets If the Signature Mismatches”

Fails on performance, security, and auditing. It can admit client B's tag on a request claiming A, breaking cross-client isolation and revocation. Exact key ID → one secret → compare → reject.

### 24.4. “Just Lowercase/Trim Key IDs for Convenience”

If the contract is case-sensitive, normalization collapses distinct IDs into aliases and causes signer/verifier drift. Require clients to send exact bytes/grammar.

### 24.5. “Pick `getFirst` When Two `X-Key-Id` Headers Arrive”

HTTP field names are case-insensitive. Gateway and backend may differ on first-wins vs. last-wins. Reject ambiguity at trusted ingress instead of picking arbitrarily.

### 24.6. “Return 404 for Unknown Key ID and 403 for Revoked Key”

Status differences reveal which keys exist. Normally return a generic public authentication failure across credential failures. Reserve `403` for **authenticated yet unauthorized** per contract.

### 24.7. “401 Needs No `WWW-Authenticate` Since We Use `X-Signature`”

Under HTTP authentication semantics, `401` requires a challenge. For custom HMAC APIs, design the proper scheme/challenge or select a compatible response contract. Never assume HMAC is a universal standard HTTP scheme.

### 24.8. “Treat a Registry Timeout as an Unknown Key ID”

Timeouts do not confirm absence. Never turn outages into `Optional.empty()`—losing alerts—or accept using stale keys; fail closed and emit internal dependency errors.

### 24.9. “A New Key ID Can Reuse the Old Secret”

Safe key rotation requires fresh, independent key IDs and secret material. Reusing secrets weakens isolation, emergency revocation, and cache consistency.

### 24.10. “Only Sign the Body; Key ID Doesn't Need Signing”

If the ID is unbound, attackers can swap selectors without altering signed bytes. Contracts should sign the key ID and relevant metadata (timestamp, nonce, audience, method, URI, body hash) as specified.

### 24.11. “Signing Logical JSON Is Equivalent to Raw Bytes”

Not when the contract signs raw body bytes. Gateway/client JSON re-serialization or whitespace shifts break digests; never patch around it by probing multiple canonical variants.

### 24.12. “Revoking Key A Disables Tenant B Too”

Revocation must be scoped accurately to the affected credential/client/tenant/grant. If A3 is compromised and B1 is independent, B should continue operating unless policy requires broader containment.

### 24.13. “A Fresh Nonce Proves the Key Is Valid”

`NEW` reflects replay state only; the key may still be unknown/revoked or the MAC invalid. Never claim nonces before MAC verification, and never infer credential existence from the nonce store.

### 24.14. “Use Raw Key ID as a Prometheus Label for Debugging”

Attackers can generate millions of labels, exhausting cardinality/memory. Aggregate by reason; use trusted principal labels only selectively and bounded.

### 24.15. “Valid Key ID + Bad HMAC Always Means Client Bug”

Not always. A gateway might rewrite a signed URI, the secret manager might serve the wrong version, or server canonicalization might differ from the client; check independent golden fixtures and audits. Yet **never** disable HMAC or fall back to mask bugs.

### 24.16. “Public Responses Must State Exactly Which Key Was Revoked”

Support troubleshooting belongs in an authenticated developer portal or ticket trace-ID lookup. Unauthenticated public APIs must not leak key existence or lifecycle.

### 24.17. “`MessageDigest.isEqual` Makes the Whole Verifier Constant-Time”

No. Lookup latency, JIT/GC, failure branches, network caches, and status policies still leak timing differences. Never treat a small benchmark as proof against timing oracles.

### 24.18. “Catch Every Exception and Call `chain.doFilter` for Availability”

That is failing open. Credential lookup, crypto, and replay errors must never yield principals or side effects; achieve availability through capacity, retry policies, and incident response.

## 25. Practice Exercises

### Exercise 1 — Internal Classification

Given 12 requests exhibiting missing key ID, Unicode, leading space, duplicate fields, unknown key, wrong secret, revoked key, expired key, wrong audience, registry timeout, nonce replay, and wrong tenant grant: assign an internal reason to each and identify which request **authenticated** yet suffered an authorization denial.

### Exercise 2 — Public Error Contract

Design the `401` response for a custom HMAC scheme on an Orders API with a `WWW-Authenticate` challenge and a Problem Details or JSON error body. Ensure unknown key, bad MAC, and revoked key responses do not leak key existence, while internal logs still distinguish them.

### Exercise 3 — Case-Sensitive Exact Match

Provision `partner-a-k3` and send `Partner-A-K3`. Tests must return unknown if no uppercase record exists. Have a fake registry intentionally return the lowercase record for the uppercase requested ID; assert `KEY_ID_RECORD_INCONSISTENT`.

### Exercise 4 — Cross-Client Mismatch

Clients A and B hold distinct secrets KA and KB. Send a request declaring key ID A with an HMAC computed using KB; assert rejection, no search for other keys, no principal created, and no nonce recorded.

### Exercise 5 — Signing the Key ID

Construct a canonical request with `key-id:partner-a-k3` and a valid tag. Keep the tag unchanged while altering the header/canonical `key-id` field to B1. Recompute expected and prove mismatch. Explain why testing with shared secret material warrants extra scrutiny.

### Exercise 6 — Header Parser Ambiguity

Send two `X-Key-Id` headers with mixed casing through a raw HTTP gateway. Confirm the backend does not silently pick first/last; verify ingress rejection. Repeat with comma-combined values and CRLF injection.

### Exercise 7 — Planned Key Rotation

A2 is `RETIRING` until T, A3 is `ACTIVE`. Test that A2/KA2 passes only during overlap and A3/KA3 passes; A3 + KA2 rejects; A2 past `verifyUntil` rejects. Note that the Section 15 demo verifier accepts only `ACTIVE`; extend it with a versioned policy for `RETIRING` **without secret fallback**.

### Exercise 8 — Emergency Revocation

Mark A3 `REVOKED`, then sign a fresh request with KA3 using a fresh timestamp and nonce. Even with a valid HMAC, the request must deny. Provision A4 with an independent new secret and verify B1 remains unaffected.

### Exercise 9 — Outage Is Not Unknown

Make the registry return a timeout vs. `Optional.empty()` in two separate tests. Verify internal reasons are `DEPENDENCY_UNAVAILABLE` and `KEY_ID_UNKNOWN` respectively, public behavior matches contract, and business logic never runs. Evaluate retry/backoff and idempotency.

### Exercise 10 — Fake Replay Store Poisoning

Send a request declaring A3 with a MAC computed using KB and nonce N, followed by a valid A3 request carrying the same nonce N. The second request must admit on first use; the invalid MAC must not claim N.

### Exercise 11 — Unknown-Key Flood

Generate 100,000 syntactically valid random key IDs and evaluate memory/CPU across registry misses, caches, and metrics. Design bounded negative caching, coarse pre-auth rate limiting, and cardinality-safe labels. Never derive authenticated quotas from raw IDs.

### Exercise 12 — Timestamp/Nonce Boundaries

Using `Clock.fixed`, test signed timestamps at `now-300s`, `now+30s`, and 1 second outside each bound. Evaluate nonce TTL ≥360s per contract and test replays after gateway retries.

### Exercise 13 — Gateway Rewrite

Client signs public path `/public/v1/orders`, while the backend sees `/v1/orders`. Create independent canonical byte vectors, define an explicit signing boundary, and test E2E. Never fix signature mismatches by trying multiple canonical paths.

### Exercise 14 — Security Filter Mapping

In Spring MVC or WebFlux, when the verifier yields `KEY_ID_UNKNOWN`, the filter must halt the request and return a generic auth error. For registry outages, apply fail-closed infrastructure mapping. For tenant denials after valid HMAC, respond per authorization policy.

### Exercise 15 — Incident Tabletop

Simulate a partner misconfiguring key ID k2 with secret k3 while one region's registry holds stale `ACTIVE` state and another holds `REVOKED`. Draft a runbook separating misconfiguration from compromise, testing propagation, and handling signed retries.

### Exercise 16 — Independent Test Vectors

Do not rely on the same canonicalizer to both sign expected values and verify them. Build an independent golden canonical string/byte fixture and RFC 4231 HMAC known-answer tests; compare method, path, query, headers, and body digest byte-for-byte.

## 26. Wrong Key ID Implementation Checklist

### 26.1. Protocol and Key Selection

- [ ] Key ID grammar, max length, and ASCII/case-sensitivity policy are published.
- [ ] No auto-trimming, lowercasing, URL-decoding, or alias resolution outside contract.
- [ ] Key ID is treated as an untrusted selector, never an authenticated principal.
- [ ] Duplicate/multi-value Key-ID/Authorization headers are rejected at trusted ingress.
- [ ] Raw client-supplied `X-Forwarded-*`/original URI headers are never trusted.
- [ ] Credential lookup is **exact-match** with unique/case-sensitive storage semantics.
- [ ] Returned records are checked for exact equality against the requested ID.
- [ ] No fallback to default/old/other-client secrets on unknown or mismatch.
- [ ] Each client/trust boundary holds independent secret material and key versions.
- [ ] Key ID, timestamp, nonce, audience, and relevant request fields are HMAC-bound.
- [ ] Algorithm/audience/status/validity come from trusted key policy, not the caller.
- [ ] Rotation overlaps have strict cutoffs; emergency revocations immediately disable compromised secrets.
- [ ] Body canonicalization uses the exact signed representation with golden fixtures.
- [ ] Full HMAC tags enforce strict encoding/length and compare with an appropriate primitive.

### 26.2. Authentication, Replay, and Authorization

- [ ] Missing/malformed/unknown/revoked/expired/wrong-audience requests **never create a principal**.
- [ ] Registry/KMS timeouts are never turned into “no key” or success.
- [ ] Invalid MACs never claim nonces and never invoke business handlers.
- [ ] Nonce claims are atomic on a shared authority with proper namespace/TTL, failing closed when unknown.
- [ ] Timestamps use server clock with explicitly defined past-age and future-skew bounds.
- [ ] REVOKED keys are denied even with cryptographically valid HMACs and fresh nonces.
- [ ] Revoking key A does not break client B when credentials are independent.
- [ ] Authenticated principal/authorities come from trusted records/policies, never key ID prefixes.
- [ ] Tenant/action/resource authorization executes **after** authentication.
- [ ] Business idempotency is never replaced by nonce replay keys.

### 26.3. HTTP Errors and Observability

- [ ] Public errors avoid leaking key existence, principals, revocation status, or secret references.
- [ ] `401` carries a `WWW-Authenticate` challenge matching the custom scheme contract.
- [ ] `400`/`401`/`403`/`503`/`429` semantics are explicitly documented.
- [ ] Infrastructure outages fail closed with clear retry semantics.
- [ ] Public responses for unknown/known-bad/revoked do not create an obvious key-existence oracle.
- [ ] Internal failures emit distinct codes for alerting without serializing them to external callers.
- [ ] Shared secrets, expected HMACs, and full replayable signed requests are never logged.
- [ ] Raw unknown key IDs never create unbounded metric labels or cache entries.
- [ ] Rate limiting, header/body bounds, cache TTLs, and backpressure are verified.
- [ ] Incident runbooks exist for revocation, rotation, and cross-node/region propagation checks.

### 26.4. Multi-Layer Testing

- [ ] Unit tests cover key ID grammar, duplicates, case variants, and record mismatches.
- [ ] Independent HMAC vectors per RFC 4231 and golden canonical fixtures exist.
- [ ] Negative tests cover unknown ID, wrong secret, swapped key ID, revoked key, and wrong audience.
- [ ] Tests verify invalid MACs do not poison nonces and test multi-node replays.
- [ ] Tests cover registry outages, negative caching, activation races, and stale revoke states.
- [ ] Spring Security integration tests run the real filter chain rather than mocked principals alone.
- [ ] Raw HTTP gateway tests cover HTTP/1.1, HTTP/2, and URI/header rewrites.
- [ ] Tests verify uniform public error shapes alongside distinct internal reason metrics.
- [ ] Tests verify tenant denials post-HMAC differ from credential failures.
- [ ] Tests cover retries/idempotency when responses drop after nonce claims.

## 27. Self-Check Questions

1. **What is a key ID?** A selector label used to locate the right credential/secret in a trusted registry.
2. **Is a key ID a secret?** Normally no; the shared secret is the confidential HMAC key material.
3. **Does knowing a key ID authenticate a caller?** No; full HMAC and policy must still verify.
4. **How does missing differ from unknown?** Missing lacks a selector; unknown matches grammar yet has no record.
5. **How does malformed differ from unknown?** Malformed violates grammar; unknown fits grammar yet lookup finds nothing.
6. **Is a registry timeout the same as unknown?** No; it is unavailable and must fail closed.
7. **Can we trim or lowercase a key ID?** Only if the protocol specifies it; V1 in this lesson forbids it.
8. **Are HTTP header names case-sensitive?** No; `X-Key-Id` and `x-key-id` share the same field name.
9. **Are key ID values case-sensitive?** Yes, under contract V1.
10. **How are duplicate key ID headers handled?** Reject ambiguity at trusted ingress; never pick first or last.
11. **Should unknown IDs fall back to a default secret?** No, that creates a fallback identity risk.
12. **What if a tag is signed with secret B while claiming ID A?** Reject as MAC mismatch; never try B.
13. **Why sign the key ID in the canonical request?** To bind the selector into request integrity.
14. **Can tenant or role be inferred from a key ID prefix?** No; principals and grants come from trusted registries/policies.
15. **Can a revoked key still produce a valid MAC?** Yes if the secret is known, yet policy must still deny it.
16. **Does a timestamp before `revokedAt` let a revoked key pass?** No, callers can backdate timestamps.
17. **Which header does 401 require?** An appropriate `WWW-Authenticate` challenge.
18. **Should unknown keys return a different public response from known bad MACs?** Normally avoid doing so to limit enumeration.
19. **Should expected HMACs ever appear in responses?** No.
20. **When is 403 typically used?** When a principal is authenticated yet lacks permission.
21. **Does a 503 registry outage let requests proceed?** No; remain fail closed.
22. **Does `NEW` nonce prove a key is valid?** No, it only proves the nonce wasn't claimed yet in the replay namespace.
23. **Should nonces be claimed before MAC verification?** No, that enables unauthenticated replay-state poisoning.
24. **Is a per-pod local nonce map sufficient?** No, if the API runs multiple verifier nodes.
25. **How should a client retry when a response drops after nonce claim?** Use operation status or a fresh-nonce signed retry with business idempotency.
26. **What risks come with negative caching unknown keys?** Delays new key activation and risks unbounded state under floods.
27. **Does `MessageDigest.isEqual` make the whole verifier constant-time?** No; lookups, networks, and status paths can still leak timing.
28. **Does revoking key A automatically revoke key B?** No, unless both share compromise scope or lack credential isolation.
29. **Does a valid HMAC allow cross-tenant access?** No; authorization is enforced separately.
30. **What is the goal of error semantics here?** Safe rejection, stable public responses, accurate internal diagnostics, and zero key-existence leaks.

## 28. References

- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication.** Shared-secret MAC and message integrity concepts.
- **RFC 4231 — HMAC-SHA-224/256/384/512 Test Vectors.** Known-answer tests for independent primitive verification.
- **RFC 9110 — HTTP Semantics, Authentication, and 401/403/WWW-Authenticate.** Public HTTP error contracts.
- **RFC 9457 — Problem Details for HTTP APIs.** Error body format suitable for public responses.
- **RFC 9112 / RFC 9113 — HTTP/1.1 and HTTP/2.** HTTP fields, framing, proxies, and duplicate/normalization boundaries.
- **RFC 3986 — URI Generic Syntax.** Percent-encoding and raw/canonical path/query signing contracts.
- **NIST SP 800-57 Part 1 — Recommendation for Key Management.** Key IDs, rotation, lifecycle, and revocation policy.
- **OWASP Authentication Cheat Sheet.** Authentication failures and user/key enumeration risks.
- **OWASP API Security Guidance.** Resource-level authorization and HTTP API security boundaries.
- **OWASP Secrets Management Cheat Sheet.** Secret isolation, rotation, provenance, and log hygiene.
- **Java SE 17 API — `javax.crypto.Mac`, `SecretKeySpec`, `MessageDigest.isEqual`, `Base64`, `Clock`.** Java primitives used in examples.
- **Spring Security Reference — `AuthenticationEntryPoint`, `AuthenticationFilter`, `AuthenticationProvider`, `AuthenticationWebFilter`.** Authentication error integration in Servlet/WebFlux.
- **Spring Security Test / JUnit Jupiter.** Testing real authentication chains, negative cases, and principal isolation.

## 29. Conclusion

**A wrong key ID is not a single failure mode.** Missing headers, grammar violations, unknown IDs, revoked keys, signing with another key's secret, and registry timeouts must all be **accurately distinguished internally**. Yet for unauthenticated callers, HTTP responses should preserve a **consistent authentication failure shape**, avoiding disclosing key existence or lifecycle state, and carrying an appropriate challenge on `401`.

In HMAC request authentication, **key ID only selects one credential**, while identity is established only when the server verifies the full HMAC over canonical method/URI/headers/raw body binding the key ID, timestamp, and nonce, followed by freshness, atomic anti-replay, and trusted principal creation. Avoiding trimming/aliasing key IDs, refusing secret-scanning loops, refusing fallbacks on registry outages, and never granting tenant permissions from key ID prefixes—paired with a multi-layer test matrix, privacy-aware monitoring, key rotation, and gateway consistency—ensures “wrong key ID” errors are handled **both accurately and without opening new authentication holes**.
