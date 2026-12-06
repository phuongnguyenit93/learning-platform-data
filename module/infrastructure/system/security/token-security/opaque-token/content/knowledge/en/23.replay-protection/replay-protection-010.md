# Investigating Replay Incidents

## 1. What is replay and why do investigations easily reach wrong conclusions?

**Replay** is the act of resending a previously observed message or authentication proof to achieve an unauthorized effect, or attempting to bypass anti-reuse mechanisms. In OAuth 2.0 systems, "replay" can refer to very different phenomena:

- A **refresh token already consumed by rotation** is presented again to the Authorization Server (AS).
- A **DPoP proof JWT with the same `jti`** is resent to forge proof of key possession.
- An **already-exchanged authorization code** is submitted to the token endpoint a second time.
- A **JWT client assertion** is replayed in violation of the AS's `jti`/lifetime policy.
- A **stolen bearer access token** is used by an attacker from another environment.

However, **the same bearer access token appearing across multiple API requests is not enough to prove an attack replay**. Bearer-style access tokens are normally used **repeatedly and legitimately** throughout their lifetime to call multiple authorized endpoints. Therefore, never configure "one token may only be used once" for all access tokens just because logs show many entries with the same token fingerprint.

For example, a Tasks app calls:

```http
GET /v1/tasks HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_access_example
```

Five seconds later it uses **that same access token** to call `GET /v1/projects`. That can be normal operation. Conversely, the same refresh token `RT-A` used twice after the AS already committed `RT-A → RT-B` is an investigative signal because refresh token rotation carries different semantics.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, *Replay protection → Investigating Replay Incidents* connects the defense layers: opaque access tokens, **introspection** checks at the Resource Server (RS), **scope/audience**, expiration, revocation, caching, refresh rotation, and fault tolerance.

> **Investigation principle:** Do not start with the conclusion "the token was stolen." Determine the **credential type, where the event originated, authoritative state, the profile's one-time/replay rules, chronological ordering, and sufficiently trusted evidence**. A duplicate indicator is a *signal*, not yet a *verdict*.

## 2. Objectives of a replay investigation

When an alert fires, operations teams must answer six questions:

1. **Which object was repeated?** Bearer access token, refresh token, authorization code, DPoP proof, or client assertion?
2. **Does the event violate that credential type's usage rules?** Access tokens can be used multiple times; authorization codes and rotated refresh tokens must not be consumed multiple times.
3. **Are the evidence sources trustworthy?** AS authoritative state, RS authorization decisions, gateway logs, transaction IDs, proof verification, commit timestamps.
4. **Is there an easily confused legitimate cause?** Network retry, proxy re-send, buggy client single-flight, multiple tabs, stale replicas, clock skew, or lost responses.
5. **What is the actual blast radius?** One token, one family, one Client, multiple devices/tenants, or compromised API access.
6. **How to contain and recover?** Block token/refresh family/grant, fix Client concurrency, rotate credentials, improve proof replay prevention, and verify enforcement at RSs.

A complete investigation should yield a **verifiable timeline, impact scope, confidence level, containment actions, verification results, and root cause**. Blame does not always fall on an attacker; Client bugs can still force the AS to revoke a refresh-token family under security policy.

## 3. Map of replay types in OAuth 2.0

| Object type | Reusable in normal operation? | Suspicious signal | Where to verify |
|---|---|---|---|
| **Bearer access token** | **Yes**, many API requests until expiry/revocation. | Same token from unusual sender/tenant/audience, after revocation, or misaligned with registered context. | RS/Gateway logs, AS introspection, scope/audience, and context. |
| **Current refresh token** | Once per valid refresh if using rotation. | Multiple requests consuming together, consumed RT re-presented, abnormal successor. | AS token endpoint + authoritative family state. |
| **Authorization code** | **No**; code is exchanged once. | Code re-presented after a successful exchange. | AS issuance/authorization-code ledger. |
| **DPoP proof JWT** | Proofs must resist replay per RFC 9449. | Same `jti`/key within replay window; wrong `htm`/`htu`/nonce/`ath`. | AS/RS DPoP verifier and replay cache. |
| **JWT client assertion** | Depends on profile and AS replay policy; short-lived assertion. | Same `jti`/assertion used against policy, unusual claims/signature. | AS client authentication logs, JWT claim/verification. |
| **mTLS-bound token** | Access token reused with valid proof of possession. | Token from connection lacking right client cert, wrong cert binding. | TLS terminator, RS/AS binding verification. |
| **ID token** | Not an access token for calling RSs. | ID token used in place of access token, wrong token type/audience. | RS profile validation, OIDC client checks. |

**Do not apply a single detector across all cases.** Detecting a reused refresh token differs from DPoP proof replay, and differs from a bearer access token being used multiple times.

### 3.1. Distinguishing *credential replay* from *HTTP retry*

Two HTTP requests with identical bodies may come from a legitimate retry. The investigation aims to check whether **the credential was used against rules** and whether the request **re-executed an unauthorized effect**.

For `GET /tasks` using an access token, retries can be valid. For `POST /oauth2/token` using refresh token rotation, a retry after commit can trigger a reused-token alarm. For `POST /payments`, retries with the same access token also involve **business-operation idempotency**; that is separate from OAuth replay protection.

### 3.2. Replay is not synonymous with token substitution

A token intended for the Tasks API sent to the Billing API violates **audience policy** and must be rejected by the Billing API, yet that alone does not prove the token was copied twice. Distinguish:

- **Replay:** previously used proof/message reused.
- **Token substitution:** a token meant for another resource or context misused elsewhere.
- **Privilege escalation:** request exceeding granted scope/permissions.
- **Revocation lag:** token already revoked by AS while RS still caches `active=true` within configured window.

These phenomena can occur together, yet require different checks.

## 4. Trust model and evidence sources

A common path:

```mermaid
flowchart LR
    C[Client] -->|Bearer access token| G[API Gateway]
    G --> RS[Resource Server]
    RS -->|Introspection| AS[Authorization Server]
    AS --> TS[(Authoritative token store)]
    AS --> AC[(AS token cache)]
    RS --> RC[(RS introspection cache)]
    C -->|Refresh token hoặc code| AS
    AS --> AUD[(Protected security audit)]
    G --> LOG[(Gateway / RS logs)]
```

**AS authoritative state** is typically the primary source for knowing whether a refresh token is **CURRENT, CONSUMED, REVOKED, EXPIRED** and which transaction committed. **RS authorization decisions** show whether an access token was actually accepted at the API, though they may rely on introspection caches.

### 4.1. AS-side evidence

- `issuer_id`, `tenant_id`, `client_id`, and grant/token family ID.
- Request type at `/token`, `/introspect`, `/revoke`, etc.
- Request/operation ID, authentication method, and Client authentication outcome.
- Refresh generation, `consumed_at`, `successor_generation`, family version, and `revoked_at`.
- Error codes `invalid_grant`, `invalid_client`, `unauthorized_client`, or service errors.
- Sender-binding check results, DPoP proof replay/nonce, or client assertion results.
- Authoritative commit timestamp, replica/region, and transaction outcome.
- Rotate/revoke/Client-disable events, cache invalidation, and queue lag.

Not every OAuth server stores all of these fields. Missing logs do not prove no attack occurred; record the level of uncertainty.

### 4.2. RS/Gateway-side evidence

- API route, HTTP method, request ID, authorization outcome, and error code.
- Introspection HTTP outcome, `active`, metadata version/cache timestamp if available.
- Route's expected audience and audience/scope check outcomes.
- **Non-replayable** token fingerprint (e.g., server-side HMAC).
- Client network context after processing the trusted-proxy chain.
- DPoP proof verification, sender binding, and permitted logged key thumbprint.
- Actual business impact: data read, command executed, or blocked.

### 4.3. Network/proxy/client evidence

- Load balancer retry policy, timeouts, connection resets, `502/503/504`.
- Client build version and retry/multi-tab coordination logic.
- Whether proxies retried `POST /token` or resent requests after upstream already committed.
- Clock synchronization and node identity.
- Whether IP/User-Agent/ASN shifts fit roaming, VPN, or NAT.

**IP, User-Agent, and geolocation are only secondary signals.** They can change for real users, be forged, or be shared. Never rely solely on these fields to conclude a token was compromised.

## 5. Normalizing events before investigating

A well-contextualized event log helps distinguish Client bugs from attacks. Example **internal log schema, not RFC standard JSON**:

```json
{
  "event_type": "oauth.refresh.reuse_detected",
  "event_id": "ev-98231",
  "request_id": "req-7a2d",
  "observed_at": "2026-12-05T03:00:06.450Z",
  "issuer_id": "auth-main",
  "tenant_id": "tenant-A",
  "client_id": "tasks-web-bff",
  "family_id": "family-42",
  "token_generation": 7,
  "token_fingerprint": "hmac-fingerprint-demo",
  "sender_binding_result": "verified",
  "family_version": 19,
  "source_node": "as-node-3",
  "decision": "REJECTED_REUSE",
  "correlation_operation_id": "rotation-op-84"
}
```

Values here are **illustrative**; never reuse them as real identities or secrets in production.

### 5.1. Distinguishing timestamps

Record clearly:

- `observed_at`: node received the request.
- `rotation_committed_at`: transaction consuming the old token committed.
- `response_sent_at`: AS began sending response.
- `client_received_at`: if the Client has trusted telemetry.
- `revoke_committed_at`: revocation status persisted.
- `cache_fetched_at` and `cache_valid_until`: freshness of verification results.

Do not merely sort by application timestamps and assert commit order. Node clocks can drift; **transaction sequences/versions and commit records** are stronger than raw log timestamps.

### 5.2. Correlation identifiers

Distinguish clearly:

| Identifier | Used to link | Risk to avoid |
|---|---|---|
| Request ID | One HTTP request across gateway/AS/RS. | Requests may retry with new IDs or proxies may keep old IDs. |
| Rotation operation ID | One committed state transition. | Never take a Client-asserted key as sole proof. |
| Family ID | Refresh tokens in the same chain/grant. | Can be sensitive data; enforce permissions and retention. |
| Token fingerprint | Multiple events for the same token without storing raw tokens. | Never expose bearer tokens or allow probing a weak token. |
| DPoP `jti` fingerprint | Checking if a proof appeared previously. | Never log full proof JWTs containing sensitive details. |
| Subject/tenant ID | Scope of protected entities. | Avoid over-tracking and mixing tenants. |

A system may generate new correlation IDs at multiple layers; use reliable tracing mechanisms and never allow callers to overwrite `verified_*` fields to impersonate.

## 6. Never store raw tokens for "easy investigation"

Bearer access tokens and refresh tokens are credentials: anyone reading the string can attempt to use it. Thus evidence collection **must not turn logging systems into token leak points**.

### 6.1. Token fingerprinting with HMAC

One pattern:

```text
tokenFingerprint = HMAC_SHA256(
    forensicCorrelationKey,
    token_kind + "|" + trusted_issuer_id + "|" + raw_token
)
```

Benefit: links events sharing a token without saving raw tokens in logs. The HMAC key must be stored securely, access-restricted, and have a versioning/rotation policy. If token values had low entropy or leaked, the correlation scheme must also assess brute-force/oracle risks.

**Hashing tokens does not protect all data automatically**: Client IDs, subjects, devices, IP addresses, and security events also require access controls, minimization, and retention limits. Never use raw refresh tokens, client secrets, or DPoP private keys as metric labels.

### 6.2. When retaining sensitive evidence is mandatory

A severe investigation might need to preserve select network/request samples. When permitted by law and policy, use an **encrypted, permissioned, audited, time-bounded evidence vault**—never paste tokens into tickets, chat, or dashboards.

Never replay real production credentials to prove replay. Prefer test accounts, synthetic/dummy tokens, and authorized test environments.

## 7. Triage: what to do in the first 15 minutes?

An initial triage workflow may include:

1. **Confirm alert type:** refresh-token reuse, DPoP proof `jti` reuse, authorization-code reuse, client-assertion replay, or access-token anomaly.
2. **Identify scope:** affected issuer/tenant/Client/family/subject/audience and critical APIs.
3. **Confirm current status** from authoritative systems: is family/token already revoked, is Client still active, does a refresh successor exist?
4. **Preserve minimal evidence:** request IDs, UTC timestamps, region/node, event sequence, token fingerprints, operation IDs, decisions.
5. **Assess severity:** are there signs an access/refresh token was exfiltrated or successful API calls came from an out-of-context sender?
6. **Contain per policy** if risk is high: revoke token/family/grant, disable Client/rotate credentials, block keys, or require re-authentication.
7. **Verify real enforcement:** AS introspection and RS authorization within cache/revocation SLO bounds.
8. **Investigate root cause** in parallel with containment; do not wait for 100% proof before protecting data if significant compromise is suspected.

**Do not automatically revoke all users immediately upon seeing one retry.** In large systems, thousands of Client errors can stem from one buggy release; response scope should match evidence and risk to avoid unnecessary outages.

### 7.1. Preliminary classification

| Level | Signal | Suggested action |
|---|---|---|
| **Informational** | One Bearer access token used across many valid requests. | Do not treat as replay; monitor normally. |
| **Needs investigation** | Reused refresh token right around commit, same Client/build, recent timeout. | Analyze retry/concurrency; apply current AS reuse policy. |
| **High** | Consumed RT from hard-to-explain sender, new access tokens or abnormal API calls. | Contain family/grant per policy, investigate credential compromise. |
| **Critical** | Multiple families/tenants replayed or key/Client secret suspected compromised, unauthorized data accessed. | Cross-team incident response, isolate affected Client/issuer/risk domain. |

The table is a **suggested operational classification**, not fixed severities for every organization.

## 8. End-to-end replay investigation workflow

```mermaid
flowchart TD
    A[Cảnh báo replay hoặc anomalous token usage] --> B{Loại credential?}
    B -->|Bearer access token| C[Kiểm token type và ngữ cảnh API]
    B -->|Rotated refresh token| D[Tra authoritative family state]
    B -->|DPoP/client assertion/code| E[Tra proof/code replay policy và ledger]
    C --> F[Đối chiếu RS decisions, audience, scope, sender]
    D --> G[Kiểm commit, generation, retry, sender và reuse]
    E --> H[Kiểm jti, time, binding, signature và endpoint]
    F --> I{Bằng chứng compromise hoặc vi phạm policy?}
    G --> I
    H --> I
    I -->|Có hoặc rủi ro cao| J[Khống chế đúng token/family/Client/grant]
    I -->|Chưa đủ| K[Bảo toàn chứng cứ, điều tra client/proxy/cache]
    J --> L[Kiểm AS state và RS reject trong SLO]
    K --> M[Đối chiếu timeline và tái hiện bằng synthetic tests]
    L --> N[Root cause, remediation, audit]
    M --> N
```

**Investigation rule:** distinguish **detected**, **rejected**, **had API impact**, **revoked**, and **enforced across all protected RSs**. Those are five distinct events.

## 9. Investigating refresh-token reuse after rotation

Refresh token rotation protects access token renewal. After valid use:

```text
RT-A: CONSUMED
RT-B: CURRENT
family_generation: 2
```

If another request brings RT-A to the token endpoint, the AS must query the **authoritative state source** instead of a potentially stale cache. Investigation must determine:

- **When and in which transaction** was RT-A consumed?
- How many valid successors were committed from RT-A?
- Did the duplicate request **arrive before or after commit**?
- Do Client/issuer/tenant/grant and sender binding match?
- Was there an HTTP retry after network failure or two concurrent requests?
- Was the family already revoked/expired/disabled before the request?
- Which reuse policy does the AS apply, and was the current family revoked?

### 9.1. Illustrative timeline: retry due to lost response

```text
10:00:00.000  Client BFF gửi refresh(RT-A), request_id=req-1.
10:00:00.030  AS commit RT-A consumed, RT-B current, operation=rot-9.
10:00:00.031  AS bắt đầu gửi response chứa RT-B.
10:00:00.040  Connection reset, Client không lưu được RT-B.
10:00:00.180  HTTP retry gửi lại RT-A, request_id=req-2.
10:00:00.190  AS nhìn RT-A CONSUMED, ghi reuse event.
```

This **could** be a network failure, yet the AS cannot safely infer req-2 is the legitimate Client merely because it arrived quickly from the same IP. Under strict rotation policy, the second request can be rejected and trigger family revocation.

### 9.2. Illustrative timeline: attacker races refresh

```text
10:00:00.000  Client thật gửi RT-A.
10:00:00.030  AS commit RT-A -> RT-B.
10:00:00.050  Attacker có bản sao RT-A gửi tới AS.
10:00:00.060  AS phát hiện RT-A đã consumed.
```

Observing **same token, tight timing** barely distinguishes the two timelines. Look at evidence from cryptographic sender binding (if any), routes, audits, Client SDKs, request/response IDs, key proofs, and token exposure indicators.

### 9.3. Conclusions never to jump to

- "Two uses of RT-A 100 ms apart, definitely a retry."
- "Two different IPs, definitely an attacker."
- "Same Client secret, definitely the same process."
- "AS returned `invalid_grant`, definitely detected replay."
- "Token is revoked, definitely no API accepted it earlier."

Each statement skips one or more conditions that must be proven with real data.

## 10. Verifying consumption counts via state versions and transactions

**Stronger signal than timestamps:** With rotation, an authoritative token family should permit only **one valid transition** from a generation.

Example investigation data:

| Field | Illustrative value |
|---|---|
| Family | `family-42` |
| Old token generation | `7` |
| Consumed operation | `rotation-op-84` |
| Successor generation | `8` |
| State version before/after | `18 → 19` |
| Committed at | `2026-12-05T03:00:00Z` |
| Duplicate request | `req-7a2d` |
| Duplicate request outcome | `REJECTED_REUSE` |
| Family revoked? | `true/false` per policy |

### 10.1. Two valid successors is a critical bug

If the same `RT-A` led to two committed successors `RT-B1` and `RT-B2`, this is not just "replay detected." It may be an AS **atomicity/consistency bug**:

```text
Node 1: reads RT-A CURRENT
Node 2: reads RT-A CURRENT
Node 1: commits successor RT-B1
Node 2: commits successor RT-B2
```

**Remediation:** inspect transactions/CAS, read replicas, failover fencing, lock semantics, and family records. Never fix by lengthening grace periods or letting both successors stay active.

### 10.2. Forensic state classification pseudocode

```text
function classifyRefreshAttempt(event, familyState):
    if familyState unavailable:
        return INDETERMINATE

    if event.clientOrSenderBindingFailed:
        return AUTHENTICATION_OR_BINDING_FAILURE

    if event.tokenGeneration == familyState.currentGeneration
       and authoritativeCASWon(event.operationId):
        return FIRST_VALID_ROTATION

    if event.tokenGeneration < familyState.currentGeneration
       or event.tokenWasConsumed:
        return REUSED_CONSUMED_TOKEN_NEEDS_TRIAGE

    if familyState.revoked or familyState.expired:
        return REVOKED_OR_EXPIRED_GRANT

    return STATE_ANOMALY_NEEDS_INVESTIGATION
```

The pseudocode only **classifies the event**. An old token is not guaranteed to be used by an attacker; yet it must never be silently re-accepted as current.

## 11. Distinguishing concurrency bugs, HTTP retries, and compromise

A concrete investigation table:

| Indicator | Could be bug/retry | Could be compromise | Verification action |
|---|---|---|---|
| Two requests within 50 ms | Two BFF pods refreshing same session. | Attacker automating right around legit refresh. | Shared lock/CAS logs, operation IDs, sender proofs. |
| Same IP | Same NAT/load balancer. | Attacker on same network or using proxy. | Trusted proxy chain, cryptographic evidence. |
| Fast IP switch | Mobile roaming/VPN. | Token copied to another machine. | Client device/auth context, geo reliability, DPoP/mTLS. |
| Same User-Agent | Shared SDK, multiple pods. | Forged User-Agent. | Client build, process traces, sender key. |
| Timeout before reuse | Retry from lost response. | Attacker intentionally firing after one success. | AS commit timestamp + Client logs. |
| Reuse spikes only after deploy | Broken single-flight or new SDK retry. | Vulnerability in release leaking tokens. | Diff behavior by version, security review. |
| Reuse across many families/tenants | Shared auth system bug. | Credential stuffing/mass token theft. | Scope by issuer/Client, audit, affected resources. |
| API access outside audience/tenant | Misconfigured client routing. | Token substitution or leak. | RS auth decisions, audience, policy, backend traces. |

**Never conclude from a single row.** Combine evidence of differing reliability to form hypotheses, try to falsify them, and record confidence levels explicitly.

### 11.1. What to ask the Client team?

- Does the SDK automatically retry `POST /token`?
- Is there a **single-flight** mechanism for refreshes?
- Do multiple tabs, web workers, mobile background tasks, or BFF replicas share a session?
- Are token pairs saved **atomically** with generation/CAS?
- Do any requests use the old token after receiving a successor?
- Is there "response received, persisted" telemetry or only "HTTP sent" logs?
- Did the Client suffer clock bugs, retry queues, or offline sync issues?

A lost response after commit may be **unrecoverable safely**, especially for Bearer refresh tokens lacking strong same-operation proofs. Reauthorization may be the right option.

## 12. Investigating DPoP proof replay

**DPoP** (RFC 9449) lets Clients prove key possession via a JWT proof bound to an HTTP request. A DPoP proof differs from an access token and refresh token; RS/AS must validate every proof per profile.

Example **illustrative DPoP proof payload without a valid signature**:

```json
{
  "jti": "proof-unique-7b",
  "htm": "GET",
  "htu": "https://tasks-api.example.com/v1/tasks",
  "iat": 1796449200,
  "ath": "example-hash-of-access-token"
}
```

AS/RS must also verify header `typ=dpop+jwt`, valid signature and JWK, acceptance timestamps, `htu`/`htm`, nonce when required, `ath` at the RS for access tokens, and token key binding (`cnf.jkt` or profile mechanism). Payloads must never be trusted solely because `jti` is present.

### 12.1. What should the replay cache be based on?

A system must block **the same DPoP proof** from being reused while the proof remains acceptable. Replay identifiers can tie to:

- Verified key thumbprint (`jkt`) or equivalent trusted key ID.
- Proof `jti`, with proper namespacing.
- AS/RS domain or endpoint per policy, preventing reuse across contexts.
- Proof acceptance expiration from `iat`/nonce and policy.
- Results of signature, method/URI/token binding checks.

**Storing global `jti` alone without context can cause false positives** if multiple Clients accidentally pick the same identifier. Conversely, overly narrow namespacing (e.g., per-replica L1 caches) can miss cross-node replays.

### 12.2. Is the same access token with a new DPoP proof a replay?

Not by default. A Client can call multiple API requests using the **same DPoP-bound access token**, provided each HTTP request carries a **valid, policy-fresh proof**, bound to method/URI and `ath`.

```text
GET /tasks với AT-X + DPoP proof jti=P1 -> có thể hợp lệ
GET /projects với AT-X + DPoP proof jti=P2 -> có thể hợp lệ
GET /tasks với AT-X + DPoP proof jti=P1 lặp lại -> proof replay đáng nghi
```

**Never set a rule "access token AT-X may only be used once"** in a DPoP system. What needs replay prevention here is the proof (and sender binding), not every use of the access token.

### 12.3. Investigating nonces and clocks

If the AS/RS requires a DPoP nonce, the Client must respond to challenges per profile. A request rejected with `use_dpop_nonce` is not necessarily a replay; the proof may simply lack a nonce or hold a rotated nonce.

When investigating:

- Did the proof match `htm`, `htu` for the endpoint verified by the server?
- Was `iat` within the allowed window?
- Was `jti` reused within the same replay policy domain?
- Did `ath` match the access token sent to the RS?
- Did the nonce originate from the server and right verification domain?
- Did the proof's key thumbprint match the token binding?
- Did the AS/RS synchronize replay state across nodes/regions?

Never expose raw proof JWTs, private keys, or raw tokens in dashboards.

## 13. DPoP proof replay and HTTP retries

An HTTP client automatically resending **the exact same request with the old DPoP proof** after a timeout can be rejected because proof `jti` was already processed by RS/AS. This may be an **SDK retry implementation bug**, not necessarily compromise.

To retry a permitted request, the Client must typically generate a **fresh proof with a new `jti`** and valid method/URI/token/nonce claims per profile, while still checking **business idempotency** to avoid repeating `POST` side effects.

Example:

```text
Request 1:
  POST /payments, AT-X, DPoP proof jti=P1
  RS xác minh và bắt đầu payment

Request 2 (network retry):
  POST /payments, AT-X, DPoP proof jti=P1 -> proof replay
  hoặc proof jti=P2 -> DPoP có thể hợp lệ,
                         nhưng payment business operation
                         vẫn phải có idempotency riêng
```

**DPoP proof anti-replay does not replace idempotency for financial operations.** A fresh protocol-valid proof does not mean two payments with the same payload should execute twice.

## 14. Investigating authorization-code reuse

The Authorization Code Grant per RFC 6749 uses **short-lived, single-exchange authorization codes**. If a code is used more than once, the AS must reject; per the standard mechanism, upon detecting code reuse the AS must reject the request and **should revoke tokens already issued based on that code when possible**.

Example:

```text
T0  Browser hoàn thành /authorize, nhận code=C1.
T1  Client gửi code=C1 + code_verifier tới /token.
T2  AS xác minh, commit code consumed, phát token.
T3  Client/proxy retry code=C1.
T4  AS nhận thấy C1 đã consumed -> invalid_grant.
```

### 14.1. Common causes

- Callback page processed twice due to frontend lifecycle/routing.
- HTTP POST retry after a lost response.
- Two browser tabs handling the same redirect URL.
- An attacker stealing the authorization code and racing to exchange it.
- Wrong `redirect_uri`, Client, or PKCE `code_verifier` binding causing errors resembling reuse.

### 14.2. Evidence to examine

- Code fingerprint, Client ID, redirect URI identity, authorization transaction ID.
- PKCE `S256` binding verified by AS (never log raw verifier).
- Code generation, consumed transaction/version, and count of successor tokens.
- Request IDs of the first redemption and subsequent attempts.
- Timestamps, session, proof/binding, issuer/tenant.
- Were tokens actually issued after a valid redemption?

**Do not confuse generic `invalid_grant` with confirmed code replay**: it can also stem from expired codes, wrong Client/redirect URI, invalid refresh tokens, or other policies.

## 15. Investigating JWT client assertion replay

A confidential Client can use a **JWT client assertion** to authenticate at the token endpoint (e.g., per RFC 7523). Assertions typically contain `iss`, `sub`, `aud`, `exp`, and optionally `iat`/`jti` per profile.

An illustrative payload:

```json
{
  "iss": "report-worker",
  "sub": "report-worker",
  "aud": "https://auth.example.com/oauth2/token",
  "exp": 1796449260,
  "iat": 1796449200,
  "jti": "assertion-event-123"
}
```

**Never trust assertions without verifying signature/issuer/Client key/claims.** When the AS enforces a `jti` replay policy, re-presenting the same assertion/`jti` can be rejected within the required window.

### 15.1. Errors to distinguish

| Indicator | Likelihood |
|---|---|
| Invalid JWT signature | Not proven replay; could be wrong key or forgery attempt. |
| `aud` points to staging, production request | Wrong assertion audience. |
| Expired `exp` or implausible `iat` | Timing/clock skew error or reused old assertion. |
| Duplicate `jti` in replay ledger | Sign of assertion reuse per policy. |
| Client repeatedly sends same short-lived assertion | SDK caches assertion instead of re-signing, or attacker replay. |
| Multi-node AS with per-node in-memory ledger | Can miss same-assertion replay across nodes. |

Not all providers enforce identical `jti` policies. Compare against actual profile, Client registration, accepted algorithms, and replay windows before concluding.

## 16. Investigating stolen bearer access tokens

With **Bearer access tokens**, anyone holding the token can try using it as long as the RS accepts it. Opaque tokens are strings that do not self-disclose claims, yet if exposed they can still be used as credentials.

**However, multiple requests using the same bearer token do not themselves prove theft/replay.** Inspect:

1. Which Client/subject did the AS issue the token to, and what are `aud` and `scope`?
2. Did the RS actually **allow** requests or merely log rejected attempts?
3. Did requests come from two contexts unexplainable by NAT/VPN/multi-region?
4. Are there signs of intrusion into the session/device/Client credentials/storage?
5. Has the token expired or been revoked? Was an RS cache still valid?
6. Which API actions actually ran, and which data/objects were accessed?
7. Was there privilege escalation, token substitution, or tenant access beyond the grant?

### 16.1. What does introspection clarify?

The RS can send the token to the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <rs-introspection-credential>
Content-Type: application/x-www-form-urlencoded

token=opq_access_example&token_type_hint=access_token
```

The AS may respond:

```json
{
  "active": true,
  "client_id": "tasks-web",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "exp": 1893456000
}
```

This response indicates **the AS currently accepts the token** and returns RS-permitted metadata, **not that the RS caller is the legitimate Client** in a Bearer-only model. An attacker holding the token can present it too. Sender constraints or other context are needed to assess presenter identity.

### 16.2. Wrong audience and scope

If a token with `aud=tasks-api` is sent to the Billing API, Billing must reject for wrong audience, regardless of `active=true` at the AS. If scope is only `tasks:read` yet the request deletes a task, the RS rejects for insufficient scope/data permissions.

These errors are vital investigative clues, yet **a wrong-audience request can be a Client routing bug**; never assume compromise automatically.

## 17. Cross-checking RS introspection caches during investigation

The RS may cache introspection results to reduce AS load. This creates an interval where a revoked token can still be accepted by the RS if a positive cache remains valid per policy.

### 17.1. Illustrative timeline

```text
10:00:00 RS introspect token T, nhận active=true.
10:00:00 RS cache metadata trong 10 giây.
10:00:04 Security admin revoke T ở AS.
10:00:05 RS nhận request chứa T, sử dụng cache còn hạn.
10:00:10 Cache hết hạn, RS introspect lại -> active=false.
```

A log showing "RS allowed token after revocation timestamp" can be **cache revocation lag**, not necessarily that the AS forgot to revoke. Yet if policy commits to blocking within at most 2 seconds, the behavior at 10:00:05 can be a **security SLO breach**, even if the cache followed its old configured TTL.

### 17.2. Three timestamps to compare

- **AS authoritative revoke committed at**.
- **RS cache valid until**.
- **RS authorization decision at**.

Also check token expiration, AS token-store caches, invalidation events, and which RS received the route. Never see a revoke timestamp in a UI and assume every node received revocation instantaneously.

### 17.3. Introspection errors are not proof of replay

- HTTP 200, `{"active":false}`: AS does not accept the token; could be revocation, `exp`, unknown, or policy.
- HTTP 401/403 from AS to RS introspection client: invalid RS credentials/authorization, **not a proven inactive token**.
- Timeout/5xx/TLS error: **INDETERMINATE**, should not be recorded as verified `active=false`.
- HTTP 200 `active=true`: RS must still check audience, scope, expiration, and object permissions.

When valid evidence and valid caches are absent, the RS **fails closed**, never letting requests through "because replay investigation is ongoing."

## 18. Analyzing the relationship between replay and revocation

A token suspected of replay is not necessarily revoked yet; a revoked token was not necessarily replayed.

| Event | Interpretation |
|---|---|
| `refresh_reuse_detected` | AS observed a consumed refresh token being re-presented. |
| `family_revocation_committed` | AS recorded that the family can no longer refresh per policy. |
| `access_token_revoked` | Status of a specific access token changed. |
| `introspection_active_false` | RS received verdict that the token is inactive. |
| `rs_request_rejected` | API actually rejected the request. |
| `rs_request_allowed_after_revoke` | Compare cache deadline, SLO, and commit timestamp. |
| `new_access_token_issued_after_family_revoke` | Potential severe race/consistency bug if based on a revoked family. |

### 18.1. Containing at the appropriate scope

- **One leaked access token:** revoke the token, evaluate the refresh token/grant, and stop new copying.
- **Rotated refresh token reused:** apply **family revocation** per policy; inspect still-live access tokens.
- **Client secret/private key compromised:** disable/rotate Client credentials, inspect Client tokens/grants.
- **DPoP key compromised:** handle key binding and related tokens, not just deleting one proof `jti`.
- **Device/user session hijacked:** revoke session/family, require reauthentication, audit API impact.
- **Infrastructure race bug:** stop unintended successor issuance, fix atomic state, inspect any impacted families.

**Do not auto-revoke an entire tenant** over one family's duplicate request unless evidence/threat policy requires broad action. Conversely, never revoke only the access token if the refresh grant leaked and the attacker can mint new tokens.

### 18.2. Admin-initiated revocation and audit

Admin management APIs must check role/tenant/target/approvals. RFC 7009 defines the **Client-facing OAuth token revocation endpoint**, not a universal full-privilege admin API. Investigations should use `operation_id` and revocation audits, distinguishing **COMMITTED** from **EFFECTIVE_AT_RS**.

## 19. How grace periods can mask replay signals

Some ASs use a **grace period** to handle duplicate refresh requests right around rotation. Grace periods are a **product choice**, with no "standard OAuth W seconds" applicable to every AS.

Suppose:

```text
10:00:00 RT-A consumed -> RT-B current.
10:00:01 request mang RT-A xuất hiện.
10:00:02 request mang RT-A xuất hiện lần nữa.
```

If a system treats every consumed RT within 5 seconds as a "normal retry," it can **miss evidence that an attacker holds RT-A**. If it returns RT-B to any request presenting RT-A, the system can **disclose the successor** to whoever holds the old token.

### 19.1. When investigating an event inside a grace window

- Is policy strict, evidenced idempotent-retry, or overlap reuse?
- Is grace measured from **authoritative commit** or request clock?
- Is there genuine cryptographic same-operation/sender proof or only IP/`Idempotency-Key`?
- Did the AS create **multiple successors** from RT-A?
- Did the system return a new refresh token to an insufficiently authorized request?
- Do revocation/absolute/idle expirations **override grace**?
- Are security events during grace logged/classified?
- Does the policy still satisfy the applicable profile's replay-detection requirements (especially RFC 9700 for public Clients)?

**`Idempotency-Key` is not a credential.** An attacker knowing RT-A and a request ID/key can try faking a retry. Never use a key or IP as the sole condition for returning successor RT-B.

## 20. Building an accurate timeline when logs arrive from multiple nodes

An incident can span AS nodes A/B, primary/replica databases, Redis caches, gateways, and multi-region RSs. Log timestamps alone cannot prove ordering.

### 20.1. Integrated example

| UTC (illustrative) | Source | Event | Version |
|---|---|---|---|
| 03:00:00.000 | Client | Sends refresh RT-A | Client storage v=10 |
| 03:00:00.020 | AS node A | Receives request 1 | Family v=6 |
| 03:00:00.040 | DB primary | Commits RT-A → RT-B | Family v=7 |
| 03:00:00.060 | Gateway | Upstream connection reset | Request 1 |
| 03:00:00.080 | Client | Retries RT-A | Storage still v=10 |
| 03:00:00.100 | AS node B | Receives request 2 | Replica still v=6 |
| 03:00:00.120 | DB primary | CAS conflict | Family v=7 |
| 03:00:00.125 | AS node B | `invalid_grant`, reuse candidate | No 2nd successor |

A transaction CAS conflict can be the **correct** protective behavior under contention. If node B issued RT-C even though primary already held v=7, that is a suspected **double consumption** requiring urgent investigation.

### 20.2. How to reconcile events

1. Normalize timestamps to UTC and retain per-node clock-offset estimates if available.
2. Use request ID/trace ID to link hops; never trust every Client-asserted ID.
3. Use **family ID + generation + operation ID** to link refresh transitions.
4. Use **DB commit order/state version** to decide which transition won.
5. Add AS/RS cache fetched-at and valid-until to explain stale decisions.
6. Note unobservable gaps; never assume "no log" means "no request."
7. Separate **observed, inferred, unverified** columns in conclusions.

### 20.3. Clock skew and time precision

- Epoch seconds vs milliseconds can distort order by a thousandfold.
- DPoP/client assertion `iat` must be checked against the verifier's **leeway policy**, not trusting Client clocks blindly.
- NTP synchronization does not guarantee zero skew on every event.
- Event queues may log receipt later than event occurrence.
- Replica commit-visible time can differ from authoritative commit.

## 21. Investigative queries: SQL examples for family reuse

The following queries use a **simulated internal audit schema**, not production commands or an OAuth standard.

Assuming table:

```text
security_events(
  observed_at, event_type, issuer_id, tenant_id,
  client_id, family_id, token_generation,
  request_id, operation_id, sender_key_id,
  outcome, source_node
)
```

### 21.1. Find families with multiple reused refresh attempts

```sql
SELECT
    issuer_id,
    tenant_id,
    client_id,
    family_id,
    COUNT(*) AS reuse_events,
    MIN(observed_at) AS first_seen,
    MAX(observed_at) AS last_seen
FROM security_events
WHERE event_type = 'oauth.refresh.reuse_detected'
  AND observed_at >= :window_start
  AND observed_at < :window_end
GROUP BY issuer_id, tenant_id, client_id, family_id
HAVING COUNT(*) >= :threshold;
```

`threshold` is tuned to system data. **A single event** can also be critical if it hits a sensitive Client; never set a high threshold that ignores single reuses.

### 21.2. Find requests near rotation time

```sql
SELECT
    e.observed_at,
    e.event_type,
    e.request_id,
    e.operation_id,
    e.token_generation,
    e.sender_key_id,
    e.outcome,
    e.source_node
FROM security_events e
WHERE e.issuer_id = :trusted_issuer
  AND e.tenant_id = :authorized_tenant
  AND e.family_id = :target_family
  AND e.observed_at BETWEEN :start_time AND :end_time
ORDER BY e.observed_at, e.operation_id;
```

Sorting by `observed_at` is **not enough** to confirm commit order. Cross-check DB transactions/versions. Restrict audit query access so operators cannot inspect another tenant's families.

### 21.3. Find multiple successors on the same generation

```sql
SELECT
    family_id,
    consumed_generation,
    COUNT(DISTINCT successor_generation_id) AS successors
FROM rotation_commits
WHERE committed_at >= :window_start
  AND committed_at < :window_end
GROUP BY family_id, consumed_generation
HAVING COUNT(DISTINCT successor_generation_id) > 1;
```

This is a high-priority indicator: **one token generation spawned more than one successor**, violating one-time semantics. Verify audit accuracy and transaction linkage before concluding a bug.

## 22. Replay detection: which rule fits which token type?

| Type | Meaningful detection rule | False positives to watch |
|---|---|---|
| Rotated refresh token | Consumed token re-presented; multiple successors/one generation. | Client concurrent requests, lost responses, network retries. |
| Authorization code | Consumed code redeemed again. | Callback double-submit, token endpoint retry. |
| DPoP proof | Same proof identifier per key/context inside acceptance window. | SDK retrying same proof, wrong cache partition, ultra-rare `jti` collision requiring clear profile. |
| JWT client assertion | Reused assertion/JTI per AS policy. | Library caching assertion, clock skew, multiple instances with buggy key/`jti` logic. |
| Bearer access token | Suspicious sender context shift, wrong audience, post-revoke access, behavioral anomaly. | NAT/VPN, microservices sharing authorized token, valid RS caching. |
| mTLS-bound access token | Token presented without matching cert binding. | Misconfigured reverse proxy, unsynced certificate rotation. |

### 22.1. Rule never to use

```text
ALERT if count(requests with same access_token) > 1
```

This rule is wrong for nearly all bearer access tokens legitimately reused multiple times.

### 22.2. Better rule for refresh token rotation

```text
IF refresh_attempt.token_digest belongs to CONSUMED record
   AND authoritative family state confirms successor commit
THEN emit reuse_suspected event
     apply AS replay policy
     correlate client/proxy/network signals for investigation
```

**AS policy can revoke the family immediately** before human investigation finishes. Logging `suspected` avoids falsely claiming an attacker was proven, rather than telling the AS to delay protecting the token.

### 22.3. Better rule for DPoP

```text
IF DPoP proof signature and binding verify
   AND replay_key(key_thumbprint, proof_jti, verifier_context)
       already observed within proof acceptance interval
THEN reject proof and emit dpop_replay_detected
```

The replay store needs **atomic insert-if-absent** per trust domain and TTL covering the acceptance window, including policy time skew. If cached only per AS/RS node, an attacker can replay the proof to another node.

## 23. Where is anti-replay state and consistency needed?

Some checks can run locally (e.g., signature verification), yet **detecting a previously used proof** requires state or dedicated security binding.

### 23.1. Refresh token

The AS needs authoritative **current/consumed generations** and transactions/CAS. Stale Redis `active=true` metadata caches must never authorize rotating again.

### 23.2. DPoP proof

The AS/RS needs replay identifiers stored per policy. With multiple instances, ensure **the same proof is never accepted on two nodes** due to a check-then-set race:

```text
SAI:
    if not cache.contains(key):
        cache.set(key)
        accept

ĐÚNG VỀ NGUYÊN TẮC:
    inserted = atomicSetIfAbsent(key, expiresAt)
    if inserted and all cryptographic/claim checks passed:
        accept
    else:
        reject replay or invalid proof
```

**Caution:** the second block is conceptual; choosing the order of verifying before recording replay keys, handling pending verifications, and backend errors must be designed to avoid DoS/cache poisoning and false accepts. Never write millions of replay keys blindly for proofs lacking valid signatures.

### 23.3. Client assertions and authorization codes

If the AS enforces `jti` replay prevention, the replay ledger must synchronize adequately across token endpoint nodes. Authorization codes must be **consumed atomically**; a short code TTL does not replace single-use binding.

### 23.4. Infrastructure failures must fail closed

If a mandatory anti-replay store is unavailable, the verifier must not accept old proofs via "temporarily skip replay check to preserve uptime." Fail closed with service errors plus rate limiting/HA. Never confuse a store error with proof that the caller is an attacker.

## 24. Bounding impact and containment by evidence

An investigation can track statuses:

| Status | Meaning | Action |
|---|---|---|
| **SUSPECTED** | Signal violates policy yet bug vs attacker is unresolved. | Preserve evidence, apply needed protective policy. |
| **CONFIRMED_PROTOCOL_REUSE** | Proven a consumed token/proof/code was re-presented. | Execute AS replay response, investigate source. |
| **LIKELY_COMPROMISE** | Trusted sender/credential/behavioral evidence shows token takeover. | Revoke proper family/grant/Client, rotate keys, audit data. |
| **CLIENT_OR_INFRA_BUG** | Analysis shows concurrency/retry/stale race is primary cause. | Fix bug, keep AS one-time semantics; assist logged-out users. |
| **INSUFFICIENT_EVIDENCE** | Missing audit/clock/state to conclude. | Document gap and improve telemetry; neither exonerate nor assert hack. |
| **CONTAINED** | Associated access blocked per measurable criteria. | Verify SLO, recovery, and postmortem. |

### 24.1. Revocation scope

- **One refresh family:** usually fits when a reused RT belonging to that family is detected.
- **One user session/device:** fits lost devices with clear bindings.
- **Entire grant/subject:** when an account is compromised or token scope cannot be bounded.
- **One OAuth Client:** when an integration's client secret/private key or token storage is compromised.
- **One issuer/tenant:** only when evidence/incident demands broad scope, with approvals and impact assessment.

Never limit incident response to **just the token seen in logs** if an attacker still holds a refresh token or Client credentials able to mint new tokens.

### 24.2. Verifying enforcement after containment

After revoking/disabling, verify:

1. AS authoritative state committed the right family/grant/token/Client.
2. Token endpoint no longer issues successors on revoked/consumed refresh tokens.
3. Fresh introspection returns `active=false` for cascaded access tokens per policy.
4. Real RSs/APIs reject that token within the revocation SLO, even through caches/gateways.
5. Out-of-scope tokens remain unaffected unexpectedly.
6. No new access tokens were issued after the revoke boundary due to races or stale replicas.

## 25. Case study A: "Replay storm" from a BFF update

### 25.1. Context

The system has:

- AS: `https://auth.example.com`.
- Tasks API: `https://tasks-api.example.com`.
- Web BFF Client: `tasks-web-bff` (confidential Client).
- Access token: opaque, 5-minute TTL.
- Refresh token: one-time rotation, 30-day family lifetime.
- BFF runs multiple replicas sharing a session store.

After deploying a new BFF release, the AS suddenly logs many `refresh_reuse_detected` events.

### 25.2. Initial trace

```text
10:00:00.000  BFF-1 đọc RT-A từ session cache.
10:00:00.001  BFF-2 cũng đọc RT-A.
10:00:00.020  BFF-1 refresh RT-A.
10:00:00.040  AS commit RT-A -> RT-B.
10:00:00.045  BFF-2 gửi RT-A.
10:00:00.050  AS từ chối consumed RT-A, audit reuse.
```

### 25.3. Analysis

- Both requests share user session and Client ID.
- New BFF version just altered retry/coordination logic.
- In the database, **only one successor** committed.
- No independent evidence of credential leak was found.
- Families across many users were impacted immediately post-deploy.

**Conditional conclusion:** high likelihood of a **Client concurrency bug**, though the reuse event is still real at the protocol level. Never fix this by letting RT-A exchange multiple times.

### 25.4. Remediation

- Restore/fix **distributed single-flight** per session/family.
- Shared token storage uses CAS/generations so RT-B cannot be overwritten by RT-A.
- Configure HTTP retries never to resend `POST /token` indefinitely.
- Keep AS atomic rotation and reuse policy; provide reauthorization flows for revoked families.
- Test two BFF replicas concurrently and verify audit reuse rate returns to baseline.

## 26. Case study B: refresh token leaked on a mobile device

### 26.1. Context

A mobile app has family `F-mobile-77` and RT-A. The normal user refreshes RT-A → RT-B. Seconds later the AS logs a request using RT-A from an unusual context.

### 26.2. Evidence

- AS authoritative state confirms RT-A was already consumed.
- Second request carries RT-A's fingerprint, **not** another token.
- Sender context lacks proof binding since the product uses bearer RTs.
- Mobile SDK logged no retry request and no matching network failure.
- Signs exist of token exposure on the device in another incident; yet reliability of that source needs checking.
- Several API requests using associated access tokens from the unusual context were allowed by the RS.

### 26.3. Classification and response

Likelihood of compromise is higher than Case A. The AS should enforce reuse policy; the security team can:

- Revoke the mobile family and related access tokens per policy.
- Require user re-authentication and inspect other sessions.
- Audit affected data/API actions.
- Fix storage to protect refresh tokens in Keychain/Keystore or an appropriate architecture.
- Consider sender-constrained refresh tokens/DPoP per AS and Client support.
- Check for token copies in logs/backups/crash reports.

**Never assert a strange IP as sole proof.** Base decisions on combined evidence: state, Client telemetry, proof bindings, API activity, and leak events.

## 27. Case study C: DPoP replay across two RS nodes

### 27.1. Context

Tasks API requires DPoP-bound access tokens. The gateway round-robins across two RS instances.

```text
Request A:
  token = AT-X
  DPoP proof = P1, jti=J1, key thumbprint=K1
  node = RS-1

Request B:
  token = AT-X
  DPoP proof = P1, jti=J1, key thumbprint=K1
  node = RS-2
```

If RS-1 and RS-2 store replay caches **only in separate local memory**, both can see `J1` as new and accept the proof.

### 27.2. Investigation

- Is the proof signature valid?
- Did `ath` match AT-X and token `cnf.jkt` match K1?
- Were `htm`/`htu`/`iat`/nonce valid?
- Was it the exact same byte-for-byte proof JWT or just duplicate `jti`?
- Was replay state **shared/atomic** across RS nodes?
- Were `decision=ACCEPTED` logs on both nodes inside the acceptance window?

### 27.3. Remediation

- Use replay key namespaces scoped to key thumbprint/verifier context.
- Atomic insert-if-absent on an appropriate replay store, with TTL covering the window.
- Define fail closed when the store is unavailable.
- Verify Client SDK generates fresh proofs on retries.
- Test concurrent requests hitting two nodes.

**Do not ban valid reuse of AT-X**. Only the exact out-of-policy proof replay is what must be blocked.

## 28. Case study D: "Token still works after revoke" due to caching

### 28.1. Context

Security admin revokes access token T at the AS. Tasks RS has a 10-second positive introspection cache TTL.

```text
10:00:00  RS introspect T -> active=true, cache valid_until 10:00:10.
10:00:04  AS commit revoke T.
10:00:06  RS nhận request với T, cache vẫn active=true.
10:00:10  RS introspect lại -> active=false.
```

### 28.2. Conclusion

Investigation verifies **the post-revoke request was accepted within the cache window**. This does not itself prove attacker token replay, yet is a **revocation effectiveness** issue to measure against SLOs.

- If the product committed to blocking within 2 seconds, this is a security SLO incident.
- If policy permits up to 10-second caching and never promised instant blocking, the system operated within accepted limits—yet post-incident risk review is still warranted.
- If requests originated from a compromised sender, both **token theft + revocation lag** occurred together.

### 28.3. Countermeasures

Cap RS/AS positive cache TTLs, add event invalidation, versions/epochs, or online checks for sensitive APIs. Never replace token expiration with "adding a grace period" to resolve this issue.

## 29. Difference between attacker replay and legitimate request behavior

A guide table for conclusions:

| Observation | Automatically proves attack replay? | Additional checks |
|---|---|---|
| Same bearer access token calls 100 API requests | **No**. | Actions, sender context, scope/audience, and policy. |
| Already-consumed refresh token reappears | Proves **protocol reuse**, not necessarily attacker. | Client retry history, response loss, sender binding, family state. |
| Same DPoP proof `jti` reused | Stronger: proof reuse per policy. | Signature, key, context, replay-store consistency, Client retries. |
| `invalid_grant` from AS | **No**. | Expired/revoked grant/code/RT, Client binding, race. |
| `401 invalid_token` at RS | **No**. | Expired, wrong audience, revoked, malformed, and introspection results. |
| Access token used after AS revoke | **Not automatically**. | RS cache, propagation, request start/finish, and SLO. |
| Token from another country's IP | **No**. | VPN, roaming, proxy, cryptographic binding, Client telemetry. |
| Two successors for one consumed RT | Severe state bug; potentially attacker-exploited. | Authoritative commits/CAS/replicas/failover. |
| DPoP token presented lacking matching key proof | Sign of binding failure. | Credential/proof extraction, proxy handling, exploit attempt. |
| An authorization code redeemed a 2nd time | Violates one-time usage; not necessarily attacker. | Callback duplication, timeout/retry, PKCE, and token issuance. |

Avoid concluding "no replay detected = no token leak." With non-sender-bound bearer access tokens, an attacker using a token once can be hard to tell apart from a legitimate request.

## 30. Common investigation mistakes

| Mistake | Why it is dangerous | Right practice |
|---|---|---|
| Treating every access token reappearance as replay. | Triggers massive false positives. | Classify token/proof/grant semantics first. |
| Writing raw tokens into logs to correlate requests. | Turns logs into an exposable bearer credential vault. | HMAC fingerprints and permissioned audits. |
| Trusting IP/User-Agent completely. | NAT, VPNs, proxies, spoofing. | Use cryptographic and state evidence. |
| Skipping AS authoritative commit checks. | Confuses pre-commit retries with post-commit reuse. | Look up versions/transaction IDs. |
| Equating `invalid_grant` = refresh-token replay. | Many other causes exist. | Cross-check AS error reasons/audits. |
| Reading only RS logs. | Misses refresh rotation and token issuance. | Combine AS/RS/Client/proxy sources. |
| Ignoring AS/RS cache TTLs. | Misdiagnoses failed revocations or instant attackers. | Compare `cache_valid_until` and SLOs. |
| Keeping per-node anti-replay stores. | Proofs accepted on other nodes. | Shared/consistent replay ledger and atomic inserts. |
| Deleting consumed state right after refresh. | Loses reuse evidence; can recreate reuse rights. | Keep lineage/tombstones per lifetime/policy. |
| Re-issuing RT successors whenever anyone knows old RT. | Hands new credentials to attackers. | Strict rotation or strongly evidenced recovery. |
| Auto-opening grace periods when errors spike. | Hides replay and widens risk windows. | Fix Client coordination, review threat model. |
| Revoking all tenants over one Client bug. | Causes needless outages. | Triage, choose blast radius from evidence. |
| Revoking only access tokens when refresh token leaks. | Attacker requests new access tokens. | Revoke family/grant and related credentials. |
| Relying on Client-supplied timestamps. | Can be forged/skewed. | Trusted server commit order and UTC time. |
| Cache miss => token inactive or active. | Wrong conclusion during outages. | Read authoritative source; fail closed when unverifiable. |
| Reporting "all APIs blocked" after admin HTTP 200. | RS caches may still be active. | Measure AS commit → RS rejection against SLO. |
| Conflating replay with business duplicates. | Can double-pay despite valid fresh proofs. | Independent business idempotency. |

## 31. Test matrix for replay investigation systems

Tests must verify **accurate event classification, sufficient evidence retention, and proper permission enforcement**, not just HTTP status codes.

| # | Scenario | Expectation |
|---|---|---|
| 1 | Same bearer access token used for two valid GETs. | No replay alert emitted merely for duplicate token. |
| 2 | Bearer access token accesses wrong audience. | RS rejects, logs audience violation; does not infer theft. |
| 3 | Bearer access token lacks scope. | `403 insufficient_scope`, not confused with refresh reuse. |
| 4 | Expired opaque access token. | RS rejects `invalid_token`, not treated as proof replay. |
| 5 | RT-A refreshes once. | One authoritative commit RT-A → RT-B. |
| 6 | RT-A re-presented after commit. | Emits reuse event, handles per policy. |
| 7 | Two concurrent refreshes on one AS node. | One transition wins; no second successor. |
| 8 | Two concurrent refreshes on two AS nodes. | CAS/transaction blocks double-consumption. |
| 9 | RT-A retried after response loss. | Clearly records ambiguous commit; neither assumes attacker nor blindly returns RT-B. |
| 10 | RT-A from another sender presented post-commit. | Attaches sender evidence, handles reuse policy. |
| 11 | New Client version triggers retry storm. | Dashboard reveals deploy correlation; AS keeps policy. |
| 12 | Refresher uses RT-B after old token consumed. | Succeeds if grant/time/Client remain valid. |
| 13 | RT-A inside grace yet family revoked. | Rejected, returns no successor. |
| 14 | RT-A past absolute/idle expiry. | Rejected, not extended by grace. |
| 15 | RT-A with same `Idempotency-Key` replayed. | Key does not replace auth; never leaks RT-B to attacker. |
| 16 | Authorization code validly redeemed once. | Issues right tokens and marks consumed. |
| 17 | Authorization code redeemed a second time. | Rejected; audit and revocation policy per RFC 6749. |
| 18 | Authorization code wrong PKCE verifier. | Rejected; never concludes replay solely from `invalid_grant`. |
| 19 | Valid DPoP proof first use. | Accepted if access token/policy also pass. |
| 20 | Same DPoP proof repeated at same RS node. | Rejects proof replay. |
| 21 | Same DPoP proof repeated across two RS nodes. | Shared/atomic replay ledger blocks. |
| 22 | Same DPoP token yet fresh valid proof `jti`. | Can call API again; token reuse not banned. |
| 23 | DPoP proof wrong `ath`. | Binding rejected, separate failure logged. |
| 24 | DPoP proof wrong `htm`/`htu`. | Rejected, proof not trusted solely for valid signature. |
| 25 | DPoP proof missing nonce when AS requires one. | Applies error/nonce policy, not automatically equated to malicious replay. |
| 26 | DPoP replay store outage. | Fails closed by design; never bypasses replay check. |
| 27 | JWT client assertion invalid signature. | Authentication rejected, reason logged; not treated as `jti` replay. |
| 28 | JWT assertion duplicate `jti` per policy. | Replay detected; no token issued. |
| 29 | Expired JWT assertion. | Rejected by time policy. |
| 30 | mTLS-bound token wrong cert. | Sender binding rejected. |
| 31 | AS introspection returns `active=false`. | RS rejects without inferring detailed cause. |
| 32 | AS introspection HTTP 401 due to wrong RS creds. | RS fails closed, logs dependency auth failure; does not conclude bearer replay. |
| 33 | AS introspection timeout, cache miss. | Fails closed, appropriate service error. |
| 34 | RS caches active after AS revoke. | Measure revocation lag and SLO, not automatically called attack replay. |
| 35 | Stale DB replica restores RT-A current. | CAS/fencing/recovery stops issuing wrong successors. |
| 36 | Backup restored prior to RT consumption. | Does not resurrect tokens due to missing ledger/epoch. |
| 37 | Token fingerprints from two issuers. | Partitioned properly, no mixing trust domains. |
| 38 | Tenant A admin queries Tenant B audits. | Denied by object-level authorization. |
| 39 | Log/metric export. | No raw tokens/secrets/private keys; proper retention. |
| 40 | Incident revokes family. | AS stops refreshing; RS blocks cascaded access tokens within SLO. |
| 41 | Payment retry with fresh DPoP proof. | Checks separate business idempotency; no double charge. |
| 42 | Clock drift across AS nodes. | Investigation relies on commit order/version, not timestamps alone. |
| 43 | Delayed event queue, audits arrive out of order. | Correlation/sequence reconstructs causal ordering. |
| 44 | Surge across multiple families post-deploy. | Detector aids blast-radius and Client-version analysis. |

### 31.1. Concurrent refresh test with barrier

```text
Arrange:
    family F, RT-A CURRENT, generation=7

Task 1:
    attempt refresh(RT-A) at AS node A
    pause before authoritative commit

Task 2:
    attempt refresh(RT-A) at AS node B

Release simultaneously:
    assert exactly one commit for generation 7
    assert no second valid successor from RT-A
    assert losing request records correct security event
    assert audit references commit/operation/version
```

### 31.2. Cross-node DPoP replay test

```text
Arrange:
    valid access token bound to JWK key K1
    DPoP proof P1 with jti J1, correct htm/htu/ath

Send P1 to RS-1
Replay exact P1 to RS-2 within acceptance window

Assert:
    at most one acceptance of proof P1
    replay event identifies verifier context and key fingerprint
    no raw proof or access token written to ordinary logs
```

### 31.3. Revocation lag test

```text
1. AS issues synthetic opaque token T.
2. RS introspects T, caches positive result.
3. AS commits revoke T, records commit timestamp.
4. Replay API requests with T to all relevant RS regions.
5. Measure first point each RS rejects T.
6. Compare against agreed end-to-end revocation SLO.
```

Do not use live production-privileged tokens to run destructive security tests without explicit test scope/authorization.

## 32. Observability and dashboards supporting investigations

| Metric/Signal | Meaning | Notes |
|---|---|---|
| `refresh_reuse_detected_total` | Count of consumed refresh tokens re-presented. | Group by issuer/Client, never label by raw token. |
| `refresh_rotation_cas_conflict_total` | State transition contention. | Spike post-deploy may signal a concurrency bug. |
| `refresh_successor_duplicate_total` | Multiple successors on one generation. | High-priority alert. |
| `authorization_code_reuse_total` | Consumed codes re-presented. | Investigate double callbacks/retries/theft. |
| `dpop_replay_rejected_total` | Rejected proof replays. | By verifier context/key category. |
| `dpop_invalid_binding_total` | `ath`/`cnf.jkt`/method/URI mismatches. | Do not lump everything into replay. |
| `client_assertion_jti_reuse_total` | Client assertions replayed per policy. | Separate from signature/expiry failures. |
| `opaque_introspection_active_false_total` | Tokens not accepted by AS. | Do not assume replay/revocation automatically. |
| `introspection_dependency_error_total` | RS unable to verify due to AS error. | Must fail closed when uncached. |
| `rs_access_after_revoke_total` | Requests accepted after revoke commit. | Measures cache lag, correlation, and SLO. |
| `security_incident_time_to_contain` | Time from detection to containment. | Define start/end milestones clearly. |
| `audit_completeness_ratio` | Share of events with correlation IDs/state versions. | Ensures forensic readiness. |

### 32.1. Priority alerts

- Detecting multiple successors committed from a single consumed refresh token.
- DPoP proof accepted at two nodes within the same replay context.
- Revoked family still minting new access/refresh tokens.
- Revoked token still accepted by RSs past SLO.
- Rising reuse after Client/AS rollout, paired with error reports or mass logouts.
- Multiple issuers/tenants exhibiting abnormally correlated security events.
- Sudden surge in key/cert binding failures.
- Lost audits, unrecoverable event ordering, or logs showing signs of token leaks.

**Never use raw tokens, refresh tokens, or per-request proof `jti` as high-cardinality metric labels**. Detailed forensic identifiers belong in permissioned audit/search systems, not public Prometheus labels.

## 33. Replay incident runbook for operations teams

### Step 1 — Receive and triage alert

Verify token/proof type, endpoint, issuer/tenant, timestamp, and severity. Check whether the alert came from the AS replay detector or an anomaly analytics system.

### Step 2 — Preserve evidence safely

Record incident ID, request/operation IDs, permitted family/subject, token fingerprints, security decisions, timestamps, and source nodes. Avoid pasting raw tokens into tickets.

### Step 3 — Determine source state

Query authoritative token/grant/family state: current, consumed, revoked, expired, version/commit ordering. For DPoP, check the replay ledger; for auth codes, check the consumed ledger.

### Step 4 — Analyze hypotheses

Compare Client versions, timeout/retry/proxy behavior, multi-tab/BFF concurrency, sender bindings, network contexts, AS/RS caches, and multi-region replication. Document evidence supporting or refuting each hypothesis.

### Step 5 — Contain per policy

Apply rotation reuse/revocation policy; if compromise is suspected, revoke family/grant or disable Client and rotate secrets/keys within scope. For API-used tokens, check RS scope/audience and data impact.

### Step 6 — Verify enforcement

Measure AS commit, token endpoint denial, cascaded introspection `active=false`, and RS/API rejection against SLO. Never treat management API HTTP 200 as proof of blocking across all RSs.

### Step 7 — Recover users/services

If Client bugs caused false replay alarms, fix single-flight/CAS, curb automatic POST retries, and route users through reauthorization when needed. Never resurrect consumed RTs just to preserve sessions.

### Step 8 — Post-incident review

Add concurrency/failover tests, replay ledger consistency checks, log correlation, SIEM rules, documentation, and training. Document **root cause, timeline, impact, action items, and residual risk**.

## 34. Investigation report template

A concise yet evidence-backed report can follow this structure:

```markdown
# Incident: Suspected OAuth refresh-token replay

## Phạm vi
- Issuer/tenant/Client: [giá trị được phép ghi]
- Family/operation IDs: [ID nội bộ]
- Khoảng thời gian UTC: [start, end]

## Kết quả xác minh
- RT generation trước/sau: [g1 -> g2]
- Authoritative commit: [timestamp/version]
- Reuse event: [request ID/decision]
- Sender binding: [verified/failed/unknown]
- AS/RS authorization impact: [được phép/đã chặn/chưa rõ]

## Giả thuyết
- Client retry/concurrency: [bằng chứng]
- Credential compromise: [bằng chứng]
- Cache/replica/clock issue: [bằng chứng]

## Kết luận và mức độ chắc chắn
- Classification: [protocol reuse / likely compromise / client bug / unresolved]
- Confidence: [low/medium/high] cùng lý do
- Dữ liệu bị ảnh hưởng: [kết luận có chứng cứ]

## Khống chế và phục hồi
- Revoke/disable/rotate: [operation ID]
- AS commit at: [timestamp]
- RS rejection observed at: [timestamp]
- SLO: [met/not met/unknown]

## Việc cần làm
- Client, AS, RS và observability fixes
- Test hồi quy và owner
```

The `[value]` markers are placeholders for the template example, not a mandate to store all personal data inside reports. Apply classification, permission, and evidence retention policies.

## 35. Self-check questions

**1.** A bearer opaque access token is used 20 times in 5 minutes to call the Tasks API. Is that definitely an attack replay?  
**Answer:** No. Bearer access tokens are normally used validly multiple times; check audience/scope, sender context, lifetime, and API behavior.

**2.** AS committed `RT-A → RT-B`, then received RT-A again. Can we conclude an attacker was present?  
**Answer:** We can conclude **consumed-token reuse** if authoritative state proves it, yet not certainly an attacker; Client retries/concurrency/lost responses can produce the same symptom.

**3.** Two refresh requests with the same RT-A yield two successors RT-B1 and RT-B2. What is most suspicious?  
**Answer:** An AS atomicity/consistency failure; inspect CAS/transactions/failover, because one-time transition was not preserved.

**4.** RS receives the same DPoP-bound access token twice, yet each request has a different valid proof `jti`. Does this violate anti-replay?  
**Answer:** Not by default. DPoP access tokens can be reused; fresh proofs must be verified each time and scope/audience must still pass.

**5.** The same DPoP proof with `jti` J1 is accepted by two RS nodes. What could be the cause?  
**Answer:** Anti-replay state is split per node or suffered a check-then-set race; a shared/consistent atomic replay ledger scoped to context and window is required.

**6.** OAuth token endpoint returns `invalid_grant`. Can we immediately mark "refresh replay confirmed"?  
**Answer:** No. `invalid_grant` can stem from expired/revoked codes/refresh tokens, wrong bindings, or many other causes. Check AS audits/authoritative state.

**7.** Two requests have different IPs; does that mean the user was compromised?  
**Answer:** Insufficient. Mobile roaming, VPNs, NAT, and proxies cause differing IPs; cryptographic binding, Client telemetry, and other security evidence are needed.

**8.** Admin revokes token at 10:00:04, RS permits request at 10:00:06 using a cache valid until 10:00:10. Is this definitely an AS failure to revoke?  
**Answer:** No. Distinguish AS commit from RS caching/propagation and compare against SLO. If the SLO required shorter latency, it may be a revocation effectiveness breach.

**9.** Should raw refresh tokens be logged to link replay requests?  
**Answer:** Not in ordinary logging. Use protected HMAC fingerprints and correlation IDs; raw tokens are credentials.

**10.** A Client lost the response after refresh commit. Should any request carrying RT-A receive RT-B back for 5 seconds?  
**Answer:** No. An attacker holding RT-A could obtain the successor too. Only consider recovery with strong proof and reviewed policy; if unprovable, require reauthorization.

**11.** RS introspection times out. Can the token be concluded `active=false` due to suspected replay?  
**Answer:** No. That is an **unverifiable** state; without an unexpired valid cache, the RS must fail closed and handle the service error.

**12.** An authorization code already exchanged once is resent. What must the investigation inspect?  
**Answer:** Authoritative consumed state, Client/redirect/PKCE binding, request IDs, retries/callback duplication, and issued tokens; the AS must reject code reuse per profile.

**13.** Why does a token fingerprint need issuer partitioning?  
**Answer:** To correlate within the right trust domain and avoid mixing events across issuers/tenants; token fingerprints do not replace issuer validation.

**14.** A DPoP proof has a valid signature yet `ath` mismatches the token at the RS. Should it be accepted?  
**Answer:** No. Verify signature **and** method/URI, timestamps, nonces if needed, `ath`, and key binding.

**15.** When a replay event surges right after an SDK release, what is a good next step?  
**Answer:** Compare Client build, retry logic, and concurrency against AS authoritative transitions while continuing to enforce reuse policy; never assume it's a bug and ignore all alerts.

## 36. Reference standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Authorization Code Grant, code one-time use requirement, refresh token grant, Client/grant binding, and `invalid_grant`.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer access token properties and `invalid_token`/`insufficient_scope` errors at the RS.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, scope/audience/expiration metadata, and opaque token verification boundaries.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and impact on related grants/tokens.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): binding authorization codes with `code_verifier`; distinct from refresh token reuse.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): client assertions, signatures/claims, and AS replay policy.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client authentication and proof-of-possession via certificates.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): `jti`, `iat`, `htm`, `htu`, `ath`, nonces, and proof replay prevention.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting refresh tokens with rotation/sender constraints, reuse detection, and limiting token theft.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): binding access tokens to resources/audiences, avoiding token substitution.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): verifying JWT access tokens at RSs; JWTs still have audience/scope/expiration.

**Summary:** Investigating replay in OAuth 2.0 is the process of **distinguishing legitimate token usage from out-of-policy credential reuse**, based on AS authoritative state, RS decisions, cryptographic sender bindings, transaction sequences, and Client/proxy evidence. **Bearer access tokens are normally reused validly**; **consumed refresh tokens, authorization codes, and DPoP proofs** have dedicated one-time/replay mechanisms to verify. Whether an alert stems from a Client bug or an attack, the system must preserve **atomic rotation, scope/audience validation, revocation, expiry, cache consistency, and fail-closed**, while storing enough audit data to investigate **without exposing credentials**.
