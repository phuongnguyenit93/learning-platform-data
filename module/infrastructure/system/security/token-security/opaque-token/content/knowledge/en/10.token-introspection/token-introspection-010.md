# Auditing Introspection Calls

**Auditing introspection** is recording and correlating key events when a **Resource Server (RS)** asks an **Authorization Server (AS)** to inspect an access token, to answer: *who verified the token, when, for which resource, what was the result, what was the access decision, and are there signs of anomalies?* Auditing helps investigate incidents, detect abuse, prove policy enforcement, and evaluate token revocation lag.

In module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, an access token can be an **opaque token**: a non-self-describing string presented by the client via `Authorization: Bearer ...`. The RS commonly uses **OAuth 2.0 Token Introspection (RFC 7662)** to know whether the token is active (`active`) and retrieve permitted metadata such as scope, audience, subject, and expiration. **Audit** is an observability and evidence-retention layer around that verification process; it **is not the introspection endpoint**, does not replace token verification, and must never expose bearer tokens.

> Principle: **Record enough evidence to investigate decisions, but never turn logs into a store for access tokens, refresh tokens, authorization codes, or RS authentication credentials.**

## 1. Goals and scope of auditing introspection

A useful audit system must distinguish at least four event layers:

| Layer | Recorder | Events to observe | Limits of the evidence |
| --- | --- | --- | --- |
| **AS – introspection endpoint** | Authorization Server | Whether caller authenticated, request permitted, token `active` or `inactive`, latency, errors | Does not know full data-access permissions enforced later by RS |
| **RS – token verification** | Resource Server | Whether token verification via introspection/cache/JWT succeeded, audience and scope passed | May not generate a new introspection request on cache hits |
| **RS – authorization decision** | Resource Server | Whether subject was permitted to act on the specific resource/tenant | Valid scope alone is insufficient to conclude object access permission |
| **AS – token lifecycle** | Authorization Server | Issuance, refresh, revocation, expiration, or validity changes related to token | State changes at AS may not be seen immediately by RS due to caching |

Never call an `active: true` record "the user is permitted to read data". The AS only returns status and metadata per contract; the **RS** must still check `audience`, `scope`, resource policies, and tenant. Likewise, an audit record at the AS does not prove every API request was introspected: **introspection caching** can let multiple RS requests share one prior verification result.

### How does auditing differ from regular logging and metrics?

- **Audit event**: an important decision or action with a stable schema, trusted emitter identity, timestamp, and trail for investigation.
- **Application log**: operational diagnostic info; may be more detailed yet should not contain tokens or unnecessary sensitive metadata.
- **Metric**: aggregated figures such as introspection count, error rate, p95 latency, cache hits; never attach tokens or users as metric labels.
- **Distributed trace**: request processing chain across services; helps connect events via trace IDs, yet traces must also have secrets stripped before collection.

Systems can share a collection platform, yet must enforce access controls and retention policies matching the sensitivity of each data type.

## 2. Event flow: audits originate at AS and RS

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant AUD as Audit pipeline
    C->>RS: GET /v1/orders/42 + Bearer opaque token
    RS->>RS: Ghi request_id; tra cache xác minh
    alt Cache miss hoặc hết TTL
        RS->>AS: POST /introspect qua TLS + xác thực RS
        AS->>AS: Xác thực caller, kiểm tra quyền introspect, trạng thái token
        AS-->>AUD: audit: introspection_evaluated
        AS-->>RS: active + metadata được phép công bố
        RS-->>AUD: audit: verification_result, source=introspection
    else Cache hit hợp lệ
        RS-->>AUD: audit: verification_result, source=cache
    end
    RS->>RS: Kiểm tra audience, scope và quyền trên đơn hàng
    RS-->>AUD: audit: authorization_decision
    RS-->>C: 200 / 401 / 403 / 503 theo kết quả
```

The diagram above illustrates **logical flow**. Systems do not have to send audit events synchronously over the network on the main processing path; they can write to a protected outbox/queue and forward to reduce latency. However, asynchronous delivery mechanisms need policies on event loss, durability, and retries; never claim "audited" if an event has not been durably persisted.

**Note:** the `AS --> Audit` arrow represents generating a record, not that the AS sends raw tokens to the audit system. At every layer, transmit only **minimal information** sufficient for audit traceability.

## 3. The introspection workflow that audits must accurately reflect

RFC 7662 defines a typical introspection request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rs-placeholder>
Content-Type: application/x-www-form-urlencoded

token=opq_example_K7rM2pQ9&token_type_hint=access_token
```

All values in the example are dummy values; the `Basic` header only illustrates one caller authentication method. The AS can use mTLS or another suitable method. Communication must go over TLS; **do not log request bodies containing `token` or `Authorization` headers**. `token_type_hint` is only a hint, not proof of a valid token.

An illustrative response:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "exp": 1924992000
}
```

Per RFC 7662, **`active` is the core field**; fields like `aud`, `scope`, `sub`, and `exp` depend on contract and AS policy. For inactive tokens, non-existent tokens, or tokens whose status must not be disclosed to the introspecting RS, the AS typically returns:

```json
{
  "active": false
}
```

An **improperly authenticated** introspection request is a different case: the AS must enforce endpoint access checks and reject per protocol/policy (e.g., HTTP `401`) instead of letting any caller probe tokens. Internal audits can record `caller_auth_failed` or `request_denied`, yet **public responses should not disclose** whether a token exists or internal reasons leading to `inactive`.

## 4. Designing a traceable audit schema

An audit event should have **common fields** so teams can search, correlate, and test:

| Field | Example value | Purpose |
| --- | --- | --- |
| `event_id` | `evt_7f3a...` | Unique event ID to deduplicate on retries |
| `event_type` | `introspection.evaluated` | Activity type, separating verification from authorization |
| `timestamp` | `2026-12-05T03:00:00.000Z` | Standard UTC time in RFC 3339/ISO 8601 |
| `service` | `authorization-server` | Emitting service |
| `environment` | `production` | Avoid mixing staging and production events |
| `correlation_id` | `req_4b9...` | Links related steps; must not be treated as a credential |
| `introspector_id` | `orders-api` | RS/party identity authenticated by the AS to introspect |
| `token_ref` | `tokref_example_8c1` | Safe pseudonymous ID to connect events **when genuinely needed** |
| `outcome` | `active`, `inactive`, `denied`, `error` | Classifies the actual result |
| `duration_ms` | `18` | Processing latency, aiding load/incident investigation |
| `error_class` | `dependency_timeout` | Stable error category, containing no secret exceptions |
| `schema_version` | `1` | Tracks audit event schema evolution |

Fields are **not required to appear in every event**. For instance, when introspection caller authentication fails, the AS has no trusted caller identity yet; never log a request-self-declared `introspector_id` as if verified. If no token record is found, `token_ref` may be absent; avoid generating identifiers that an adversary could use to test whether two fake tokens match.

**Separate three identities:** `introspector_id` is the RS calling introspection, `client_id` is the OAuth client issued the token, and `subject` is the subject represented by the token (if any). They **are not necessarily the same**; in particular, Client Credentials tokens do not default to representing a user.

### Classifying outcomes clearly enough for investigation

| Event | Internal meaning | What to avoid |
| --- | --- | --- |
| `introspection.active` | Valid caller, token confirmed active within allowed context | Inferring RS allowed every operation |
| `introspection.inactive` | AS returned `active: false` | Disclosing specific cause or third-party token info to client |
| `introspection.caller_denied` | Caller lacked introspection permission or had wrong credential | Logging plaintext credentials and Authorization headers |
| `introspection.invalid_request` | Request missing/malformed parameters per policy | Saving raw request body for debugging |
| `introspection.error` | AS database, cache, or internal dependency error | Recording fake `active: false` instead of infrastructure error |
| `verification.cache_hit` | RS reused valid verification metadata | Calling this a new introspection request at the AS |
| `authorization.insufficient_scope` | Token verified yet lacks scope for API operation | Conflating with token revocation |
| `authorization.resource_denied` | Scope may suffice yet subject lacks permission on object | Logging full sensitive object data into audit |

Use a **versioned** taxonomy and a mapping table to HTTP results. Add internal reason fields only when there is a clear operational need and proper read access control. Never rely on free-form error messages to aggregate reports.

## 5. Minimized, secret-safe audit event examples

Example **logged by AS when introspection completes** (all IDs are dummy):

```json
{
  "schema_version": 1,
  "event_id": "evt_demo_as_001",
  "event_type": "introspection.evaluated",
  "timestamp": "2026-12-05T03:00:00.000Z",
  "service": "authorization-server",
  "environment": "production",
  "correlation_id": "req_demo_913",
  "introspector_id": "orders-api",
  "outcome": "active",
  "token_ref": "tokref_demo_184",
  "duration_ms": 18,
  "error_class": null
}
```

Example **logged by RS for the permission decision** after checking metadata:

```json
{
  "schema_version": 1,
  "event_id": "evt_demo_rs_002",
  "event_type": "authorization.decision",
  "timestamp": "2026-12-05T03:00:00.024Z",
  "service": "orders-api",
  "environment": "production",
  "correlation_id": "req_demo_913",
  "verification_source": "introspection",
  "token_ref": "tokref_demo_184",
  "audience_check": "pass",
  "scope_check": "pass",
  "resource_policy_check": "deny",
  "operation": "orders.read",
  "http_status": 403
}
```

The two records accurately reflect the difference: **the AS recognized the token as active** yet **the RS denied reading the specific order**. The RS event avoids storing raw order numbers, usernames, or tenants when unnecessary; if an object must be identified for investigation, use minimal IDs, pseudonymization, or split read permissions by policy.

There are no `access_token`, `refresh_token`, `authorization`, `client_secret`, raw request body, or full introspection response fields in the examples above. This is an **intentional choice**: those fields can be credentials or disclose subject details, permission scopes, and resources.

## 6. Protecting tokens when correlating multiple events

A practical audit need is asking: "did these introspection calls use **the same token**?" Never answer this by storing raw tokens. Options by need level:

1. **Use only correlation ID / request ID** when investigating a specific request; this minimizes data most.
2. **Use an internal record ID** once the AS has verified and located the token, if that ID is not a bearer credential and exposes no sensitive data.
3. **Use a keyed fingerprint** (e.g., HMAC-SHA-256 under a dedicated audit key), only when events must be linked by token across services. Emit the pseudonymous ID only within controlled scope and retention.

Illustrative Python snippet for generating a fingerprint, not complete production code:

```python
import hashlib
import hmac


def audit_token_ref(raw_token: str, audit_key: bytes, key_version: str) -> str:
    # audit_key lấy từ secret manager, khác khóa phát hành/lookup token.
    # raw_token chỉ tồn tại tạm thời trong bộ nhớ xử lý yêu cầu.
    digest = hmac.new(
        audit_key,
        raw_token.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()
    return f"{key_version}:{digest}"
```

The example intentionally uses the full digest; in real deployments, evaluate storage/query needs and data minimization options. Even a fingerprint can become a **tracking identifier**: limit which services may generate it, who may query it, retention duration, and key rotation plans. When the audit key rotates, the fingerprint for the same token changes; **this is a change in audit representation**, not the token changing value itself.

**Do not include fingerprints in introspection responses to clients or unauthorized parties.** Do not use unkeyed hashes on low-entropy tokens; the primary control remains generating cryptographically random tokens with sufficient entropy. Avoid computing fingerprints from the full `Authorization` header (which may include sensitive data/inconsistent formatting); the adapter should only receive the extracted, safely handled token value.

### Data that must strictly never be logged verbatim

| Data | Why sensitive | What to log instead |
| --- | --- | --- |
| Raw access token / refresh token | Can be replayed while still valid | Correlation ID, internal record ID, controlled token fingerprint |
| `Authorization: Bearer ...` | Contains bearer credential | `auth_scheme=Bearer` or `credential_present=true` |
| Introspection caller credential (Basic/mTLS private material) | Grants access to protected endpoint | **Authenticated** caller identity and general auth method |
| Authorization code, PKCE verifier, secret | Can compromise OAuth transactions | Grant type, verification outcome, non-secret transaction ID |
| Full introspection request/response | Contains raw token or `sub`, scope, sensitive metadata | Outcome, RS identity, minimal decision codes |
| Cookies, session IDs, personal data, API payloads | Can expose sessions and resource contents | Operation code, pseudonymous subject, or restricted data |

Configure **redaction at source** as well as at collector/log ingestion layers. Do not rely on deleting tokens after logs have been replicated across backups, traces, dead-letter queues, or monitoring tools.

## 7. Linking audit events from AS and RS via correlation ID

An introspection request can usually be tied to the API request that triggered it, yet **never blindly trust client-sent `X-Request-ID` or trace headers**. The RS should validate format/length, generate its own ID when needed, and forward correlation metadata only over authenticated RS–AS channels. The AS must still record `introspector_id` from actual authentication info, not from a client-asserted header.

Example request flow:

```text
RS:  11:00:00.000 request_received          correlation=req-813
RS:  11:00:00.003 verification.cache_miss    correlation=req-813
AS:  11:00:00.013 introspection.evaluated    correlation=req-813, active
RS:  11:00:00.020 verification.success       correlation=req-813
RS:  11:00:00.024 authorization.denied       correlation=req-813, insufficient_scope
```

If **multiple concurrent RS requests** need to verify one token, an adapter can coalesce introspection into a single call (single-flight) to cut load. Then **one AS event** can correspond to **multiple RS requests**. Audits should capture that relationship via `verification_request_id`/trace span and related request IDs if truly needed; do not force a 1:1 assumption.

Use UTC-synchronized timestamps and also record durations using a monotonic clock where appropriate. Due to networks/queues, event arrival order in the audit system **is not necessarily execution order**; investigations must account for source timestamps, clock skew, and correlation IDs.

## 8. Introspection caching changes how audit metrics are read

RSs may cache `active: true` results for a short TTL to cut latency and AS load. Therefore:

- **API request count ≠ AS introspection count.** Cache hits produce authorized requests without the AS seeing a new introspection.
- **An `active: true` in AS audits does not guarantee the token stays active seconds later.** The token may be revoked or expire.
- **`active: false` counts do not fully reflect all denied accesses.** RSs also deny for scope, audience, data permissions, or errors prior to introspection.
- **Absence of an AS event at the time of an API request does not prove the RS skipped verification.** It could be a cache hit or another verification model; check RS events.

Hypothetical example:

| Time | AS state | What RS is using | Audit evidence |
| --- | --- | --- | --- |
| 09:00:00 | Token T is active | Cache miss, calls introspection | AS logs `active`, RS logs source=`introspection` |
| 09:00:04 | AS revokes T | RS still has `active: true` cache within approved TTL | AS has revocation event; RS may log source=`cache` |
| 09:00:10 | T remains revoked | RS cache expires, calls AS | AS returns `active: false`; RS rejects |

Timestamps are illustrative only, not a recommended TTL configuration. To audit **revocation lag**, link when state was invalidated at the AS with the **last time the RS accepted the token**, distinguishing actual processing time, event propagation lag, and configured cache TTL. Never claim "instant revocation" merely because the AS has a revocation endpoint.

For sensitive services, audits can additionally log numeric `cache_age_ms`, `verification_source`, `verification_policy_version`, or `cache_ttl_policy_ms` without tokens. **Avoid turning these numbers into proof that a token is still valid**: they only describe which verification result the RS relied on.

## 9. Errors to distinguish during investigation

| Symptom | True state | What audit should record | Typical RS behavior |
| --- | --- | --- | --- |
| AS returns `active: false` | Verification response says token is inactive/not disclosed | `outcome=inactive` | Rejects, usually `401 invalid_token` |
| RS gets `active: true` yet wrong audience | Token is not intended for RS | `verification=active`, `audience_check=fail` | Rejects, usually `401` |
| Valid token yet missing scope | Insufficient permission for operation | `scope_check=fail` | `403 insufficient_scope` |
| Sufficient scope yet lacking object permission | Not permitted to access resource | `resource_policy_check=deny` | `403` or `404` per policy |
| AS introspection timeout | **Unable to verify** | `outcome=dependency_timeout` | Denies access; may return `503` |
| AS returns `5xx` error | Verification component failure | `outcome=dependency_error` | Does not assume token is `active` |
| RS has cache within TTL | Valid prior metadata usable per policy | `verification_source=cache`, cache age | Checks audience, scope, resource permissions |
| RS has **expired-TTL** cache and AS fails | No trusted basis remaining | `cache_expired` + `dependency_error` | Does not silently extend cache |
| Introspection caller unauthenticated | Request to AS unauthorized | `caller_auth_failed` | AS rejects request; discloses no token status |

**Key boundary:** `active: false` is a **protocol result from the AS**, whereas a timeout is not. For accurate incident reporting, separate **token authentication errors**, **authorization errors**, and **infrastructure errors**; never lump all of them under one `invalid_token` label.

## 10. Detecting attack signals through audits

Audits only deliver value when detections map to concrete actions:

| Observed signal | Potential risk | Response/verification |
| --- | --- | --- |
| An introspector sees abnormal spike in `inactive` rate | Mass expired tokens, buggy client, or guessing tokens | Check client version, token issuance times, request volume, and network source |
| Repeated introspection calls with wrong credentials | Brute-forcing endpoint or misconfigured RS | Rate-limit, check source, verify client, security alert |
| Many introspection requests from unregistered callers | Endpoint probing, misconfiguration, or unauthorized access | Reject, investigate network path, check allowlists/policies |
| One `token_ref` appears across anomalous systems/regions | Possible token theft or improper forwarding | Cross-check client type, gateway, access mechanism; avoid claiming theft from one signal alone |
| Revoked token keeps getting accepted past TTL/SLO | Cache bug, slow invalidation, or missing check | Compare revocation time with `cache_age_ms`, route, and policy version |
| `insufficient_scope` spikes after a deploy | Policy change/missing scope or broken integration | Compare API versions, policies, issued grants |
| Introspection timeouts spike across multiple RSs | AS/network overload or outage | Check p95 latency, error rate, circuit breakers, cache misses |
| Successful RS requests without verification/audit events | Middleware bypass or audit pipeline data loss | Cross-check redacted access logs, traces, and queue stats |

Never put high-cardinality `token_ref`, `sub`, email, or client IDs into **metric labels**; that explodes cardinality, drives up cost, and can leak data. For security alerts, threshold against per-service baselines, avoiding declaring incidents from small samples.

### Suggested metrics

- `introspection_requests_total` by `introspector`, `outcome`, `environment` (only when labels are controlled).
- `introspection_duration_seconds` as a histogram to monitor p50, p95, p99.
- `resource_server_verification_total` by `source=introspection|cache|jwt`, `result`.
- `authorization_denials_total` by type `invalid_token|insufficient_scope|resource_denied|unavailable`.
- `audit_pipeline_delivery_failures_total` and latency from event emission to durable write.

Measure **cache hit/miss rate**, `active: false` rate, revocation detection lag, and introspection caller auth failures. Be able to explain whether metrics are measured at the **AS** or **RS**, as both sides have different event counts.

## 11. Storing, preserving, and controlling access to audits

Audit logs can reveal system topology, customer activity, API permissions, and security indicators. Therefore, manage logs as a **sensitive asset**:

1. **Minimize data at source**: collect only fields serving clear audit purposes; by default never collect raw requests/responses/tokens.
2. **Assure emitter identity**: service identity, TLS/mTLS, or trusted channels between services and collectors; never let clients forge audit events trusted on par with AS events.
3. **Prevent unauthorized modification/deletion**: append-only write permissions, access controls, tamper resistance, or integrity verification commensurate with risk.
4. **Control read and query access**: only authorized operations/security staff can view needed contents; audit reads, exports, or retention policy changes.
5. **Encrypt data** in transit and at rest; control keys, backups, and dead-letter queues holding events.
6. **Retention policies** aligned with data type, investigation needs, and applicable legal/organizational requirements; avoid arbitrary or indefinite retention.
7. **Test recovery and completeness**: detect lost events, retry duplicates, clock skew, parser bugs, and collector failures.
8. **Version schemas** and manage changes so dashboards/alerts do not misinterpret result fields after deployments.

If the audit pipeline must guarantee zero lost events for critical decisions, use a **transactional outbox**, durable queue, or equivalent mechanism. When the audit sink is unavailable, establish clear policies for buffering, retries, capacity limits, and behavior on high-risk operations. Never automatically **bypass access token authentication** to compensate for an audit write failure.

## 12. Safe audit logger example at the RS

The Python pseudocode below emphasizes **field allowlisting**, decision classification, and banning raw tokens from logs. The introspection adapter and durable writer are separate components assumed to be secured:

```python
from datetime import datetime, timezone
from uuid import uuid4


ALLOWED_OUTCOMES = {
    "active", "inactive", "insufficient_scope",
    "resource_denied", "dependency_timeout", "dependency_error",
}


def audit_event(*, service: str, correlation_id: str,
                outcome: str, verification_source: str,
                duration_ms: int):
    if outcome not in ALLOWED_OUTCOMES:
        raise ValueError("unknown audit outcome")
    if verification_source not in {"introspection", "cache"}:
        raise ValueError("unknown verification source")
    if not isinstance(duration_ms, int) or duration_ms < 0:
        raise ValueError("invalid duration")

    # Xây event theo allowlist; không truyền dict request/response thô.
    return {
        "schema_version": 1,
        "event_id": str(uuid4()),
        "event_type": "verification.result",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "service": service,
        "correlation_id": correlation_id,
        "outcome": outcome,
        "verification_source": verification_source,
        "duration_ms": duration_ms,
    }


# emit_audit_durably(audit_event(...)) qua kênh được bảo vệ.
# Không truyền token, Authorization header, client secret hoặc
# nguyên vẹn introspection response vào audit_event.
```

This is **design-illustrative code**; it does not yet validate `service`/`correlation_id` inputs across trust boundaries, bound lengths or protect against log injection, or implement retries/backpressure/outbox. When implementing, derive `service` from runtime identity and normalize `correlation_id` per policy. Selecting logged fields must fit audit needs, while subject/token data requires privacy review and access control.

## 13. Testing audits against realistic scenarios

Merely "having logs" does not equal complete auditing. Test **success paths, denial paths, and infrastructure failures**, including when caching is active:

| Test scenario | Expected verification/permission result | Expected audit evidence |
| --- | --- | --- |
| Valid opaque token, right audience/scope/permissions | RS may return `200` | AS `active` if fresh introspection occurred; RS `verification.success` and `authorization.allow` |
| Token `active: false` | RS rejects, usually `401` | AS `inactive`; RS `invalid_token`; token not logged |
| Active token yet wrong audience | RS rejects | RS `audience_check=fail`; not treated as `insufficient_scope` |
| Active token yet missing scope | `403 insufficient_scope` | RS `scope_check=fail` and corresponding operation |
| Right scope yet different tenant | `403` or `404` per policy | RS `resource_policy_check=deny`, no tenant data leaked |
| Unauthenticated introspection caller | AS denies request | Event `caller_auth_failed`; does not reveal whether token exists |
| Cache hit within TTL | RS verifies via cache then checks permissions | RS `source=cache`; **no need** for new AS event |
| AS timeout, no valid cache | RS denies access; possibly `503` | `dependency_timeout`, no fake `inactive` logged |
| AS timeout, cache expired | RS denies processing per policy | `cache_expired` and infrastructure error; TTL not silently extended |
| Token revoked while RS holds cache | Accept or reject depends on designed TTL/invalidation | Revocation event can be correlated with RS's next verification |
| Audit collector fails or queue full | Buffering/durability policy enforced | Delivery failure metric emitted, alerted, no silent event loss |
| Request carries token in URL/unusual header | Does not leak token via telemetry | Tests scan logs, traces, metrics, exceptions, and DLQ |

When testing, use **dummy tokens and test-only fixtures**, never sending production tokens into test systems or snapshot files. Beyond checking that events exist, verify **events contain no secrets**, have right field types and timestamps, are not duplicated beyond contract, and correlate across services.

## 14. Investigation scenario: revoked token yet API still returns 200

Suppose access token **T** was issued for `orders-api` with `scope=orders.read` and a 15-minute lifetime. The RS caches introspection results for up to 20 seconds per approved policy.

1. **10:00:00** — RS introspects T, AS returns `active: true`. AS audit logs `introspection.active`; RS logs `verification_source=introspection`.
2. **10:00:05** — AS revokes T. Token-lifecycle audit logs a **separate revocation event**, not an introspection event.
3. **10:00:10** — Client keeps using T. If cache is still valid, RS **may** return `200` after checking audience, scope, and data permissions. RS audit must show `verification_source=cache`, cache age, and outcome; AS may **receive no new introspection**.
4. **10:00:21** — Old cache expires; RS re-introspects and receives `active: false`. RS rejects, usually `401 invalid_token`, logging verification result and decision.
5. **Investigation** — Compare revocation timestamp with subsequently accepted RS requests; check cache TTL, invalidation mechanism, and revocation-lag SLO. If RS kept accepting **beyond policy limits**, investigate cache bugs, AS replicas, clocks, or middleware bypasses.

Timestamps are hypothetical, not describing a specific production system. **Do not conclude a vulnerability exists merely because AS logged revocation at 10:00:05 while RS returned 200 at 10:00:10**; evaluate against approved cache policy. Conversely, never use "we have caching" as an excuse to ignore evidence that the RS accepted tokens past allowed TTL.

## 15. Checklist for designing introspection auditing

- Does the AS authenticate and check permissions of the **introspection caller** before returning token data?
- Do audit events distinguish `active`, `inactive`, rejected requests, and infrastructure errors?
- Does the RS log verification source **introspection / cache**, audience, scope, and business permission results at an investigable level?
- Is there a safe **correlation ID** to connect AS–RS flows without logging raw bearer tokens?
- Are access tokens, refresh tokens, authorization codes, client secrets, Authorization headers, and raw requests/responses stripped from logs, traces, metrics, and audit queues?
- Is there a genuine need for `token_ref`? If yes, is that ID generated and stored under clear pseudonymization, key, query access, and retention policies?
- Are **AS introspection counts** distinguished from **RS authorization counts** on cache hits?
- Are p95/p99 latency, `active: false`, timeouts, rate-limits, cache hits, and revocation detection lag monitored?
- Are alerts set for abuse/credential stuffing or anomalous introspection callers while avoiding metric labels containing sensitive identities?
- Does the audit pipeline enforce access control, encryption, data integrity, retention limits, schema versioning, and lost-event detection?
- When the AS or audit pipeline fails, does the system have predefined behavior that **does not fail-open authentication**?
- Have tests confirmed audits **contain no credentials** on every error branch and correlate with RS permission decision logs?

**Takeaway:** auditing introspection needs to observe **three different things**: token status at the AS, the RS's verification process (direct or cached), and the RS's resource access decision. Those events can differ in timing, count, and outcome. A good audit system explains those differences, establishes revocation limits, and detects abuse, while strictly protecting bearer token secrets and sensitive metadata.

**Reference standards:** RFC 6749 (OAuth 2.0 Authorization Framework), RFC 6750 (OAuth 2.0 Bearer Token Usage), RFC 7662 (OAuth 2.0 Token Introspection), RFC 7009 (OAuth 2.0 Token Revocation), RFC 8707 (OAuth 2.0 Resource Indicators), RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens), and RFC 9700 (OAuth 2.0 Security Best Current Practice).
