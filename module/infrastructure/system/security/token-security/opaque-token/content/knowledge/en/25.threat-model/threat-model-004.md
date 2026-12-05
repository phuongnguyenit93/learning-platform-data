# Token Replay

**Chapter:** Threat model  
**Lesson:** Token replay  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

**Token replay** is a threat scenario in which an attacker **obtains an already-accepted credential or proof** and resends it to make the system perform an action not authorized by the owner. With OAuth 2.0 **opaque access tokens**, the token string usually cannot be decoded to read permissions; the Resource Server (RS) queries the Authorization Server (AS) via **introspection (RFC 7662)** to learn whether the token is `active`, along with its scope, audience, and lifetime. However, **an `active: true` response does not prove who holds the bearer token string or who actually sent the HTTP request**.

This lesson builds a **threat model usable for architectural decision-making**, rather than just listing anti-replay techniques. We define assets to protect, what attackers can do, trust boundaries, feasible attack paths, relative severity, defensive controls, and tests proving effectiveness. Risks are evaluated in the context of **opaque tokens vs. JWTs, API Gateways, introspection, scope, audience, lifetime, revocation, caching, and fault tolerance**.

**Core focus:** access tokens copied/replayed at the RS or gateway. Reuse of **authorization codes, refresh tokens, DPoP proofs, and JWT client assertions** are covered as related attack paths, though each credential type follows its own usage rules. **Not every reuse of an access token is malicious**: normal bearer access tokens are permitted across multiple requests within their lifetime.

## 1. Threat Model Goals and Security Invariants

A good threat model does not ask only “is the token signed or stored safely?”. It must answer **who can cause harm, via which path, with what impact, which defense layer blocks where, and how we verify it**.

### Security Goals

1. **Credential confidentiality:** unauthorized parties cannot obtain bearer tokens, refresh tokens, private keys, JWT proofs, or introspection credentials.
2. **Presenter restriction:** if an API requires sender-constrained tokens, **only the party proving possession of the bound key/certificate** may use the access token.
3. **Resource and permission restriction:** tokens work only at the granted **audience**, scope, tenant, and business permissions, even if the token string has leaked.
4. **Temporal validity:** expired, revoked, or not-yet-valid tokens must be rejected per policy.
5. **No downgrades:** DPoP-bound or mTLS-bound access tokens must not be accepted as plain bearer tokens merely because the proof is missing or the gateway failed.
6. **Single-use proof replay prevention:** authorization codes, DPoP proofs, and other credentials requiring single-use semantics must have consistent anti-reuse enforcement.
7. **Safety during failures:** timeouts, stale caches, replica lag, or broken replay stores **must not open an authorization path when evidence is missing**.
8. **Bounded business side effects:** even a legitimate POST retry must not unintentionally create duplicate payments/orders.

### Verifiable Invariants

```text
IF access_token is expired OR revoked OR inactive:
    RS must not authorize a new protected operation

IF route requires sender-bound token:
    valid_token AND matching_current_sender_proof are both required

IF token audience does not include target RS:
    deny, even when token is active and has similar scopes

IF validation dependency is unavailable and no authorized valid cache exists:
    fail closed, do not infer active

IF a one-time proof has been consumed:
    its replay must be rejected within the full acceptance window
```

These invariants are **target policies of the illustrative architecture**; where checks live, cache boundaries, and authorization timing must be clarified. **Revocation does not undo operations already authorized earlier**, and a 5-second revocation SLA does not exist if the gateway caches `active: true` for 60 seconds.

## 2. Modeled System Context

Consider a platform placing an API Gateway in front of two services, a web/mobile Client, and an AS issuing **opaque access tokens**:

```mermaid
flowchart LR
    U["Người dùng"] --> C["OAuth Client / BFF / Mobile"]
    C -->|"1. Xin token"| AS["Authorization Server"]
    AS -->|"2. Opaque token A"| C
    C -->|"3. Authorization: Bearer / DPoP"| G["API Gateway"]
    G -->|"4. Route /orders"| O["orders-api"]
    G -->|"4. Route /payments"| P["payments-api"]
    G <-->|"5. Token introspection"| AS
    AS <-->|"6. Lookup / revoke / exp"| TS["Token Store"]
    G <-->|"7. Cache active / binding"| CA["Introspection cache"]
    G -.->|"Log / trace (phải redact)"| LOG["Observability"]
    O --> D1["Order data"]
    P --> D2["Payment data"]
```

**Illustrative identifiers:**

| Component | Identifier / Role |
|---|---|
| **AS** | `https://auth.example.test`, authoritative source issuing/revoking tokens. |
| **OAuth Client** | `orders-web` or `orders-mobile`, receives tokens via authorized grants. |
| **Gateway** | `https://api.example.test`, validates tokens on behalf of target APIs per contract. |
| **Orders RS** | Audience `api://orders`, sample scopes `orders:read` / `orders:write`. |
| **Payments RS** | Audience `api://payments`, sample scopes `payments:read` / `payments:refund`. |
| **Token Store** | Opaque token metadata store: client, subject, audience, scope, expiry, revocation, sender binding. |
| **Replay store (if DPoP)** | Record of consumed proof `jti` values within the validity window. |

**Architectural assumption of example:** the gateway is responsible for validating tokens against the **target RS** audience; backends cannot be bypassed from public networks; gateway–backend links carry authenticated service identities. If a real system uses a pass-through proxy or backends introspect themselves, **control/test placement must change** rather than copying the diagram mechanically.

### In Scope and Out of Scope

| In Scope | Not Directly in Scope, Though Related |
|---|---|
| Tokens copied from Client, proxy, logs, caches, RS. | Cryptographic attacks breaking SHA-256/RSA/ECDSA from scratch when algorithms/keys are chosen properly. |
| Same-audience and wrong-audience access token replay. | Every SQL injection/XSS type not directly leaking tokens; still considered as credential-exposure sources. |
| DPoP proof replay, mTLS sender binding, and key compromise. | Absolute hardware attestation guarantees or malware-proof devices. |
| Introspection, cache TTL, revocation, replicas, and failover. | Physical data center security processes. |
| Grant/refresh replay and duplicate business requests at endpoints. | Custom business rules for every endpoint not described here. |

**Threat models must be updated** when changing Client types, topology, token formats, AS/RS, internal networks, or key storage; never treat them as static artifacts after initial launch.

## 3. Assets, Consequences, and Values to Protect

| Asset | Value to Attacker | Consequences If Abused |
|---|---|---|
| **Opaque bearer access token** | Usable at matching-audience RS while active if lacking sender binding. | Read/modify data within token's scope, tenant, and permissions. |
| **Refresh token** | Can request fresh access tokens if unexpired/unrevoked and inadequately protected. | Extends access beyond a single access token's lifecycle. |
| **DPoP/mTLS private key** | Crafts proofs/connections proving key ownership. | Bypasses sender binding when paired with the matching token or abusing a signer. |
| **Unused DPoP proof JWT** | Holding both token and full proof lets attacker race first use/replay. | Executes unauthorized requests in short windows if RS fails to block. |
| **Authorization code / client assertion** | Can try exchanging for tokens or authenticating Client before consumption/expiry. | Unauthorized token issuance if lacking PKCE, client binding, expiry, and anti-replay. |
| **Introspection results and cache** | Evidence of `active`/scope/audience state and binding metadata. | RS uses stale or forged state to allow invalid tokens. |
| **RS introspection credential** | Permits querying token info within AS-granted permissions. | Discloses token metadata or weakens tenant boundaries if AS authorization is poor. |
| **Business data/side effects** | Reading profiles, viewing orders, refunds, transfers. | Security, financial, and compliance damage. |

**Classify consequences per route** instead of treating all exposed tokens as equal risk. Replaying an `orders:read`-only token differs from replaying a `payments:refund` token, though read-only tokens can still cause severe harm if data contains sensitive information.

## 4. Threat Actors and Assumed Capabilities

For each threat scenario, state clearly what the attacker **already possesses**; never conclude a control is effective by silently assuming the attacker lacks a capability they realistically hold.

| Actor | Assumed Capability | Not Assumed by Default |
|---|---|---|
| **Unauthorized log reader** | Reads copies of `Authorization` headers in APM/proxy logs. | Lacks Client private key if only raw token leaked. |
| **Malware on Client** | Reads memory/storage or invokes app/keystore signing when permitted. | Cannot always extract hardware-backed keys. |
| **Compromised proxy/upstream** | Sees tokens, rewrites routes/headers, can forward tokens elsewhere. | Does not by default control the AS or all backends. |
| **Internet attacker knowing only token** | Sends new requests with captured token, alters methods/paths, probes accessible APIs. | Cannot infer scope/audience from opaque strings alone. |
| **Attacker holding token and DPoP proof** | Copies full request/proof within the freshness window. | Cannot by default sign **new proofs** without the private key. |
| **Attacker holding token and private key/cert** | Crafts new proofs or valid mTLS connections. | Does not automatically hold rights to all resources; token stays bound by audience/scope/exp. |
| **Misconfiguring/abusive insider** | Enables secret logging, alters routing, disables validation to restore service. | Not every employee has admin rights; evaluate RBAC/change control specifically. |

### Three Capability Tiers Determining Sender-Binding Effectiveness

```text
Level 1: Attacker có access token A nhưng KHÔNG có private key K.
  -> DPoP/mTLS-bound token có thể ngăn dùng A từ bên khác nếu RS kiểm đúng.

Level 2: Attacker có A + proof P đã ký, nhưng KHÔNG có K.
  -> Freshness + jti/nonce + replay cache giảm reuse;
     vẫn tồn tại khả năng đua sử dụng P lần đầu.

Level 3: Attacker có A + quyền ký bằng K (hoặc chiếm thiết bị).
  -> Có thể tạo proof mới; sender binding riêng không đủ.
     Cần revoke, khoá phiên/khóa, ứng cứu thiết bị, kiểm nghiệp vụ.
```

Never say “DPoP makes replay impossible” if an attacker can **invoke the on-device signer**. Nor say “mTLS is completely useless” just because malware can exist: assess **how likely an attacker truly obtains the private key/signing access** and the effect of each layer.

## 5. Trust Boundaries: Where Do Assumptions Change?

A replay threat model often fails by ignoring **handoffs of credentials and context** across components. Mark every trust boundary:

```mermaid
flowchart TB
    subgraph E["Boundary A: thiết bị / trình duyệt"]
      C["OAuth Client"]
      K["Keystore / private key"]
      C --> K
    end
    subgraph N["Boundary B: public network + edge"]
      G["API Gateway / TLS terminator"]
    end
    subgraph S["Boundary C: mạng dịch vụ"]
      RS["orders-api"]
      CS["Introspection cache"]
      G --> RS
      G --> CS
    end
    subgraph I["Boundary D: AS / dữ liệu nhạy cảm"]
      AS["Authorization Server"]
      DB["Token Store + revocation"]
      AS --> DB
    end
    C -->|"Bearer hoặc DPoP token + proof"| G
    G <-->|"Introspection; RS credential"| AS
```

### Boundaries That Must Be Described

1. **Client → Gateway:** TLS, trusted DNS/origin/redirects; tokens may pass through browsers, mobile networks, or user proxies.
2. **Gateway → RS:** Can the backend be called directly? Are raw bearer tokens or verified contexts forwarded? Who may set `X-Verified-Subject`/`X-Scopes`?
3. **RS/Gateway → AS:** Which introspection endpoint, which RS credential, does the AS authorize metadata visibility by tenant/audience?
4. **AS → Token Store:** Which source is fresh enough to determine revocation/exp? How stale can replica reads be?
5. **RS → Cache/replay store:** Does the cache enforce TTL, `no-store`, scope/issuer/tenant isolation? Is `jti` replay atomic across nodes?
6. **Observability/backups:** Are logs exported to third-party vendors or wider-access channels? Are raw `Authorization`, refresh tokens, and proofs redacted?

**Verification at one boundary does not automatically become valid proof at another boundary.** For example, a gateway verifying DPoP while the backend trusts an Internet-sent `X-DPoP-Verified: true` header is a bypass path.

## 6. STRIDE Classification for Token Replay

STRIDE structures systematic questioning. Replay directly causes **Spoofing**, yet can trigger several other categories:

| STRIDE | Replay-Related Manifestation | Threat Model Question |
|---|---|---|
| **S — Spoofing** | Attacker presents stolen access token and RS treats them as legitimate Client/subject. | Does the RS have sender proof or only a bearer credential? |
| **T — Tampering** | Proxy/header rewrites make a token or proof accepted at the wrong endpoint/URI. | How are canonical routes, `htu`/`htm`, and trusted forwarding protected? |
| **R — Repudiation** | Cannot distinguish legitimate retry from replayed token because logs lack correlation or record only Client ID. | Is there secret-free auditing proving sequence and policy decisions? |
| **I — Information disclosure** | Tokens leak via logs, traces, URLs, browser storage; replay reads data. | Are secrets exported to auxiliary stores or log readers? |
| **D — Denial of service** | Attacker floods token/introspection requests or proof replays to exhaust caches/stores. | Are rate limiting, request sizes, concurrency/circuit breakers working? |
| **E — Elevation of privilege** | Token for API A used at API B, or backend trusts self-asserted privilege headers. | Are exact audience, scope, and business objects enforced at target? |

**Never substitute STRIDE labels for attack-path analysis.** Several table items are **enabling causes** or **consequences** of replay, rather than credential copying itself.

## 7. Attack Tree: How Do Attackers Achieve Replay Goals?

Goal: **unauthorizedly call `GET /orders/42` or `POST /payments/refund` with a valid token's permissions**.

```mermaid
flowchart TD
    G["Mục tiêu: thực hiện API action trái phép"]
    G --> A["A. Lấy Bearer token đang active"]
    G --> B["B. Vượt sender binding"]
    G --> C["C. Tận dụng lỗi xác minh/ủy quyền"]
    A --> A1["Log / trace / URL leak"]
    A --> A2["XSS / malware / storage leak"]
    A --> A3["Proxy / backend forwarding"]
    B --> B1["Lấy private key / khả năng ký"]
    B --> B2["Phát lại proof đã có"]
    B --> B3["Bypass proof tại gateway/RS"]
    C --> C1["Chỉ kiểm active, không kiểm aud"]
    C --> C2["Cache active sau revoke/exp"]
    C --> C3["Tin header quyền do Client tự khai"]
```

Logical note: branches above are **related attack routes/conditions**, not proof that one single branch always suffices. For example, **getting the private key alone is insufficient** without a matching token; **getting the token alone is insufficient** if the RS mandates DPoP/mTLS. In practice, preconditions combine:

```text
Bearer replay succeeds when:
    stolen_active_token
    AND RS_accepts_bearer_at_target
    AND audience/scope/business_policy_allow_action
    AND no effective risk response has invalidated access

DPoP-bound token misuse may succeed when:
    stolen_active_token
    AND (signing_key_control OR usable_unconsumed_proof_race
         OR validation_bypass)
    AND target/method/binding/freshness checks are satisfied_or_bypassed
    AND business_policy_allows_action
```

This is **precondition analysis**, not an exploitation algorithm. It helps engineering teams decide whether to invest in **reducing token leaks**, **sender binding**, **gateway hardening**, or **reducing business privileges**.

## 8. Prioritized Abuse Cases

### T1 — Bearer Token Leaks via Logs and Gets Replayed

**Preconditions:** gateway or APM records raw `Authorization: Bearer ...`; unauthorized party has log read access; token is still active and authorized for target API.

**Flow:** attacker extracts token, sends new request; RS introspects `active:true`. If RS checks only bearer, and audience/scope/permissions still match, the request may succeed.

**Consequence:** unauthorized access while token remains usable; may be hard to spot because `client_id`/`sub` in introspection do not change.

**Controls:** never log raw tokens; least-privilege log access, exfiltration audits, reasonable TTL, narrow audience, token revocation, sender-constraining when needed.

**Validation:** inject a **dedicated synthetic test token** over HTTP and check the entire log/trace pipeline contains no copy; test using the exposed synthetic token against an RS enforcing DPoP/mTLS replay prevention.

### T2 — Wrong-Audience Token Accepted at Shared-Gateway API

**Preconditions:** Client has a token for `api://orders`; gateway checks only `active:true` and forwards all routes, or scopes share generic names like `read`.

**Flow:** a valid orders token is tried on payments. If the route fails to match audience, API B suffers **cross-resource token substitution**.

**Controls:** AS issues narrow-audience tokens (RFC 8707 resource indicators where applicable); RS/gateway checks **exact audience of target route**; operation-specific scopes and business permissions; never let `aud=A` cross to B merely because they share a hostname.

**Validation:** using an active token `aud=["api://orders"]`, call `GET /orders` and `GET /payments`; the second request must be rejected **for wrong audience**, not merely missing scope.

### T3 — Cached `active:true` Extends Replay Window After Revocation

**Preconditions:** attacker holds token; AS revoked token; RS/gateway retains positive introspection cache or reads a stale replica.

**Flow:** attacker replays token while RS has not yet observed `active:false`. Token Store is right, yet access decisions remain stale.

**Controls:** TTL bounded by `exp`, AS directives, and **revocation SLA**; reliable cache invalidation, appropriate read consistency, replica lag monitoring; never infinite stale-while-error.

**Validation:** revoke an active token, measure time from **AS commit** until all RSs stop accepting; test cache hits, cache expiry, and delayed/lost invalidation events.

### T4 — DPoP-Bound Token Accepted Under Bearer Scheme

**Preconditions:** AS issued a DPoP-bound token, yet a backend accepts raw tokens without checking proofs or the gateway downgrades when the `DPoP` header is absent.

**Flow:** attacker holding only the token sends `Authorization: Bearer <token>`; RS skips binding and allows it.

**Controls:** AS returns authoritative token/binding metadata; RS checks `cnf.jkt` and enforces **`Authorization: DPoP` + valid proof** for the request; deny when binding is missing on required routes.

**Validation:** DPoP-bound token succeeds with a fresh proof from the right key; the same token without proof or under the Bearer scheme must be rejected.

### T5 — DPoP Proof Replayed Across Multiple Nodes or First-Use Race

**Preconditions:** attacker holds **both the token and a signed proof** within the validity window, without necessarily holding the private key.

**Flow A:** RS node 1 consumed proof `jti=J1`, yet node 2 does not share replay state; proof is replayed through node 2.  
**Flow B:** attacker intercepts proof **before the Client finishes sending** and races to use it first.

**Controls:** unique `jti`, `iat` freshness/nonce where applicable, multi-node atomic replay store, TLS, and Client protection; recognize that **a replay store cannot tell who the legitimate owner is on first use**.

**Validation:** send the same proof sequentially and concurrently to two nodes; assert at most one acceptance per policy; simulate a first-use race to document **residual risk** rather than claiming DPoP is absolute.

### T6 — Device or Signing Service Compromised

**Preconditions:** attacker not only reads the token but can **use the DPoP/mTLS private key** or keystore/KMS signing API.

**Flow:** attacker mints fresh valid proofs for unauthorized requests, completely different from replaying an old proof.

**Controls:** key isolation, minimal signing privileges, device/app security, user confirmation for sensitive actions when feasible, anomaly monitoring, token/credential revocation, and device enrollment recovery processes.

**Validation:** in tests simulating signer abuse, verify the system detects/revokes, old tokens are rejected after revocation, and business rights do not exceed scope/audience.

### T7 — Internet Identity Header Spoofs Gateway Verification Results

**Preconditions:** backend allows direct calls or gateway fails to strip Client-sent `X-Verified-Subject`, `X-Scopes`, `X-DPoP-Verified`.

**Flow:** attacker gets the backend to trust self-asserted headers and bypass token/proof verification; this is a **trust boundary bypass** allowing token replay even when the gateway is sound.

**Controls:** block direct backend traffic, strip/overwrite headers at edge, mTLS/service identity gateway→backend, internal context with integrity/expiry, and backend permission checks.

**Validation:** Client injects `X-Verified-Subject: admin` and sends a request missing/with invalid token; backend must deny access.

### T8 — Authorization Code / Refresh Token Reused

**Preconditions:** code or refresh token stolen before/after an exchange; AS lacks single-use/rotation/reuse detection or transactions race.

**Flow:** attacker tries exchanging an authorization code or refresh token again to obtain fresh credentials. This is replay **at the token endpoint**, distinct from bearer replay at the RS.

**Controls:** Authorization Code + PKCE, redirect/Client bindings, atomic code consumption; refresh token rotation or sender-constraining per profile/policy, reuse detection, and token family handling.

**Validation:** redeem the same code twice, refresh the same rotated token in two concurrent requests; AS issues no extra off-policy tokens and errors at the right boundary.

### T9 — Write Business Request Executed Twice

**Preconditions:** legitimate Client retries POST after timeout or attacker replays an accepted request. Bearer tokens can be used multiple times; even DPoP Clients can mint new proofs on retries.

**Flow:** identical payment/refund creation command executes twice due to missing idempotency.

**Controls:** idempotency key bound to Client/tenant/payload, transactions, unique business constraints, business permissions, and clear retry rules.

**Validation:** same `Idempotency-Key` + same payload sent twice → **one** business effect; same key with different payload → conflict per contract. Never use DPoP `jti` as the transaction idempotency key.

## 9. Risk Assessment: Scoring Methodology and Risk Register

Do not assign “CVSS scores” or absolute severities simply because the threat is named token replay. **Likelihood and impact depend on real configuration**, token exposure feasibility, target routes, lifetimes, bindings, caches, and business authorization.

An illustrative rubric for discussion:

- **Likelihood (L)**: 1 = hard/few access paths; 2 = feasible preconditions; 3 = common leak source or bypass in the specific system.
- **Impact (I)**: 1 = low-sensitivity data/few side effects; 2 = important data or permissions; 3 = highly sensitive data, payments, admin rights, or broad impact.
- **Priority score**: `L × I` from 1 to 9, solely an **illustrative internal risk-management matrix**. Do not treat this formula as a mandatory standard or substitute for rigorous quantitative analysis.

| ID | Threat Scenario | L | I | Illustrative Score | Priority Control |
|---|---|---:|---:|---:|---|
| **T1** | Token leaks in APM/proxy logs; attacker replays. | 3 | 2 | **6** | Redact and restrict log access; sender binding if needed. |
| **T2** | Token for API A used at API B. | 2 | 3 | **6** | Exact `aud` per route, scope, and backend authorization. |
| **T3** | Revoked token remains cached as active. | 2 | 3 | **6** | TTL/invalidation per SLA, consistency. |
| **T4** | DPoP-bound token accepted as Bearer. | 2 | 3 | **6** | Enforce token type and proof binding at RS. |
| **T5** | DPoP proof replay cross-node/first-use. | 2 | 2 | **4** | Atomic replay state, nonce/freshness, TLS. |
| **T6** | Attacker compromises signer/device. | 2 | 3 | **6** | Key isolation, device response, revocation. |
| **T7** | Forged headers bypass gateway. | 2 | 3 | **6** | Strip headers, internal mTLS, block direct calls. |
| **T8** | Authorization code/refresh replay. | 2 | 3 | **6** | PKCE, single-use, rotation/reuse detection. |
| **T9** | Duplicate POST causes financial side effects. | 3 | 3 | **9** | Business idempotency and atomic transactions. |

**Numbers are not measurements of a real system.** When completing a production risk register, gather evidence: sensitive routes, token exposure in logs, telemetry, refresh/revocation speeds, existing controls, ownership, and real-world exploitability.

### Fillable Risk Register Template

```yaml
# Ví dụ template, không phải file cấu hình bắt buộc.
threat_id: T3
asset: opaque_access_token_and_protected_orders_data
attack_prerequisites:
  - attacker_has_stolen_active_token
  - RS_positive_cache_may_outlive_revocation_commit
trust_boundary: resource_server_to_AS_introspection
likelihood: medium
impact: high
controls:
  - enforce_bounded_cache_ttl
  - AS_cache_control_contract
  - revocation_invalidation_or_bounded_propagation
  - RS_audience_scope_business_authorization
verification:
  - revoke_then_measure_RS_convergence
  - test_stale_cache_and_AS_outage
residual_risk: bounded_revocation_delay
owner: team_responsible_for_RS_and_AS
decision: requires_measured_SLA_before_release
```

**A threat model is incomplete if it has only a threat table without naming owners, tests, and risk acceptance criteria.**

## 10. Reviewing Defenses at the OAuth Client

The Client is usually where access tokens, refresh tokens, and potential sender-proof keys are directly held.

### Bearer Tokens

- Never put tokens in URLs/query strings; prefer `Authorization: Bearer` over HTTPS per **RFC 6750**.
- Never write tokens to logs, traces, analytics, crash dumps, clipboards, or user support tools.
- Keep tokens in minimal necessary process/storage scope; for web apps consider a **Backend for Frontend (BFF)** to limit token presence in JavaScript.
- Reduce risks of XSS, open redirects, session fixation, and token forwarding to other origins.
- Never “extend” permissions by retrying expired tokens; handle refreshes via AS per policy.

### Sender-Constrained Tokens

- DPoP: mint fresh proofs per request, protect private keys (OS keystore/hardware when suitable), never log `DPoP` headers or raw proofs.
- mTLS: protect certificate private keys, limit certificate usage permissions, manage certificate rotation and TLS termination.
- Never share one static private key across all installations if policy demands per-device/Client binding.
- If a device/key is lost, use **authenticated recovery/enrollment**, obtain new tokens with proper binding, and revoke old tokens per policy.
- Never auto-fall back to bearer tokens when proofs/keystores/KMS are unavailable.

### Limitations to Record in the Threat Model

A “non-exportable” private key **does not mean** malware cannot ask the device to sign. If an attacker controls the app, fresh proofs may still validate. Key possession also **does not prove the acting user is the account owner**; user authentication and business permissions require independent evaluation.

## 11. Reviewing Defenses at the Authorization Server

The AS issues permissions and holds authoritative state:

1. **Generate opaque tokens with a CSPRNG** and high entropy; avoid predictable tokens from timestamps/client IDs.
2. **Authenticate Clients/grants** per registered method; Authorization Code + PKCE with proper redirect/client bindings.
3. **Issue minimal scope/audience** and reasonable lifetimes; RFC 8707 resource indicators when supported by profile.
4. **If sender-constrained:** store `cnf.jkt` (DPoP) or `cnf["x5t#S256"]` (mTLS) bindings per profile/contract; never issue DPoP-bound tokens while leaving RS unable to verify them.
5. **Refresh token rotation/sender-constraining** and reuse detection fitting Client type and RFC 9700 policy; use atomic state transitions.
6. **RFC 7009 Revocation:** authenticate/authorize callers, update token/grant state consistently, and avoid disclosing token existence via responses.
7. **RFC 7662 Introspection:** authenticate/authorize RSs; avoid leaking metadata across issuers/tenants; return `active` per state and query permissions.
8. **Manage keys** for mTLS/DPoP and Token Store HMAC lookup keys if used; establish rotation/incident response procedures.

### Why Is Token Introspection Not Anti-Replay Proof?

This example response:

```json
{
  "active": true,
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

**Does not prove** the RS's incoming request originated from the genuine Client. Metadata describes the **token and grant**; who is presenting the token belongs to the bearer/sender-binding layer. To defend against replay, the RS must verify proofs/certificates bound **to the token**, when policy applies.

### Storing Token State Without Exposing Credentials

If the AS must look up opaque tokens, it can use a one-way hash/HMAC as a lookup tag; avoid storing raw bearer tokens in indexed columns unnecessarily. However, **storing tags safely does not stop tokens from leaking at Clients or proxies**, and HMAC does not replace high token entropy.

## 12. Reviewing Defenses at Resource Server and Gateway

This is where it is decided **whether token replay becomes unauthorized access**.

### Recommended Check Sequence

```text
function authorize_request(request):
    route = match_trusted_route(request)
    if route missing_or_no_security_policy:
        deny_by_default

    (scheme, token) = parse_single_authorization_header(request)
    if token missing_or_malformed:
        401

    info = introspect_from_configured_AS_or_permitted_valid_cache(token)
    if introspection_network_or_schema_error:
        fail_closed_with_dependency_error
    if info.active is not boolean_true:
        401

    if issuer_or_tenant_not_trusted_for_route(info):
        401
    if not exact_audience_contains(info.aud, route.expected_audience):
        401
    if not valid_exp_nbf_and_local_contract(info):
        401
    if not required_scopes_present(info.scope, route):
        403

    if route.requires_DPoP:
        require scheme == DPoP
        require info.cnf.jkt trusted_and_present
        verify_signed_proof_and_thumbprint_binding()
        verify_htm_htu_ath_iat_nonce_as_applicable()
        atomic_consume_current_proof_jti()
    elif route.requires_mTLS_binding:
        require authenticated_TLS_client_certificate
        verify_cert_thumbprint_matches_info.cnf()
    elif route.permits_bearer:
        require scheme == Bearer
    else:
        deny_by_default

    if not object_level_permission_allows(info.subject, route.resource):
        403
    process_authorized_operation()
```

**This pseudocode illustrates conditions**, not a drop-in replacement for production OAuth/JOSE middleware. The RS must explicitly validate claim types, error codes, algorithms, trusted AS/tenants, HTTP grammar, sender bindings, and cache policies. **Never pick the validation mode based on a Client-declared `token_type`**.

### Critical Checks for Opaque Tokens

| Check | Why Does It Mitigate Replay? | Limitation |
|---|---|---|
| **Accurate `active`** | Revoked/expired tokens are rejected. | `active:true` does not prove sender identity. |
| **Exact-match audience** | API A tokens do not run at API B. | Replay remains possible at API A if bearer token leaks. |
| **Scope and object authorization** | Reduces impact when a token leaks. | Does not stop attacker using already-granted permissions. |
| **mTLS/DPoP sender binding** | A copied token **alone** is insufficient. | Does not solve key compromise or first-use proof races. |
| **Cache TTL/invalidation** | Shrinks window where revoked tokens stay accepted. | Cannot have both long caches and instant revocation promises. |
| **Rate limits/anomaly detection** | Limits mass probing, aids detection. | Does not replace token/proof checks and cannot identify attackers from IP alone. |

### Headers and Bypass

The gateway must **strip or replace** Client-supplied identity headers such as `X-User-Id`, `X-Scopes`, `X-DPoP-Verified`, and `X-Client-Cert`. Backends must trust context only from **authenticated service channels** or internal messages carrying appropriate integrity/expiry. If backends have direct call paths, they must verify tokens/proofs themselves or reject untrusted traffic.

## 13. Threat Model for DPoP Proofs: Assets and Limits

**DPoP (RFC 9449)** binds access tokens to a **public key thumbprint**; the Client signs a **per-request proof JWT**. With opaque tokens, the AS can return the binding via introspection, for example:

```json
{
  "active": true,
  "token_type": "DPoP",
  "aud": ["api://orders"],
  "scope": "orders:read",
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT_DEMO"
  }
}
```

A DPoP proof for a resource request may contain:

```json
{
  "jti": "proof-unique-demo-001",
  "htm": "GET",
  "htu": "https://api.example.test/orders/42",
  "iat": 2000000000,
  "ath": "BASE64URL_SHA256_ACCESS_TOKEN_DEMO"
}
```

These are **illustrative values**, not valid signed tokens/proofs. When using a DPoP-bound token, the Client typically presents:

```http
GET /orders/42 HTTP/1.1
Host: api.example.test
Authorization: DPoP opa_DEMO_DPOP_BOUND_TOKEN
DPoP: SIGNED_HEADER.SIGNED_PAYLOAD.SIGNATURE
```

### DPoP-Specific Threats

| Threat | Mandatory Verification Layer |
|---|---|
| Attacker crafts proof using a different key. | RS compares proof **JWK thumbprint** with `cnf.jkt` from verified token metadata. |
| Attacker pairs proof with a different token. | `ath` must match the current request's **access token string**. |
| Attacker uses proof on a different method/path. | `htm` and `htu` must match method/URI per RFC 9449. |
| Attacker replays intact proof. | `jti` anti-replay, `iat`/nonce window, atomic replay store. |
| Attacker submits proof remotely ahead of Client. | **First-use race** remains possible if attacker captures token+proof before RS sees it; protect transport and Client. |
| Attacker holds private key or compromised signer. | DPoP cannot stop new proofs; requires key/device response, revocation, and business permissions. |
| Gateway rewrites host/path. | Determine **trusted public URI** for `htu`; never use unsanitized `X-Forwarded-*` headers. |

### Anti-Replay Store and Consistency

```text
replay_key = protected_digest(
    trusted_RS_or_issuer_namespace,
    DPoP_key_thumbprint,
    jti
)

atomically_insert_if_absent(replay_key, ttl_covering_proof_window)
  -> success: proof chưa có trong cửa sổ, tiếp tục
  -> duplicate: từ chối proof đã sử dụng
  -> storage_error: không cấp quyền nếu route yêu cầu replay check
```

**Never use separate check-then-insert calls.** With multiple RS nodes, use a shared/partitioned store with enough consistency to prevent accepting duplicate proofs within the same window. TTL must **cover the full duration the proof could still be accepted**; deleting `jti` too early lets old proofs be replayed.

### DPoP Does Not Sign the Full Body or Query

Under DPoP rules, `htu` binds the URI excluding query/fragment parts. Nor does the proof **by default sign the JSON body**. DPoP is primarily **proof of possession and request binding on normalized fields**, not an end-to-end signature over an entire payment command. For sensitive operations, enforce payload authorization, transactions, and idempotency; never assume DPoP protects all fields from tampering.

## 14. Threat Model for mTLS and Device Keys

**RFC 8705** describes **certificate-bound access tokens**. The AS binds the access token to the Client certificate; the RS must verify the presenter actually holds the **mTLS-authenticated certificate** matching the thumbprint:

```json
{
  "active": true,
  "aud": ["api://orders"],
  "cnf": {
    "x5t#S256": "CERT_SHA256_THUMBPRINT_DEMO"
  }
}
```

### Questions During Threat Reviews

1. Is mTLS established at the **AS**, **RS**, **gateway**, or multiple points? **Client certificate authentication at the AS** does not automatically make issued access tokens certificate-bound.
2. Who selects/validates Client certificates, chains, and private keys? Does a reverse proxy terminate TLS?
3. Does the backend verify the thumbprint **from an authenticated TLS layer** or only from an `X-Client-Cert` header?
4. When rotating certificates, are old tokens rejected because the thumbprint changed? What is the rotation/overlap policy?
5. If a key/device is lost or compromised, within what time can related tokens and grants be revoked?

### Do Not Equate Proof of Possession with Device Attestation

A DPoP/mTLS signature proves **the sender can use the private key**. It **does not prove** the private key sits in a Secure Enclave/TPM, the device is untampered, the person holding the device is the account owner, or the user approved the request. If the threat model demands those assurances, add **enrollment, attestation, user authentication/presence, and dedicated policies**, while recognizing hardware limits and malware using the signer in-place.

## 15. Revocation Lag and Caching: Time-Based Threat Model

With opaque tokens, the AS can revoke a token before `exp`. Yet the RS/gateway usually avoids querying the AS on **every** request when introspection caching is enabled.

```text
T0:        AS cấp token A (exp=T0+600)
T0+30:     Gateway introspect A -> active=true; cache 30 giây
T0+35:     Attacker lấy bản sao A
T0+40:     AS commit revoke A
T0+41..60: Gateway có thể còn cache positive theo policy
T0+60+:    Cache hết TTL / invalidation đã đến -> introspect lại
            -> active=false -> từ chối A
```

**The risk window** does not necessarily close when the AS receives revocation. With an unexpired positive cache, the RS may not yet see the change; this must be documented in the risk register and SLA.

### TTL Principles

```text
remaining_token_lifetime = max(0, exp - now)
effective_cache_ttl = min(
    local_max_ttl,
    AS_permitted_ttl,
    remaining_token_lifetime,
    revocation_freshness_budget
)

if AS_response_has_no_store:
    do_not_cache()
```

`AS_permitted_ttl` and `revocation_freshness_budget` are **configuration/contract limits**, not automatic RFC 7662 fields. If introspection omits `exp` and the AS permits caching, use a policy-bounded finite TTL; never treat tokens as perpetual.

### AS and RS Consistency

| Data Source | Replay Risk | Question to Test |
|---|---|---|
| **AS primary Token Store** | Revocation uncommitted or transaction failed. | Does revocation HTTP 200 reflect authoritative write per contract? |
| **AS read replica** | Replica lag reads stale active state. | Does post-commit introspection meet freshness SLA? |
| **RS introspection cache** | Positive cache still used post-revocation. | Are max TTL/invalidation and `no-store` respected? |
| **Gateway/edge cache** | Cache layer outside RS holds metadata or content lacking proper identity. | Were any extra caches missed when measuring propagation delay? |
| **Replay `jti` store** | Proof accepted on another node or after overly short TTL. | Atomicity, retention, and failover consistency? |

**Failing closed does not mean returning 401 for every error**. When the AS times out or the replay store breaks, the RS must not grant access without valid proof; HTTP **503** may reflect dependency failure more accurately than `invalid_token`.

## 16. Business Threat Model: Replay Causing Side Effects

An attacker does not always need elevated privileges to cause harm if an API re-executes an operation. For example:

```http
POST /payments/refund HTTP/1.1
Host: api.example.test
Authorization: Bearer opa_DEMO_PAYMENT_TOKEN
Idempotency-Key: refund-request-demo-001
Content-Type: application/json

{
  "payment_id": "payment-42",
  "amount": 10000
}
```

Even a legitimate Client may retry a request after timeout; if business logic **re-executes** upon receiving an identical request, it could issue a double refund. **DPoP only prevents reusing the proof**, while a Client can generate **a valid new proof** to retry the same action. Therefore:

- **OAuth token validation:** who may present the credential, and is token active/scope/audience/binding valid?
- **Business authorization:** is the subject allowed to refund `payment-42` for that amount?
- **Idempotency/transaction:** is a logical operation executed **at most once per contract**?

An `Idempotency-Key` works only when the backend binds it to **identity/tenant, operation, payload fingerprint**, and transaction state, storing/checking it **atomically**. Never use DPoP `jti` as the business idempotency key because every legitimate retry must craft a new proof.

### New Threat Scenario to Add to Risk Register

If the payload was permitted for the token and Client yet **timing changes** go unchecked, an old action might execute after object state changed. Sensitive operations need **business preconditions** such as version/ETag, transaction deadlines, order state, and commit-time permission checks rather than relying solely on cached `active:true`.

## 17. Red-Team / QA Test Plan per Attack Path

You do not need to trigger production incidents to prove a threat model. Use **valid synthetic tokens in test environments**, fake clocks, fault injection, and multi-node setups when needed.

### Threat → Test → Acceptance Matrix

| Threat ID | Test Simulation | Passing Criteria |
|---|---|---|
| **T1** | Send synthetic token through gateway and inspect logs/APM/test traces. | No raw `Authorization`/opaque token in unauthorized sinks. |
| **T1/T4** | Take DPoP-bound token and send without proof. | RS/gateway rejects; no Bearer downgrade. |
| **T2** | Token `aud=api://orders` calls `api://payments`. | Rejected for wrong audience despite `active:true`. |
| **T3** | Revoke active token while cache holds old entry. | Convergence stays within SLA; never caches past `exp`/`no-store`. |
| **T4** | Submit validly signed proof with key differing from `cnf.jkt`. | Binding mismatch rejected. |
| **T5** | Replay one `jti=J1` proof across two RS nodes. | Never accepted twice within window; replay store atomic. |
| **T5** | Race attacker/Client to use unseen proof first. | Document residual risk, TLS, and guardrails; do not claim “impossible”. |
| **T6** | Simulate abused signer in test environment. | Monitoring, revoke/recovery, and business privilege limits exist. |
| **T7** | Send `X-Verified-Subject: admin` from Internet. | Header stripped/ignored; backend grants no access. |
| **T8** | Redeem the same authorization code twice. | Code single-use; second attempt rejected per grant rules. |
| **T8** | Reuse rotated refresh token in two concurrent requests. | No off-policy token minted; family/reuse detection handled. |
| **T9** | Retry POST with same idempotency key/payload. | Single side effect per contract; conflict if payload differs. |
| **AS failure** | Introspection 5xx/timeout, no unexpired cache. | RS denies access; returns appropriate dependency error. |
| **Bad metadata** | String `active="true"` or missing mandatory `cnf`. | Denies access due to invalid schema evidence. |
| **Proxy** | Rewrite host/path and forged `X-Forwarded-Host`. | DPoP `htu` checked against trusted public URI; no bypass. |
| **mTLS** | Present bound token with mismatched certificate. | Access denied even with active token and valid scope. |

### Using Fake Clocks to Test Time Windows

```text
proof_iat = T0
proof_acceptance_window = W

At T0:      first use P may pass if all conditions valid
At T0 + 1:  replay P must be rejected
At T0 + W:  result follows documented freshness boundary
After W:    P is rejected as stale

replay_store_retention >= the entire period P can be accepted
```

**Never use `sleep` to infer exact boundaries** when you can inject clocks into AS/RS/replay stores. For multi-node setups, test with concurrency barriers instead of sequential calls expecting them to represent races.

### Unit Test for Audience Check and Replay Key

```typescript
type Introspection = {
  active: boolean;
  aud: string[];
};

function acceptsAudience(
  info: Introspection,
  expected: string
): boolean {
  return info.active === true && info.aud.includes(expected);
}

// Mã minh họa: production cần validate JSON schema trước hàm này.
const orders = {
  active: true,
  aud: ["api://orders"]
};

if (!acceptsAudience(orders, "api://orders")) {
  throw new Error("Unexpected denial");
}
if (acceptsAudience(orders, "api://payments")) {
  throw new Error("Audience substitution vulnerability");
}
```

This snippet illustrates only **audience matching on an already-parsed list**; it tests neither sender binding nor networking. Integration/end-to-end tests with real AS and RS/gateway in a test environment are required; avoid claiming unit tests close T2/T4/T5 completely.

## 18. Replay Detection and Incident Response

**You cannot identify an attacker with certainty solely from IP geolocation or seeing the same bearer token multiple times.** Mobile users, NAT, proxies, and legitimate retries also send multiple requests with the same token; for bearer tokens, that is normal behavior.

### Signals to Observe

| Metric / Event | Analytical Value |
|---|---|
| Duplicate DPoP `jti` scoped to protected key/RS. | Proof replay or Client improperly retrying proofs. |
| DPoP `ath`, `htm`, `htu` mismatch. | Token substitution, broken path rewrite, or wrong-target replay. |
| mTLS thumbprint mismatch. | Sender binding failure, certificate misconfig, or stolen token. |
| 401 `invalid_token` and introspection `active:false`. | Token expired, revoked, nonexistent, or rejected by policy. |
| Multiple tokens/Clients from anomalous sources per risk model. | Suggests token leak/credential misuse, **not an automatic conclusion**. |
| Revocation commit → RS denial latency. | Measures revocation SLA and cache/replica staleness. |
| Replay store insert conflicts or outages. | Proof anomalies and risk of lost anti-replay guarantees. |
| Route/header/proxy configuration change events. | Detects bypasses from config/boundary shifts. |

**Never log raw tokens, DPoP proofs, refresh tokens, `Authorization`, private keys, or introspection credentials** to “prove replay”. Use correlation IDs, restricted internal token references, and redacted verification events.

### Short Response Playbook

1. **Classify** whether raw bearer token, DPoP proof, refresh token, or private key/signing access was exposed.
2. **Scope** issuer, Client, subject, tenant, audience, and RSs that may accept the credential.
3. **Revoke/rotate** per policy: access token, refresh family, grant, or keys; avoid wrongly revoking other Clients.
4. **Invalidate caches** if reliable invalidation events exist; measure convergence time of each RS.
5. **Fix the leak source** (logs, APM, XSS, proxy, storage, signer permissions), rather than merely tweaking TTL/revoking.
6. **Reconcile side effects** that occurred prior to revocation; if payments/orders happened, apply business remediation.
7. **Update the threat model**: which preconditions materialized, which controls failed, which regression tests must be added.

### Incident Communication Rules

Never state “the token was revoked so no data was accessed” without reviewing **when the token leaked, first use, caches, logs, and RSs**. Revocation cuts future access subject to system latency; it neither reverses data already read nor completed side effects.

## 19. Design Review: Choosing Controls by Risk Level

Architecture teams can use the table below to select proportionate controls rather than forcing the heaviest solution everywhere:

| System Condition | Minimum Controls to Consider | Decision to Record |
|---|---|---|
| Read-only API, low-sensitivity data, confidential Client. | TLS, no token logging, audience/scope, TTL, introspection, and revocation. | Are bearer access tokens acceptable? |
| API reading sensitive personal data via public Client. | XSS/device theft threat model, BFF when suitable, short token TTL, DPoP if AS/RS support. | What is the risk if token leaks without key? |
| Refund/financial-operation API. | Sender-constrained tokens when feasible, granular business rights, idempotency, audits, and revocation SLA. | Must both token replay and duplicate transactions be blocked? |
| Multi-gateway/multi-region system. | Distributed replay store/nonce policy, cache propagation, consistency, and fail-closed. | How are cross-node `jti` uniqueness and revocation latency ensured? |
| Backend has direct call path. | RS self-verifies or blocks direct traffic, internal service auth. | Can the gateway be bypassed? |
| Device keys could be invoked by malware. | Device security, key isolation, user presence when appropriate, recovery, and token/session revocation. | Are attestation or advanced device controls needed? |

**Risk acceptance criteria need an accountable owner**, test evidence, and a review date. Marking “T5 Mitigated” just because a single-node test stopped duplicate `jti` while production runs across three regions is invalid.

### Architecture Decision Template

```text
Threat ID:          T3 - token active cache after revocation
Business impact:    unauthorized API access after grant revoked
Affected boundary:  AS -> RS/gateway introspection cache
Chosen design:      positive cache <= policy budget, invalidation enabled
Residual risk:      bounded propagation delay during network partition
Validation:         test revoke with cache warm, multi-region, AS outage
Owner:              AS and API platform owners
Acceptance:         evidence that measured delay meets approved SLA
Review trigger:     new cache layer, higher token TTL, new API scope/region
```

## 20. Final Checklist and Key Takeaways

When finalizing the **Token replay** threat model, verify:

1. **Described attacker goals and affected assets**, not merely saying “token stolen”.
2. **Defined threat actors and capabilities**: token only, token + proof, or token + private key/signer.
3. **Mapped data paths and trust boundaries** across Client, gateway, RS, AS, store, replay cache, and observability.
4. **Distinguished legitimate multi-use bearer tokens from unauthorized replay**; do not turn normal access tokens into single-use tokens off-policy.
5. **Audited credential leak sources**: logs/APM, URLs, TLS termination, browser/mobile storage, backend forwarding.
6. **Checked audience/scope per target RS**, not only `active:true` or a Client ID.
7. **Verified sender binding at RS** when AS issues DPoP/mTLS-bound tokens; never downgrade to Bearer.
8. **Evaluated DPoP first-use race, `jti` replay, and key compromise** without promising absolute protection.
9. **Analyzed revocation/cache/replica behavior over time**, knowing acceptable lag and fail-closed policies.
10. **Checked code/refresh replay and business idempotency** as separate attack paths with transactions/rotation.
11. **Tied every threat to an owner, controls, and tests**, with a risk register, acceptance evidence, and residual risk.
12. **Established monitoring/response plans** that never log raw tokens or sensitive keys, plus threat-model update triggers.

**Core takeaway:** A Token replay threat model does not end at “the opaque token is introspected by AS and returns `active:true`”. **Introspection checks token state**, **sender binding proves key possession**, **audience/scope restrict purpose**, **cache/revocation govern freshness**, and **business permissions govern the operation**. Attackers win when any one of these layers is skipped or placed across the wrong trust boundary. A practical threat model turns assumptions into **conditional scenarios, concrete controls, measurable tests, and responsibly accepted residual risks**.

### Standards Documents

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
