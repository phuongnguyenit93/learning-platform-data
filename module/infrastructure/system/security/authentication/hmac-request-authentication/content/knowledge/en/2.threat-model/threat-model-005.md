# Client-Impersonating Attacker in HMAC Request Authentication

> **Chapter:** Threat Model  
> **Topic:** Client-Impersonating Attacker  
> **Scope:** HTTP request authentication using **HMAC + shared secret**, where both sides construct an identical **canonical request** from the method, URI, signed headers, and/or body per contract. This lesson analyzes when an actor can be mistaken for a legitimate client, the consequences, and how to test protective layers.

## 1. Problem Statement: What Is the System Authenticating?

Suppose partner `merchant-A` is permitted to call the platform's API:

```http
POST /v1/refunds?orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-A-key-2
X-Timestamp: 1795800000
X-Nonce: 8d73a1cd772af5308bfa2cdba94cb290
X-Signature: v1=<hmac-tag-base64url>

{"amount":150000}
```

This is a **custom illustrative protocol example**, not a universal standard for all HMAC systems. The sender computes a tag with the secret mapped to the key ID; the receiver looks up the secret, reconstructs the canonical request, and verifies the HMAC. Under this example signing contract, method, host/authority, path, canonical query, `content-type`, `x-key-id`, `x-timestamp`, `x-nonce`, and SHA-256 of the **raw body bytes** are all bound into the signing input; the tag is sent in `X-Signature`.

The protection goal is: **only requests bearing a valid tag computed with an active secret belonging to the right client, with intact signed data and a fresh request, may proceed to authorization**.

Key points of the threat model:

- `X-Key-Id: merchant-A-key-2` is an **unauthenticated public claim** identifying which credential to look up. An attacker can copy or set this header arbitrarily.
- HMAC proves that **the tag creator had the ability to use the corresponding shared secret**, assuming the secret is uncompromised and verification is correct. HMAC **does not prove** that the software, device, or human sending the request is the original client.
- A valid tag may come from the **real client**, **someone who stole the secret**, **an abused internal service acting as a signer**, or **an old request replayed** when anti-replay is absent.
- After authentication, `merchant-A` may still operate only on resources permitted by **authorization**. Knowing a key ID or holding a valid signature does not grant permission to modify `merchant-B`'s orders.

In this lesson, a **client impersonator** is an actor attempting to make the server treat their request as a trusted request from a legitimate client, without authorization from that principal.

## 2. Identifying Assets, Actors, and Trust Boundaries

| Component / Asset | What Must Be Protected | If Manipulated |
| --- | --- | --- |
| **Shared secret** | Confidentiality, randomness, and usage rights; key bound to the right client. | New valid tags can be forged to impersonate the client until revoked. |
| **Credential registry** | Relationship `keyId → secret → client/principal → status/scope`. | Misassigned identity or cross-environment/cross-client key usage. |
| **Signing contract** | Exact definition of signed bytes, version, algorithm, and normalization. | Client and server verify something different from what gets executed. |
| **HTTP request** | Business-meaningful method, authority, URI, query, headers, and body. | Unsigned fields can be altered while the tag stays valid. |
| **Timestamp and nonce** | Freshness and single-use guarantees for verified requests. | Old requests can be re-executed. |
| **Proxy / API gateway** | Reliable forwarding of original data; HMAC verification point and identity propagation. | Forged identity headers or URI/body rewrites after the signing boundary. |
| **Authorization rules** | Mapping principal to allowed tenants, endpoints, resources, and actions. | A properly authenticated client can escalate across another client's resources. |
| **Audit, logs, metrics** | Detecting abuse without leaking credentials. | Secrets or sensitive requests appear in logs; incident investigation lacks trails. |

**Actors in the model:**

1. **Legitimate client**: provisioned with one or more HMAC credentials, able to actively generate fresh requests.
2. **External attacker**: sends HTTP requests with chosen headers/URI/body; may know key IDs yet **does not know the secret**.
3. **Attacker holding a request copy**: obtained a signed request from logs, an intermediary, or a compromised system; can replay that exact request.
4. **Attacker with an exposed secret**: can generate valid HMACs for new requests within the scope of the exposed secret.
5. **Faulty or compromised intermediary**: a gateway, reverse proxy, or signing service capable of altering requests or supplying untrusted identities.

Never assume the attacker can read server memory or break HMAC-SHA256 by default. If assumptions change—for instance, the secret has been stolen—**defenses and incident response must change accordingly**.

### Trust Boundaries in the Request Flow

```mermaid
flowchart LR
    C["Client holding shared secret"] -->|"HTTPS + signed request"| G["Gateway / proxy"]
    A["Client impersonator"] -->|"Forged / replayed request"| G
    G -->|"Processed HTTP"| V["HMAC verifier"]
    R["Credential registry"] -->|"keyId, secret, principal, status"| V
    V -->|"Request to record nonce"| N["Shared nonce store"]
    V -->|"Authenticated principal"| Z["Authorization"]
    Z --> B["Business service"]
```

In the diagram, the path **does not automatically ensure security**. You must decide whether the gateway performs verification, whether signed data arrives intact at the verifier, how downstream services trust the principal, and whether the nonce store is shared across all instances.

## 3. Distinguishing Forms of “Client Impersonation”

| Behavior | Does Attacker Have Secret? | Can Craft New Requests with Valid HMAC? | Primary Control Layer |
| --- | --- | --- | --- |
| **Spoofing key ID**: sending real client's `X-Key-Id` | No | **No**, if verifier looks up the right secret and checks tag. | Trusted credential lookup; derive principal solely from verified credential. |
| **Guessing HMAC tag** | No | Practically infeasible if key is sufficiently random and HMAC is implemented properly. | Strong keys; fixed algorithm; safe tag comparison; rate limits. |
| **Replaying signed request** | No | Cannot forge tags for new content, yet can resend the **exact request**. | Signed timestamp, signed nonce, atomic nonce store. |
| **Tampering unsigned fields** | No | Can keep the tag valid while altering **fields outside the signing contract**. | Sign all fields affecting processing and identity/routing. |
| **Exploiting canonicalization mismatch** | Possibly no | Can cause verifier to accept representation A while business logic interprets B. | Consistent canonicalization, reject ambiguous requests. |
| **Stealing shared secret** | Yes | **Yes**, attacker creates valid requests until key is invalidated. | Protect secret, narrow scope, detect and revoke/rotate. |
| **Abusing signing oracle**: exploiting a service with signing access | Indirect access to key | Can sign attacker-chosen requests if signer lacks policy checks. | Restrict signing API, allowed data scope, and caller authorization. |
| **Spoofing post-gateway identity header** | Not needed if bypassing verification | Can be mistakenly trusted downstream if internal network/headers lack protection. | Strip client-supplied headers, authenticate gateway–backend trust. |

**Must be stated clearly in the threat model:** “Lacking the shared secret” only blocks **forging a new valid HMAC tag for the signed data**. It does not automatically prevent replay, parsing mismatches, abuse of unsigned fields, or gateway bypasses.

## 4. Scenario A — Spoofing Only Key ID and Signature

**Precondition:** the attacker knows `merchant-A-key-2`, sends arbitrary requests to the API, yet does not know that credential's shared secret.

**Attack path:** the attacker sets `X-Key-Id` to merchant A's ID and puts in a fabricated `X-Signature` or a tag computed with their own secret. If the server authenticates merely by “key ID exists”, or looks up credentials wrongly, the attacker will be mistaken for merchant A.

**Proper defense:** key ID only selects the **credential record**; the server computes HMAC using that record's secret, compares tags, and verifies credential status. Only after all authentication conditions pass does the server obtain the principal from the registry. Never read the authenticated tenant/role directly from `X-Key-Id`, `X-Client-Id`, or client-supplied body values.

| Attacker-Controlled Input | What May It Be Used For? | What Must It Never Be Used For? |
| --- | --- | --- |
| `X-Key-Id` | Look up the **candidate** credential in the registry. | Sole proof that the sender is the legitimate client. |
| `X-Signature` | Input to compare against the server-computed HMAC. | Proof of validity merely due to expected length or valid Base64URL decoding. |
| `X-Timestamp` and `X-Nonce` | Signed inputs for freshness and anti-replay checks. | Trusted as truth unless bound by the signature. |
| `merchantId` / `tenantId` in path or body | Request parameter, signed or unsigned per contract. | Authenticated principal or default access grant. |

**Expected outcome:** a request with a valid key ID yet invalid signature fails authentication, e.g., HTTP 401. Never leak in external responses whether the key ID exists or which check failed.

## 5. Scenario B — Stolen Shared Secret or Signing Service Abuse

This is a far more severe scenario because HMAC **cannot distinguish** a request created by the legitimate client from one created by an attacker when **both can use the same secret**.

### Common Sources of Key Exposure

- Secrets committed to source code, screenshots, tickets, docs, shared config variables, or application logs.
- CI/CD printing secrets to console, passing secrets through uncontrolled tooling, or sharing across too many services.
- Secrets embedded in mobile apps, browser-executed JavaScript, or end-user distributed binaries; secrets cannot be assumed safe inside user-controlled environments.
- Compromised client host or verifier server, leading to reading secrets from files, environment variables, or memory.
- Overly broad vault/KMS access permissions; reusing one credential across multiple tenants or across both test and production environments.
- A “signing service” holding server-side keys that lets callers sign arbitrary canonical requests; an attacker needs no direct access to the secret to obtain tags for unauthorized requests.

**Fundamental limitation:** timestamps and nonces do not stop an attacker **holding the secret** from generating fresh requests with current timestamps and new nonces. Rate limiting only slows abuse; it does not turn a compromised key back into a safe one.

### Mitigations and Incident Response

1. **Provision high-entropy keys**, e.g., 32 random bytes from a CSPRNG per HMAC-SHA256 credential; never use guessable passwords.
2. **Isolate keys per client, application, and environment**, binding key ID to principal, status, permissions, and expiry. Never share secrets across tenants.
3. **Store secrets in a secure vault**, enforce read/use permissions, minimize services allowed to see secrets; never log secrets or raw Authorization headers containing them.
4. **Constrain signers**: a signing service must authenticate callers and enforce allowed endpoints, tenants, methods, and payloads. Avoid “sign any arbitrary bytes” APIs for untrusted callers.
5. **Rotate/revoke keys**: issue a new key ID, migrate clients to the new key, end the overlap window; when compromise is suspected, **revoke the old key immediately** per operational capability.
6. **Contain the incident**: identify requests by key ID, timestamp, tenant, source, and action; consider business-level rollback or recovery if abuse occurred.

A sound HMAC system must have a **key-compromise response procedure**, because no signature comparison algorithm can compensate when an attacker knows the secret.

## 6. Scenario C — Impersonating a Client by Replaying a Real Request

An attacker possesses a **validly signed** copy of `POST /v1/refunds`, without knowing the secret. If the server checks only the signature, the attacker resends that exact request and the HMAC still matches. This is a **replay attack**, not breaking HMAC.

### Freshness Controls

**Timestamp** is the request creation time, recorded in the agreed unit (e.g., Unix seconds) and **covered in the signed payload**. The server can tolerate clock skew within a bounded window, such as:

```text
abs(serverNowSeconds - signedTimestampSeconds) <= 300
```

**Nonce** is a single-use random value, e.g., 128 bits from a CSPRNG, **also covered in the signed payload**. After HMAC and timestamp validate, the server must record the nonce in a shared store via an atomic **insert-if-absent** operation; if the nonce already exists, reject the request.

```mermaid
flowchart TD
    A["Receive HTTP request"] --> B{"Valid format and credential?"}
    B -->|No| X["Reject authentication"]
    B -->|Yes| C{"Timestamp within window?"}
    C -->|No| X
    C -->|Yes| D{"Canonical request HMAC matches?"}
    D -->|No| X
    D -->|Yes| E{"Atomic nonce write succeeds?"}
    E -->|"No: nonce exists or store error"| X
    E -->|Yes| F["Assign principal and check authorization"]
    F --> G{"Authorized?"}
    G -->|No| Y["Reject authorization"]
    G -->|Yes| H["Execute business logic"]
```

Often-missed boundaries:

- **Never reserve a nonce before verifying the HMAC**: an actor without the secret could try to “pre-claim” a client's nonces to block legitimate requests.
- **Nonce check and write must be atomic**: two instances receiving the same request concurrently must never both pass an “absent nonce” check.
- **TTL must cover the entire period the request could remain valid**. With a `±300`-second window, a future-dated timestamp can be valid from `T-300` to `T+300`; if the cache retains the nonce for only 300 seconds from earliest receipt, the request can be replayed once the cache entry expires while still within the window. Pick a TTL covering edge cases and latency.
- **Fail closed when the nonce store errors** for sensitive operations; fallback policies must be explicitly decided rather than silently bypassing anti-replay.
- **Retries and idempotency** are a separate problem: resending the exact same request with an old nonce must be rejected; a valid retry can use a new nonce with a signed `Idempotency-Key` so business logic returns the original result instead of executing twice.

## 7. Scenario D — Preserving HMAC While Altering Fields Outside the Signing Contract

HMAC protects **only the bytes present in the signing input**. An attacker can try modifying other fields without changing the tag.

For example, if the contract signs only method, path, and body while omitting the **`merchantId` query parameter** that the backend uses to identify the tenant, the same signature can pair with two different queries. If the body is unsigned, the attacker can change `amount` without affecting the HMAC. If host/authority selects the service or tenant yet is unsigned, requests can be redirected under weak routing designs.

Therefore, when defining a signing contract, ask:

1. Which **Method** is invoked? Does changing `GET` to `POST` alter impact?
2. Which **Host/authority, path, and query** determine routing, tenant, target object, and action?
3. Which **Headers** affect payload parsing, API version, idempotency, or permissions?
4. Which **Body bytes** will be processed? Does the server sign the raw body digest before parsing?
5. Are **Key ID, timestamp, nonce, and version** bound against substitution and downgrade?

### Example of Two Ways to Alter the Same Request

| Modification Attacker Tries | If Field Is Signed Properly | If Unsigned or Verifier Differs from Backend |
| --- | --- | --- |
| Change `?orderId=42` to `?orderId=99` | HMAC fails to match. | Target business object can change while tag stays valid. |
| Change `{"amount":150000}` | Body hash changes, HMAC fails. | Amount can be altered if body is outside signing contract. |
| Change `Content-Type` | HMAC fails if header is in signed headers. | Could trigger a different parser or data handling. |
| Change `X-Key-Id` | HMAC fails when key ID is signed; server still looks up the right key from registry. | Could cause credential confusion if secrets are shared or lookup is inconsistent. |
| Change `X-Nonce` or `X-Timestamp` | HMAC fails. | Attacker could alter metadata to evade replay/freshness checks. |
| Change `Host` / `:authority` | HMAC fails when contract signs authority. | Could alter routing if authority is trusted without binding. |

**There is no universal list of “headers to sign” for every API**: sign exactly the inputs affecting security and business outcomes, and standardize how they traverse the gateway. You cannot secure an API by signing “a few common headers” without modeling how the application consumes the full request.

## 8. Scenario E — Canonicalization and HTTP Parsing Discrepancies

Two sides may construct or interpret a request under different rules. This bug is especially dangerous when the verifier accepts a signature on representation A while the backend framework **executes content B**.

### Ambiguities to Include in the Threat Model

| Data Area | Ambiguous Representations | Expectation |
| --- | --- | --- |
| **URI encoding** | `/a%2Fb` vs. `/a/b`; `+` vs. `%20`; `/a/../b` paths. | Define encoding/normalization explicitly; reject ambiguous forms if not handled identically. |
| **Query parameters** | `role=user&role=admin`; reordered keys or empty keys. | Define duplicate key handling, sorting, and empty values; verifier/backend must match. |
| **Header names/values** | `X-Mode` vs. `x-mode`; extra whitespace; duplicate header names. | Normalize names, handle OWS consistently, reject ambiguous duplicates. |
| **JSON body** | `{"a":1,"b":2}` differs byte-wise from `{"b":2,"a":1}`. | Hash **raw body bytes** or use a fully specified canonical JSON; never arbitrarily parse/re-serialize. |
| **Content length/encoding** | HTTP/1.1 to HTTP/2 translation, chunked, compression/decompression. | Agree on verification point and exact byte sequence treated as payload. |
| **Version/algorithm** | `v1` vs. `v2`, using a client-asserted algorithm header. | Verifier accepts only the version/algorithm configured for the credential; reject unauthorized downgrades. |

**Example:** the verifier takes only the first value of `?role=user&role=admin` during canonicalization, whereas the backend takes the last value. The signature validates for `role=user` while the application processes `role=admin`. Ensure verifier and business layer use **the same parsing semantics** or proactively reject duplicate parameters.

In HTTP, discrepancies also arise when reverse proxies rewrite paths, convert `Host` to `:authority`, strip headers, add prefixes, or alter whitespace. The signing contract must be tied to a **specific verification location** and define what data was signed, rather than assuming “both see the same URL”.

## 9. Scenario F — Identity Spoofing Through a Proxy/Gateway

A common architecture lets the gateway verify HMAC and then pass authenticated identity to the backend via an internal header, e.g., `X-Authenticated-Client: merchant-A`. The **trust boundary** then shifts from “client ↔ verifier” to “gateway ↔ backend”.

An attacker can send a self-asserted `X-Authenticated-Client` header alongside an unsigned request. If the gateway **fails to strip this header and replace it with the verified value**, or if the backend exposes a direct port bypassing the gateway, the backend may mistakenly trust the attacker as merchant A.

### Implementation Rules

- Explicitly choose **who** acts as the HMAC verifier: the gateway or the target service. Never let both layers infer identity from conflicting sources.
- If the gateway verifies, **strip client-supplied identity headers**, set the principal from the verified credential, and secure the channel to the backend using network controls and appropriate service-to-service authentication (e.g., mTLS).
- The backend **trusts principal metadata only** from the authenticated internal path; reject similar headers on direct client access.
- If the target service verifies, the gateway must forward **canonicalizable data** faithfully per the contract, or pass original values through a strictly defined trusted channel.
- `X-Forwarded-*` headers are trusted inputs **only when** the proxy strips client-supplied values and sets them under a configured trust model.

**Lesson:** HMAC on a request does not automatically protect extra headers and internal components across a distributed system. The boundary where identity transitions from “unverified” to “authenticated” must be protected end to end.

## 10. Scenario G — Credential Confusion Across Clients, Environments, and Key Rotation

An attacker can exploit bugs in **credential lookup** without breaking HMAC.

- **Non-unique key IDs** or server selecting the wrong record based on a client-supplied tenant. If two customers share a secret, principal separation breaks down.
- **Test keys accepted in production**, or a single key allowed across multiple systems without environment/gateway scoping.
- **Stateless rotation bugs**: server re-accepts revoked keys or fails to block old key IDs after the grace period.
- **Request-chosen algorithm/version**: server inadvertently verifies under a weak mode or one inconsistent with the credential.
- **Old secret exposure** where the API leaves the key active longer than necessary.

Maintain a credential registry containing at least `keyId`, `client/principal`, `secret reference`, `algorithm/version`, `status`, `notBefore/notAfter`, and `scope/environment` (as required by the system). Lookup enforces server-side policy; the request has no authority to dictate which tenant a credential maps to.

**Controlled rotation:** generate key `k2`; permit verification of `k1` and `k2` during transition; client switches to signing with `k2`; once the window closes, `k1` is rejected. When compromise is suspected, revoke immediately per incident procedure rather than defaulting to a grace period.

## 11. Mapping the Threat Model onto the Verification Flow

The sample flow below guides **control design**. Code layout and check ordering may vary, yet the safety invariants must hold.

```text
HTTP request at the defined verification point
  -> Enforce size limits / validate formats / reject ambiguous headers
  -> Read keyId solely as a credential lookup key
  -> Look up registry: which principal owns the key, is it active, in which environment?
  -> Verify timestamp within allowed window
  -> Build canonical request using the contract's single rule set
  -> Compute HMAC with the right secret, compare tag using constant-time comparison
  -> Atomic claim (keyId, nonce) with TTL covering the freshness window
  -> Assign authenticated principal from registry
  -> Authorization on endpoint, tenant, resource, and action
  -> Execute business logic with idempotency where appropriate
```

When designing the HMAC verification step, ensure:

- The server **never accepts arbitrary algorithms** from the client; version/algorithm is enforced via credential policy.
- Signing input uses the exact **specified bytes**, especially for the body. The signature header is parsed and decoded per agreed encoding; byte tags are compared using timing-leak-mitigating comparison.
- Missing fields, malformed inputs, out-of-window timestamps, or invalid tags are rejected **without mutating nonce state**.
- Nonces are recorded only when HMAC is valid, and the atomic write occurs **before business side effects**. Every instance uses the same replay store or equivalent mechanism.
- Even when a request passes authentication and replay controls, **authorization** is still mandatory; never treat a request target tenant as the principal.

### Checklist for Designing a Safe Signing Contract

| Design Question | If the Answer Is “No” or “Unknown” |
| --- | --- |
| Does Key ID map uniquely to the exact client, key, environment, version, and status? | Risk of credential confusion. |
| Are routing and business-impacting fields included in the signing input? | Attackers can modify unsigned fields. |
| Do verifier and downstream interpret URI, query, headers, and body identically? | Risk of canonicalization/parsing mismatch. |
| Are timestamp and nonce signed, checked, and stored via shared atomic claim? | Risk of replay. |
| Does the secret have high entropy plus issuance, storage, revocation, and rotation processes? | Risk of forged signatures if secret leaks or is mismanaged. |
| When a gateway verifies, does downstream verify the principal source and block bypasses? | Risk of spoofed identity headers. |
| Is authorization enforced based on the authenticated principal and actual business object? | Risk of cross-tenant/cross-resource access. |

## 12. Test Suite Focused on “Client Impersonation”

Prepare **client A** and **client B**, each with its own shared secret; a test environment with a production-like gateway/proxy; and a shared nonce store across instances. Send test requests against an authorized test environment.

| # | Test Case | Expected Result |
| --- | --- | --- |
| 1 | Client A properly signs request with key A, valid timestamp, fresh nonce. | **Authentication succeeds**, followed by authorization checks. |
| 2 | Use A's key ID yet compute tag with secret B. | **401 / authentication rejected**. |
| 3 | Alter one byte of signed body, keep old signature. | **HMAC rejected**. |
| 4 | Alter method, path, canonical query, or signed header, keep old signature. | **HMAC rejected**. |
| 5 | Alter signed timestamp or nonce, keep old signature. | **HMAC rejected**. |
| 6 | Resend exact already-processed request within freshness window. | **Replay rejected** via duplicate nonce. |
| 7 | Send a request older than the time window with a still-valid HMAC. | **Rejected due to timestamp**. |
| 8 | Send same request/nonce concurrently to two instances. | **Only one** request claims the nonce and proceeds. |
| 9 | Client A has valid tag yet attempts to act on B's resource. | **Authorization rejected**, typically HTTP 403. |
| 10 | Client spoofs internal principal header from the Internet. | Gateway strips header; backend ignores spoofed principal. |
| 11 | Bypass gateway, call backend directly with `X-Authenticated-Client` header. | Blocked by network/internal auth; does not reach business logic. |
| 12 | Use revoked/expired key or staging key on production. | **Authentication rejected** even if tag matches old key. |
| 13 | Duplicate query keys, ambiguous path percent-encoding, or duplicate headers. | Rejected or handled consistently per contract, zero parser mismatch. |
| 14 | Proxy alters host/path prefix, transfer encoding, or body representation. | Verifies consistently at signing boundary; fails closed if signed data changed. |
| 15 | Nonce store unavailable during sensitive operation. | Never skips replay control; fails closed per policy. |
| 16 | Request has valid signature yet body format/encoding header violates contract. | Rejected on format, never guesses parsing to “rescue” a signature. |

During testing, collect **categorized internal error codes and reasons** (`invalid_signature`, `stale_timestamp`, `replayed_nonce`, `credential_revoked`, `authorization_denied`), while **avoiding overly detailed responses to callers** and **never logging secrets or full signatures**. Log correlation ID, key ID or sanitized identifier, timestamp, endpoint, and security outcome for auditing.

## 13. Interpreting Results and Prioritizing Controls

Classify failures by **what capability the attacker actually had**:

| Observation | Possible Meaning | Control to Check First |
| --- | --- | --- |
| Request with spoofed key ID and no secret succeeds. | HMAC check bypassed, wrong key lookup, or trusting identity header. | Fix authentication flow and trust boundary. |
| Old request accepted a second time. | Missing/broken replay protection. | Atomic nonce, TTL, clock skew, multi-instance cluster. |
| Request with modified query/body still passes. | Signing contract omits fields or canonicalization diverges. | Cover impactful fields; align parsers. |
| Valid signature accesses another client's resource. | Authorization does not bind principal to resource. | Server-side authorization and tenant isolation. |
| Newly signed valid requests appear after client reports key leak. | Secret compromised or signer abused. | Revoke/rotate, investigate leak vector, and narrow scope. |
| Fails only via gateway or HTTP/2. | Data divergence across hops. | Standardize signing/verification at one clear point and test end-to-end. |

Never conclude “HMAC is insecure” simply because an impersonated request succeeded. Pinpoint whether the request succeeded due to a **leaked secret**, **replay**, **fields outside signing contract**, **identity confusion**, **gateway bypass**, or **authorization bug**; each root cause demands a different fix.

## 14. Self-Check Questions

**Question 1.** An attacker knows merchant A's `X-Key-Id`. Is this enough to forge valid requests?

**Answer:** No. With a proper verifier and uncompromised secret, knowing the key ID only selects the credential; it grants no ability to compute valid HMACs.

**Question 2.** Should an HMAC-valid request that already succeeded previously be executed again?

**Answer:** No, when the contract requires single-use nonces. An atomic replay store with sufficient TTL is needed in addition to timestamps.

**Question 3.** When A's secret is exposed, will adding nonces and timestamp windows stop an attacker from forging new requests?

**Answer:** No. The attacker signs requests with fresh timestamps and nonces. You must revoke/rotate the credential, investigate the leak, and constrain permissions.

**Question 4.** The gateway verified HMAC. Can the backend trust `X-Authenticated-Client` on every incoming request to the backend?

**Answer:** No. You must secure the communication channel, block bypasses, and accept identity only from an authenticated gateway after the gateway strips client-supplied headers.

**Question 5.** Client A's signature is valid, yet the request accesses B's order. Is this an authentication or authorization bug?

**Answer:** If the signature is valid for A, **authentication succeeded**; denying access to B's resource is the responsibility of **authorization**.

**Question 6.** If the server signs only the body and method, will modifying the query invalidate the signature?

**Answer:** No, if the query is excluded from the signed data. That is why the signing contract must be built around the fields that actually govern routing and business logic.

---

**Learning takeaway:** In the *client-impersonating attacker* threat model, begin by asking **can the attacker obtain or use the shared secret, or do they control only the request?** Next verify **whether the signing contract protects business data**, **whether requests can be replayed**, **whether credentials can be confused**, **whether the gateway can be bypassed**, and **whether the principal is over-privileged**. HMAC proves possession of the secret for the signed data; overall system security depends equally on key protection, canonicalization, replay prevention, key rotation, trust boundaries, and authorization.
