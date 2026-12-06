# Introspection Abuse

**Token introspection** is the mechanism by which an authorized party — typically a **Resource Server (RS)** — queries an **Authorization Server (AS)** about the state and metadata of an access token. Under **RFC 7662**, the AS can return details such as `active`, `scope`, `client_id`, `sub`, `aud`, `iss`, and `exp` depending on the token, context, and caller privileges. With **opaque access tokens**, introspection is especially important because the RS cannot self-read and trust metadata from the token string alone.

This very role makes the introspection endpoint an **attractive attack target**. It can be abused to **probe whether tokens exist**, **harvest identities/scopes/audiences**, **overload the authentication system**, **steal or replay bearer credentials**, or lead to **authorization bypass** if the RS trusts the wrong source, caches the wrong context, or treats AS failures as allow.

The lesson **“Introspection abuse”** belongs to the **Threat model** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. We analyze trust flows and practical threats, design defenses across the **AS, RS, gateway, cache, token store, and monitoring systems**, and turn those threats into **security invariants, test cases, and response playbooks**. Scope includes opaque tokens vs. JWTs, scope, audience, expiration, revocation, caching, and fault tolerance.

> **Core Principle:** **The introspection endpoint is a sensitive security API, not a public token-lookup utility.** Callers must be authenticated and authorized to introspect **the right token/context**; responses must contain only needed metadata. The RS must verify the response comes from a trusted AS, check `active`, issuer, audience, scope, lifetime, and business permissions. **Without a valid conclusion, never grant access**, whether the reason is an inactive token or an AS outage.

## 1. What Does Introspection Do?

An RS receives a request:

```http
GET /orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_M8r2sZ...
Accept: application/json
```

Because `opq_M8r2sZ...` is an opaque token, the RS cannot reliably tell from the string whether it is still valid, which client/subject it belongs to, or which resource it was issued for. The RS calls the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-rieng-cua-orders-rs>
Content-Type: application/x-www-form-urlencoded

token=opq_M8r2sZ...&token_type_hint=access_token
```

The AS may return a successful response:

```json
{
  "active": true,
  "client_id": "orders-bff",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

Or return:

```json
{"active": false}
```

**`active:false` does not necessarily mean “the token expired”.** The token may not exist, may be revoked, not yet permitted for use, or barred from disclosure to the caller per AS policy. The AS may intentionally withhold the reason to hinder probing.

### What Does Introspection Not Replace?

- Does not replace **OAuth client authentication** at the token endpoint.
- Does not by itself decide **permissions on an order record**.
- Does not automatically add **sender constraints** to a plain bearer token.
- Does not make a token **intended for another API** valid at Orders API.
- Does not automatically push instant revocation to every RS caching `active:true`.
- Does not allow the RS to trust all metadata just because the AS returned HTTP 200: **content, data types, and trust context** must be read and verified.

## 2. Distinguishing Actors and Assets to Protect

| Actor | Legitimate Role | Abuse Capability to Consider |
|---|---|---|
| **OAuth client/BFF** | Obtains access tokens, calls RS | Leaking tokens via logs, runtime compromise, sending tokens to wrong audience |
| **Resource Server** | Validates tokens and guards API | Exposed introspection credential, querying unauthorized tokens, bad caching |
| **Authorization Server** | Issues/manages tokens, introspects | Over-disclosing metadata, broken caller auth, missing rate limits |
| **API gateway/ingress** | Traffic throttling, TLS, routing | Header spoofing, logging tokens, forwarding across wrong trust boundaries |
| **Token database/cache** | Stores fingerprints, state, metadata | Heavy token lookups, replication lag, cache poisoning |
| **Admin/security operator** | Manages clients/grants, handles incidents | Overly broad privileges, misoperations, missing audits |
| **Internet attacker** | No introspection rights | Scanning endpoints, measuring response differences, causing load |
| **Malicious/compromised RS** | May hold valid introspection credential | Querying tokens of other RSs, reading PII metadata |
| **Attacker holding access token** | Holds a leaked bearer token | Replaying at other RSs, using introspection as a token oracle |
| **Observability-privileged insider** | Views logs/traces for operations | Extracting raw tokens or sensitive metadata |

### Critical Assets

**Secrets and credentials:** raw opaque access/refresh tokens, RS introspection client secrets, private keys/mTLS identities, AS-to-RS service account tokens.

**Authoritative state:** `active`, expiry, revoked flags, grant state, client state, sender binding, tenant, and token audience.

**Sensitive metadata:** `sub`, `username`, `client_id`, `scope`, `aud`, `iss`, tenant, consent/grant, and sometimes email addresses.

**Operational resources:** CPU, connection pools, DB read capacity, key-management services, AS rate budgets, cache capacity, RS request latency.

A sound threat model must protect **confidentiality, integrity, and availability**. Preventing token guessing without defending against introspection DoS still leaves AS-dependent APIs paralyzed.

## 3. Identifying Trust Boundaries Before Listing Threats

```mermaid
flowchart LR
    C["OAuth client / BFF"] -->|"Bearer opaque T"| R["Resource Server"]
    R -->|"Authenticated back-channel POST /introspect"| A["Authorization Server"]
    A -->|"Lookup T fingerprint"| D[("Token state store")]
    A -->|"Decision metadata"| R
    R -->|"Authorization / business ACL"| B[("Protected resource")]
    U["Untrusted caller"] -.->|"Scan token; fake headers; flood"| A
    U -.->|"Replayed bearer / spoofed issuer"| R
    L["Logs, trace, cache, replicas"] -.->|"Potential secondary exposure"| A
```

Boundaries to specify clearly:

1. **Client → RS:** Bearer token from the request is **unverified data**.
2. **RS → AS:** Back-channel connection to a **pre-configured AS endpoint**, with TLS and caller authentication.
3. **AS → token store:** Authoritative state lookup; caches/replicas may lag behind the write source.
4. **AS → RS:** Introspection response carries context-granting authority; must not be accepted as arbitrary Internet data.
5. **RS → business data:** `active:true` is only one input to authorization; the RS also checks resource permissions.
6. **Logs, metrics, caches, tracing:** Can create **secondary copies** of tokens and metadata outside the auth system.

### Untrusted Data at Each Boundary

| Boundary | Untrusted Data | Conditions to Promote to Evidence |
|---|---|---|
| Incoming HTTP request at RS | Bearer string, `X-Client-Id`, `X-Issuer`, query tokens | RS verifies via trusted AS / exact contract |
| Request to introspection | `token`, `token_type_hint`, client-supplied identifiers | AS authenticates caller and enforces policy for actual token |
| Introspection response | JSON received over network | Trusted endpoint/TLS/caller config + valid HTTP/schema/metadata |
| Cache | Metadata valid at an earlier time | Entry within TTL/`exp`, matching issuer/RS/tenant/policy context |
| Request to business handler | Post-verification claims | Plus audience/scope/tenant/ACL and resource policies |

Never allow clients to **choose the introspection URL** or an untrusted “issuer” and ask the RS to call it; this can lead to **SSRF, exfiltrating bearer tokens externally, or trust confusion**.

## 4. Threat Model by STRIDE

**STRIDE** is a framework prompting threat category discovery. The table maps directly to introspection.

| STRIDE | Concrete Scenario | Harm | Priority Defenses |
|---|---|---|---|
| **S — Spoofing** | Attacker impersonates RS via exposed credential | Queries introspection and harvests metadata | Strong caller authentication, rotation, mTLS/PoP when suitable |
| **S — Spoofing** | RS trusts caller-sent `X-Issuer`/AS URL | RS calls fake AS, accepts forged metadata | Trusted configured issuers/endpoints, never user-controlled |
| **T — Tampering** | Cache entry `active:false` altered to `true` | Bypasses token validation | Cache ACLs, integrity, schema checks, trust boundaries |
| **T — Tampering** | Proxy modifies `aud`/`scope` or `cnf` in transit | Token accepted at wrong RS | TLS, trusted ingress, enforce metadata from AS |
| **R — Repudiation** | An RS scans many tokens while logs omit caller identity | Cannot investigate misuse | Audits with correlation, client auth identity, rate metrics |
| **I — Information disclosure** | Token oracle reveals real tokens or user/scope | Enumeration, PII/data mapping | AuthN/AuthZ, minimal responses, uniform inactive |
| **I — Information disclosure** | Raw access tokens in APM/logs | Credential replay | Redact and minimize captured data |
| **D — Denial of service** | Introspection floods, cache miss storms, DB scans | AS/RS timeouts, dependency failures | Rate limits, quotas, bounded lookups, capacity, backpressure |
| **E — Elevation of privilege** | RS checks only `active:true`, skipping `aud`/`scope` | Cross-resource access | Strict audience/scope/ACLs |
| **E — Elevation of privilege** | Fail-open when AS is unavailable | API grants access without verification | Fail closed, distinguish unknown from invalid |
| **E — Elevation of privilege** | Skipping mTLS/DPoP `cnf` checks | Sender-constrained tokens replayed | Verify proof at RS on every request |

Not every scenario fits neatly into one cell: a **credential leak** can cause both spoofing and information disclosure; **cache poisoning** can cause tampering and elevation of privilege.

## 5. Essential Questions for Threat-Modeling Sessions

A useful review should answer:

- Is the introspection endpoint reachable from the Internet? Which callers **are authenticated**?
- Can an RS introspect **every token issued by the AS**, or only tokens intended for it?
- What metadata does the AS return to RS-A vs. RS-B? Are there unnecessary PII fields?
- How are **nonexistent**, **revoked**, **expired**, and **unauthorized-caller** tokens handled?
- Will a client sending one million random tokens exhaust the database or Redis?
- Can a fake `active:true` response come from a user-controlled AS URL?
- Does the introspection cache key include **issuer/RS identity/tenant/audience/policy version** when needed?
- How long can cached `active:true` still be accepted **after `exp` or after revocation**?
- When the AS times out, does the RS have an **allow** branch?
- Who can view `Authorization` headers, `token=...` request bodies, traces, and crash dumps?
- If tokens are mTLS/DPoP sender-constrained, does the RS verify proofs?
- Can abuse detection tell **token scanning** apart from legitimate cache-miss traffic?

The sharper the questions, the easier they turn into acceptance criteria. “Do we have security?” is never enough to verify a system.

## 6. Abuse #1 — Introspection Endpoint Becomes a Token Oracle

A **token oracle** lets an unauthorized party tell “usable tokens” apart from “worthless tokens”. If the endpoint is public and returns `active:true` with identity, scope, and expiry, attackers can test tokens found elsewhere to learn their value.

### Flawed Scenario

An implementation allows unauthenticated requests:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

token=opq_sample...
```

and returns:

```json
{
  "active": true,
  "sub": "user-123",
  "email": "user@example.com",
  "scope": "orders:read billing:read"
}
```

**This is an insecure design** when the caller is unauthenticated/unauthorized. It leaks both token validity and client–user–scope relationships.

### Defenses

1. Enforce **caller authentication** at the introspection endpoint per RFC 7662; never open anonymous introspection.
2. Authorize **which tokens a caller may query**, by RS/resource/audience/tenant and AS policy.
3. Minimize returned data: for inactive tokens or tokens the caller should not see, return **`{"active":false}`** per policy rather than detailed metadata.
4. Apply rate limits/quotas on **caller identity**, not just IP.
5. Audit anomalous queries without recording raw tokens.
6. Never expose the introspection endpoint to frontends as a shared “validate token” helper API.
7. Never treat an authenticated RS as authorized to introspect every grant in the system.

**Test failure condition:** an unauthorized party submitting a valid token must still **receive no sensitive metadata**.

## 7. Abuse #2 — Caller Impersonation or Exposed Introspection Credentials

RFC 7662 requires the introspection endpoint to authenticate protected resources calling it. Methods can be HTTP client authentication, mTLS, or appropriately scoped bearer credentials per AS profile.

### Real-World Pitfalls

- All RSs share **one secret**, so compromising one API lets an attacker query tokens across the entire system.
- Introspection credentials placed in frontend JavaScript or mobile binaries.
- Secrets appearing in HTTP Basic logs, config dumps, or container images.
- Secrets never rotated or lacking revocation mechanisms.
- AS checks only `client_id` in the HTTP form body without verifying authentication.
- Gateway lets callers self-send `X-Authenticated-Service` headers to spoof workloads.

### Defensive Design

| Control | Benefit |
|---|---|
| **Dedicated workload identity per RS** | Shrinks blast radius, tracks who is introspecting |
| **Least privilege per audience/tenant** | A compromised RS cannot read metadata of all APIs |
| **mTLS or equivalent strong method** | Reduces credential spoofing, per profile |
| **Secret/key rotation and emergency disable** | Caps how long an exposed credential can be abused |
| **Short credential TTL when suitable** | Reduces leak consequences |
| **KMS/secret manager** | No hardcoded credentials in repos/container images |
| **No-secret logs/tracing** | Prevents leaking Bearer/Basic/client assertions |
| **Per-caller-identity auditing** | Detects abused RSs |

**Separate two credential types:** the bearer access token **being introspected** and the RS's own credential **used to call the AS**. The two must never be interchangeable.

## 8. Abuse #3 — Authenticated RS Queries Unauthorized Tokens

**Authenticated does not mean authorized.** A legitimate RS can be compromised or misconfigured; if the AS returns metadata to any authenticated caller, one RS can read another RS's tokens.

Example:

```text
Orders RS có credential introspection hợp lệ.
Token T được AS cấp cho Billing RS, audience=Billing API.
Orders RS gửi T tới AS để hỏi.
```

If the AS returns full `sub`, `scope=billing:read`, and Billing metadata, Orders RS can harvest data unrelated to its job. Worse, if Orders API also **skips audience checks**, it could misuse that response to accept a wrong-resource token.

### Two Independent Defense Layers

**At the AS:** Verify whether the caller is authorized to see state/metadata for the token in the **right resource context**; a common policy returns `active:false` or restricted details to callers outside the allowed audience/authorization.

**At the RS:** Even when the AS returns `active:true`, the RS must still verify **its own audience** and accept only scopes/issuers/tenants permitted by policy.

### Subtle Points

- The `client_id` of the party **issued the token** is not the identity of the **RS introspection caller**.
- A token may carry **multiple valid audiences**; restricting metadata per caller must account for token structure.
- An AS may permit a shared RS to introspect multiple audiences by policy, yet those rights must be explicitly defined and audited.
- Caller authorization can change while cached responses remain live; caches must reflect proper **caller/policy contexts**.

Never bind audiences by trusting a caller-supplied `resource=orders` parameter before the AS verifies that caller's rights to that resource.

## 9. Abuse #4 — Cross-Tenant Metadata Leakage

In multi-tenant SaaS systems, one AS serves multiple tenants. Tokens may carry `tenant_id`, `sub`, or an issuer/realm mapping.

### Scenario

```text
Tenant A:
  RS-A được phép introspect các token dành cho API-A của tenant A.

Tenant B:
  Token T-B dành cho API-B, chứa sub/customer_id nhạy cảm.

Lỗi:
  RS-A gửi T-B và AS trả metadata đầy đủ vì RS-A có credential hợp lệ.
```

This is **cross-tenant data leakage**, even if RS-A never uses the token to call an API.

### Defenses

1. Bind **introspection caller identity → allowed tenant/resource/issuer context** at the AS.
2. Never use client display names or self-declared `X-Tenant` headers as authorization sources.
3. Verify tenant from the authoritative token/grant store.
4. Response minimization based on caller privileges.
5. Partition caches by tenant/issuer/caller.
6. Test with **real tenant B fixture tokens** from RS-A; do not rely solely on dummy placeholders.
7. Prevent admin consoles/analytics from querying cross-tenant without explicit authorization.

**The AS does not always need to return `tenant_id` in introspection.** If the RS needs tenant for authorization, provide it under a minimal protected contract; otherwise, do not disclose superfluously.

## 10. Abuse #5 — Distinguishing Tokens via Errors, Timing, and Metadata

An endpoint might omit `sub` yet accidentally reveal token existence through:

- Different HTTP statuses between “token does not exist” and “token revoked”.
- Overly detailed response body messages.
- Differing JSON sizes.
- Database query latency differences when a token record exists vs. is absent.
- Differing cache headers when a token actually exists.
- Internal error codes reflected to callers.
- `token_type_hint` or lookup paths creating measurable response branches.

### Goal

To unauthorized callers, **do not provide a useful oracle to enumerate tokens**. Return consistent `active:false` responses per policy for inactive/unauthorized tokens. At the same time, avoid promising **strictly constant-time end-to-end responses**, because distributed systems have natural variance and operational constraints.

### Practical Defenses

| Risk | Mitigation |
|---|---|
| Verbose responses | Minimize metadata for inactive/unauthorized; generic errors |
| Different HTTP codes when token absent | Use proper protocol responses, typically 200 `active:false` for valid introspection of inactive tokens |
| Measurable query timing | Indexed lookups, no anomalously heavy branches; benchmark timing distributions |
| Huge/arbitrary queries | Bound body sizes/token lengths, parse strictly |
| High-volume scanning callers | Rate limits, quotas, abuse detection |
| Sequential/predictable tokens | High CSPRNG entropy; HMAC fingerprints in store where suitable |
| Internal error messages | Never disclose grant state/reasons/PII to unauthorized callers |

**Never treat differences between `active:false` and AS timeouts as an oracle signal.** Timeouts must be recorded as dependency errors, not conclusions that a token does not exist.

## 11. Token Entropy: Keep Opaque Tokens Unpredictable

An opaque token being **non-self-describing** does not make it **unguessable**. If the AS builds tokens from `userId + timestamp`, attackers can guess candidates without reading payloads.

### Risk Source

```text
SAI:
  access_token = "user-123-" + current_timestamp

ĐÚNG VỀ NGUYÊN TẮC:
  access_token = encode(CSPRNG_bytes_with_sufficient_entropy)
```

For example, **32 cryptographically random bytes** provide 256 bits of theoretical entropy when CSPRNG is properly implemented; Base64url encoding merely turns bytes into strings and **adds no entropy**.

### Token Store Needs Not Store Raw Tokens

For opaque reference tokens, the AS can store:

```text
fingerprint = HMAC_SHA256(token_lookup_key, presented_token)
record = token_store.find_by_fingerprint(fingerprint)
```

When the AS does not need to recover original tokens, fingerprints prevent raw bearer tokens from leaking via read-only DB exposure. However:

- HMAC does not fix low token entropy.
- Tokens leaked via clients/logs **can still be replayed** while valid.
- HMAC lookup keys must be protected separately with planned rotation.
- Token metadata in the DB can still be sensitive.
- Lookups should be efficiently indexed with input size bounds.

**Never pick short, sequential tokens to make them “easy to debug”.** Use controlled request IDs/fingerprints for correlation instead of printing raw bearer tokens.

## 12. Abuse #6 — DoS via Introspection Floods

Even a syntactically valid request incurs load: authenticating the caller, parsing form data, looking up the token record, checking grant/client state, checking revocation, and serializing metadata.

If the RS calls introspection **on every API request**, the AS becomes a centralized bottleneck vulnerable to overload.

### Illustrative Load Model

Suppose:

```text
Orders API requests:          20,000 requests/second
Introspection cache miss:     25%
AS introspection requests:    5,000 requests/second
Average AS DB lookups:        2 per introspection
Approximate DB read ops:      10,000 / second
```

This is an **illustrative calculation**, not metrics from a real product. If an attacker triggers a wave of requests with unique tokens that always miss caches, miss ratios spike sharply. How much traffic an AS can handle must be measured.

### Attack Paths to Watch

- Internet calling the introspection endpoint directly if caller auth/rate limits are missing.
- A compromised RS using valid credentials to flood the AS.
- Clients sending floods of random Bearer tokens to RSs, triggering introspection calls.
- Token-scanning scripts generating a **unique token per request**, defeating negative caching.
- Unusually long tokens burning CPU on parsing/hashing/memory.
- Unbacked-off retries multiplying load as the AS starts timing out.
- Multiple RSs restarting simultaneously, causing a **cache miss storm**.
- A slow AS instance exhausting RS thread/connection pools.

### Three Layers Against Overload

1. **Ingress at RS:** preliminary request validation, request size/header length caps, IP/workload rate limits, suitable quotas.
2. **AS introspection edge:** caller auth, per-caller quotas, global concurrency caps, token length bounds, no expensive DB queries on junk input.
3. **RS/cache:** policy-bounded TTL caches, per-key single-flight, timeouts, circuit breakers, bulkheads, and bounded retries.

**Never design rate limits on IP alone.** Multiple RSs behind NAT/proxies may share an IP; attackers can distribute across IPs. Caller identities and workload quotas are usually far more meaningful.

## 13. Cache Stampedes, Retry Storms, and Negative Caching

### Cache Stampede

```mermaid
sequenceDiagram
    participant C as N request API đồng thời
    participant R as Resource Server
    participant K as Introspection cache
    participant A as Authorization Server
    C->>R: N request dùng cùng token T
    R->>K: Lookup T
    K-->>R: Cache miss
    Note over R: Không có single-flight
    loop N lần
      R->>A: Introspect T
    end
    A-->>R: N response
```

Without **per-token/context single-flight**, one cache miss can spawn N requests to the AS. Against random token scanning, single-flight **helps little** because every token is a distinct key.

### Negative Caching

Caching `active:false` reduces repeated lookups for the same invalid token. Still:

- Never cache **AS timeouts/HTTP 5xx** as `active:false`.
- Choose short TTLs accommodating newly issued tokens facing replication lag.
- Never use raw tokens as readable cache keys/logs; use HMAC fingerprints with context.
- Prevent attackers from inserting unbounded invalid keys into caches and evicting legitimate users' entries.
- Partition cache capacities with proper eviction policies.

### Retry Budgets

A brief AS blip can cascade into a major outage if every RS retries 5 times without jitter. Use **timeouts and bounded retries**; without a valid result, the RS **never grants access**. Circuit breakers protect dependencies—they are never mechanisms to auto-allow tokens when the AS fails.

## 14. Abuse #7 — Abusing `token_type_hint` and Parsers

RFC 7662 lets callers pass `token_type_hint` as a **hint** to the AS about token type. It is **not proof of authentication, authorization, or a guarantee of token type**.

```http
POST /oauth2/introspect HTTP/1.1
Content-Type: application/x-www-form-urlencoded

token=opq_sample&token_type_hint=refresh_token
```

A flawed implementation may:

- Trust the hint as fact and query the wrong store.
- Return refresh token metadata to an unauthorized RS.
- Ignore a valid token just because the hint was wrong.
- Trigger extremely expensive lookup paths on unusual hints.
- Accept duplicate `token` parameters and use different values across two middleware layers.
- Treat an `active` parameter in the request as trusted data.

### Parser Hardening

| Input | Safe Policy |
|---|---|
| Empty `token` | Reject malformed request without lookup |
| Oversized `token` | Enforce size and cost limits |
| Duplicate `token` parameters | Consistent parser policy, typically reject ambiguous input |
| Unknown `token_type_hint` | Never infer privileges; handle hints per RFC/profile |
| Unsupported `Content-Type` | Reject per HTTP contract |
| Invalid form encoding | Avoid divergent interpretation across multiple parsers |
| Binary/control characters in token | Validate against token format/contract |
| Body with thousands of fields | Bound field count/body size/concurrency |
| Multi-source/conflicting `Authorization` | Never mix caller credentials or trust spoofed headers |

**Test parsers at both the gateway and AS.** Two layers decoding forms differently can create **parameter pollution** or inconsistent token parsing.

## 15. Abuse #8 — Response Spoofing and Trust Confusion at RS

A poorly designed RS might accept **“introspection results” from the client**, read a URL inside a token and fetch JSON, or accept responses from an AS outside trusted issuers.

### Dangerous Pattern

```text
issuer_url = request.headers["X-Issuer"]
introspection_url = issuer_url + "/introspect"
result = HTTP_POST(introspection_url, token)
if result.active:
    allow()
```

If `X-Issuer` is unverified, an attacker can force the RS to:

- **Send the raw bearer token** to an attacker-controlled server.
- Perform **SSRF** against internal networks/metadata endpoints.
- Receive forged `{"active":true}` to bypass authorization.
- Confuse the token's issuer/tenant with the route's trusted issuer.

### Sound Design

1. RS maintains a **pre-configured list of trusted issuers and introspection endpoints**.
2. Endpoints are selected from **route/resource configuration or trusted issuer verification**, never arbitrary caller URLs.
3. HTTP clients enforce TLS certificate validation, hostname verification, timeouts, and strict proxy/redirect policies.
4. Never follow redirects to other hosts while carrying tokens/RS credentials.
5. Responses must originate from allowed endpoints and match expected JSON/schema/contract.
6. Partition caches by **issuer, RS/caller identity, tenant, audience, and policy context** when needed.
7. Issuer B tokens must never authorize Issuer A decisions merely because strings or `client_id`s match.

### Multi-Issuer

With non-self-describing opaque tokens, an RS may **not know the issuer from the token string**. In multi-AS setups, establish a trusted routing strategy that **never sends tokens to unrelated ASs**, or design token namespaces/configs per contract. Never “try the token against every issuer” unboundedly, which leaks tokens and wastes load.

## 16. Abuse #9 — RS Trusts `active:true` and Skips Authorization

An `active:true` response only indicates **the AS considers the token active in the evaluated context**. It does not prove the token is used on the right API or authorized for the record.

### Privilege Bypass Example

Issued token:

```json
{
  "active": true,
  "scope": "billing:read",
  "aud": "https://api.example.com/billing",
  "sub": "user-123"
}
```

Orders API merely runs:

```text
if introspection.active:
    return order_42
```

That is a **cross-audience authorization bypass**.

### Complete Decision Logic at RS

```text
ACCEPT only if:
  AS is trusted for this resource
  AND introspection.active is strictly boolean true
  AND issuer/tenant are accepted
  AND token audience includes this Resource Server
  AND token is within validity time
  AND scope/permission meets endpoint policy
  AND sender constraint is verified when required
  AND principal may access this specific business resource
```

**`scope` does not replace ACLs:** `orders:read` may allow viewing orders within a tenant, not automatically viewing any order ID.

### Optional Metadata

RFC 7662 mandates boolean `active` in successful introspection responses; many fields like `scope`, `aud`, `exp` are **optional**. If an RS requires a field to make an authorization decision and the AS omits it without equivalent proof, **never infer “allow”**.

## 17. Abuse #10 — Wrong Type for `active`, JSON Confusion, and Error Mapping

A tiny bug can turn an inactive token active:

```javascript
// KHÔNG AN TOÀN: "false" là chuỗi truthy trong JavaScript.
if (response.active) {
  allowAccess();
}
```

Another flaw:

```text
if HTTP status == 200:
    assume token valid
```

A successful HTTP 200 introspection response can contain `{"active":false}`. HTTP status never replaces the value of `active`.

### Safe Parsing

- Accept only **`active === true`**; never coerce strings `"true"`/`"false"`.
- Ensure the response is a JSON object per contract; reject arrays/HTML/empty bodies.
- Validate types of `exp`, `aud`, `scope`, `iss`, `cnf` when used in authorization decisions.
- Never conflate HTTP 401 of **RS credentials at the AS** with HTTP 401 of the **client at the RS**.
- Never cache protocol errors or network timeouts as negative introspection results.
- Protect against duplicate JSON keys/parser discrepancies if the stack is exposed.
- Enforce response size caps so broken ASs/proxies cannot exhaust RS RAM.
- Never reflect introspection error bodies containing sensitive metadata to browsers.

### Outcome Table

| Result | What Does RS Understand? | Decision |
|---|---|---|
| HTTP 200 + `active:true` | Token active per AS at check time | Continue checking issuer/aud/scope/exp/ACL |
| HTTP 200 + `active:false` | Must not be treated as active | Reject, typically 401 `invalid_token` |
| HTTP 200 + `active:"true"` | Schema error | Do not authorize |
| HTTP 200 + missing `active` | Schema/contract error | Do not authorize |
| HTTP 401 from AS introspection | RS credential invalid/unaccepted | RS–AS error; do not infer token expired |
| HTTP 429 from AS | Caller rate-limited | Backpressure; deny without proof |
| HTTP 5xx/timeout | No fresh conclusion | Fail closed if no valid cache exists |
| Cached `active:true` past TTL | Stale evidence | Do not use stale entry to authorize |

## 18. Abuse #11 — Fail-Open When AS Is Unavailable

Introspection introduces a runtime dependency. If the AS fails, the RS must decide based on **still-valid evidence**, never yielding to uptime pressure by skipping verification.

### An Anti-Pattern

```text
try:
    info = introspect(token)
except Timeout:
    return ALLOW
```

Attackers can intentionally induce AS timeouts and then submit invalid tokens to the RS. This turns an **availability problem** into an **authentication bypass**.

### Distinguishing Three States

| State | Evidence | Action |
|---|---|---|
| **Verified valid** | Trusted `active:true`/metadata and policies pass | May allow |
| **Verified invalid** | `active:false` or bad exp/aud/scope/binding | Reject |
| **Unknown** | AS timeout, TLS error, 5xx, 429, bad schema, cache miss | **Do not allow**; appropriate dependency error |

**Unknown does not mean `active:false`.** Both deny access, yet keeping the reasons distinct prevents clients from being forced into endless re-logins during an AS outage.

### Policy When Cache Remains Unexpired

If the RS holds a verified `active:true` entry **still within allowed TTL**, a system may rely on the cache per contract even if the AS just started failing. Still:

- Never use entries past `exp`.
- Never use entries past invalidated deadlines or policy versions.
- Never skip sender-binding verification on **the current request**.
- Never extend TTL whenever the AS times out.
- Never claim this provides “instant verification”; a revocation lag window remains.

## 19. Abuse #12 — Cache Poisoning and Context Confusion

An introspection cache can return wrong metadata if keys are insufficiently partitioned or written by untrusted sources.

### Flawed Cache Key

```text
cache_key = raw_token
```

This key both risks leaking tokens in metrics/debugging and **lacks context** when introspection results vary by issuer, tenant, or RS caller.

### Context-Aware Cache Key

```text
cache_key = HMAC_SHA256(
  local_cache_secret,
  canonical_encode(
    token,
    trusted_issuer,
    rs_identity,
    tenant_context,
    expected_audience,
    introspection_policy_version
  )
)
```

Which context fields are required depends on the AS/RS contract; never inject unverified user-controlled strings into the key and treat them as trusted context.

### Problems to Prevent

- **Token collision across issuers:** Same token string/namespace does not distinguish issuers.
- **Cross-RS cache reuse:** RS-A sees metadata that RS-B is forbidden from seeing.
- **Cache write injection:** Other backends have write permissions to introspection Redis keys.
- **Stale `active:true`:** Token revoked while positive entry persists.
- **Key confusion:** Cache keys concatenated without delimiters, risking structural collisions.
- **Schema downgrade:** Old cached entries missing `aud` or `cnf` treated as valid under newer policy.
- **Cache evictions:** Token scans generate junk keys, evicting valid entries and triggering miss storms.

### Defenses

Enforce cache ACLs, per-service namespaces, schema versioning, finite TTLs, bounded capacities, and circuit breakers against abuse. RSs must cache only **verified responses from trusted ASs**, never JSON provided by users or untrusted gateways.

## 20. Abuse #13 — Stale Introspection After Token Revocation

Opaque tokens normally let the AS mark `revoked` at the state source. Yet the RS may hold a positive response from before revocation.

```text
10:00:00  RS introspect T -> active:true; cache 30 giây
10:00:07  AS revoke T
10:00:15  RS vẫn dùng metadata active:true từ cache
10:00:30  Cache hết TTL
10:00:31  RS introspect lại -> active:false
```

**At 10:00:15, the token may still be accepted by the RS if cache policy permits**. This is residual risk to measure, not a cryptographic flaw. Sensitive APIs may need small TTLs or high-reliability invalidation events.

### Distinguishing Revocation, Expiration, and Cache Lifetime

| Milestone | Authority | Rule |
|---|---|---|
| Access token `exp` | AS | Must not accept past deadline per contract |
| Revocation time | AS/token store | Token inactive in authoritative state |
| Cache TTL | RS/AS directives | Caps reuse of previously verified metadata |
| RS enforcement time | RS | Moment requests with old token actually begin failing |
| Session expiry at BFF | BFF | Does not automatically revoke all AS-issued tokens |

### Bounding Positive Cache by `exp`

```text
remaining = trusted_exp_seconds - trusted_now_seconds
ttl = max(0, min(policy_max_positive_ttl,
                 remaining - safety_margin))
```

Never apply `ttl=30s` blindly when `exp` is only 2s away. Even before cache eviction, the RS must still check `exp` during authorization if required by contract.

### Revocation Events

The AS can push events to RSs to invalidate caches sooner. Events need **authenticated sources, idempotency, versioning/sequencing, and retries**, and must never become a new “allow token” path. Lost events require TTL as an upper bound or reliable state-sync mechanisms.

## 21. Abuse #14 — Sender-Constrained Token Downgraded to Bearer

A token may be bound to an **mTLS certificate** (RFC 8705) or **DPoP key** (RFC 9449). If the RS only introspects and checks `active:true`, an attacker holding the token string can replay it without the corresponding private key.

### mTLS-Bound Access Token

The AS may return:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "cnf": {
    "x5t#S256": "<base64url-sha256-der-client-cert>"
  }
}
```

The RS must verify the **actual client certificate** on the TLS connection or trusted gateway context, then compare the SHA-256 of the **DER X.509 certificate** against `cnf.x5t#S256`. Never trust self-declared `X-Client-Cert` headers from Internet callers.

### DPoP-Bound Access Token

DPoP uses `cnf.jkt` and a matching proof JWT per profile. The RS must verify proof signature, method/URI, timestamp, replay identifier/nonce where applicable, and binding. A `cnf.jkt` **is not** a `cnf.x5t#S256`.

### Threat Tests

| Scenario | Expectation |
|---|---|
| mTLS-bound token T + right certificate/key | RS proceeds to check active/aud/scope/ACL |
| T + different certificate | Reject |
| T + copy of public certificate only | Insufficient TLS private-key proof |
| T + self-declared `X-Client-Cert` header | Insufficient |
| DPoP-bound token T + missing proof | Reject |
| T + proof with wrong URL/method | Reject |
| Introspection missing `cnf` on sender-constrained-only route | Never fall back to plain bearer |

**Attackers stealing both the token and private key can bypass sender constraints.** Runtime/key protection and revocation playbooks remain essential.

## 22. Abuse #15 — Logging Tokens and Metadata into Logs, Traces, Caches, or URLs

A system can lock down the introspection endpoint tightly while **accidentally broadcasting tokens** through observability.

### Dangerous Data

```text
Authorization: Bearer opq_real_token
Authorization: Basic base64(rs_client_id:rs_secret)
POST body: token=opq_real_token
GET /introspect?token=opq_real_token
trace tags: token=opq_real_token; sub=user-123; email=...
```

**Never place tokens in query strings** because URLs land in reverse proxy logs, browser history, referrers, or analytics. RFC 7662 introspection uses HTTP POST with a form-encoded body.

### Locations to Inventory

- Reverse proxy, WAF, and API gateway access/error logs.
- AS HTTP request/response logging.
- RS HTTP client logs when calling AS.
- Distributed tracing/APM, debug snapshots, and exception reports.
- Retry queues, dead-letter queues, network captures.
- Cache keys, metric labels, and dashboards.
- Database backups, admin exports, and incident evidence.

### Safe Policy

- Never log raw `token`, `Authorization`, `Cookie`, `Set-Cookie`, client secrets, or client assertions.
- Redact at the **point of collection**, not only after logs are stored.
- Maintain an audit field allowlist instead of logging full introspection JSON.
- Limit retention and viewing rights for `sub`, client, and audience/scope metadata.
- Use correlation IDs and controlled token fingerprints/HMACs only when genuinely needed.
- Test redaction using tagged synthetic credentials and confirm none appear in CI/APM artifacts.

### Safe Audit Example

```json
{
  "event": "oauth.introspection.rejected",
  "caller_rs": "orders-rs",
  "issuer": "https://auth.example.com",
  "reason": "caller_not_authorized_for_token",
  "request_id": "req-20a6",
  "decision": "deny",
  "timestamp": "2026-12-05T03:00:00Z"
}
```

Recording `sub` or raw tokens is rarely needed for investigations. Detailed reasons in internal logs should be access-controlled and never reflected in public responses.

## 23. Abuse #16 — Abusing Introspection for Bulk Metadata Queries

Some systems add internal “introspect many tokens” APIs or use introspection for reporting. This creates a **bulk data-harvesting vector** if metadata read privileges differ from RS token validation privileges.

### Risks

- Callers submit token lists and receive unauthorized `sub/email`/`scope` values.
- AS allows querying tokens by user ID/client ID instead of **presented token** without separate admin authorization.
- One valid RS dumps token records across all tenants.
- Batching lets attackers rapidly scan millions of candidate tokens, bypassing per-request quotas.
- Monitoring becomes an unaudited user-data query API.

### Design Rule

**Introspection must not become a user-directory API.** If reporting is required, build a **separately authorized administrative API** with tailored return fields, audits, and quotas. Never widen introspection caller permissions to serve a temporary report.

## 24. Response Minimization: AS Shares Only Needed Metadata

Introspection responses can contain user identifiers, clients, scopes, audiences, and lifetimes. This is **sensitive data** even though the access token is opaque.

### Classifying by Need

| Metadata | RS May Need | Over-Disclosure Risk |
|---|---|---|
| `active` | Mandatory on successful introspection | Oracle if endpoint lacks auth |
| `scope` | Determines endpoint permissions | Reveals permission/application structure |
| `aud` | Ensures token targets this RS | Reveals API catalog |
| `iss` | Isolates trust domains | Reveals issuer/tenant layout |
| `sub` | Principal for ACLs | PII, user activity correlation |
| `client_id` | Client policies, audits | Maps partners to tokens |
| `exp` | Bounds cache TTL/blocks expiry | Reveals active token lifetime |
| `username`/`email` | Often unneeded if RS uses subject ID | Unnecessary PII |
| `cnf` | Verifies sender-constrained tokens | Binding metadata aids correlation |
| Internal risk score/reason | Rarely needed at RS | Leaks abuse-detection signals |

**Principle:** Return only metadata the RS is permitted to know and needs to enforce security policies. Never send full token records or superfluous financial/identity data to every caller.

### Inactive Tokens

Responses are normally minimal:

```json
{"active": false}
```

Do not automatically attach:

```json
{
  "active": false,
  "sub": "user-123",
  "reason": "user_disabled",
  "last_seen_ip": "192.0.2.10"
}
```

to parties that do not need the reason. Detailed state can remain in AS audits for authorized operators.

## 25. Designing Control Layers at the Authorization Server

A secure introspection endpoint should execute **checks in logical order**, not necessarily as identical middleware.

### Layer 1 — Connection and Caller Authentication

- Allow only **HTTPS/TLS** with valid server identity.
- Authenticate RS callers via AS-configured methods; never trust self-declared `client_id`.
- Enforce rate limits/concurrency caps **before** heavy lookups.
- Bound request size/token length/parsing.
- If a gateway handles auth, pass workload identity over a **trusted channel**, never a public header.

### Layer 2 — Authorization for the Queried Token

- Verify the caller **is permitted to introspect the specific token**, by issuer/tenant/resource/audience.
- Never treat `token_type_hint` as authorization.
- Return minimal metadata to authorized callers.
- For inactive or off-limits tokens, return non-disclosing responses per policy/RFC.

### Layer 3 — Token State

- Look up fingerprint from the authoritative token store.
- Evaluate expiration, revocation, grant/client status, and defined constraints.
- Never treat record existence alone as proof of `active`.
- If DB lookup **times out**, never return active/inactive as if the lookup succeeded.

### Layer 4 — Response and Observability

- Serialize `active` strictly as a **boolean**.
- Never echo raw tokens in responses or logs.
- Apply appropriate response size/cache policies.
- Audit caller/result/latency/error category without secrets.
- Never expose internal details to unauthorized callers.

## 26. AS Pseudocode: Defending Against Introspection Abuse

```text
introspect_request(request):
    require_tls_and_trusted_endpoint_context(request)

    caller = authenticate_introspection_caller(request)
    if caller invalid:
        audit("caller_auth_failed", safe_context)
        return HTTP_401_OR_POLICY_AUTH_ERROR

    enforce_global_and_caller_rate_limits(caller)
    enforce_request_body_size_and_form_schema(request)

    token = read_single_required_form_parameter(request, "token")
    if token invalid_or_too_long:
        return HTTP_400_INVALID_REQUEST

    hint = read_optional_token_type_hint(request)
    # Hint chỉ hỗ trợ lookup; không nâng quyền caller.

    record = authoritative_token_lookup_by_fingerprint(token, hint)

    if lookup_failed_due_to_dependency:
        audit("introspection_dependency_unknown", caller)
        return HTTP_503_DEPENDENCY_ERROR

    if record missing:
        audit("inactive_or_unknown_token", caller)
        return HTTP_200_JSON({"active": false})

    if not caller_may_introspect_this_token(caller, record):
        audit("caller_not_authorized_for_token", caller)
        return HTTP_200_JSON({"active": false})  # theo chính sách

    state = evaluate_token_expiry_revocation_grant_client(record)
    if state is not ACTIVE:
        audit("inactive_token", caller)
        return HTTP_200_JSON({"active": false})

    visible = project_minimal_metadata_for_caller(caller, record)
    audit("authorized_introspection", caller)
    return HTTP_200_JSON({"active": true, ...visible})
```

**This pseudocode is not a complete RFC implementation**. HTTP error formats and client authentication methods must follow the AS profile. The core rule is **no deep lookups for unauthenticated callers**, **no leaking metadata for unauthorized tokens**, and **no failing open when state is unavailable**.

### A Warning on Timing

Even when responses are `active:false` for both nonexistent and unauthorized tokens, differing DB query paths can introduce timing variations. Test/measure latency distributions and avoid markedly different lookup paths where practical risks exist. **Never promise strictly constant-time end-to-end responses** across distributed networks.

## 27. Designing Control Layers at the Resource Server

The RS protects the resource. **Introspection abuse at the AS** can turn into **authorization bypass at the RS** if the RS is implemented improperly.

### Requirements at the RS

1. Parse exactly **one** valid Bearer credential; reject ambiguous/cross-source credentials.
2. Never place access tokens in URLs or logs.
3. Select AS/issuer from **trusted configuration**, never unverified input.
4. Call introspection with the **RS's own credential**, TLS, and timeouts.
5. Accept `active` only when **boolean true**.
6. Verify mandatory metadata: issuer, audience, scope, expiration, tenant, sender binding, and ACLs as required by profile.
7. Cache by **token fingerprint + context** with finite TTL not exceeding `exp`.
8. AS timeout/HTTP 5xx/invalid schema → **unknown**, never default allow.
9. Return 401 for invalid tokens, 403 for insufficient permissions where appropriate, 503 for dependency errors when needed.
10. Never invoke business handlers causing side effects before verification finishes.

### RS Pseudocode

```text
authorize_api_request(request, resource_policy):
    bearer = parse_single_bearer(request)
    if bearer absent:
        return HTTP_401_BEARER_CHALLENGE
    if bearer malformed:
        return HTTP_400_INVALID_REQUEST

    trusted_context = configured_issuer_resource_context(resource_policy)
    cached = lookup_verified_cache(bearer, trusted_context)

    if cached is valid_now:
        info = cached
    else:
        try:
            info = authenticated_introspection_to_fixed_endpoint(
                trusted_context,
                bearer
            )
        except TimeoutOrTransportOrProtocolFailure:
            return HTTP_503_AND_NO_BUSINESS_ACCESS

    if info.active is not boolean true:
        return HTTP_401_INVALID_TOKEN

    if not expected_issuer_and_tenant(info, trusted_context):
        return DENY_WRONG_TRUST
    if not expected_audience(info, resource_policy.audience):
        return DENY_WRONG_AUDIENCE
    if token_expired_under_trusted_policy(info):
        return HTTP_401_INVALID_TOKEN
    if not required_scope_present(info, resource_policy.scope):
        return HTTP_403_INSUFFICIENT_SCOPE
    if resource_policy.sender_constrained:
        if not verify_sender_proof_against_cnf(info, request):
            return HTTP_401_INVALID_TOKEN
    if not business_acl_allows(info.principal, request.resource):
        return HTTP_403_OR_404_BY_POLICY

    return ALLOW_RESOURCE_ACCESS
```

**Note:** Caching `active:true` **does not grant permission on a specific order**. Business ACLs can change independently of token lifetime and require separate enforcement.

## 28. Rate Limiting and Backpressure Without Self-Inflicted Denial of Service

Overly aggressive flood protection can block legitimate RSs, causing every API to fail authentication. Design **layered fairness and quotas**:

| Layer | Strategy | What to Avoid |
|---|---|---|
| AS ingress | Global concurrency/CPU budgets | Letting one RS starve all workers |
| Caller identity | Per-RS quotas, burst control | Relying solely on shared NAT/IPs |
| Token lookup | Fingerprint index, body/token length caps | Full table scans on random tokens |
| Cache | Single-flight, bounded negative cache | Unique-invalid scans exhausting RAM |
| RS HTTP client | Timeouts, bounded retries, jitter | Uncontrolled exponential retry loops |
| Circuit breaker | Shed load when AS overloads | Falling back to auto-allowing access |
| Observability | Metrics per caller, outcome class | Raw tokens as high-cardinality labels |
| Incident mode | Throttle abuse channels, prioritize critical RSs | Opening anonymous introspection to “cut errors” |

### Estimating Load from Cache Hit Rate

With total traffic `R` requests/second and cache hit rate `h`:

```text
introspection_request_rate ≈ R × (1 - h)
```

With retry multipliers, stampedes, or attackers sending unique tokens, actual traffic can exceed that estimate substantially.

### Never Use Negative Caches to Mask All Errors

Never write an `active:false` entry from the AS simply because the AS returned 503. When the AS recovers, real tokens may still be active. Separate **not active** from **unable to determine** in caches and telemetry.

## 29. Detecting and Classifying Introspection Abuse via Telemetry

A secure system cannot rely on raw token logs for investigations. It needs **minimized metrics and audits**.

| Metric | Meaning | Alert Signal |
|---|---|---|
| `introspection_requests_total` | Total requests per caller | Abnormal sudden spikes |
| `introspection_active_false_ratio` | Inactive ratio per caller/AS | Scanning, misconfig, mass expiry |
| `introspection_unique_token_fingerprint_rate` | Diversity of candidate tokens (measured safely) | Random token scanning or cache-bypass |
| `introspection_caller_auth_failure_total` | RS caller authentication failures | Credential guessing/bad rollout |
| `introspection_caller_denied_total` | Tokens outside caller's rights | Cross-RS/tenant probing |
| `introspection_rate_limited_total` | Throttled requests | Abuse or under-provisioned quota |
| `introspection_latency_p95_p99` | AS latency | DB saturation, retry storms |
| `introspection_db_pool_saturation` | Pool exhaustion | DoS/backpressure |
| `introspection_timeout_total` | AS connection failures | Dependency outage |
| `rs_auth_unknown_total` | RS unable to verify token | Fail-closed health |
| `rs_invalid_token_total` | Inactive tokens | Client behavior or abuse |
| `rs_invalid_audience_total` | Tokens used at wrong API | Cross-resource replay/misconfiguration |
| `rs_sender_binding_mismatch_total` | Invalid mTLS/DPoP proofs | Token theft/rollout mismatch |
| `rs_revocation_detection_delay` | Time until RS sees token revoked | TTL/invalidation missing SLO |
| `introspection_cache_miss_rate` | Cache miss level | Token scanning, cold starts |
| `rs_auth_fail_open_total` | Detected bypass branches | **Must equal 0** |

**Never place raw tokens in metric labels.** Even an HMAC fingerprint remains correlatable data; restrict its access and retention.

### Distinguishing Indicators from Conclusions

A rising `active:false` ratio **does not prove an attack is underway**: it can stem from buggy client apps, batch token expiration, clock drift, or AS replica lag. Correlate caller identity, request type, quotas, deployment sources, client releases, and error categories before escalating.

## 30. Proactive Testing: Test Fixtures and Methodology

Security test suites should use **dedicated test issuers, RSs, clients, and tokens**. Never use real user access tokens to test scanners.

### Fixture

```yaml
test_fixture:
  issuer: "https://auth.test.example"
  introspection_endpoint: "https://auth.test.example/oauth2/introspect"
  rs_callers:
    orders_rs:
      allowed_audiences: ["https://api.test.example/orders"]
      allowed_tenants: ["tenant-a"]
    billing_rs:
      allowed_audiences: ["https://api.test.example/billing"]
      allowed_tenants: ["tenant-b"]
  tokens:
    T_orders_active:
      state: "active"
      audience: "https://api.test.example/orders"
      tenant: "tenant-a"
      scope: "orders:read"
    T_billing_active:
      state: "active"
      audience: "https://api.test.example/billing"
      tenant: "tenant-b"
      scope: "billing:read"
    T_orders_revoked:
      state: "revoked"
      audience: "https://api.test.example/orders"
  policies:
    caller_auth_required: true
    no_cross_rs_metadata: true
    max_positive_cache_ttl_seconds: 30
    disallow_stale_on_auth_error: true
```

**This is an illustrative fixture**, not a standard configuration for any specific AS product. Test secrets must be generated separately and omitted from reports.

### Test Execution Principles

- Use **fake clocks** for expiry/cache and fault injection for timeouts/5xx.
- Test **both AS responses and RS behavior** after introspection.
- Run bounded load tests in staging, never self-scan production.
- Assert **no side effects** occur at business APIs when verification fails.
- Verify PII/secrets never appear in logs/traces/test artifacts.
- Use barrier-based concurrent tests to reproduce races/stampedes.
- Separate positive, negative, and chaos tests for easier triage.

## 31. Introspection Abuse Security Test Matrix

| # | Scenario | Expected Outcome |
|---:|---|---|
| 1 | Uncredentialed caller calls introspection | AS rejects auth; returns no metadata |
| 2 | Caller presents wrong credential | AS does not introspect token |
| 3 | Orders RS introspection credential disabled | AS rejects once change takes effect |
| 4 | Request supplies only self-declared `client_id` without auth | Not treated as valid caller |
| 5 | Orders RS queries token within right audience/tenant | Returns permitted metadata when token active |
| 6 | Orders RS queries Billing token | Does not leak Billing metadata per policy |
| 7 | Tenant A caller queries Tenant B token | Does not leak cross-tenant metadata |
| 8 | Caller authorized for multiple RSs, subset of audiences | Cannot exceed allowlist permissions |
| 9 | Nonexistent token | Successful introspection returns `active:false` |
| 10 | Revoked token | `active:false` |
| 11 | Expired token | `active:false` |
| 12 | Token before `nbf` if applicable | Not active per contract |
| 13 | Caller unauthorized to see an active token | Does not reveal metadata/token state beyond rights |
| 14 | Nonexistent vs. unauthorized token yields different body | Test detects oracle/metadata leak |
| 15 | Response includes `sub/email` when RS doesn't need it | Data minimization test fails |
| 16 | Request carries incorrect `token_type_hint` | Does not escalate privileges; hint handled per contract |
| 17 | Request missing `token` | 400/invalid request per API contract |
| 18 | Request contains empty token | No resource-heavy lookup |
| 19 | Oversized token in request | Bounded prior to heavy DB query |
| 20 | Duplicate `token` param with two values | Parser rejects or handles consistently without ambiguity |
| 21 | Invalid form encoding | No crash/uncontrolled access |
| 22 | Caller sends multi-MB payload | Body size enforced |
| 23 | Caller sends thousands of form fields | Field count/parse budget enforced |
| 24 | High-entropy random tokens, bulk lookups | Quotas/budgets/bounded cache prevent DoS |
| 25 | Compromised RS uses valid credential to flood AS | Per-caller rate/quotas protect system |
| 26 | Many unique tokens grow negative cache rapidly | Bounded memory/eviction |
| 27 | 100 requests for same T on cache miss | Single-flight cuts duplicate lookups where applicable |
| 28 | AS times out and RS retries infinitely | Bounded retries and circuit breakers |
| 29 | AS returns 429 | RS does not fail open; backpressure applied |
| 30 | AS returns 503 + cache miss | RS denies access; dependency error classified |
| 31 | AS returns 503 + unexpired positive cache | RS honors TTL/policy; never extends cache |
| 32 | AS returns HTTP 200 + `active:false` | RS rejects |
| 33 | AS returns HTTP 200 + `active:"true"` | RS rejects wrong type |
| 34 | AS returns HTTP 200 missing `active` | RS fails closed |
| 35 | AS returns malformed JSON/HTML | RS fails closed, handler does not crash |
| 36 | AS returns oversized body | RS blocks per response size policy |
| 37 | AS returns 401 for bad RS credential | Do not infer client token invalid; report dependency/auth error |
| 38 | Caller injects arbitrary `X-Issuer`/introspection URL | RS performs no SSRF/exfiltration |
| 39 | AS returns redirect to untrusted host | RS does not forward token/secret to unknown host |
| 40 | Issuer B token matches string of Issuer A | Caches and trust contexts never cross |
| 41 | Cache key omits RS caller identity | Test catches cross-RS metadata reuse |
| 42 | Cache key omits tenant | Test catches cross-tenant leakage |
| 43 | Cache entry altered to `active:true` by another client | Cache ACL/integrity blocks/detects |
| 44 | Policy changes scope/audience with stale cache schema | RS rejects metadata failing new policy |
| 45 | Token revoked while positive cache still has TTL | Stale window measured against SLO |
| 46 | Token past `exp` though cache not yet evicted | RS rejects |
| 47 | Positive cache TTL exceeds `exp` | Test fails |
| 48 | `active:false` cached from AS timeout | Never cache dependency errors as verified inactive |
| 49 | Negative cache flood evicts positive cache | Memory/quota isolation and metrics exist |
| 50 | Token `active:true`, wrong audience | RS rejects |
| 51 | Token `active:true`, missing scope | RS rejects `insufficient_scope` |
| 52 | Token active, aud/scope right, user doesn't own order | RS rejects ACL |
| 53 | Token active, untrusted `iss` metadata | RS rejects |
| 54 | Token active, missing RS-required metadata | RS never grants default access |
| 55 | mTLS-bound token uses different cert | RS rejects despite `active:true` |
| 56 | DPoP-bound token lacks valid proof | RS rejects |
| 57 | Introspection returns `cnf` yet RS skips check | Security test fails |
| 58 | Gateway accepts self-declared `X-Client-Cert` from Internet | Security test fails |
| 59 | Token in URL query | Policy blocks and logs do not leak |
| 60 | Access token/RS Basic credential in HTTP logs | Redaction must block |
| 61 | Unnecessary `sub/email` in APM traces | Redaction/minimization must block |
| 62 | Candidate token scan behind NAT using varied source IPs | Per-caller quota still holds |
| 63 | Anonymous scan sends active/inactive probes | Endpoint is not a public oracle |
| 64 | Client presents refresh token at RS as access token | RS rejects |
| 65 | RS uses cached `active:true` from another audience | Forbidden |
| 66 | AS database lookup timeout | AS returns neither fake `active:true` nor `active:false` |
| 67 | AS replica lags behind revocation data | Lag measured; policy/invalidation tested |
| 68 | AS returns `active:false` yet RS checks only HTTP 200 | Test fails, blocking bypass |
| 69 | Attack using `token_type_hint=refresh_token` for RT metadata | Caller auth and minimization block |
| 70 | Token leaked only via logs without sender binding | Incident response flags replay risk |
| 71 | Caller audit lacks request ID | Observability test fails |
| 72 | Rate limit blocks legitimate RS due to shared IP | Fair per-identity quotas balance |
| 73 | Introspection call over HTTP instead of HTTPS | TLS policy rejects |
| 74 | Caller sends duplicate `Authorization`/conflicting credentials | Parser/auth policy rejects ambiguity |
| 75 | AS/RS recovers from outage | Does not reuse stale cache automatically; re-verifies |
| 76 | RS introspection rights elevated without audit | Governance test catches permission drift |

**Crucial negative assertion:** On all failure cases, assert **zero business handler side effects**, no protected data returned, no raw token leaks, and no `ALLOW` decision caused by exception fallbacks.

## 32. Sample Automated Tests for AS and RS

The functions below are **TypeScript pseudocode** of a test harness, not a runnable library. Their goal is expressing invariants.

### 32.1. Never Disclose Cross-Audience Token Metadata

```typescript
test("orders RS cannot introspect billing token metadata", async () => {
  const fx = await testHarness.createAS({
    requireCallerAuth: true,
    restrictTokenAudienceToCaller: true
  });

  const billingToken = await fx.issueOpaqueToken({
    audience: "billing-api",
    tenant: "tenant-b",
    scope: "billing:read"
  });

  const response = await fx.introspectAs("orders-rs", billingToken);

  expect(response.body.active).toBe(false);
  expect(response.body.sub).toBeUndefined();
  expect(response.body.scope).toBeUndefined();
  expect(response.body.aud).toBeUndefined();
  await fx.assertNoRawTokensInLogs();
});
```

**Expected `active:false` is an assumed fixture policy**. An AS may have a different response rule for unauthorized callers; the core invariant is **never exposing unauthorized metadata**.

### 32.2. Never Fail Open on AS Timeout

```typescript
test("RS denies resource if introspection is unavailable", async () => {
  const fx = await testHarness.createOrdersApi({
    issuer: "https://auth.test.example"
  });

  fx.introspection.stubTimeout();
  fx.introspectionCache.clear();

  const response = await fx.callOrdersApi({
    authorization: fx.sampleOpaqueToken
  });

  expect(response.status).toBe(503);
  expect(await fx.businessHandlerCallCount()).toBe(0);
  await fx.assertNoRawTokensInLogs();
});
```

### 32.3. Reject `active:"false"`

```typescript
test("RS strictly parses active as boolean", async () => {
  const fx = await testHarness.createOrdersApi();
  fx.introspection.reply({
    active: "false",
    aud: "orders-api",
    scope: "orders:read"
  });

  const response = await fx.callOrdersApi({
    authorization: fx.sampleOpaqueToken
  });

  expect(response.status).not.toBe(200);
  expect(await fx.businessHandlerCallCount()).toBe(0);
});
```

### 32.4. Cache Never Exceeds Token Expiration

```typescript
test("RS does not accept a token after exp even with old cache", async () => {
  const clock = testHarness.fakeClock(1000);
  const fx = await testHarness.createOrdersApi({ clock });

  fx.introspection.replyOnce({
    active: true,
    aud: "orders-api",
    scope: "orders:read",
    exp: 1005
  });

  clock.set(1001);
  await fx.callOrdersApi({ authorization: fx.token });

  clock.set(1005);
  const expired = await fx.callOrdersApi({
    authorization: fx.token
  });

  expect(expired.status).toBe(401);
  expect(await fx.businessHandlerCallCountAt(1005)).toBe(0);
});
```

**Do not use this test to claim every AS must return `exp`.** The test applies to response contracts providing a trusted `exp`.

## 33. Incident Response: Detecting Endpoint Abuse

Scenario: dashboards show introspection traffic multiplying several-fold, mostly distinct candidate tokens and `active:false`, beginning after an RS credential leaked.

### Phase 1 — Triage

1. Identify the **caller identity** driving traffic rather than inferring solely from IP.
2. Check authentication failures, `active:false` ratios, token uniqueness (via safe fingerprints), `429`s, and DB saturation.
3. Distinguish scanning/token probing from **RS restarts, cache cold starts, or buggy client releases**.
4. Determine which issuers/tenants/RSs may have had metadata exposed.
5. Inspect logs/APM for raw access tokens or RS secrets.
6. Establish since when AS/RS might have held inconsistent state/caches.

### Phase 2 — Stop the Abuse

1. Rate-limit or isolate the suspected caller/workload **per operational authority and plan**.
2. Revoke/rotate the exposed **introspection credential** without breaking unrelated RSs if avoidable.
3. Restrict endpoint reachability via network/service identity.
4. Protect DB pools/AS capacity and apply backpressure.
5. If raw tokens leaked, evaluate revoking related access/refresh tokens or grants per policy.
6. Never disable caller authentication or let RSs fail open just because the AS is overloaded.

### Phase 3 — Verify and Recover

1. Test that the old credential **cannot call introspection**.
2. Verify legitimate RSs continue working with new credentials.
3. Verify cross-RS/tenant query denials and metadata minimization.
4. Measure RS auth dependency errors/latency and cache correctness.
5. Verify token revocations reach RSs after TTL/invalidation; never claim instant propagation.
6. Preserve forensic evidence with bounded retention and restricted permissions; never scatter raw tokens.
7. Fix root causes: log leaks, secret reuse, missing rate limits, AS authorization, or parser bugs.

### Two Playbooks That Must Not Be Confused

**Compromised RS introspection credential:** Revoke the **RS's credential for querying the AS** and investigate accessed token/metadata records.

**Compromised OAuth access token:** Consider revoking the **token/grant** and blocking replay at RSs; you do not necessarily need to revoke every RS introspection credential.

Confusing these two can leave the actual incident unblocked while triggering a widespread outage.

## 34. Risk Assessment by Exploitability and Impact

A reference priority table (illustrative levels, adjust to environment):

| Threat | Likelihood Without Controls | Impact | Priority |
|---|---|---|---|
| Anonymous introspection + metadata | High | Leaks token status/PII/scope | **P0** |
| Authenticated caller lacking token-level ACL | Medium–high | Cross-RS/tenant metadata leak | **P0** |
| RS fails open on AS timeout | Medium | Authentication bypass | **P0** |
| RS skips audience/scope | Medium | Cross-resource privilege escalation | **P0** |
| RS skips `cnf` checks | Medium | Sender-constrained token replay | **P0** |
| User-controlled introspection endpoint | Medium | SSRF/exfiltration/forged allow | **P0** |
| Introspection flood and DB scan | High | AS/RS outage, cascading failure | **P1** |
| Overly long cache TTL, delayed revocation | High if misconfigured | Revoked tokens retain access | **P1** |
| Raw tokens in logs | Medium–high | Credential theft/replay | **P0/P1** per scope |
| Small timing/response oracle variance | Depends on token entropy/rate limits | Hints assisting probing | **P1/P2** |
| Monitoring lacking correlation | Medium | Delayed incident detection | **P1** |

**P0/P1/P2 are not RFC-defined levels.** They are implementation priority suggestions that must account for **threat actors, token lifetimes, traffic, PII, regulatory requirements, business criticality, and existing controls**.

### Residual Risks to Document

Even when the AS requires authentication and returns minimal metadata, risks remain:

- A compromised legitimate RS can introspect tokens **within its granted scope**.
- Tokens leaked at clients can still be replayed if plain bearer and unexpired.
- Positive introspection caches create a policy-defined revocation lag window.
- AS outages can stop RSs from **authorizing valid traffic**, reducing availability while not failing open.
- Insiders with broad admin/KMS/log access can bypass individual controls.
- Legitimate traffic spikes and abuse may be hard to tell apart cleanly.

Record these risks with **owners, SLOs, compensating controls, and incident plans**, rather than claiming “we use OAuth so we're safe”.

## 35. Introspection Endpoint Hardening Checklist

### Authorization Server

- [ ] Introspection endpoint **does not allow anonymous calls**; caller authentication is enforced.
- [ ] Each RS holds dedicated identity/credentials when suitable, with rotation/emergency disable.
- [ ] AS verifies caller **has authority to query the specific token** by issuer/audience/tenant.
- [ ] Returned metadata is **minimized** by caller and resource permissions.
- [ ] Inactive/unknown/unauthorized tokens reveal no PII or detailed state.
- [ ] `token_type_hint` is treated as a hint, never as authorization.
- [ ] Parser bounds body/token length/field count and rejects ambiguous params.
- [ ] Token store lookups indexed by fingerprint/HMAC where suitable, avoiding raw token retention.
- [ ] Token handles generated via CSPRNG with high entropy.
- [ ] Per-caller/global quotas, concurrency caps, bounded lookups, and backpressure active.
- [ ] DB timeouts/schema errors never emit fake `active:true`; errors classified separately.
- [ ] Audits contain no raw tokens, RS credentials, or superfluous PII metadata.
- [ ] No reporting/batch endpoints bypassing introspection permissions.

### Resource Server

- [ ] RS picks **fixed trusted AS/issuers**, never calling user-controlled URLs.
- [ ] RS verifies TLS and never forwards bearer tokens across redirects to other hosts.
- [ ] RS uses its **own credential** to introspect; never uses client tokens as AS credentials.
- [ ] RS accepts only `active === true` with valid JSON/schema.
- [ ] RS checks issuer, audience, scope, lifetime, tenant, and ACLs.
- [ ] Sender-constrained tokens enforce `cnf` and proof verification per profile.
- [ ] Missing mandatory metadata fails closed; never defaults to allow.
- [ ] Cache keyed by fingerprint and **caller/issuer/tenant/audience context** when needed.
- [ ] Finite positive TTL not exceeding `exp`; never uses stale entries to ride out AS outages.
- [ ] Never caches 5xx/timeouts as verified `active:false`.
- [ ] Single-flight, bounded retries, timeouts, and circuit breakers **never fail open**.
- [ ] Auth middleware completes before business handlers cause side effects.
- [ ] API responses distinguish 401 invalid token, 403 insufficient scope, and dependency errors.
- [ ] Tokens and `Authorization` never enter URLs, logs, traces, or metric labels.

### Operations

- [ ] SLOs for AS latency/availability and RS revocation detection are published.
- [ ] Alerts exist for caller auth failures, cross-RS denials, floods, token scans, cache miss storms.
- [ ] Tests exist for multi-region replication, issuer/tenant mix-up, failover, and timeouts.
- [ ] Incident playbooks exist for stolen RS credentials, leaked access tokens, and AS DoS.
- [ ] Redaction and data retention are verified across tracing/APM/backups.
- [ ] Security reviews occur when adding RSs, scopes/audiences, or changing issuers.
- [ ] Never equate “AS returned 200” with “token active”.
- [ ] Never equate “caller authenticated” with “caller authorized to introspect every token”.

## 36. Self-Check Questions

**1. Why should the introspection endpoint not let arbitrary Internet clients submit tokens to check?**

Because the endpoint can become a **token oracle** and leak `sub`, scope, audience, and expiration. RFC 7662 requires caller authentication; the AS must also enforce token/context authorization.

**2. An RS holds a valid introspection credential. May it read metadata of tokens meant for another RS?**

Not by default. **Authenticated does not mean authorized**. The AS should restrict token-level introspection permissions by resource/audience/tenant; the RS must still check audience itself.

**3. Why does `active:false` not prove the token expired?**

The token might not exist, may be revoked, not yet usable, or the caller lacks introspection permission. The AS may withhold the exact reason.

**4. The AS returns HTTP 200 with `{"active":false}`. Should the RS allow because the response succeeded?**

No. HTTP 200 only means the introspection request was processed successfully; the token is **not active**.

**5. A response contains `{"active":"false"}`. What happens with JavaScript `if (response.active)`?**

The string `"false"` is truthy, risking unauthorized access. The RS must verify strict boolean `active === true` and schema.

**6. Why is keying the introspection cache solely by raw token potentially unsafe?**

Because raw tokens can leak in logs/metrics and caches can collide across issuers, RS callers, tenants, and audience/policy contexts. Safe fingerprints and proper context partitioning are required.

**7. AS times out, RS lacks an unexpired cache. Can the token be allowed to preserve availability?**

No. That is **unknown**, lacking valid evidence. The RS fails closed and may return a 503 dependency error.

**8. A token is revoked, yet the RS caches `active:true` for 30 seconds. Can it still be accepted?**

Yes, within the cache window per policy. Short TTLs/invalidation and measuring revocation detection delay are required. Caching must never exceed `exp`.

**9. A caller sends `token_type_hint=refresh_token`. Should the AS let the caller read refresh token metadata?**

No. Hints merely assist lookup; caller authorization must be verified independently of hints.

**10. A token has `scope=orders:read` yet its audience is Billing API. Should Orders RS allow it?**

No. Scope does not replace audience; the RS must verify the token targets the right resource.

**11. An mTLS-bound token is `active:true` yet the client lacks the bound certificate's private key. May the RS skip proof checks?**

No. Skipping proofs turns a sender-constrained token into a plain bearer token. The RS must verify binding per profile.

**12. An AS is flooded with distinct random tokens. Does negative caching protect completely?**

No. Every random token is a new key, causing cache misses and evictions. Rate limits/quotas, bounded lookups, resource budgets, and observability are required.

**13. A client sends an `X-Issuer` header pointing to a fake AS and the RS follows it. Why is that dangerous?**

It can cause SSRF, leak raw bearer tokens/RS credentials, or trick the RS into trusting forged `active:true`. Introspection endpoints must come from trusted configuration.

**14. What should be done if an RS's introspection credential leaks?**

Revoke/rotate the RS credential, restrict/review token-level introspection permissions, audit queried data, protect logs, and verify legitimate RSs keep operating post-cutover.

## Key Takeaways

**Introspection abuse encompasses the risks where a token-verification API becomes a token oracle, metadata leak source, DoS vector, or authorization bypass path.** With **opaque access tokens**, RSs rely on introspection for authoritative state, yet this endpoint must **authenticate and authorize callers**, minimize metadata, throttle token scanning, protect secrets, and resist overload.

**`active:true` does not replace audience, scope, lifetime, tenant, sender constraints, or ACLs.** Never take AS issuer/URLs from untrusted requests, never accept wrong-typed `active`, and never treat HTTP 200 responses as access decisions. Caches must respect context and TTLs without extending lifetimes or masking revocations. When the AS fails, **without valid evidence fail closed**, while distinguishing **unknown** from **verified inactive** for clean operations.

**References:** [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707); [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705); [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068); [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700); [OWASP API Security Top 10](https://owasp.org/API-Security/).
