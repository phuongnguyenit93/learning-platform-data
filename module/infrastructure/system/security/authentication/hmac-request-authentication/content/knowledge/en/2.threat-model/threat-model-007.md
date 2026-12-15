# Threat Model: Untrusted Proxy in HMAC Request Authentication

HMAC request authentication allows a client and server to use a **shared secret** to generate and verify a signature over a **canonical request**. When the signature verifies properly, the server has grounds to trust that the signed components were not altered and the request was created by a party able to use the secret. Yet requests commonly pass through forward proxies, reverse proxies, load balancers, or API gateways. An untrusted proxy can modify requests, inject headers, alter path representations, block requests, or replay validly signed requests.

This lesson belongs to the **Threat Model** chapter and focuses on an **Untrusted Proxy**: defining attacker capabilities at an intermediary hop, placing trust boundaries, protecting method/URI/headers/body per the signing contract, testing paths through proxies/gateways, preventing replay with timestamps/nonces, managing key rotation, and separating authentication from authorization.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish a TLS-tunneling proxy, a TLS-terminating proxy, and trusted infrastructure ingress/gateways.
2. Clearly describe what HMAC protects and what HMAC **cannot** prevent when a proxy is compromised.
3. Analyze attacks altering URI, query, headers, and body; header spoofing; request replay; parser disagreements; and request smuggling.
4. Determine where signature verification belongs and how to handle rewrites so that the **verified** information matches what the application executes.
5. Design a security test suite covering HTTP/1.1, HTTP/2, TLS termination, and multiple replicas.

## 2. Reference Architecture and Trust Boundaries

~~~mermaid
flowchart LR
    C["Client holding shared secret"] -->|Request + HMAC| P["Untrusted intermediary proxy"]
    P -->|Can modify or replay| G["System-owned ingress / gateway"]
    G --> B["Business-processing backend"]
    S[("Secret store and nonce store")] --- G
    S --- B
~~~

A **trust boundary** is where traffic from an externally controlled component enters a system that is authenticated and governed. Labels like proxy, gateway, internal network, or private IP address **do not by themselves prove** trustworthiness; you must know who controls configuration, who can reach the backend directly, where TLS terminates, and how identity crosses hops.

| Intermediary Model | What Can the Proxy Do? | Security Implication |
| --- | --- | --- |
| HTTPS tunneled via proxy CONNECT, client verifies real server cert | Proxy observes connection metadata, sizes, timing; can delay/drop but cannot read/alter plaintext HTTP | TLS protects the request; HMAC adds an application-layer authentication check. |
| Proxy terminates TLS and re-initiates connection | Proxy can read/alter plaintext HTTP and forge responses; whoever controls TLS termination can view sensitive data | HMAC detects changes to **signed components** if the secret is safe and the verifier uses the same contract; it does not restore confidentiality or authenticate responses. |
| Organization-managed gateway, authenticated across hops | Can rewrite paths, normalize headers, transform bodies per policy | Can serve as a trusted verification point, provided verification and rewriting follow a unified design. |

An untrusted proxy can corrupt or drop requests, yet without the secret it **cannot forge a valid HMAC signature for altered canonical data**, assuming sound cryptography and secret management. However, it can still replay a valid request verbatim, alter **unsigned parts**, shift routing at a buggy layer, exploit parser differentials, or cause denial of service.

**HTTPS remains necessary.** HMAC does not encrypt bodies or headers, does not authenticate responses, and does not guarantee delivery. If a proxy terminates TLS and the client trusts its certificate, the proxy can read plaintext even though the request is signed. If confidentiality is required end-to-end to the backend, design TLS termination around actual trust boundaries rather than merely adding HMAC.

## 3. Assets, Attacker, and Assumptions

### Assets to Protect

- **Shared secret and key ID:** secret must remain confidential and bound to client, service/audience, key version, and validity period.
- **Security-significant data:** HTTP method, request target, query, identity/tenant/audience headers, content type/encoding, and operation body.
- **Business correctness:** exact endpoint, target object, amount, account, authorization scope, and execution count.
- **Post-authentication identity:** backend must distinguish an identity verified by a trusted gateway from caller-asserted strings.
- **Anti-replay state:** timestamp/nonce plus a nonce store shared across replicas; idempotency for side effects.

### Attacker Capabilities

Assume the adversary **does not know the shared secret**, yet controls a proxy between client and verifier and can inspect plaintext if the proxy terminates TLS. The adversary can:

- Add, remove, edit, and duplicate HTTP headers; modify method, raw path, query, or body.
- Rewrite URLs, alter percent-encoding, reorder parameters, downgrade HTTP/2 to HTTP/1.1, or change framing representations.
- Inject headers such as X-Forwarded-For, X-Forwarded-Host, X-Forwarded-Proto, X-Original-URI, and X-Authenticated-User.
- Save copies of signed requests and replay them, dispatch them concurrently to multiple backends, or delay requests until expiration.
- Drop requests, return forged responses if controlling TLS termination, or flood traffic to overload capacity.

Outside this assumption are compromised secrets or compromised gateways/verifiers. In those cases, the attacker can sign new requests or forge verification outcomes; HMAC alone does not solve key compromise. You must revoke keys, rotate, isolate compromised components, and investigate.

## 4. What Exactly Does HMAC Protect?

Suppose the client sends a transfer command:

~~~http
POST /v1/transfers?dryRun=false HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-42
X-Key-Id: key-2026-11
X-Timestamp: {epoch-seconds}
X-Nonce: {128-bit-random-hex}
X-Content-SHA256: {sha256-of-body}
X-Signature: {base64-hmac-signature}

{"from":"A","to":"B","amount":250000}
~~~

Bracketed values are **placeholders**, not precomputed digests or signatures.

If the client signs only the **body**, a proxy can switch the query from dryRun=false to dryRun=true or alter routing while the body signature stays valid. If it signs only method and URI, the proxy can change amount. If it computes a body hash without placing that hash inside the **HMAC-protected** canonical request, an adversary can swap both body and hash. Without audience/target service protection, the same signature risks misuse against another service if secrets are shared.

| Requirement | Solved by HMAC? | Additional Controls |
| --- | --- | --- |
| Detect modifications to **signed** method, URI, headers, body | Yes, if canonical form matches on both sides and secret is safe | Reject invalid signatures; sign all fields governing business logic. |
| Authenticate holder of the shared secret | Yes, if key binds to the right client/audience | Key management, per-service secret isolation, revocation, and rotation. |
| Prevent verbatim replay of a valid request | Not automatically | Timestamp, unique nonce, atomic nonce storage, and TTL. |
| Keep request confidential from a proxy seeing plaintext | No | End-to-end TLS to trusted endpoint, restrict TLS termination. |
| Authenticate server responses | No | Endpoint-verified TLS or dedicated response authentication when needed. |
| Prevent drops, delays, or DoS | No | Timeouts, bounded retries, rate limits, circuit breakers, monitoring. |
| Decide which resources a client may access | No | Authorization by identity, scope, tenant, and resource. |

Therefore, never conclude “the request has HMAC so it is safe through any proxy.” Only components **present in the canonical request and verified by the verifier on the exact same representation** are bound by HMAC.

## 5. Designing the Canonical Request Contract

An **illustrative** contract may use the format below; no single HMAC request format automatically applies to all APIs. Lines are joined with **LF** (byte 0A), without a trailing LF, then UTF-8 encoded:

~~~text
HMAC-V1
POST
/v1/transfers?dryRun=false
api.example.test
x-client-id:partner-42
x-key-id:key-2026-11
x-timestamp:1795800000
x-nonce:4efc20b22d40a23d08e02c60f74e96a1
content-type:application/json
content-encoding:identity
x-content-sha256:{64-lowercase-hex-characters}
~~~

~~~text
bodyHash  = lowerHex(SHA256(bodyBytes))
canonical = joinLinesWithLF(contractFields)
signature = Base64(HMAC_SHA256(secretBytes, UTF8(canonical)))
~~~

**The contract must explicitly specify**:

1. **Version/domain marker:** HMAC-V1 is an illustrative marker preventing format confusion when protocols evolve; it is not a universal standard.
2. **Method and URI:** ASCII uppercase method; request target taken from raw path + raw query; preserve ordering, percent-encoding, duplicate parameters, and question mark on empty queries. Do not decode and re-encode.
3. **Audience:** api.example.test is bound to configuration/verifier and the authorized target service, never read blindly from an unverified X-Forwarded-Host.
4. **Headers:** list, ordering, lowercase names, whitespace handling, duplicate values, and special characters must be agreed. In this example, signed headers are single-valued with no CR/LF or excess whitespace; reject if ambiguous.
5. **Body:** SHA-256 computed over the **exact bytes per contract**, including empty bodies. If content encoding like gzip is used, specify whether hashing applies to the encoded or decoded representation and at which point before/after proxies; never leave both sides guessing.
6. **Secret:** key ID selects the secret only; the secret never appears in the request and should be provisioned via a secret manager/secure channel. X-Signature carries the Base64 HMAC; the signature header **must not sign itself**.
7. **Replay metadata:** timestamp in epoch seconds, nonce as a sufficiently strong random value such as 128 bits from SecureRandom; both sit in the canonical string so a proxy cannot alter them while keeping the signature valid.

The field **content-encoding:identity** in the example is a *logical value defined by the contract* for an uncompressed body; real HTTP requests might omit Content-Encoding when identity. Client and verifier must agree on how this value enters the canonical string. If Content-Type, tenant, user/role, idempotency key, or another header impacts business logic, bind it via signature as well; never assume headers are inherently trustworthy.

### 5.1. URIs Can Be Interpreted Differently

The following request targets can lead to different routes or parameters:

~~~text
/v1/files/a%2Fb?role=user&role=viewer
/v1/files/a/b?role=user&role=viewer
/v1/files/a%2Fb?role=viewer&role=user
/v1/files/a%2Fb?role=viewer
~~~

A proxy might decode %2F into a slash, collapse double slashes, sort query parameters, or pick one value on duplicate query keys; the backend might parse differently. The verifier could then check the signature on representation A while the handler processes representation B.

Safe design ensures **the exact verified meaning drives routing and authorization**. You can require a unique raw request target, or normalize under pre-defined rules at a controlled boundary so client and verifier produce identical canonical strings. If an input form is unsupported or ambiguous, reject the request rather than trying multiple canonicalizations until a signature matches.

### 5.2. Forwarded and Identity Headers Cannot Be Trusted Automatically

~~~http
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
X-Forwarded-Host: admin.internal.test
X-Original-URI: /admin
X-Authenticated-User: superuser
X-Verified: true
~~~

These strings are **not proof** of IP, scheme, original route, identity, or verified state. A client or untrusted proxy can fabricate them. If forwarded headers are needed, a trusted ingress must strip/overwrite external values, reconstruct them from verified connection state and config, and forward over a trusted channel. The backend must reject direct calls spoofing these headers.

Hop-by-hop headers like Connection, Transfer-Encoding, or Via are generally unsuitable for end-to-end signature binding. Yet headers governing data interpretation—such as Content-Type, Content-Encoding, tenant, or idempotency key—must be protected under an explicit contract.

## 6. Specific Attack Vectors

| Attack | How the Proxy Exploits It | Defensive Design |
| --- | --- | --- |
| Tamper unsigned fields | Alter query dryRun, role, accountId; alter tenant header | Sign all fields governing business decisions; reject inputs violating contract. |
| Path rewrite | Rewrite /public/transfer to /internal/transfer or decode %2F | Verify before rewrite at a trusted point, or use trusted mapping so backend recovers original request and validates route. |
| Header spoofing | Inject X-Authenticated-User, X-Forwarded-Host, X-Original-URI | Ingress strips/overwrites; authenticate internal hops; ignore caller-supplied metadata. |
| Header ambiguity | Send two Content-Type or two X-Timestamp headers, alter order/casing | Single parser and canonical policy; reject duplicate/ambiguous fields before verification. |
| Body mutation | Alter amount, JSON whitespace, Unicode, content encoding | Hash body bytes per contract, validate exact representation prior to processing. |
| Replay | Proxy captures valid POST and resends inside timestamp window | Shared nonce store with atomic claim; idempotency for side effects. |
| Cross-service replay | Two APIs share a secret without audience binding | Isolate secrets per service/client; sign and verify audience and key scope. |
| Request smuggling | Proxy and backend parse Content-Length/Transfer-Encoding differently | Reject ambiguous framing at ingress, align HTTP parsers, and test gateway; HMAC does not replace this defense. |
| Verification bypass | Call backend directly with X-Verified: true | Isolate backend, authenticate gateway→backend, accept identity only from verified ingress. |
| Drop, delay, or DoS | Proxy drops, delays, or floods invalid-signature requests | Timeouts, rate limits, bounded resources, observability; HMAC does not guarantee availability. |

### Replay Attack Without Modifying the Signature

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Malicious Proxy
    participant V as Verifier
    participant N as Nonce Store
    C->>P: POST + HMAC + timestamp + nonce=n1
    P->>V: Forwards exact signed request
    V->>N: Claim (clientId, keyId, n1)
    N-->>V: Success
    V-->>P: Request valid
    P->>V: Replays exact request, nonce=n1
    V->>N: Claim (clientId, keyId, n1)
    N-->>V: Already exists
    V-->>P: Reject replay
~~~

Timestamps bound request lifetime, e.g., accepting ±300 seconds skew per service policy; this is **not** a fixed constant mandated by HMAC. Checking only the timestamp will **not** block two copies arriving inside the valid window. Nonces must be recorded by the server using an atomic **insert-if-absent** operation across all replicas, with a TTL covering the full acceptance window. For state-creating operations, a retry with a new nonce can still execute twice if the first response was lost; therefore, require a signed **idempotency key** enforced at the business layer.

## 7. Placing the Verifier When the Gateway Rewrites

### Option A: Verify at Trusted Ingress Before Rewriting

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Untrusted Proxy
    participant G as Trusted Ingress
    participant B as Backend
    C->>P: Request + HMAC
    P->>G: Forward / modify / replay
    G->>G: Parse + check contract
    G->>G: HMAC, timestamp, nonce, audience
    alt Valid
        G->>G: Apply route rewrite per policy
        G->>B: Verified identity over authenticated channel
        B->>B: Authorization + idempotency
        B-->>C: Result via ingress
    else Invalid
        G-->>C: Reject
    end
~~~

The advantage is that the verifier sees the request at the entry boundary prior to internal mutations. If signed data was altered by an untrusted proxy, the signature fails and the system **fails closed**. Post-verification, ingress can rewrite per policy and pass the verified identity to the backend over **mTLS or an authenticated, access-controlled internal channel**. The backend must also block direct external calls and never derive identity from self-asserted headers.

Remember: **you cannot delegate verification to an adversary-controlled proxy** and trust a “verified” header sent by that proxy. A gateway is a trusted boundary only if your system genuinely controls and authenticates it.

### Option B: Backend Verification Behind the Gateway

The backend can hold secrets and verify HMAC directly if it receives the **exact data signed by the client**. However, the gateway might change the raw path, host, a signed header, or body before reaching the backend. The backend then computes a different canonical string and must reject.

If backend verification is required in a rewriting architecture, the **trusted** ingress must preserve original request metadata authentically and bind it to the internal request. The backend must rely on metadata genuinely supplied by ingress over a trusted channel and validate the mapping from signed URI to internal route, never trusting X-Original-URI directly from the internet. Original request references must travel bound to the executed request to prevent swapping body, target, or client.

**Selection rule:** identify the first trusted node capable of reading method, raw request target, signed headers, and body per contract; verify there **before transformations alter security semantics**, or build a trusted mechanism to convey original data to the verifier. Verification results must bind directly to the backend action and resource executed. Avoid “fixing” signature mismatches by dropping URI/headers/body from signed inputs.

## 8. Additional Controls at the Trust Boundary

1. **Request pre-checks:** limit body size, header count, and URI length; reject duplicate/invalid headers and ambiguous HTTP framing before business logic. Align HTTP parsers between ingress and backend to mitigate request smuggling.
2. **Accurate verification:** fetch secret by (client ID, key ID) from a controlled key store; verify key status and audience; build a single canonical form, hash body bytes, and compute HMAC. Compare Base64-decoded signature bytes with a near-constant-time function such as MessageDigest.isEqual in Java.
3. **Replay:** check timestamp and atomically claim nonce after valid signature, before side effects. Never use per-process local nonce maps across multiple replicas.
4. **Authorization:** verify the authenticated client is permitted to execute the specific method/route, belongs to the right tenant, and may access the target object. A read-only client's valid signature does not grant permission to delete data.
5. **Protect internal hops:** ingress strips untrusted identity headers and emits internal identity only after verification; restrict network paths and authenticate gateway→backend. Never let the backend accept X-Verified or X-Authenticated-User from external callers.
6. **Key rotation management:** key ID selects the right secret and service scope; maintain an overlap policy for old/new keys, then revoke the old key. Never try arbitrary secrets until one matches. If key exposure is suspected, revoke early instead of waiting out the rotation period.
7. **TLS, timeouts, and observability:** verify TLS to trusted endpoints, configure timeouts/rate limits, and log only error codes, trace IDs, and public key IDs as needed; never log secrets, sensitive payloads, or full canonical strings containing confidential data.

A note for **Java/Spring/Servlet**: request APIs often return URIs that have undergone one or more parse/normalize passes, and getPath differs from getRawPath. Never assume the controller URI matches the raw request target signed by the client. Verify against the exact HTTP stack and gateway in use, especially when HTTP/2 uses :method, :path, :authority and proxies translate to HTTP/1.1 with Host. Also test proxy body compression/decompression: body byte digests match on both sides only when the contract specifies encoded vs. decoded bytes and processing order.

## 9. Proxy/Gateway Test Suite

Build a test environment with an HMAC-signing client using a **test-only** secret, a proxy configured to intentionally mutate requests, a verifier, and two backend replicas. Never use production shared secrets or dump secrets into logs. Record route ID, HTTP status, code-level error reasons, key ID, and trace ID; avoid logging sensitive bodies.

| Scenario | Proxy Mutation | Expectation |
| --- | --- | --- |
| Happy path | Forward request unmodified | Valid HMAC, fresh nonce, authorized in scope. |
| Tamper query | dryRun=false → dryRun=true | Signature fails because query is signed. |
| Tamper method | POST → DELETE | Signature fails. |
| Tamper body | Change amount or JSON whitespace | Digest/HMAC fails because body bytes changed. |
| Inject spoofed headers | X-Authenticated-User: admin, X-Forwarded-Host: internal | Does not alter verified identity, audience, or permissions. |
| Ambiguous headers | Two X-Timestamp or Content-Type headers | Request rejected per parser/contract policy. |
| Ambiguous URI | %2F, //, trailing slash, duplicate query names, reordered params, + vs %20 | Routing/authz and verification data align; unsupported forms rejected. |
| Proxy rewrite | Rewrite /api/v1/items to /internal/items | Signature accepted only if verification placement/trusted mapping preserves contract. |
| Protocol translation | HTTP/2 externally, HTTP/1.1 to backend | Method, path, authority, headers share identical contract meaning, no signature drift. |
| Body transform | Gzip/identity or transfer framing changes | Only transformations permitted by signing contract succeed; no silent representation changes. |
| Sequential replay | Resend intact request | Second request rejected via nonce. |
| Concurrent replay | Send same request to two replicas | At most one atomic nonce claim succeeds. |
| Delay | Forward past timestamp window | Rejected as expired. |
| Key rotation | Send with old key, new key, revoked key | Verifier selects right key by key ID and status, rejects revoked key. |
| Bypass verifier | Call backend directly or add X-Verified: true | Cannot spoof verified identity. |
| Unauthorized client | Valid HMAC yet calls another tenant's resource | Authentication PASS, authorization DENY. |

### Scenario Exercises

**Scenario A — Signed body is enough?** A transfer API takes the account number from the path and the dryRun flag from the query; the signature covers only the JSON body. The proxy alters query and path while keeping the body. Identify the two omitted fields, how to update the signing contract, and the expected outcome after verifier checks.

**Scenario B — Gateway rewrite.** The client signs /api/v1/orders/42, the gateway rewrites it to /orders/42, and the backend verifies using the post-rewrite request URI. Propose placing the verifier at ingress before rewriting or a trusted original-metadata mechanism; explain why caller-supplied X-Original-URI is dangerous.

**Scenario C — Concurrent replay.** A validly signed payment POST hits two replicas with the same nonce. Why is a timestamp insufficient? Design a nonce store with atomic insert-if-absent, TTL, and idempotency to avoid executing the transaction twice.

**Scenario D — Valid signature without permission.** A client authorized only to read invoices validly signs a DELETE for someone else's invoice. What must the HMAC verifier and the authorization layer return at each step?

## 10. Pre-Deployment Checklist

- [ ] Mapped all HTTP/TLS hops, proxy control boundaries, and the first trusted point; explicitly specified where TLS terminates, rewrites occur, and verification runs.
- [ ] Versioned signing contract with exact byte ordering protecting method, target, audience, and security-meaningful headers/body.
- [ ] Rules defined for raw URI, duplicate query params, duplicate headers, whitespace, content encoding, and HTTP/1.1 ↔ HTTP/2; ambiguous inputs rejected.
- [ ] Verifier checks the exact same representation used by routing and authorization; no permissive multi-normalization fallback to force signatures to pass.
- [ ] External forwarded and identity headers stripped/overwritten at trusted ingress; backend has no bypass path.
- [ ] Secrets stored securely and isolated per client/audience; key IDs tied to key lifecycle, rotation, and revocation.
- [ ] Timestamp/nonce signed and verified server-side; shared nonce store with atomic claim; idempotency protects side effects.
- [ ] HTTPS, rate limits, timeouts, and monitoring designed separately since HMAC does not protect confidentiality, response authenticity, or availability.
- [ ] Tests cover tampering, replay, path/header parser ambiguity, proxy rewrites, multi-replica concurrency, and direct backend routes.
- [ ] Even with a valid signature, the application still checks scope, tenant, and resource permissions.

**Remember:** When an untrusted proxy sits on the path, HMAC protects **only what actually resides in the canonical request and is verified consistently**. Rejecting changes to signed fields is proper defensive behavior. Replay, key rotation, transport security, and authorization require independent controls placed at clear trust boundaries.
