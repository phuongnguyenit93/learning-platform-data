# Anomaly Detection

## 1. Why is anomaly detection important for opaque bearer tokens?

A system places an **opaque access token** in the `Authorization: Bearer ...` header, and the Resource Server (RS) calls **token introspection** to verify that the token is active, has the right audience, and has sufficient scope. At the protocol level, a request carrying a valid token can be processed. However, **a technically valid token does not prove that the sender is the party authorized to hold the token**.

Suppose a bearer access token `T1` is copied from logs or a Client machine. An attacker sends the same `T1` from another network, repeatedly calling a data export endpoint. If `T1` is still `active:true`, has the right audience and scope, and has no sender constraint, the RS may not be able to distinguish a legitimate Client's request from an attacker's request **solely based on the token value**.

**Anomaly detection** adds visibility into *how credentials are used*: frequency, action sequences, connection origins, traffic pattern shifts, types of accessed data, and signs of constraint violations. The goal is to **detect potential abuse early, prioritize investigation, and trigger appropriate responses**, even while the token remains active.

This lesson belongs to the **Replay protection** chapter, covering **"Anomaly Detection"**, in the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The focus is designing anomaly detection around **OAuth 2.0 opaque access tokens**, differences from JWTs, and coordinating **scope, audience, expiration, revocation, caching, introspection, and fault tolerance**.

> **Important rule:** Anomaly detection is an **additional layer**, not a replacement for token validation or authorization. Never use an anomaly detection system to legitimize tokens that are `active:false`, wrong-audience, missing scope, or unauthorized to access records.

## 2. Not every token reuse is a replay attack

The term **replay** must be tied to a specific anti-replay mechanism. A bearer access token is usually designed to be used **multiple times** within its lifetime.

| Behavior | Reasonable conclusion | Appropriate control |
| --- | --- | --- |
| Client sends `T1` to call 20 valid APIs | **Normal**, if matching permissions and usage patterns | Validate token, scope, audience, rate limits |
| Two different requests use the same access token `T1` | Insufficient proof of theft | Analyze context and behavior |
| Same already-**ROTATED** refresh token `R1` is sent to AS | **Clear reuse signal** per rotation policy | Detect family reuse and revoke active successor |
| Same DPoP proof `jti` presented again within freshness window | Proof replay signal if validator is implemented properly | Reject proof per RFC 9449, store `jti` atomically |
| Token `T1` used in parallel from different networks doing bulk downloads | **Anomalous**, yet theft unconfirmed | Risk scoring, investigation, step-up, or revocation per policy |
| Request rejected due to wrong issuer/audience | **Validation failure**, not merely an anomaly score | Reject first; record security signal if helpful |
| A user logs in legitimately from mobile data then switches to Wi-Fi | Can be normal variation | Use context, do not default to treating as an attack |

The difference:

- **Protocol-level anti-replay**: deterministic verification, such as a refresh token consumed only once or a DPoP `jti` never accepted twice within a defined boundary.
- **Behavioral anomaly detection**: evaluates imperfect evidence such as request volume, network addresses, API paths, and volume of accessed data.

**Do not call the event "same opaque access token appeared in two HTTP requests" definitive proof of an attack.** Without sender-constraining or per-request nonces/proofs, plain bearer access tokens are not single-use.

## 3. Threat model: what does the attacker want to do?

Anomaly detection is useful when it answers a **specific attack scenario**, not merely displaying colorful charts.

| Potential token leak source | Attacker capability | Signals to observe |
| --- | --- | --- |
| Access logs containing Bearer header or token in URL | Reuses unexpired bearer token | New network origin, different request pattern, abnormal data reads |
| XSS or malicious code in browser Client | Extracts token and sends it out | Access spike, shift from UI behavior to bulk API calls |
| Compromised mobile/desktop machine | Uses token or keys/proofs co-located on the device | Hard to distinguish from legitimate Client; requires endpoint defenses and extra constraints |
| Stolen refresh token | Requests new access tokens via token endpoint | Refresh reuse, grant/session anomalies, issuer-side telemetry |
| Source code or CI leaks client secret | Requests tokens via allowed grant | Token issuance surge, different grant/Client origin, unusual scope/resource |
| Buggy Client integration | Retry storm, sending wrong-audience tokens, excessive API calls | Spike in 401/403/429, timeouts, broken request sequences |
| Insider with data access | Uses valid credentials for unauthorized activities | Large data exports, rare object access, workflow shifts |

**Not every attack produces a clear anomaly pattern.** An attacker may go slowly, use proxies in the same region, or hijack the legitimate device itself. Therefore, never treat a "low risk score" as proof credentials have not been compromised.

Conversely, a legitimate change like an app rollout or users switching networks can trigger alerts. The system must manage **false positives** to avoid forcing mass re-logins.

## 4. Placing anomaly detection in the authn/authz pipeline

An API defense pipeline should distinguish **mandatory decisions** from **supplementary risk evaluation**:

1. Receive Bearer credential from a **source accepted by the API**, over HTTPS.
2. Identify AS/issuer from trusted configuration; introspect opaque token or use valid cache.
3. Reject if `active` is not boolean `true`, token has wrong issuer/audience, is expired, or fails sender constraints.
4. Check **route scope** and **record/tenant permissions**.
5. Record minimal normalized security event; **never log raw tokens**.
6. Apply anomaly rules/risk engine to request context; decide additional controls per policy.
7. Execute business logic or return corresponding error, auditing the final outcome.

```mermaid
flowchart TD
    A[Request API với opaque bearer token] --> B[Kiểm tra header, HTTPS, giới hạn đầu vào]
    B --> C[Introspection hoặc cache hợp lệ]
    C --> D{Active, issuer, aud, exp, sender binding hợp lệ?}
    D -- Không --> X[Từ chối: invalid token/verification failure]
    D -- Có --> E{Đủ scope và quyền bản ghi?}
    E -- Không --> Y[403 hoặc 404 theo policy]
    E -- Có --> F[Thu thập tín hiệu đã chuẩn hóa]
    F --> G[Risk/anomaly evaluation]
    G --> H{Policy response}
    H -- Rủi ro thấp --> I[Cho phép thao tác]
    H -- Trung bình --> J[Giới hạn/challenge/step-up nếu hỗ trợ]
    H -- Cao, bằng chứng mạnh --> K[Chặn và kích hoạt revoke/điều tra]
    X --> L[Audit không ghi credential]
    Y --> L
    I --> L
    J --> L
    K --> L
```

**The ordering in the diagram is a logical model, not a requirement for every request to call a synchronous risk engine service.** Some signals can be collected at the gateway, AS, or in an asynchronous pipeline. However, the final decision must preserve the principle of **never letting unverified tokens pass**, and blocking actions must have policies avoiding self-inflicted denial of service.

## 5. Useful anomaly detection signals

| Signal | Example | Things to note |
| --- | --- | --- |
| **Request rate** | Jumps from 2 req/s to 800 req/s for one token | Legitimate batch jobs can spike; bound by Client/route |
| **Distinct origin / ASN** | Same token fingerprint from multiple ISPs in a very short time | NAT, proxies, mobile roaming, and API gateways create noise |
| **Geo-velocity** | Two requests suggesting distant locations within implausible travel time | GeoIP is inaccurate; VPNs and proxies are legitimate |
| **HTTP method/route shift** | Read-only token suddenly calls bulk export/update endpoints | Must verify scope and permissions, not just statistics |
| **Sensitive action burst** | Repeated consecutive exports or refunds | Needs business context and rate-limit policies |
| **Deny ratio** | One Client suddenly generates many 401/403 errors | Could be mass token expiry or misconfiguration |
| **Unusual object fan-out** | Reading tens of thousands of distinct IDs | Could be a legitimate job; check tenant and object-level auth |
| **Refresh/token issuance anomalies** | Rising refreshes, `invalid_grant`, or client auth failures | Requires telemetry from AS, not inferred at RS |
| **DPoP/mTLS proof failures** | Duplicate `jti`, key/certificate binding mismatch | Direct security-relevant constraint violation |
| **Concurrency pattern** | Same token has two distant sensitive access streams | Analyze timing/network; do not assert theft from token reuse alone |
| **Token age / expiry proximity** | Sharp traffic surge right before `exp` | Could be faulty Client refresh or trying to exploit lifetime |
| **Revocation-lag symptom** | Token continues being accepted after a revoke event | Must investigate cache/replica lag, not only unusual users |

A single signal is rarely conclusive. For example, **access from two ASNs** could be a user switching from Wi-Fi to 4G or a backend with multiple egress NATs. Combining signals with **Client registration context, token type, scope, audience, route, tenant, and activity history** is much more effective.

## 6. Classifying signals: strong evidence, weak indicators, and operational faults

Separate three groups:

### 6.1. Clear constraint violation evidence

- A **rotated/consumed** refresh token re-presented within a family under anti-replay policy.
- A DPoP proof with an already-accepted `jti` reappearing within the replay check scope of the same key/context.
- mTLS/DPoP sender proof mismatching the key/certificate bound to the token.
- Revoked, inactive, or wrong-audience token still being used.

These signals support **immediate request rejection** when protocol/policy requires. However, **still authenticate the caller and scope before using a signal to revoke other credentials**, avoiding turning the system into a DoS tool.

### 6.2. Behavioral indicators requiring evaluation

- Unusual geo-velocity.
- Sudden rate surge on sensitive data endpoints.
- One token appearing across two unusual networks.
- Suddenly scanning many object IDs or calling rare endpoints.

These do not prove a token was stolen; they fit **risk scoring, adaptive controls, alerting, and investigation**.

### 6.3. Infrastructure and configuration failures

- Introspection timeout/HTTP `5xx`.
- AS/RS clock skew or expired cache TTL.
- AS replica has not yet seen new token/revocation.
- Buggy SDK making multiple concurrent refresh requests.
- Gateway stripping the `Authorization` header.

They can produce patterns resembling attacks yet **need availability and consistency handled at the proper layer**. Do not lump every `401` into "token replayed."

## 7. Tracking a token without logging raw bearer tokens

To know whether multiple requests used **the same access token**, the system needs an internal linking identifier. **Never use raw access tokens as log keys, metric labels, or trace IDs**.

One option is a **fingerprint/HMAC** computed in a trusted environment:

```text
token_ref = HMAC_SHA256(
    telemetry_key,
    "oauth-observability-v1" ||
    issuer_id || token_type || tenant_id || raw_token
)
```

Benefits:

- Links events using the same token **within the designed scope** without recording raw credentials.
- Avoids storing raw tokens in log backends or SIEMs.
- A dedicated telemetry HMAC key isolates it from the AS's HMAC key used for token state lookup.

However, **the fingerprint remains sensitive pseudonymous data**: it can link activity, leak privacy, and increase system cardinality. Read permissions, retention, environments, and purposes must be restricted, and never disclose it in error responses.

### Node.js example generating a fingerprint

```javascript
import { createHmac } from "node:crypto";

function tokenFingerprint(rawToken, context, telemetryKey) {
  if (typeof rawToken !== "string" ||
      rawToken.length === 0 ||
      rawToken.length > 8192) {
    throw new Error("invalid_token_input");
  }
  const { issuerId, tenantId, tokenType } = context;
  if (!issuerId || !tenantId || !tokenType) {
    throw new Error("missing_trust_context");
  }

  const mac = createHmac("sha256", telemetryKey);
  const fields = [
    "oauth-observability-v1",
    issuerId, tenantId, tokenType, rawToken
  ];
  // Length-prefix ngăn ghép chuỗi mơ hồ.
  for (const value of fields) {
    const encoded = Buffer.from(value, "utf8");
    const prefix = Buffer.alloc(4);
    prefix.writeUInt32BE(encoded.length);
    mac.update(prefix);
    mac.update(encoded);
  }
  return mac.digest("base64url");
}

// telemetryKey lấy từ secret manager ở workload tin cậy;
// không ghi rawToken, telemetryKey hoặc fingerprint ra log công khai.
```

**Sample code is not a token validator.** Only compute fingerprints for events after the request is parsed per contract, properly authorized, and trusted issuer/tenant are determined. Never take `issuerId`/`tenantId` solely from Client-supplied headers and treat that as safe tenant separation.

## 8. Normalized event format across Gateway/RS/AS

Anomaly detection needs a **consistent event schema**, without extracting the entire introspection response:

```json
{
  "event_id": "evt-api-1284",
  "event_type": "oauth.access_request_evaluated",
  "occurred_at": "2030-05-01T09:02:14.180Z",
  "issuer_ref": "issuer-primary",
  "rs_ref": "orders-api",
  "tenant_ref": "tenant-17",
  "client_ref": "orders-mobile",
  "token_ref": "hmac-fingerprint-internal-only",
  "route_template": "/orders/{id}",
  "method": "GET",
  "decision": "authorized",
  "source_network_class": "mobile-network",
  "risk_signal_codes": [],
  "correlation_id": "req-93bd"
}
```

This is an **illustrative application schema**, not standard required fields of RFC 7662. Identifiers and timestamps can be used to correlate behavior, so appropriate access control, retention, and personal data protection must apply.

### What should be collected?

| Field | Purpose | Risk if collected improperly |
| --- | --- | --- |
| Event ID and correlation ID | Deduplication, flow investigation | Using token as correlation ID |
| Trusted issuer/RS/tenant | Separate trust domains | Mixing two issuers sharing `sub` |
| Internal token fingerprint | Correlate requests sharing a token | Leaking behavioral identifiers across systems |
| Route **template** | Analyze operation types | Logging real paths containing data/tokens |
| Decision and reason code | Distinguish 401/403/rate limit/outage | Writing full metadata or secrets into errors |
| IP prefix/ASN if permitted | Detect new network origins | Unnecessarily storing full IPs, GeoIP dependence |
| Sensitive action category | Score risk by function | Conflating read and data-export operations |
| Timestamp/clock health | Sequence analysis, velocity windows | Clock skew creating false "impossible travel" |

Do not log **`Authorization` headers, refresh tokens, client secrets, DPoP private keys, session cookies, queries containing credentials**, or sensitive object contents just to "boost AI accuracy."

## 9. Which events to collect at Authorization Server vs Resource Server?

The **AS** holds token issuance/revocation details; the **RS** holds API request context. Understanding abuse requires **correlation**, without exchanging raw credentials.

| AS telemetry | RS telemetry |
| --- | --- |
| Token issuance by Client, grant, and granted resource | API route, method, decision, and business action |
| Refresh success/failure; `invalid_grant`, reuse signals | Presented Bearer token and validation metadata |
| Grant/session/refresh family revocation | Introspection cache hit/miss and enforcement time |
| Client auth errors; grant/scope request anomalies | Deny ratio, object fan-out, export/download volume |
| Sender proof failures at token endpoint | Sender proof failures at RS if deployed |
| AS token store/replication health | RS clock health, downstream errors, gateway policy |

```mermaid
sequenceDiagram
    autonumber
    participant C as Client hoặc attacker
    participant R as Resource Server
    participant A as Authorization Server
    participant T as Security telemetry pipeline
    participant D as Risk/Detection service
    C->>R: API request + opaque access token
    R->>A: Introspect khi cache miss
    A-->>R: active và metadata được phép
    R->>R: Kiểm active/issuer/audience/scope/quyền
    R-->>C: API response theo authorization
    R->>T: Event đã redact + token_ref nội bộ
    A->>T: Issuance/refresh/revoke event phù hợp
    T->>D: Chuẩn hóa, dedupe và correlation
    D->>D: Rule/score và xử lý policy
    D-->>R: Tín hiệu quyết định khi có kênh được xác thực
    D-->>A: Đề nghị revoke qua luồng có quyền khi cần
```

If the risk engine is **asynchronous**, a request can complete before an alert is raised. To **block an in-flight request**, design a **synchronous decision path** with timeouts, authenticated responses, approved fallbacks, and DoS protection. Never assume an async audit pipeline can revoke instantaneously.

## 10. Identifying network origin: IP/ASN is a signal, not an identity

IP addresses help spot access-origin changes, yet many exceptions exist:

- A mobile user switches from Wi-Fi to 4G within seconds.
- Carrier-grade NAT causes thousands of devices to share public IPs.
- A backend has multiple egress gateways/regions.
- Corporate VPNs route requests from varying exit nodes.
- IPv6 privacy addresses rotate over time.
- Browsers/Clients are routed through global edge networks.

**Do not hard-bind opaque bearer tokens to a single IP** if the architecture cannot tolerate it, as that causes severe errors for mobile users or distributed services. Cryptographic sender-constraining like mTLS/DPoP differs fundamentally from "today's IP differs from yesterday's."

### Be careful with `X-Forwarded-For`

If an RS sits behind a reverse proxy, taking "Client IP" directly from a header spoofable by callers is wrong. Trust forwarded header chains only per a **configured list of trusted proxies**, identifying the right origin hop and verifying the path. An `X-Forwarded-For: 127.0.0.1` header attached by an attacker **does not prove** the request came from localhost.

GeoIP is also not accurate GPS. Never use geographic discrepancies as the sole reason to revoke all of a user's grants.

## 11. Impossible travel and geographic shifts

A common rule detects the same token or session appearing in two very distant locations within a short interval:

```text
Sự kiện 1:
  token_ref = T_hash
  location_estimate = City A
  time = 09:00 UTC

Sự kiện 2:
  token_ref = T_hash
  location_estimate = City B
  time = 09:02 UTC

Rule:
  distance(A, B) / delta_time > threshold
  => possible_impossible_travel
```

However, several factors must be handled:

1. **Location source** may be an approximate IP geolocation guess, not true physical location.
2. **Event timestamps** can be reordered by queues, clock skew, or retries.
3. **Proxy/VPN location** can differ from user location.
4. A **service account** running multi-region does not fit rules designed for personal phones.
5. The system might observe **two requests sharing a token** sent through a legitimate aggregator system.

Therefore the right conclusion is a **risk signal requiring verification**, not "token is definitely stolen." Combine with sensitive actions, device/session events, rates, and Client-type history.

## 12. Request rate, object fan-out, and sensitive actions

A bearer token with `orders.read` scope can legitimately read many orders. Yet a sudden jump from a few records to tens of thousands per minute can indicate **data scraping or exfiltration**.

Example signal groups:

| Rule | Illustrative condition | Appropriate action |
| --- | --- | --- |
| RPS above baseline | 500 req/min instead of 20 req/min | Rate limit, alert, inspect Client type |
| Sharp rise in unique object IDs | Thousands of distinct `/orders/{id}` | Check object-level permissions, block enumeration |
| Export burst | 100 exports in 1 minute | Limit data exports or step-up if flow supports |
| Sensitive method shift | From normal GETs to sensitive POST/PATCH | Evaluate scope, business policy, and risk |
| Rising 403 rate | Token probes multiple unscoped routes | Investigate client bug or privilege probing |
| Rising 401 rate | Many invalid tokens | Check AS outage, mass expiration, token guessing |

The thresholds above are **purely illustrative**. An authorized batch job might send 10,000 requests/minute, whereas a payment endpoint warrants alerting after just a few consecutive refunds. **Per-client-type and per-route baselines** reduce false positives.

Crucially: **scope does not replace record-level authorization**. A token with `orders.read` still must not read orders belonging to another tenant. If the system lacks object-level authorization, anomaly detection only alerts after data has been accessed—it does not fix the root flaw.

## 13. Request sequence patterns and role-shift behavior

RPS statistics only describe "how many"; **sequence analysis** examines "in what order."

Example of a normal orders app:

```text
GET /orders
GET /orders/42
GET /orders/42/items
```

A flow worth reviewing:

```text
GET /orders/1
GET /orders/2
GET /orders/3
...
GET /orders/5000
POST /orders/5000/export
```

Yet **an unusual sequence does not automatically prove fraud**. An authorized migration tool may scan data sequentially. Compare against **Client purpose, scope, audience, tenant, rate policies, and business events**.

Do not assume an OAuth scope carries behavioral constraints itself. `orders.read` typically only describes a granted permission group; deciding whether "reading 5,000 orders/minute is acceptable" can be an independent **rate/business policy**.

### Distinguishing Service Clients from User Clients

An access token issued via `client_credentials` may represent the **service itself**, not an end user. Rules based on "moving user device" do not fit service-to-service traffic. For multi-worker, multi-region Clients, establish workload-specific baselines and clear credential bindings.

## 14. Risk scoring: combining signals by severity and confidence

A detection mechanism can assign scores:

```text
minh họa:
  new_asn_for_token            +15
  geo_velocity_unusual         +15
  sensitive_export_burst       +25
  object_fanout_high           +20
  recent_invalid_scope_probes  +15

  >= 60: high risk
  30-59: medium risk
  < 30: monitor
```

**These weights/thresholds only explain structure**, not a universal secure configuration. A system must calibrate against legitimate traffic, seasonality, Client platforms, and potential damage. Avoid **summing correlated signals as if independent**: "new IP" and "new ASN" are often the same network change.

An explicit policy:

| Level | Illustrative condition | Response |
| --- | --- | --- |
| **Low** | Plausible pattern, full validation | Allow and minimal audit |
| **Medium** | Weak indicators or unverified behavior change | Monitor, throttle rate/volume, step-up when supported |
| **High** | Strong signal combination on sensitive action | Block sensitive operation, security alert, consider revocation |
| **Critical / protocol violation** | Confirmed proof replay/binding mismatch or inactive token | Reject per protocol; handle revocation/incident per policy |

**Risk score must never be a condition to bypass validation.** An `active:false` token is invalid even if score is 0; a wrong-audience token cannot pass just because the Client has a good reputation.

## 15. Code example: simple risk signal evaluator

The JavaScript snippet below receives **normalized events without raw tokens**. It illustrates classification, not a production detection engine.

```javascript
const DEMO_POLICY = Object.freeze({
  highRiskScore: 60,
  mediumRiskScore: 30
});

function scoreAccessEvent(event) {
  // Caller phải bảo đảm event đã được xác thực/chuẩn hóa,
  // token validation và authorization không bị bỏ qua.
  const evidence = new Set(event.signalCodes ?? []);
  let score = 0;
  const reasons = [];

  const weights = new Map([
    ["NEW_NETWORK_FOR_TOKEN", 15],
    ["GEO_VELOCITY_UNUSUAL", 15],
    ["SENSITIVE_EXPORT_BURST", 25],
    ["OBJECT_FANOUT_HIGH", 20],
    ["RECENT_SCOPE_PROBING", 15]
  ]);

  for (const [signal, weight] of weights) {
    if (evidence.has(signal)) {
      score += weight;
      reasons.push(signal);
    }
  }

  const level =
    score >= DEMO_POLICY.highRiskScore ? "HIGH" :
    score >= DEMO_POLICY.mediumRiskScore ? "MEDIUM" : "LOW";

  return { level, score, reasons };
}

const sample = scoreAccessEvent({
  signalCodes: [
    "NEW_NETWORK_FOR_TOKEN",
    "SENSITIVE_EXPORT_BURST",
    "OBJECT_FANOUT_HIGH"
  ]
});
// sample.level === "HIGH" (15 + 25 + 20 = 60).
```

**Important limitations:** The code neither generates signals itself nor proves Client compromise. Production requires time windows, Client-type baselines, event deduplication, event authorization, versioned policies, precision monitoring, and rollback mechanisms. Prevent untrusted sources from injecting `signalCodes=["..."]` to lock accounts.

## 16. Sliding-window detection: rate limiting differs from anomaly scoring

**Rate limiting** can be an immediate enforcement control, whereas **anomaly scoring** uses historical patterns. They can work together yet are not identical.

Example of a 60-second window counting verified requests for an internal token fingerprint:

```text
window_key = issuer_id || rs_id || tenant_id || token_ref || route_class
window_length = 60 seconds

count = atomic_increment(window_key, bounded_ttl)

if count > allowed_limit_for_client_class:
    enforce_throttle_policy()
    emit("RATE_ANOMALY")
else:
    continue_other_checks()
```

Design considerations:

- **Atomic increment** at the counter store; multiple RS instances must not each grant their own full quota when a cluster-wide quota is needed.
- **Cardinality and memory limits**: an attacker can generate countless random tokens to explode keys. Create counters only for verified tokens or enforce separate ingress guards.
- **Timing**: use TTL/monotonic durations of the counter store properly; clock skew distorts windows.
- **Quota hierarchy**: may need scoping by Client, tenant, route, IP class, and token, avoiding letting one legitimate Client exceed quotas merely due to many users.
- **Timeouts/failures**: choose fallback per route sensitivity; never let a risk counter failure turn an inactive token into active.

**Do not use raw access tokens as Redis keys that might be dumped or logged.** Use HMAC fingerprints with bounded retention and proper ACLs.

## 17. DPoP: proof replay checks differ from behavioral anomaly detection

**DPoP (RFC 9449)** is a cryptographic proof-of-possession mechanism. In supporting protocols, the Client sends a **DPoP proof JWT** bound to HTTP method/URI, timestamp, and `jti`; the RS/AS verifies the proof in context.

Important components can include:

| Attribute | Verification meaning |
| --- | --- |
| `jti` | Unique proof identifier, used for proof replay detection within the needed window |
| `iat` | Proof creation timestamp, must fall within freshness policy |
| `htm` | HTTP method, compared with actual request |
| `htu` | Target HTTP URI per profile canonicalization rules |
| `ath` | Hash of the access token when the proof accompanies an access token at the RS |
| `nonce` | Additional binding to a server nonce when enforced by the recipient |
| Signature and key/JWK | Proves the proof was signed by the key tied to the token binding |

**Merely seeing duplicate `jti` is insufficient** without verifying signature, key, token binding, method, URI, freshness, and other required conditions. These fields must be verified per **RFC 9449 and deployment profile**, never just decoding the JWT and trusting its payload.

### Replay cache for `jti` requires atomicity

After verifying necessary conditions, a receiver can store `jti` scoped by **key/context and freshness window**:

```text
replay_key = HMAC(
  replay_cache_key,
  issuer || receiver || proof_key_thumbprint || jti
)

result = atomic_insert_if_absent(replay_key, ttl=proof_acceptance_window)
if result == ALREADY_PRESENT:
    reject_proof_replay()
else:
    continue_request_authorization()
```

**TTL and key semantics must match the `iat`/nonce/freshness window**. A cache living on only one RS instance in a cluster can miss replays hitting another instance; shared state or routing constraints meeting the threat model must be defined.

Do not treat `jti` as a secret or a substitute for signatures. A DPoP proof with a fresh `jti` yet invalid signature must still be rejected, and a DPoP-bound access token must never be accepted as an **unbound Bearer**.

## 18. mTLS sender-constraining and anomaly detection points

With **mTLS** and certificate-bound access tokens per an applicable profile (such as RFC 8705), tokens can bind to Client certificates. If an attacker only steals the raw token without the matching key/cert, the request fails sender-binding.

Notable signals:

- Bearer/access token presented yet certificate mismatches binding;
- Client certificate revoked/expired while requests continue being attempted;
- A supposedly certificate-bound token gets forwarded by a gateway without mTLS proof;
- Traffic to sensitive endpoints rises abnormally from another workload/certificate.

**Must verify the TLS chain and ensure cert info cannot be spoofed via arbitrary headers**. If TLS terminates at a gateway and the RS receives cert metadata via headers, gateway/RS must enforce a **trust boundary**, strip Client-sent headers, and protect internal hops.

The anomaly engine does not replace the **verify cert/token binding** step. Rejecting for binding mismatch is a cryptographic/protocol decision; logging alerts and statistics is a supplementary step.

## 19. Refresh token reuse detection is a strong signal from the AS

When the AS implements **refresh token rotation**, each valid refresh replaces the old token. If an **already-consumed** refresh token is re-presented, the AS can detect **reuse**. This is far stronger evidence than "access token IP changed."

```mermaid
sequenceDiagram
    autonumber
    participant C as Client hợp lệ
    participant X as Bên giữ bản sao refresh token
    participant A as Authorization Server
    participant S as Refresh token family state
    participant R as Resource Server
    C->>A: Refresh bằng R1
    A->>S: Atomic consume R1, tạo R2
    S-->>A: Commit
    A-->>C: Access A2 + refresh R2
    X->>A: Dùng lại R1
    A->>S: R1 đã ROTATED?
    S-->>A: Có, family còn ACTIVE
    A->>S: Revoke active successor/family theo policy
    A-->>X: invalid_grant
    A->>R: Tín hiệu invalidation nếu thiết kế hỗ trợ
    Note over R: Introspection kế tiếp xét trạng thái grant/access
```

**The AS may not be able to distinguish** which request belongs to the legitimate Client and which to the attacker if both hold R1. Policy should avoid merely rejecting R1 while **leaving the refresh successor active** when it might belong to the attacker.

For public Clients, RFC 9700 requires appropriate anti-replay protections when issuing refresh tokens, such as **rotation or sender-constraining**. However, **reuse detection does not automatically revoke every issued access token**: that is an AS policy decision and must become visible to the RS via introspection/appropriate state.

## 20. Opaque access tokens, introspection, and response on suspected theft

For **opaque access tokens**, the RS typically verifies via **RFC 7662 Token Introspection**:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_access&token_type_hint=access_token
```

The AS may return:

```json
{
  "active": true,
  "client_id": "orders-mobile",
  "sub": "user-123",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

And after the token is invalidated by the AS per policy:

```json
{
  "active": false
}
```

**`active` is the required field of a successful introspection response per RFC 7662; the remaining fields are optional per the standard and may be required per the AS–RS contract.** The RS must verify issuer/audience, scope, expiration, sender-binding if any, and record permissions.

If the risk engine suspects T1 was stolen, the system can:

1. **Alert/investigate** without changing state when signals are weak.
2. **Restrict sensitive operations** or require re-authentication via a trusted flow if policy supports.
3. **Revoke the access token or grant** when evidence and policy are strong enough.
4. **Introspection returns `active:false`** for revoked tokens; RS rejects upon seeing the status.
5. **Emit cache invalidation** to shrink the window RS uses stale `active:true` snapshots, while still keeping a ceiling TTL.

**The RS must never force `active:true` just because the risk score is low.** If the AS returns `active:false` or cannot verify the token, access must not be granted.

## 21. Introspection caching and detection/revocation latency

A system may use:

```text
10:00:00 RS cache introspection T1: active=true, TTL 20s
10:00:05 Detection service xác định nguy cơ cao, AS revoke T1
10:00:07 Client/attacker gửi T1 vào cùng RS
10:00:07 RS cache hit: vẫn có snapshot active=true
10:00:20 Cache hết hạn; introspection mới trả active=false
```

Therefore:

- **Detecting an anomaly at 10:00:05 does not mean enforcement at 10:00:05**.
- Event invalidation shrinks the stale window if delivered and processed promptly, yet can be lost.
- Positive TTL must be bounded by `exp` if known, revocation policy, and staleness budget.
- Introspection cache keys must bind **specific token, issuer, RS/caller, and tenant/trust context** when altering outcomes.
- Never extend an expired cache on AS timeout; when valid evidence is missing, **fail closed**.

```text
positive_ttl = min(
  configured_max_ttl,
  remaining_access_token_lifetime_if_known,
  allowed_revocation_staleness,
  other_policy_limits
)

if positive_ttl <= 0:
    do_not_cache_positive()
```

**Clock skew and replica lag** can also introduce latency or false alerts. A detector must track **time sources and event ordering**, without treating every request with an odd timestamp as replay.

## 22. Designing risk-based responses: avoid disrupting the whole system

An anomaly detector might see the same token at two IP addresses. If it immediately auto-revokes **every session across the entire tenant**, an attacker only needs to provoke an alert to cause a massive denial of service.

Response levels should be separated:

| Action | When to consider | Main risk |
| --- | --- | --- |
| **Audit and alert** | Single signal, low confidence | Alert fatigue, retaining data too long |
| **Per-route/Client rate limit** | Bursts, scraping, exceeding quota | Blocking legitimate batches if baseline is wrong |
| **Step-up authentication** | Sensitive action, re-verification possible | Not all OAuth flows support it; UX complexity |
| **Block sensitive operations** | High risk, insufficient proof to revoke full session | Reduces availability, requires accurate route classification |
| **Revoke specific token** | Clear credential exposure or strong policy-defined risk | Must handle cache/invalidation, Client retries |
| **Revoke refresh family/grant** | Refresh reuse or compromise per policy | Legitimate users must re-authorize |
| **Revoke all user sessions** | Account compromise with strong evidence/severe threat | High blast radius, avoid automating from weak signals |

**Step-up authentication does not simply mean the RS asks for a password inside an API request.** A safe flow must be supported by the identity system/AS, properly scoped and bound, avoiding arbitrary password transmission over APIs. Without step-up capability, the system can **deny sensitive actions and direct the Client through a designed authorization flow**.

A request blocked by rate limiting does not necessarily have an invalid token; avoid leaking risk rule internals or user/session details in public responses.

## 23. HTTP codes: invalid token, missing scope, rate limit, or infrastructure failure?

| Scenario | Typically appropriate response | Notes |
| --- | --- | --- |
| Missing Bearer credential | **401 Unauthorized** | Bearer challenge, do not read token from URL |
| AS returns `active:false` or wrong audience/issuer | **401**, possibly `invalid_token` | Do not retry infinitely with revoked token |
| Token valid yet missing route scope | **403 Forbidden**, possibly `insufficient_scope` | Not proof of token replay |
| Token sufficient scope yet lacks record permission | **403** or **404** per policy | Independent object-level authorization |
| Rate limited per policy | **429 Too Many Requests** when appropriate | May include `Retry-After`, avoid revealing detection rules |
| Action denied by risk policy | **403** or challenge result per API contract | Do not mark token invalid if not yet revoked |
| AS timeout/`5xx`, cache expired | **503** or appropriate infrastructure error | **Fail closed**, never fake `active:true` |
| Rotated refresh token reused | Token endpoint typically `invalid_grant` | Requires handling family state at AS |
| DPoP proof replay/binding mismatch | Error per specific DPoP/token profile | Do not mix with Bearer errors by guesswork |

Example Bearer challenge for a revoked token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Example rate limit:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Cache-Control: no-store
```

Do not use `401 invalid_token` for every anomaly error: Clients will think the access token has definitely expired and try to refresh, potentially triggering a **refresh storm** or breaking legitimate sessions.

## 24. Deploying a fault-tolerant and protected detection pipeline

A realistic pipeline may use **event producers** at gateway/RS/AS, a **message broker**, **stream processor**, **rule engine**, **case management**, and a least-privilege **action executor**.

```mermaid
flowchart LR
    G[Gateway và Resource Servers] --> P[Redaction/normalization]
    A[Authorization Server] --> P
    P --> B[Event bus có ACL]
    B --> W[Window aggregations]
    W --> D[Rules / risk decisions]
    D --> O[Alert/case management]
    D --> X[Policy action service]
    X --> S[AS revoke API / trusted admin workflow]
    S --> I[RS cache invalidation]
```

System requirements:

1. **Schema versioning**: events evolve in a controlled way; never silently drop required fields.
2. **Authentication/authorization**: only trusted producers can emit events and only authorized action services can request revocations.
3. **Deduplication**: retried publishes must not double-count scores or trigger redundant revocations.
4. **Ordering**: events can arrive out of order; use event time/ingestion time and late-event policies.
5. **Bounded state**: bound memory, TTL, and cardinality for token fingerprints.
6. **Backpressure**: when the event bus slows down, do not exhaust RS/AS memory or skip token validation.
7. **Disaster recovery**: after restarts, never resurrect revoked families/tokens; recover detector without losing security boundaries.
8. **Least privilege**: a detection service reading telemetry **does not automatically gain permission to revoke every Client/tenant**.

If an async risk pipeline fails, the system must still **enforce authentication, introspection, scope/audience/object authorization, and core rate limits**. For sensitive endpoints requiring synchronous risk decisions, losing the risk service must lead to **pre-defined behavior** (e.g., deny/challenge), never accepting by default.

## 25. Clock skew, event delay, and fabricated "impossible travel"

When RS region A runs 7 seconds fast and region B runs 5 seconds slow, the same real sequence can be observed **out of order** or with negative elapsed time.

```text
Thời gian thực:
    R1 từ vùng A lúc 10:00:00
    R2 từ vùng B lúc 10:00:04

Event timestamp không đồng bộ:
    R1 ghi 10:00:07
    R2 ghi 09:59:59

Sự kiện có vẻ diễn ra đảo chiều.
```

The detector needs:

- Synchronized and monitored NTP/chrony or equivalent trusted time sources.
- Recording **event time and ingestion time** when needed, with measured uncertainty.
- Handling out-of-order events with appropriate **watermarks/windowing**.
- Never adding minutes of leeway to token `exp` just to make anomaly metrics "look nicer."
- Distinguishing **network delay, queue backlog, cache TTL, clock skew, and replication lag**.

A geographic rule relying on Client-submitted timestamps **is untrustworthy** if Clients can supply those values. Only use controlled time sources/metadata with suitable accuracy.

## 26. Privacy, personal data, and over-surveillance risk

Anomaly detection easily leads to collecting more data than necessary. A system might try storing full IPs, locations, user agents, devices, routes, and token fingerprints for **every request forever**. That increases privacy risks and impact if the telemetry store is breached.

Principles:

1. **Data minimization**: every field must tie to a detection use case.
2. **Purpose limitation**: never use security telemetry for out-of-scope profiling without policy/legal basis.
3. **Finite retention**: short retention for detailed logs, longer for aggregates if appropriate.
4. **Access control**: only teams/roles needing access may view sensitive events.
5. **Bounded pseudonymization**: HMAC `token_ref` avoids leaking raw tokens, yet still allows behavioral linkage.
6. **Environment/tenant isolation**: never reuse telemetry keys to track users arbitrarily across tenants/issuers.
7. **Data access auditing**: know who read or exported investigation records.
8. **Legal/operational compliance**: respect personal data protection requirements applicable to the specific system.

**Never log raw refresh tokens to make reuse easy to find.** The AS can use digest/HMAC + token family/lineage and retain consumed state without storing original credentials.

## 27. Reducing false positives, evaluating detector quality, and rolling out rules

A new rule might detect theft yet also lock out thousands of legitimate users. Test **before enabling enforcement actions**:

### Recommended process

1. **Define threat scenario:** looking for stolen bearer tokens, refresh reuse, or data exfiltration?
2. **Engineer evidence-backed features:** trusted IP/ASN, route classification, `token_ref`, event time.
3. **Run in shadow mode:** compute scores/alerts only, do not revoke or block.
4. **Compare against ground truth:** confirmed incidents, abuse reports, authorized red-team tests.
5. **Measure precision/recall** where labels are good enough; break down false-positive rates by Client, tenant, and workflow type.
6. **Calibrate by segment:** public Client, confidential service, mobile, BFF, partner API.
7. **Canary rollout:** enforce only within a small approved scope with rollback capability.
8. **Post-deployment monitoring:** revocations, step-ups, retry storms, support tickets, and user errors.

Never treat "attack" labels generated by the rule itself as **independent ground truth**. For example, if a rule marks every new IP as theft and then measures precision using labels generated by that same rule, the metrics will mislead operators.

### Distinguishing alert severity from confidence

An event may carry **high potential damage** yet **weak evidence**. For example, a token with large refund rights appearing from a new IP: high sensitivity, yet a new IP alone does not prove theft. Track **impact** and **confidence** separately, avoiding automatic revocation from a single uncalibrated score.

## 28. Testing checklist for anomaly detection and replay protection

| Scenario | Expected signal/outcome |
| --- | --- |
| Legitimate Client calls API 10 times with same access token | Not flagged as protocol replay solely for repeating token |
| Stolen bearer from another source | Unusual network origin and action signals; responds per policy |
| Mobile switches from Wi-Fi to 4G | Not auto-revoked on isolated IP/ASN change |
| Multi-region service account | Appropriate baseline, user impossible-travel rules not applied |
| Gateway receives spoofed `X-Forwarded-For` | Uses only trusted proxy chain to infer source IP |
| Token revoked by AS | Introspection `active:false`, RS rejects despite low risk score |
| Wrong-audience token | RS rejects before risk evaluation |
| Right-scope token accesses wrong tenant's record | RS rejects at object-level authorization |
| 403 surge due to SDK bug | Detector distinguishes Client bugs from potential privilege probing |
| Export burst from authorized Client | Rate/quantity policy per Client type and scope |
| Raw token appears in simulated logs | Redaction prevents credential storage, fires leak alert per runbook |
| Unauthorized access to token fingerprints | No raw tokens exposed; telemetry keys and retention protected |
| Unverified tokens flood junk requests | Does not create unbounded keys in detection state |
| DPoP `jti` reused across two RS instances | Replay cache/validator blocks per design boundary |
| Invalid-signature DPoP proof with new `jti` | Proof rejected; never trust `jti` alone |
| mTLS token used with different certificate | Rejected for binding mismatch |
| Refresh token R1 reused after rotation | AS detects reuse and handles active family |
| Two concurrent valid refresh requests | Atomic transaction; Client single-flight reduces duplicates |
| Lost refresh response | Retry/false-positive policy tested |
| AS introspection timeout | RS grants no access when cache invalid |
| Duplicate events | Detector deduplicates, never increments score twice |
| Out-of-order events | Windowing does not draw overconfident conclusions |
| ±5 second clock skew | Geovelocity/sequence alerts account for uncertainty |
| Risk engine outage | Sensitive endpoints follow protective fallbacks |
| Spoofed detection service action | Revoke rejected due to missing authentication/authorization |
| Lost revocation event | RS still blocks within cache TTL limits if AS state is visible |
| New rule in canary | Does not exceed approved false-positive budget |
| Unauthorized access to audit logs/SIEM | Contains no raw bearer tokens, refresh tokens, or client secrets |

Combine **rule unit tests**, **AS–RS integration tests**, **multi-instance tests** for atomic replay detection, **chaos/outage tests**, and **authorized red-team simulations** to evaluate detection capability and real enforcement latency.

## 29. Practical scenario: token stolen and used to export orders

A system has:

- Client `orders-dashboard` using an **opaque bearer access token** `T1` with `scope=orders.read orders.export`.
- RS `orders-api` verifying via introspection with max 8-second positive cache.
- AS with revocation state and invalidation events.
- Telemetry service recording token HMAC fingerprint, route template, ASN class, and risk signals; never storing raw tokens.

### Step 1: legitimate request

User calls:

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_T1
```

RS verifies `active:true`, right issuer/audience, sufficient `orders.read`, and user permission to read order 42. Detector sees normal behavior.

### Step 2: attacker steals token

Due to a misconfigured APM, the raw Bearer header appears in exposed logs. Attacker copies T1 and sends multiple export requests from a new network source. **The token has not expired** and has no sender constraint, so relying on `active` alone cannot detect sender identity.

The anomaly engine observes signals:

```text
NEW_NETWORK_FOR_TOKEN        +15
SENSITIVE_EXPORT_BURST       +25
OBJECT_FANOUT_HIGH           +20
-------------------------------
DEMO_SCORE                   =60 / HIGH
```

This is an **illustrative score**, not forensic proof or definitive confirmation of account compromise.

### Step 3: executing controlled response

Per sensitive API policy:

1. Halt or rate-limit high-risk export operations via an authenticated decision path.
2. Alert the security team; inspect network origin evidence, request IDs, and access token issuance events.
3. If compromise evidence suffices per policy, AS revokes T1 and related credentials/grants within a **reasonable scope**.
4. Emit cache invalidation; subsequent RS introspection receives `active:false`.
5. Stop further leaks at APM/logs, assess accessed data, and notify per incident procedures.

### Step 4: verifying effectiveness

Do not merely confirm the AS saved `revoked_at`. Test token T1 against **every RS instance**, measuring time from AS commit to the last time an RS accepted T1. Check cache TTLs, clock skew, replica lag, event delivery, and network errors. If T1 still works for 30 seconds despite a promised 8-second max cache, investigate that gap separately.

### What changes if DPoP or mTLS is used?

If the token is properly bound to a proof key/certificate and the attacker **only** grabs the raw token from logs, requests can be rejected immediately for lacking valid proofs. Anomaly detection then remains helpful to record attempts to use tokens with wrong bindings, while **sender-binding verification is the direct blocking layer**.

## 30. Design exercise: building a non-DoS detector

Design an anomaly detection system for a **payments API with opaque access tokens**, 3 RS regions, multi-instance AS, and 3 Client groups: SPA/BFF, native mobile, and service-to-service.

### Constraints

1. Never log raw tokens, refresh tokens, or client secrets to logs/event buses.
2. Never accept tokens failing `active`, issuer, audience, or scope due to a low score.
3. A new IP or different GeoIP **never auto-revokes a grant**.
4. Each Client type has tailored baselines and route policies.
5. Events may arrive out of order, duplicated, or dropped; the detector maintains bounded resources.
6. If the risk service fails, sensitive payment routes must have an **approved fallback**.
7. When deciding to revoke, define **token/family/grant scope** and enforcement SLO across all RSs.
8. Audit trails must distinguish **DPoP proof replay**, **refresh token reuse**, and **access token behavioral anomalies**.

### Questions to answer

| Question | Design points needed |
| --- | --- |
| How to identify the same token? | HMAC fingerprint, issuer/tenant, retention, and IAM |
| Where does trusted source IP come from? | Trusted proxy chain, gateway policy |
| Which risks can block immediately? | Validation/proof violations vs behavioral alerts |
| Where do counters/windows live? | Atomicity, cardinality, time handling, multi-region |
| When to step-up? | Supported AS/IdP flow, transaction type, and UX |
| When to revoke? | Confidence + impact, approvals, token/family/grant scope |
| What if events are lost? | Outbox/replay, TTL, reconciliation, monitoring |
| How to measure effectiveness? | False positives, detection latency, enforcement latency, incident outcomes |
| How to resist attackers spoofing events? | Producer authentication, action authz, and idempotency |

**Acceptance criteria:** A legitimate request is permitted per its rights, a proof replay is rejected per profile, an anomalously behaving stolen bearer token can be detected/throttled, and no single weak IP signal can lock out accounts en masse.

## 31. Common misconceptions

1. **"Using an access token twice is a replay attack."** False: bearer access tokens can normally serve multiple requests.
2. **"Opaque tokens can't be replayed because payloads are unreadable."** False: anyone holding a bearer token can try presenting it.
3. **"`active:true` proves the Client hasn't been compromised."** False: it only reflects that the token is active in introspection context.
4. **"A low risk score lets you skip issuer, audience, or scope."** Never.
5. **"Same token on two IPs definitely means stolen."** No: mobile/VPN/NAT and multi-region setups are common exceptions.
6. **"With GeoIP, you know exactly where the user is."** False: GeoIP is an estimate.
7. **"Repeated DPoP `jti` without checking signature suffices to prove replay."** No: proofs must be verified per profile.
8. **"DPoP and refresh token rotation are the same mechanism."** No: one binds proofs, the other tracks refresh token lineage.
9. **"Hashing tokens in the database detects stolen bearer tokens everywhere."** No; hashing at rest does not replace behavior monitoring and sender-binding.
10. **"An anomaly alert means the RS already blocked the token."** No: action paths, AS state, caches, and consistency still matter.
11. **"Revoking a refresh family automatically revokes all issued access tokens."** Not by default; depends on AS policy.
12. **"Raw tokens must be logged for good investigations."** No: controlled fingerprints and audit metadata are usually safer.
13. **"Monitoring HTTP 401 alone is enough."** No: abuse can use valid tokens and receive 200s.
14. **"If the risk service is down, let all sensitive actions pass."** No: an evaluated fallback is required.
15. **"All Clients should share the same impossible-travel thresholds."** No: multi-region services differ from mobile users.
16. **"An unsigned/un-ACL'd `password_changed` or `reuse` event should still trigger revocation for safety."** False: creates a DoS vector.
17. **"HTTP 429 always means an invalid token."** No: it typically indicates rate limiting.
18. **"With DPoP/mTLS, behavioral monitoring isn't needed."** No: keys and devices can be compromised, and legitimate Clients can abuse privileges.
19. **"A high-accuracy ML model is enough to drop API authorization."** No: policies and authorization remain mandatory.
20. **"Store detailed events forever to aid future investigations."** No: data minimization and retention are required.

## 32. Self-check questions

1. Why isn't using the same bearer access token for multiple requests automatically a replay attack?
2. What does anomaly detection add to `active`, issuer, audience, and scope validation?
3. Name three ways an opaque token can leak and three signals that may appear when it is abused.
4. Distinguish **proof replay**, **refresh token reuse**, and **behavioral anomaly**.
5. Which signals are more deterministic than unusual IPs or GeoIP?
6. Why must `X-Forwarded-For` be processed through a trusted proxy chain?
7. How do you create a token fingerprint to correlate events without logging raw tokens?
8. Why does an HMAC fingerprint still need access controls and retention like sensitive data?
9. For what legitimate reasons can an impossible-travel rule misfire?
10. How do you choose different baselines for a mobile Client vs a `client_credentials` service?
11. Why shouldn't two correlated signals be counted as two completely independent pieces of evidence?
12. When risk score is high yet the token is still active, which responses should be weighed before revoking all sessions?
13. When a DPoP `jti` repeats within the freshness window, what must be verified and stored atomically?
14. How does mTLS sender-binding differ from IP checking?
15. What does reusing a rotated refresh token R1 indicate, and why must the active successor be considered?
16. If a stolen bearer token is detected and revoked by the AS, what lets the RS still accept it briefly?
17. When AS introspection times out and the cache is expired, what should the RS do?
18. Why does a detector event stream need deduplication, watermark/late-event handling, and bounded cardinality?
19. What impact can a false positive from a Client switching Wi-Fi to 4G cause if the risk response is too broad?
20. Which metrics demonstrate fast detection while proving enforcement across all RSs remains intact?
21. Why shouldn't raw tokens be logged even when tracing security incidents?
22. Design a bulk-export case study where risk policy blocks sensitive abuse without locking out an entire tenant.

**Remember:** **Anomaly detection in replay protection** is about observing **credential usage behavior and constraint violations**, not claiming every reuse of a bearer access token is replay. With **opaque access tokens**, the RS must verify tokens via **RFC 7662 introspection** or a trusted mechanism, checking **`active`, issuer, audience, scope, expiration, and resource permissions**; anomaly detection can then use **HMAC fingerprints, route/rate/object fan-out, network origin, and AS signals** to evaluate risk. **DPoP/mTLS** enforces profile-based sender-binding, while **refresh token rotation** detects old credentials being reused. When threats are detected, respond according to **severity and evidence**, protect telemetry from leaking tokens, control false positives and DoS, and ensure **revocation, introspection caching, consistency, and fail-closed** truly take effect at every Resource Server.
